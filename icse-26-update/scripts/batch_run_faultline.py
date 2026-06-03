import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


UPDATE_ROOT = Path(__file__).resolve().parents[1]
BASELINE_ROOT = UPDATE_ROOT.parent / "icse-26"


METHOD_ROOTS = {
    "baseline": BASELINE_ROOT,
    "update": UPDATE_ROOT,
}


VARIANT_FLAGS = {
    "full": [],
    "no-flow": ["--no_flow"],
    "no-branch": ["--no_branch"],
    "no-flow-no-branch": ["--no_flow", "--no_branch"],
}


def safe_name(text):
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in text)


def workdir_suffix(method, variant):
    flags = VARIANT_FLAGS[variant]
    suffix = "_update" if method == "update" else ""
    if "--no_flow" in flags:
        suffix += "_no_flow"
    if "--no_branch" in flags:
        suffix += "_no_branch"
    return suffix


def project_workdir(root, method, dataset, variant, project):
    return root / "data" / dataset / f"workdir{workdir_suffix(method, variant)}" / "project-sources" / project


def remove_tree_with_retries(path):
    if not path.exists():
        return

    def onerror(func, target, _exc_info):
        try:
            os.chmod(target, 0o700)
        except OSError:
            pass
        func(target)

    last = None
    for _ in range(6):
        try:
            shutil.rmtree(path, onerror=onerror)
            return
        except OSError as exc:
            last = exc
            time.sleep(2)
    raise RuntimeError(f"Could not remove locked workdir {path}: {last}")


def clean_workdir(root, method, dataset, variant, project):
    path = project_workdir(root, method, dataset, variant, project)
    parent = path.parent.resolve()
    resolved = path.resolve()
    if path.exists() and (resolved == parent or parent not in resolved.parents):
        raise RuntimeError(f"Refusing to remove unexpected path: {resolved}")
    remove_tree_with_retries(path)


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        return list(csv.DictReader(f))


def advisory_cwes(root, dataset, project):
    path = root / "data" / dataset / "advisory" / f"{project}.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return []
    return data.get("database_specific", {}).get("cwe_ids", []) or data.get("cwe_ids", [])


def count_java_files(project_dir):
    method_info = project_dir / ".method_info.csv"
    if method_info.exists():
        try:
            with method_info.open(newline="", encoding="utf-8", errors="replace") as f:
                return max(0, sum(1 for _ in f) - 1)
        except OSError:
            pass
    try:
        return sum(1 for _ in project_dir.rglob("*.java"))
    except OSError:
        return 0


def discover_cases(dataset, cwe_filter=None):
    root = UPDATE_ROOT
    source_root = root / "data" / dataset / "project-sources"
    advisory_root = root / "data" / dataset / "advisory"
    build_rows = {
        row.get("project") or row.get("Project") or next(iter(row.values()), ""): row
        for row in read_csv(root / "data" / dataset / "data" / "build_info.csv")
    }

    cases = []
    for project_dir in sorted(source_root.glob("*")):
        if not project_dir.is_dir():
            continue
        project = project_dir.name
        advisory = advisory_root / f"{project}.json"
        dockerfile = project_dir / "Dockerfile.vuln"
        cwes = advisory_cwes(root, dataset, project)
        build_status = (build_rows.get(project, {}) or {}).get("status", "")
        size_score = count_java_files(project_dir)
        if cwe_filter and not any(cwe in cwes for cwe in cwe_filter):
            continue
        cases.append({
            "project": project,
            "has_source": project_dir.exists(),
            "has_advisory": advisory.exists(),
            "has_dockerfile": dockerfile.exists(),
            "build_status": build_status,
            "size_score": size_score,
            "cwe": ",".join(cwes),
        })
    cases.sort(
        key=lambda row: (
            row["build_status"] != "success",
            not row["has_advisory"],
            not row["has_dockerfile"],
            row["cwe"] != "CWE-22",
            row["size_score"],
            row["project"],
        )
    )
    return cases


