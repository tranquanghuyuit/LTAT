import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


ROOT = Path(__file__).resolve().parents[1]
BASELINE_ROOT = ROOT.parent / "icse-26"
UPDATE_ROOT = ROOT


METHODS = {
    "baseline": {
        "label": "FaultLine Original",
        "root": BASELINE_ROOT,
    },
    "update": {
        "label": "FaultLine Update",
        "root": UPDATE_ROOT,
    },
}


VARIANT_LABELS = {
    "full": "Full",
    "no-flow": "No Flow",
    "no-branch": "No Branch",
    "no-flow-no-branch": "No Flow + No Branch",
}


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def merge_results(results):
    merged = {}
    for item in results or []:
        if isinstance(item, dict):
            merged.update(item)
    return merged


def variant_from_args(args):
    no_flow = bool(args.get("no_flow"))
    no_branch = bool(args.get("no_branch"))
    if no_flow and no_branch:
        return "no-flow-no-branch"
    if no_flow:
        return "no-flow"
    if no_branch:
        return "no-branch"
    return "full"


def read_output(log_json):
    output_path = log_json.parent / "output.txt"
    if output_path.exists():
        return output_path.read_text(encoding="utf-8", errors="replace")
    return ""


def classify_failure(results, output):
    if results.get("validation") == "success":
        return "success"
    lower = output.lower()
    if "timeout" in lower or "timed out" in lower:
        return "timeout"
    if "empty sse stream" in lower or "api returned unusable" in lower or "modelexception" in lower:
        return "llm/api failed"
    if "build failed" in lower or "error: failed to build" in lower or "compilation failure" in lower:
        return "build failed"
    if results.get("test_gen") != "success":
        return "test generation failed"
    if "test passed in vulnerable state" in lower:
        return "test passed on vulnerable"
    if "coverage" in lower and ("not observed" in lower or "did not show" in lower):
        return "no coverage hit"
    if results.get("validation") == "incorrect":
        return "validation incorrect"
    if results.get("validation") == "failure":
        return "validation failed"
    return "incomplete"


def output_has_any(output, patterns):
    low = output.lower()
    return any(pattern.lower() in low for pattern in patterns)


def extract_case_evidence(output):
    source = ""
    sink = ""
    payload = ""
    coverage_source = ""
    coverage_sink = ""

    candidate = re.search(r"Candidate #1:.*?source=([^,]+), sink=([^\n]+)", output)
    if candidate:
        source = candidate.group(1).strip()
        sink = candidate.group(2).strip()

    source_api = re.search(r"source API\s*:\s*(.+)", output)
    if source_api:
        source = source_api.group(1).strip()

    sink_code = re.search(r"sink code\s*:\s*(.+)", output)
    if sink_code:
        sink = sink_code.group(1).strip()

    if "../faultline-pov.txt" in output:
        payload = "../faultline-pov.txt"
    elif "../pov.txt" in output:
        payload = "../pov.txt"
    elif "../" in output:
        payload = "../ traversal payload"

    reached = re.findall(r"Coverage-guided target reached:\s*([^\n\r]+)", output)
    if reached:
        parts = [item.strip() for item in reached[-1].split(",") if item.strip()]
        if len(parts) >= 2 and len(parts) % 2 == 0:
            targets = [f"{parts[i]},{parts[i + 1]}" for i in range(0, len(parts), 2)]
        else:
            targets = parts
        if targets:
            coverage_source = targets[0]
        if len(targets) > 1:
            coverage_sink = ", ".join(targets[1:])

    instrumentation = re.findall(r"\[INSTRUMENTATION\]\s*([^\n\r]+)", output)
    if instrumentation:
        coverage_source = coverage_source or instrumentation[0]
        if len(instrumentation) > 1:
            coverage_sink = instrumentation[-1]

    return source, sink, payload, coverage_source, coverage_sink


def advisory_cwe(dataset, project):
    if dataset != "cwe-bench-java":
        return "demo" if dataset == "demo-java" else ""
    path = UPDATE_ROOT / "data" / dataset / "advisory" / f"{project}.json"
    data = load_json(path)
    if not data:
        return ""
    specific = data.get("database_specific", {})
    cwes = specific.get("cwe_ids") or data.get("cwe_ids") or []
    return ",".join(cwes)


