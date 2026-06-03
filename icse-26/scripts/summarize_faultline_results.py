import argparse
import csv
import json
from pathlib import Path


def result_map(results):
    merged = {}
    for item in results or []:
        merged.update(item)
    return merged


def summarize_log(log_json):
    data = json.loads(log_json.read_text(encoding="utf-8"))
    args = data.get("args", {})
    actions = data.get("actions", [])
    results = result_map(data.get("results", []))

    llm_calls = [action for action in actions if action.get("type") == "llm_call"]
    validations = [action for action in actions if action.get("type") == "validation"]
    last_action = actions[-1] if actions else {}

    return {
        "log_dir": log_json.parent.name,
        "date": data.get("date", ""),
        "dataset": args.get("dataset", ""),
        "project": args.get("project", ""),
        "model": args.get("model", ""),
        "no_flow": args.get("no_flow", False),
        "no_branch": args.get("no_branch", False),
        "flow_reasoning": results.get("flow_reasoning", ""),
        "branch_reasoning": results.get("branch_reasoning", ""),
        "test_gen": results.get("test_gen", ""),
        "validation": results.get("validation", ""),
        "llm_calls": len(llm_calls),
        "input_tokens": sum(int(call.get("input_tokens", 0) or 0) for call in llm_calls),
        "output_tokens": sum(int(call.get("output_tokens", 0) or 0) for call in llm_calls),
        "cached_tokens": sum(int(call.get("cached_tokens", 0) or 0) for call in llm_calls),
        "reported_cost": round(sum(float(call.get("cost", 0) or 0) for call in llm_calls), 6),
        "validation_runs": len(validations),
        "elapsed_tool_time": round(float(last_action.get("accumulated_time", 0) or 0), 3),
    }


def write_markdown(rows, md_path):
    columns = [
        "dataset",
        "project",
        "model",
        "no_flow",
        "no_branch",
        "flow_reasoning",
        "branch_reasoning",
        "test_gen",
        "validation",
        "llm_calls",
    ]
    lines = []
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in columns) + " |")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--logs", default="logs")
    parser.add_argument("--out-dir", default="reports")
    args = parser.parse_args()

    log_root = Path(args.logs)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for log_json in sorted(log_root.glob("*/log.json")):
        try:
            rows.append(summarize_log(log_json))
        except Exception as exc:
            rows.append({
                "log_dir": log_json.parent.name,
                "date": "",
                "dataset": "",
                "project": "",
                "model": "",
                "no_flow": "",
                "no_branch": "",
                "flow_reasoning": "",
                "branch_reasoning": "",
                "test_gen": "",
                "validation": "parse_error",
                "llm_calls": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cached_tokens": 0,
                "reported_cost": 0,
                "validation_runs": 0,
                "elapsed_tool_time": 0,
                "error": str(exc),
            })

    fieldnames = [
        "log_dir",
        "date",
        "dataset",
        "project",
        "model",
        "no_flow",
        "no_branch",
        "flow_reasoning",
        "branch_reasoning",
        "test_gen",
        "validation",
        "llm_calls",
        "input_tokens",
        "output_tokens",
        "cached_tokens",
        "reported_cost",
        "validation_runs",
        "elapsed_tool_time",
    ]
    csv_path = out_dir / "faultline_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    md_path = out_dir / "faultline_results.md"
    write_markdown(rows, md_path)
    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