def write_preflight(cases, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "preflight_cases.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        fieldnames = ["project", "cwe", "has_source", "has_advisory", "has_dockerfile", "build_status", "size_score"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(cases)
    return path


def variant_from_args(args):
    if args.get("no_flow") and args.get("no_branch"):
        return "no-flow-no-branch"
    if args.get("no_flow"):
        return "no-flow"
    if args.get("no_branch"):
        return "no-branch"
    return "full"


def latest_matching_log(root, method, dataset, project, variant, model):
    pattern = f"{project}_coverage_guided_*" if method == "update" else f"{project}_*"
    candidates = []
    for log_json in (root / "logs").glob(f"{pattern}/log.json"):
        try:
            data = json.loads(log_json.read_text(encoding="utf-8"))
        except Exception:
            continue
        args = data.get("args", {})
        if args.get("dataset") != dataset or args.get("project") != project or args.get("model") != model:
            continue
        if variant_from_args(args) != variant:
            continue
        candidates.append((log_json.stat().st_mtime, log_json))
    if not candidates:
        return None
    return sorted(candidates)[-1][1]


def merged_results(log_json):
    if not log_json or not log_json.exists():
        return {}
    try:
        data = json.loads(log_json.read_text(encoding="utf-8"))
    except Exception:
        return {}
    merged = {}
    for item in data.get("results", []):
        if isinstance(item, dict):
            merged.update(item)
    return merged


def should_skip(root, method, dataset, project, variant, model, resume):
    if resume == "none":
        return False, None
    log_json = latest_matching_log(root, method, dataset, project, variant, model)
    if not log_json:
        return False, None
    results = merged_results(log_json)
    if resume == "success" and results.get("validation") == "success":
        return True, log_json
    if resume == "any":
        return True, log_json
    return False, log_json


def build_command(root, method, dataset, project, variant, model, budget, agent_timeout, top_k, require_coverage):
    script = "main_update.py" if method == "update" else "main.py"
    cmd = [
        sys.executable,
        "-u",
        script,
        "--dataset",
        dataset,
        "--project",
        project,
        "--model",
        model,
        "--budget",
        str(budget),
        "--timeout",
        str(agent_timeout),
    ]
    cmd.extend(VARIANT_FLAGS[variant])
    if method == "update":
        cmd.extend(["--top_k", str(top_k)])
        if require_coverage:
            cmd.append("--require_coverage")
    return cmd


def classify_run(returncode, raw_text, log_json):
    results = merged_results(log_json)
    if results.get("validation") == "success":
        return "success"
    low = raw_text.lower()
    if "advisory file" in low and "does not exist" in low:
        return "missing_advisory"
    if (
        returncode == 124
        or "[timeout]" in low
        or "timed out" in low
        or "exceeded timeout" in low
        or "build failed: timeout" in low
    ):
        return "timeout"
    if "error: failed to build" in low or "compilation failure" in low or "build failed" in low:
        return "build_failed"
    if (
        "empty sse stream" in low
        or "api returned unusable" in low
        or "too many retries" in low
        or "gateway time-out" in low
    ):
        return "llm_api_failed"
    if results.get("test_gen") == "failure" or "test generation failed" in low:
        return "test_generation_failed"
    if results.get("validation") == "incorrect":
        return "validation_incorrect"
    if returncode != 0:
        return "process_failed"
    return "incomplete"


def run_one(root, method, dataset, project, variant, args, raw_dir):
    clean_workdir(root, method, dataset, variant, project)
    cmd = build_command(
        root=root,
        method=method,
        dataset=dataset,
        project=project,
        variant=variant,
        model=args.model,
        budget=args.budget,
        agent_timeout=args.agent_timeout,
        top_k=args.top_k,
        require_coverage=args.require_coverage,
    )
    started = time.time()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_path = raw_dir / f"{stamp}_{method}_{variant}_{safe_name(project)}.log"
    raw_path.parent.mkdir(parents=True, exist_ok=True)

    with raw_path.open("w", encoding="utf-8", errors="replace") as raw:
        raw.write("$ " + " ".join(cmd) + "\n\n")
        raw.flush()
        proc = subprocess.Popen(
            cmd,
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        lines = []
        try:
            while True:
                line = proc.stdout.readline()
                if line:
                    raw.write(line)
                    raw.flush()
                    lines.append(line)
                    if args.echo:
                        print(line, end="")
                if proc.poll() is not None:
                    rest = proc.stdout.read()
                    if rest:
                        raw.write(rest)
                        lines.append(rest)
                        if args.echo:
                            print(rest, end="")
                    break
                if time.time() - started > args.run_timeout:
                    proc.kill()
                    raw.write(f"\n[TIMEOUT] killed after {args.run_timeout}s\n")
                    lines.append("[TIMEOUT]\n")
                    returncode = 124
                    break
            else:
                returncode = proc.returncode
            returncode = proc.returncode if proc.returncode is not None else locals().get("returncode", 124)
        finally:
            try:
                proc.kill()
            except Exception:
                pass

    log_json = latest_matching_log(root, method, dataset, project, variant, args.model)
    raw_text = raw_path.read_text(encoding="utf-8", errors="replace")
    status = classify_run(returncode, raw_text, log_json)
    return {
        "time": datetime.now().isoformat(timespec="seconds"),
        "method": method,
        "dataset": dataset,
        "project": project,
        "variant": variant,
        "model": args.model,
        "returncode": returncode,
        "status": status,
        "raw_log": str(raw_path),
        "log_json": str(log_json) if log_json else "",
    }


def append_manifest(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_case_file(path):
    if not path:
        return None
    return [
        line.strip()
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def main():
    parser = argparse.ArgumentParser(description="Batch runner for FaultLine baseline/update experiments.")
    parser.add_argument("--dataset", default="cwe-bench-java")
    parser.add_argument("--methods", nargs="+", choices=["baseline", "update"], default=["update"])
    parser.add_argument("--variants", nargs="+", choices=sorted(VARIANT_FLAGS), default=["full"])
    parser.add_argument("--model", default="freemodel-openai")
    parser.add_argument("--budget", type=float, default=5.0)
    parser.add_argument("--agent-timeout", type=int, default=2400)
    parser.add_argument("--run-timeout", type=int, default=3000)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--require-coverage", action="store_true")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--cwe", nargs="*", default=None)
    parser.add_argument("--cases-file", default=None)
    parser.add_argument("--only-build-success", action="store_true")
    parser.add_argument("--resume", choices=["none", "any", "success"], default="success")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--echo", action="store_true")
    args = parser.parse_args()

    out_dir = UPDATE_ROOT / "experiments" / "batch" / "results"
    raw_dir = out_dir / "raw"
    manifest = out_dir / "batch_manifest.jsonl"

    cases = discover_cases(args.dataset, cwe_filter=args.cwe)
    selected = load_case_file(args.cases_file)
    if selected is not None:
        case_by_project = {case["project"]: case for case in cases}
        cases = [case_by_project[project] for project in selected if project in case_by_project]
    if args.only_build_success:
        cases = [case for case in cases if case["build_status"] == "success"]
    runnable = [
        case for case in cases
        if case["has_source"] and case["has_advisory"] and case["has_dockerfile"]
    ]
    if args.limit > 0:
        runnable = runnable[: args.limit]

    preflight_path = write_preflight(cases, out_dir)
    print(f"Preflight written: {preflight_path}")
    print(f"Discovered {len(cases)} case(s), selected {len(runnable)} runnable case(s).")

    if args.preflight_only or args.dry_run:
        for case in runnable:
            print(f"{case['project']} [{case['cwe']}] build={case['build_status']}")
        return

    for case in runnable:
        project = case["project"]
        for method in args.methods:
            root = METHOD_ROOTS[method]
            for variant in args.variants:
                skip, existing = should_skip(root, method, args.dataset, project, variant, args.model, args.resume)
                if skip:
                    row = {
                        "time": datetime.now().isoformat(timespec="seconds"),
                        "method": method,
                        "dataset": args.dataset,
                        "project": project,
                        "variant": variant,
                        "model": args.model,
                        "returncode": 0,
                        "status": "skipped_existing_success" if args.resume == "success" else "skipped_existing",
                        "raw_log": "",
                        "log_json": str(existing),
                    }
                    append_manifest(manifest, row)
                    print(f"[SKIP] {method} {variant} {project} -> {row['status']}")
                    continue
                print(f"[RUN] {method} {variant} {project}")
                try:
                    row = run_one(root, method, args.dataset, project, variant, args, raw_dir)
                except Exception as exc:
                    row = {
                        "time": datetime.now().isoformat(timespec="seconds"),
                        "method": method,
                        "dataset": args.dataset,
                        "project": project,
                        "variant": variant,
                        "model": args.model,
                        "returncode": -1,
                        "status": "runner_error",
                        "error": str(exc),
                        "raw_log": "",
                        "log_json": "",
                    }
                append_manifest(manifest, row)
                print(f"[DONE] {method} {variant} {project} -> {row['status']}")

    print(f"Manifest: {manifest}")


if __name__ == "__main__":
    main()