def summarize_log(method_key, log_json):
    data = load_json(log_json)
    if not data:
        return None
    args = data.get("args", {})
    results = merge_results(data.get("results", []))

    if method_key == "update" and not (
        results.get("multi_candidate_discovery") or "coverage_guided" in log_json.parent.name
    ):
        return None
    if method_key == "baseline" and results.get("multi_candidate_discovery"):
        return None

    dataset = args.get("dataset", "")
    project = args.get("project", "")
    if not dataset or not project:
        return None

    output = read_output(log_json)
    actions = data.get("actions", [])
    llm_calls = [a for a in actions if a.get("type") == "llm_call"]
    tool_calls = [a for a in actions if a.get("type") == "tool_call"]
    validation_actions = [
        a for a in actions if a.get("type") in {"validation", "coverage_guided_validation"}
    ]
    last_action = actions[-1] if actions else {}

    build_ok = output_has_any(output, [
        "Docker image built successfully",
        "BUILD SUCCESS",
    ]) or results.get("validation") == "success"
    vulnerable_fail = output_has_any(output, [
        "Test failed in vulnerable state",
        "expected] test fails on vulnerable",
        "vulnerable fails",
    ]) or results.get("validation") == "success"
    coverage_hit = output_has_any(output, [
        "Coverage-guided target reached",
        "instrumentation reached vulnerable method",
        "[INSTRUMENTATION]",
        "coverage evidence was present",
    ])
    source, sink, payload, coverage_source, coverage_sink = extract_case_evidence(output)
    failure_reason = classify_failure(results, output)

    return {
        "method_key": method_key,
        "method": METHODS[method_key]["label"],
        "log_dir": log_json.parent.name,
        "timestamp": data.get("date", ""),
        "dataset": dataset,
        "project": project,
        "cwe": advisory_cwe(dataset, project),
        "variant": variant_from_args(args),
        "model": args.get("model", ""),
        "multi_candidate": results.get("multi_candidate_discovery", "n/a"),
        "flow_reasoning": results.get("flow_reasoning", "disabled" if args.get("no_flow") else ""),
        "branch_reasoning": results.get("branch_reasoning", "disabled" if args.get("no_branch") else ""),
        "test_gen": results.get("test_gen", ""),
        "validation": results.get("validation", ""),
        "success": results.get("validation") == "success",
        "build_ok": build_ok,
        "vulnerable_fail": vulnerable_fail,
        "coverage_hit": coverage_hit,
        "manual_correct": "manual_required" if results.get("validation") == "success" else "",
        "failure_reason": failure_reason,
        "llm_calls": len(llm_calls),
        "tool_calls": len(tool_calls),
        "validation_runs": len(validation_actions),
        "input_tokens": sum(int(a.get("input_tokens", 0) or 0) for a in llm_calls),
        "output_tokens": sum(int(a.get("output_tokens", 0) or 0) for a in llm_calls),
        "elapsed_time": round(float(last_action.get("accumulated_time", 0) or 0), 2),
        "source": source,
        "sink": sink,
        "payload": payload,
        "coverage_source": coverage_source,
        "coverage_sink": coverage_sink,
    }


def collect_rows(model_filter=None, dataset_filter=None, project_filter=None):
    all_rows = []
    for method_key, info in METHODS.items():
        log_root = info["root"] / "logs"
        for log_json in log_root.glob("*/log.json"):
            row = summarize_log(method_key, log_json)
            if not row:
                continue
            if model_filter and row["model"] != model_filter:
                continue
            if dataset_filter and row["dataset"] != dataset_filter:
                continue
            if project_filter and row["project"] != project_filter:
                continue
            all_rows.append(row)

    latest = {}
    for row in sorted(all_rows, key=lambda item: item["timestamp"]):
        key = (row["method_key"], row["dataset"], row["project"], row["variant"], row["model"])
        latest[key] = row
    return list(latest.values())


def write_csv(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def md_table(rows, columns):
    lines = []
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
    for row in rows:
        values = []
        for col in columns:
            value = row.get(col, "")
            if isinstance(value, bool):
                value = "OK" if value else "-"
            values.append(str(value).replace("\n", " ") or "-")
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def aggregate_overview(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["method"], row["dataset"])].append(row)
    out = []
    for (method, dataset), items in sorted(grouped.items()):
        out.append({
            "method": method,
            "dataset": dataset,
            "cases": len({item["project"] for item in items}),
            "runs": len(items),
            "test_gen_ok": sum(item["test_gen"] == "success" for item in items),
            "build_ok": sum(item["build_ok"] for item in items),
            "vulnerable_run_fail": sum(item["vulnerable_fail"] for item in items),
            "coverage_hit": sum(item["coverage_hit"] for item in items),
            "success": sum(item["success"] for item in items),
            "success_rate": f"{(sum(item['success'] for item in items) / len(items) * 100):.1f}%",
        })
    return out


def aggregate_ablation(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["method"], row["variant"])].append(row)
    out = []
    for variant in VARIANT_LABELS:
        for method in [METHODS["baseline"]["label"], METHODS["update"]["label"]]:
            items = grouped.get((method, variant), [])
            if not items:
                out.append({
                    "variant": VARIANT_LABELS[variant],
                    "method": method,
                    "runs": 0,
                    "success": 0,
                    "success_rate": "-",
                    "avg_llm_calls": "-",
                    "avg_runtime": "-",
                })
                continue
            out.append({
                "variant": VARIANT_LABELS[variant],
                "method": method,
                "runs": len(items),
                "success": sum(item["success"] for item in items),
                "success_rate": f"{(sum(item['success'] for item in items) / len(items) * 100):.1f}%",
                "avg_llm_calls": f"{(sum(item['llm_calls'] for item in items) / len(items)):.1f}",
                "avg_runtime": f"{(sum(item['elapsed_time'] for item in items) / len(items)):.1f}s",
            })
    return out


