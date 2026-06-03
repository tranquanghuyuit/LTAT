import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


UPDATE_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = UPDATE_ROOT / "experiments" / "batch" / "results"


def safe_name(text):
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in text)


def load_jsonl(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            rows.append({"status": "bad_manifest_row", "raw": line})
    return rows


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        return list(csv.DictReader(f))


def merged_results(log_json):
    if not log_json or not log_json.exists():
        return {}
    try:
        data = json.loads(log_json.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {}
    merged = {}
    for item in data.get("results", []):
        if isinstance(item, dict):
            merged.update(item)
    return merged


def variant_from_args(args):
    if args.get("no_flow") and args.get("no_branch"):
        return "no-flow-no-branch"
    if args.get("no_flow"):
        return "no-flow"
    if args.get("no_branch"):
        return "no-branch"
    return "full"


def locate_raw_log(row, raw_dir):
    raw = row.get("raw_log") or ""
    if raw:
        path = Path(raw)
        if path.exists():
            return path
    project = row.get("project", "")
    method = row.get("method", "")
    variant = row.get("variant", "")
    pattern = f"*_{method}_{variant}_{safe_name(project)}.log"
    matches = sorted(raw_dir.glob(pattern), key=lambda p: p.stat().st_mtime)
    return matches[-1] if matches else None


def locate_log_json(row):
    raw = row.get("log_json") or ""
    if raw:
        path = Path(raw)
        if path.exists():
            return path
    method = row.get("method", "")
    project = row.get("project", "")
    dataset = row.get("dataset", "")
    model = row.get("model", "")
    variant = row.get("variant", "")
    root = UPDATE_ROOT if method == "update" else UPDATE_ROOT.parent / "icse-26"
    pattern = f"{project}_coverage_guided_*/log.json" if method == "update" else f"{project}_*/log.json"
    candidates = []
    for candidate in (root / "logs").glob(pattern):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        args = data.get("args", {})
        if args.get("dataset") != dataset or args.get("project") != project or args.get("model") != model:
            continue
        if variant_from_args(args) != variant:
            continue
        candidates.append((candidate.stat().st_mtime, candidate))
    return sorted(candidates)[-1][1] if candidates else None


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
    return row_status_fallback(raw_text)


def row_status_fallback(raw_text):
    return "incomplete" if raw_text else "no_raw_log"


def summarize_row(row, raw_dir, cwe_by_project):
    raw_log = locate_raw_log(row, raw_dir)
    log_json = locate_log_json(row)
    raw_text = raw_log.read_text(encoding="utf-8", errors="replace") if raw_log else ""
    try:
        returncode = int(row.get("returncode", -1))
    except (TypeError, ValueError):
        returncode = -1
    status = classify_run(returncode, raw_text, log_json)
    results = merged_results(log_json)
    return {
        "time": row.get("time", ""),
        "method": row.get("method", ""),
        "variant": row.get("variant", ""),
        "dataset": row.get("dataset", ""),
        "project": row.get("project", ""),
        "cwe": cwe_by_project.get(row.get("project", ""), ""),
        "model": row.get("model", ""),
        "status": status,
        "manifest_status": row.get("status", ""),
        "returncode": returncode,
        "flow_reasoning": results.get("flow_reasoning", ""),
        "branch_reasoning": results.get("branch_reasoning", ""),
        "test_gen": results.get("test_gen", ""),
        "validation": results.get("validation", ""),
        "raw_log": str(raw_log.relative_to(UPDATE_ROOT)) if raw_log and raw_log.is_relative_to(UPDATE_ROOT) else str(raw_log or ""),
        "log_json": str(log_json.relative_to(UPDATE_ROOT)) if log_json and log_json.is_relative_to(UPDATE_ROOT) else str(log_json or ""),
    }


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "time",
        "method",
        "variant",
        "dataset",
        "project",
        "cwe",
        "model",
        "status",
        "manifest_status",
        "returncode",
        "flow_reasoning",
        "branch_reasoning",
        "test_gen",
        "validation",
        "raw_log",
        "log_json",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        out.append("| " + " | ".join(str(cell).replace("\n", " ") for cell in row) + " |")
    return "\n".join(out)


def write_markdown(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["method"], row["variant"])].append(row)

    summary_rows = []
    for (method, variant), items in sorted(grouped.items()):
        counts = Counter(item["status"] for item in items)
        summary_rows.append([
            method,
            variant,
            len(items),
            counts.get("success", 0),
            counts.get("timeout", 0),
            counts.get("build_failed", 0),
            counts.get("llm_api_failed", 0),
            counts.get("validation_incorrect", 0),
            len(items)
            - counts.get("success", 0)
            - counts.get("timeout", 0)
            - counts.get("build_failed", 0)
            - counts.get("llm_api_failed", 0)
            - counts.get("validation_incorrect", 0),
        ])

    status_rows = []
    for status, count in Counter(row["status"] for row in rows).most_common():
        status_rows.append([status, count])

    per_case_rows = [
        [
            row["method"],
            row["variant"],
            row["project"],
            row["cwe"],
            row["status"],
            row["validation"] or "-",
            row["raw_log"] or "-",
            row["log_json"] or "-",
        ]
        for row in rows
    ]

    text = [
        "# Batch FaultLine Experiment Summary",
        "",
        f"Generated: {datetime.now().isoformat(timespec='seconds')}",
        "",
        "This report is generated from real batch manifest rows and raw terminal logs. It separates algorithmic failures from infrastructure failures such as API timeout and Docker build timeout.",
        "",
        "## Summary by Method and Variant",
        "",
        md_table(
            ["Method", "Variant", "Total", "Success", "Timeout", "Build failed", "LLM/API failed", "Validation incorrect", "Other"],
            summary_rows,
        ),
        "",
        "## Status Breakdown",
        "",
        md_table(["Status", "Count"], status_rows),
        "",
        "## Per-Case Evidence",
        "",
        md_table(
            ["Method", "Variant", "Project", "CWE", "Status", "Validation", "Raw terminal log", "Log JSON"],
            per_case_rows,
        ),
        "",
        "## How To Read This",
        "",
        "- `success`: generated test passed the tool validation.",
        "- `timeout`: run exceeded local timeout, usually Docker/Maven or provider latency.",
        "- `llm_api_failed`: model provider returned unusable/empty/timeout API responses before validation could finish.",
        "- `build_failed`: generated test or project failed to compile/build.",
        "- `validation_incorrect`: test ran but did not satisfy the validation criteria.",
    ]
    path.write_text("\n".join(text) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Summarize batch FaultLine runs into CSV and Markdown.")
    parser.add_argument("--results-dir", default=str(RESULTS_DIR))
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--out-dir", default=str(UPDATE_ROOT / "reports" / "batch"))
    args = parser.parse_args()

    results_dir = Path(args.results_dir)
    manifest = Path(args.manifest) if args.manifest else results_dir / "batch_manifest.jsonl"
    raw_dir = results_dir / "raw"
    preflight = results_dir / "preflight_cases.csv"
    cwe_by_project = {row.get("project", ""): row.get("cwe", "") for row in read_csv(preflight)}

    manifest_rows = load_jsonl(manifest)
    rows = [summarize_row(row, raw_dir, cwe_by_project) for row in manifest_rows]

    out_dir = Path(args.out_dir)
    csv_path = out_dir / "batch_summary.csv"
    md_path = out_dir / "batch_summary.md"
    write_csv(csv_path, rows)
    write_markdown(md_path, rows)

    print(f"Rows summarized: {len(rows)}")
    print(f"CSV: {csv_path}")
    print(f"Markdown: {md_path}")


if __name__ == "__main__":
    main()
