import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


DATASETS = {
    "cwe-bench-java": {
        "diffdir": Path("results") / "faultline_java",
        "source_root": Path("data") / "cwe-bench-java" / "project-sources",
    },
    "primevul": {
        "diffdir": Path("results") / "faultline_primevul",
        "source_root": Path("data") / "primevul" / "project-sources",
    },
}


def primevul_order():
    path = Path("data") / "primevul" / "cwe_labels.tsv"
    if not path.exists():
        return []
    projects = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        projects.append(line.split("\t", 1)[0])
    return projects


def run_command(args, timeout):
    proc = None
    try:
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        stdout, _ = proc.communicate(timeout=timeout)
        return proc.returncode, stdout
    except subprocess.TimeoutExpired as exc:
        if proc is not None:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                proc.kill()
            output, _ = proc.communicate()
        else:
            output = exc.stdout or ""
            if isinstance(output, bytes):
                output = output.decode("utf-8", errors="replace")
        return 124, output + f"\n[TIMEOUT after {timeout}s]"


def tail(text, limit=4000):
    text = text or ""
    if len(text) <= limit:
        return text
    return text[-limit:]


def safe_log_name(dataset, project, stage):
    raw = f"{dataset}__{project}__{stage}"
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    safe = "".join(char if char.isalnum() or char in "._-" else "_" for char in raw)
    return f"{safe[:120]}__{digest}.log"


def validation_file():
    return Path("logs") / "validation_results.jsonl"


def read_validation_result(project):
    path = validation_file()
    if not path.exists():
        return None
    found = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("project_name") == project:
            found = item
    return found


def is_infrastructure_failure(message):
    lowered = (message or "").lower()
    markers = [
        "input/output error",
        "io.containerd.metadata.v1.bolt",
        "docker daemon",
        "docker desktop",
        "error during connect",
        "failed to solve: write /var/lib/desktop-containerd",
        "the pipe has been ended",
    ]
    return "build failed" in lowered and any(marker in lowered for marker in markers)


def remove_validation_result(project):
    path = validation_file()
    if not path.exists():
        return
    kept = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("project_name") != project:
            kept.append(item)
    path.write_text(
        "".join(json.dumps(item) + "\n" for item in kept),
        encoding="utf-8",
    )


def collect_cases(dataset_names, filters, primevul_limit=None):
    cases = []
    allowed_primevul = None
    if primevul_limit is not None:
        allowed_primevul = set(primevul_order()[:primevul_limit])
    for dataset in dataset_names:
        info = DATASETS[dataset]
        for patch in sorted(info["diffdir"].glob("*.patch")):
            project = patch.stem
            if dataset == "primevul" and allowed_primevul is not None and project not in allowed_primevul:
                continue
            if filters and not any(token in project for token in filters):
                continue
            cases.append({
                "dataset": dataset,
                "project": project,
                "diffdir": str(info["diffdir"]),
                "source_exists": (info["source_root"] / project).exists(),
            })
    return cases