def aggregate_failures(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["method"]].append(row)
    reasons = [
        "success",
        "build failed",
        "test passed on vulnerable",
        "no coverage hit",
        "llm/api failed",
        "timeout",
        "test generation failed",
        "validation incorrect",
        "incomplete",
    ]
    out = []
    for method, items in sorted(grouped.items()):
        counts = Counter(item["failure_reason"] for item in items)
        row = {"method": method, "runs": len(items)}
        for reason in reasons:
            row[reason] = counts.get(reason, 0)
        out.append(row)
    return out


def aggregate_cwe(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["method"], row["cwe"] or "unknown")].append(row)
    out = []
    for (method, cwe), items in sorted(grouped.items()):
        out.append({
            "cwe": cwe,
            "method": method,
            "runs": len(items),
            "success": sum(item["success"] for item in items),
            "success_rate": f"{(sum(item['success'] for item in items) / len(items) * 100):.1f}%",
        })
    return out


def write_markdown(path, rows, overview, ablation, failures, cwe):
    lines = []
    lines.append("# Baseline vs Update Experiment Tables")
    lines.append("")
    lines.append("Scope: latest log per method/dataset/project/variant/model.")
    lines.append("`manual_correct` is marked `manual_required` because paper-style manual inspection cannot be fully automated.")
    lines.append("")
    lines.append("## Table 1. Overview")
    lines.append(md_table(overview, [
        "method", "dataset", "cases", "runs", "test_gen_ok", "build_ok",
        "vulnerable_run_fail", "coverage_hit", "success", "success_rate",
    ]))
    lines.append("")
    lines.append("## Table 2. Failure Breakdown")
    lines.append(md_table(failures, [
        "method", "runs", "success", "build failed", "test passed on vulnerable",
        "no coverage hit", "llm/api failed", "timeout", "test generation failed",
        "validation incorrect", "incomplete",
    ]))
    lines.append("")
    lines.append("## Table 3. Ablation")
    lines.append(md_table(ablation, [
        "variant", "method", "runs", "success", "success_rate", "avg_llm_calls", "avg_runtime",
    ]))
    lines.append("")
    lines.append("## Table 4. CWE Breakdown")
    lines.append(md_table(cwe, ["cwe", "method", "runs", "success", "success_rate"]))
    lines.append("")
    lines.append("## Table 5. Per-Case Evidence")
    evidence_cols = [
        "method", "dataset", "project", "cwe", "variant", "model", "source", "sink",
        "payload", "build_ok", "vulnerable_fail", "coverage_hit",
        "coverage_source", "coverage_sink", "validation", "manual_correct", "log_dir",
    ]
    lines.append(md_table(rows, evidence_cols))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="freemodel-openai")
    parser.add_argument("--dataset", default=None)
    parser.add_argument("--project", default=None)
    parser.add_argument("--out-dir", default="reports/comparison")
    args = parser.parse_args()

    rows = collect_rows(
        model_filter=args.model,
        dataset_filter=args.dataset,
        project_filter=args.project,
    )
    out_dir = ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    row_cols = [
        "method", "dataset", "project", "cwe", "variant", "model", "multi_candidate",
        "flow_reasoning", "branch_reasoning", "test_gen", "validation", "success",
        "build_ok", "vulnerable_fail", "coverage_hit", "manual_correct", "failure_reason",
        "llm_calls", "tool_calls", "validation_runs", "input_tokens", "output_tokens",
        "elapsed_time", "source", "sink", "payload", "coverage_source", "coverage_sink",
        "log_dir",
    ]
    write_csv(out_dir / "per_run_latest.csv", rows, row_cols)

    overview = aggregate_overview(rows)
    ablation = aggregate_ablation(rows)
    failures = aggregate_failures(rows)
    cwe = aggregate_cwe(rows)

    write_csv(out_dir / "overview.csv", overview, list(overview[0].keys()) if overview else [])
    write_csv(out_dir / "ablation.csv", ablation, list(ablation[0].keys()) if ablation else [])
    write_csv(out_dir / "failure_breakdown.csv", failures, list(failures[0].keys()) if failures else [])
    write_csv(out_dir / "cwe_breakdown.csv", cwe, list(cwe[0].keys()) if cwe else [])
    write_markdown(out_dir / "baseline_vs_update_tables.md", rows, overview, ablation, failures, cwe)

    print(f"Wrote {out_dir / 'baseline_vs_update_tables.md'}")
    print(f"Wrote {out_dir / 'per_run_latest.csv'}")
    print(f"Rows: {len(rows)}")


if __name__ == "__main__":
    main()