def write_reports(rows):
    out_dir = Path("reports")
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path = out_dir / "paper_full_windows.csv"
    fieldnames = [
        "dataset",
        "project",
        "stage",
        "status",
        "reached_vuln_method",
        "elapsed_seconds",
        "message",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    counts = {}
    for row in rows:
        key = row["status"]
        counts[key] = counts.get(key, 0) + 1

    md_path = out_dir / "paper_full_windows.md"
    lines = [
        "# FaultLine Paper Full Windows Run",
        "",
        "## Summary",
        "",
        "| status | count |",
        "| --- | ---: |",
    ]
    for status, count in sorted(counts.items()):
        lines.append(f"| {status} | {count} |")
    lines.extend([
        "",
        "## Results",
        "",
        "| dataset | project | stage | status | reached_vuln_method |",
        "| --- | --- | --- | --- | --- |",
    ])
    for row in rows:
        lines.append(
            "| {dataset} | {project} | {stage} | {status} | {reached_vuln_method} |".format(**row)
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")


def load_existing_report():
    csv_path = Path("reports") / "paper_full_windows.csv"
    if not csv_path.exists():
        return []
    with csv_path.open("r", newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if row.get("status") != "Pending"]


def main():
    parser = argparse.ArgumentParser(description="Run FaultLine paper artifacts across benchmarks on Windows.")
    parser.add_argument(
        "--dataset",
        choices=["all", "cwe-bench-java", "primevul"],
        default="all",
    )
    parser.add_argument("--filter", nargs="+", help="Only run projects whose names contain one of these tokens.")
    parser.add_argument("--limit", type=int, help="Run only the first N selected cases.")
    parser.add_argument(
        "--paper-mode",
        action="store_true",
        help="Run the FaultLine paper count only: all 70 CWE-Bench-Java artifacts and the first 30 PrimeVul labels.",
    )
    parser.add_argument(
        "--primevul-limit",
        type=int,
        help="Limit PrimeVul cases using data/primevul/cwe_labels.tsv order.",
    )
    parser.add_argument("--fresh", action="store_true", help="Clear validation_results.jsonl before running.")
    parser.add_argument("--resume", action="store_true", help="Continue from reports/paper_full_windows.csv.")
    parser.add_argument(
        "--retry-statuses",
        nargs="+",
        default=[],
        help="When resuming, remove selected existing rows with these statuses and run them again.",
    )
    parser.add_argument("--recreate-timeout", type=int, default=900)
    parser.add_argument("--evaluate-timeout", type=int, default=1800)
    args = parser.parse_args()

    Path("logs").mkdir(exist_ok=True)
    if args.fresh and validation_file().exists():
        validation_file().unlink()

    rows = [] if args.fresh or not args.resume else load_existing_report()

    dataset_names = list(DATASETS) if args.dataset == "all" else [args.dataset]
    primevul_limit = 30 if args.paper_mode else args.primevul_limit
    cases = collect_cases(dataset_names, args.filter, primevul_limit=primevul_limit)
    if args.limit is not None:
        cases = cases[:args.limit]

    retry_statuses = set(args.retry_statuses)
    if args.resume and retry_statuses:
        selected = {(case["dataset"], case["project"]) for case in cases}
        before = len(rows)
        rows = [
            row for row in rows
            if not (
                (row.get("dataset"), row.get("project")) in selected
                and row.get("status") in retry_statuses
            )
        ]
        removed = before - len(rows)
        if removed:
            print(
                "Retrying "
                f"{removed} existing row(s) with status: {', '.join(sorted(retry_statuses))}"
            )

    completed = {
        (row.get("dataset"), row.get("project"))
        for row in rows
        if row.get("status") != "Pending"
    }

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_log_dir = Path("logs") / f"paper_full_windows_{run_id}"
    raw_log_dir.mkdir(parents=True, exist_ok=True)

    total = len(cases)
    for index, case in enumerate(cases, start=1):
        dataset = case["dataset"]
        project = case["project"]
        if args.resume and (dataset, project) in completed:
            print(f"[{index}/{total}] {dataset} / {project} skipped (already in report)")
            continue
        print(f"[{index}/{total}] {dataset} / {project}")

        if not case["source_exists"]:
            rows.append({
                **case,
                "stage": "precheck",
                "status": "missing_source",
                "reached_vuln_method": "",
                "elapsed_seconds": 0,
                "message": "Project source directory is missing.",
            })
            write_reports(rows)
            continue

        remove_validation_result(project)

        recreate_args = [
            sys.executable,
            "scripts/recreate_workdir.py",
            "--dataset",
            dataset,
            "--diffdir",
            case["diffdir"],
            "--filter",
            project,
            "--overwrite",
        ]
        started = datetime.now()
        code, output = run_command(recreate_args, args.recreate_timeout)
        (raw_log_dir / safe_log_name(dataset, project, "recreate")).write_text(output, encoding="utf-8")
        elapsed = (datetime.now() - started).total_seconds()
        if code != 0:
            rows.append({
                **case,
                "stage": "recreate",
                "status": "timeout" if code == 124 else "recreate_failed",
                "reached_vuln_method": "",
                "elapsed_seconds": round(elapsed, 3),
                "message": tail(output, 1000).replace("\r", " ").replace("\n", " "),
            })
            write_reports(rows)
            continue

        evaluate_args = [
            sys.executable,
            "evaluate.py",
            "--dataset",
            dataset,
            "--filter",
            project,
        ]
        started = datetime.now()
        code, output = run_command(evaluate_args, args.evaluate_timeout)
        (raw_log_dir / safe_log_name(dataset, project, "evaluate")).write_text(output, encoding="utf-8")
        elapsed = (datetime.now() - started).total_seconds()
        result = read_validation_result(project)
        if code == 124:
            status = "timeout"
            reached = ""
            message = tail(output, 1000)
        elif result and result.get("status") != "Pending":
            status = result.get("status", "unknown")
            reached = result.get("reached_vuln_method", "")
            message = result.get("message", "")
        else:
            status = "evaluate_failed" if code != 0 else "no_result"
            reached = ""
            message = tail(output, 1000)
        if status in {"Incorrect", "evaluate_failed"} and is_infrastructure_failure(message):
            status = "infra_failed"

        rows.append({
            **case,
            "stage": "evaluate",
            "status": status,
            "reached_vuln_method": reached,
            "elapsed_seconds": round(elapsed, 3),
            "message": (message or "").replace("\r", " ").replace("\n", " ")[:1000],
        })
        write_reports(rows)


if __name__ == "__main__":
    main()
