import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


VARIANTS = {
    "full": {
        "label": "Full FaultLine",
        "flags": [],
    },
    "no-flow": {
        "label": "No Flow",
        "flags": ["--no_flow"],
    },
    "no-branch": {
        "label": "No Branch",
        "flags": ["--no_branch"],
    },
    "no-flow-no-branch": {
        "label": "No Flow + No Branch",
        "flags": ["--no_flow", "--no_branch"],
    },
}


ROOT = Path(__file__).resolve().parents[3]
ABLATION_DIR = ROOT / "experiments" / "ablation"
CONFIG_PATH = ABLATION_DIR / "config.json"
RESULTS_DIR = ABLATION_DIR / "results"
RAW_DIR = RESULTS_DIR / "raw"
MANIFEST_PATH = RESULTS_DIR / "ablation_manifest.jsonl"

RUN_FIELDS = [
    "variant",
    "variant_label",
    "dataset",
    "project",
    "model",
    "status",
    "exit_code",
    "flow_reasoning",
    "branch_reasoning",
    "test_gen",
    "validation",
    "llm_calls",
    "tool_calls",
    "validation_runs",
    "input_tokens",
    "output_tokens",
    "cached_tokens",
    "reported_cost",
    "elapsed_tool_time",
    "wall_seconds",
    "log_dir",
    "raw_log",
    "parse_error",
]

AGG_FIELDS = [
    "variant",
    "variant_label",
    "cases",
    "success",
    "failed",
    "success_rate",
    "llm_calls",
    "validation_runs",
    "input_tokens",
    "output_tokens",
    "reported_cost",
    "wall_seconds",
]


def load_config():
    if not CONFIG_PATH.exists():
        raise SystemExit(f"Missing config: {CONFIG_PATH}")
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def safe_name(text):
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in text)


def variant_flags(variant):
    return VARIANTS[variant]["flags"]


def workdir_suffix(variant):
    if variant == "no-flow":
        return "_no_flow"
    if variant == "no-branch":
        return "_no_branch"
    if variant == "no-flow-no-branch":
        return "_no_flow_no_branch"
    return ""


def safe_rmtree(path, root):
    path = Path(path)
    if not path.exists():
        return
    resolved = path.resolve()
    root = Path(root).resolve()
    if resolved == root or root not in resolved.parents:
        raise RuntimeError(f"Refusing to remove unexpected path: {resolved}")
    shutil.rmtree(resolved, onerror=lambda func, target, exc_info: (os.chmod(target, 0o700), func(target)))


def clean_project_workdir(dataset, project, variant):
    if dataset == "demo-java":
        return
    suffix = workdir_suffix(variant)
    workdir_root = ROOT / "data" / dataset / f"workdir{suffix}" / "project-sources"
    project_workdir = workdir_root / project
    safe_rmtree(project_workdir, workdir_root)


def latest_log_dir(project, after_ts):
    candidates = []
    for path in (ROOT / "logs").glob(f"{project}_*"):
        log_json = path / "log.json"
        if log_json.exists() and path.stat().st_mtime >= after_ts - 5:
            candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def build_command(case, config, variant):
    cmd = [
        sys.executable,
        "main.py",
        "--dataset",
        case["dataset"],
        "--project",
        case["project"],
        "--model",
        str(config.get("model", "freemodel-openai")),
        "--budget",
        str(config.get("budget", 2)),
        "--timeout",
        str(config.get("timeout", 900)),
    ]
    if config.get("verbose", True):
        cmd.append("--verbose")
    if config.get("use_patch", False):
        cmd.append("--use_patch")
    cmd.extend(variant_flags(variant))
    return cmd


def stream_command(cmd, raw_log):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    with raw_log.open("w", encoding="utf-8", errors="replace") as f:
        f.write("$ " + " ".join(cmd) + "\n\n")
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="")
            f.write(line)
        return proc.wait()


def append_manifest(record):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with MANIFEST_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_variant(variant):
    if variant not in VARIANTS:
        raise SystemExit(f"Unknown variant: {variant}")

    config = load_config()
    cases = config.get("cases", [])
    if not cases:
        raise SystemExit("No cases configured in experiments/ablation/config.json")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    print(f"== Ablation variant: {VARIANTS[variant]['label']} ==")
    for case in cases:
        dataset = case["dataset"]
        project = case["project"]
        run_id = f"{timestamp()}_{variant}_{safe_name(project)}"
        raw_log = RAW_DIR / f"{run_id}.log"
        cmd = build_command(case, config, variant)

        print()
        print(f"== Case: {dataset} / {project} ==")
        print("Command:", " ".join(cmd))

        started_wall = time.time()
        started = datetime.now().isoformat(timespec="seconds")
        exit_code = 1
        log_dir = None
        try:
            clean_project_workdir(dataset, project, variant)
            exit_code = stream_command(cmd, raw_log)
            log_dir = latest_log_dir(project, started_wall)
        finally:
            ended_wall = time.time()
            record = {
                "run_id": run_id,
                "variant": variant,
                "variant_label": VARIANTS[variant]["label"],
                "dataset": dataset,
                "project": project,
                "command": cmd,
                "raw_log": str(raw_log.relative_to(ROOT)),
                "log_dir": str(log_dir.relative_to(ROOT)) if log_dir else "",
                "exit_code": exit_code,
                "started": started,
                "ended": datetime.now().isoformat(timespec="seconds"),
                "wall_seconds": round(ended_wall - started_wall, 3),
            }
            append_manifest(record)
            print(f"Recorded run: {MANIFEST_PATH.relative_to(ROOT)}")

        summarize()


def result_map(results):
    merged = {}
    for item in results or []:
        if isinstance(item, dict):
            merged.update(item)
    return merged


def read_manifest():
    if not MANIFEST_PATH.exists():
        return []
    rows = []
    for line in MANIFEST_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def latest_records(records):
    latest = {}
    for record in records:
        key = (record.get("variant"), record.get("dataset"), record.get("project"))
        current = latest.get(key)
        if current is None or record.get("ended", "") > current.get("ended", ""):
            latest[key] = record
    return list(latest.values())


def summarize_log(record):
    log_dir = record.get("log_dir", "")
    log_json = ROOT / log_dir / "log.json" if log_dir else None
    data = {}
    parse_error = ""
    if log_json and log_json.exists():
        try:
            data = json.loads(log_json.read_text(encoding="utf-8", errors="replace"))
        except Exception as exc:
            parse_error = str(exc)
    else:
        parse_error = "log.json not found"

    args = data.get("args", {})
    actions = data.get("actions", [])
    results = result_map(data.get("results", []))
    llm_calls = [action for action in actions if action.get("type") == "llm_call"]
    tool_calls = [action for action in actions if action.get("type") == "tool_call"]
    validation_runs = [action for action in actions if action.get("type") == "validation"]
    last_action = actions[-1] if actions else {}
    validation = results.get("validation", "")
    exit_code_value = record.get("exit_code")
    exit_code = 1 if exit_code_value in (None, "") else int(exit_code_value)
    status = "success" if validation == "success" and exit_code == 0 else "failed"
    if parse_error and not results:
        status = "no_log"

    return {
        "variant": record.get("variant", ""),
        "variant_label": record.get("variant_label", record.get("variant", "")),
        "dataset": record.get("dataset", args.get("dataset", "")),
        "project": record.get("project", args.get("project", "")),
        "model": args.get("model", ""),
        "status": status,
        "exit_code": exit_code,
        "flow_reasoning": results.get(
            "flow_reasoning",
            "skipped" if record.get("variant") in {"no-flow", "no-flow-no-branch"} else "",
        ),
        "branch_reasoning": results.get(
            "branch_reasoning",
            "skipped" if record.get("variant") in {"no-branch", "no-flow-no-branch"} else "",
        ),
        "test_gen": results.get("test_gen", ""),
        "validation": validation,
        "llm_calls": len(llm_calls),
        "tool_calls": len(tool_calls),
        "validation_runs": len(validation_runs),
        "input_tokens": sum(int(call.get("input_tokens", 0) or 0) for call in llm_calls),
        "output_tokens": sum(int(call.get("output_tokens", 0) or 0) for call in llm_calls),
        "cached_tokens": sum(int(call.get("cached_tokens", 0) or 0) for call in llm_calls),
        "reported_cost": round(sum(float(call.get("cost", 0) or 0) for call in llm_calls), 6),
        "elapsed_tool_time": round(float(last_action.get("accumulated_time", 0) or 0), 3),
        "wall_seconds": record.get("wall_seconds", 0),
        "log_dir": record.get("log_dir", ""),
        "raw_log": record.get("raw_log", ""),
        "parse_error": parse_error,
    }


def write_csv(rows, path, default_fields=None):
    fieldnames = list(default_fields or [])
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as f:
        if fieldnames:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        else:
            f.write("")


def aggregate(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["variant"]].append(row)

    aggregates = []
    for variant in VARIANTS:
        items = grouped.get(variant, [])
        total = len(items)
        success = sum(1 for item in items if item["status"] == "success")
        aggregates.append({
            "variant": variant,
            "variant_label": VARIANTS[variant]["label"],
            "cases": total,
            "success": success,
            "failed": total - success,
            "success_rate": round(success * 100 / total, 1) if total else 0.0,
            "llm_calls": sum(int(item["llm_calls"]) for item in items),
            "validation_runs": sum(int(item["validation_runs"]) for item in items),
            "input_tokens": sum(int(item["input_tokens"]) for item in items),
            "output_tokens": sum(int(item["output_tokens"]) for item in items),
            "reported_cost": round(sum(float(item["reported_cost"]) for item in items), 6),
            "wall_seconds": round(sum(float(item["wall_seconds"]) for item in items), 3),
        })
    return aggregates


def write_markdown(rows, aggregates, path):
    lines = [
        "# FaultLine Ablation Comparison",
        "",
        "This report compares the three local ablation variants:",
        "",
        "- Full FaultLine",
        "- No Flow",
        "- No Branch",
        "- No Flow + No Branch",
        "",
        "Each row is generated from `logs/<project>_<timestamp>/log.json` and the run manifest.",
        "",
        "## Aggregate",
        "",
        "| variant | cases | success | failed | success_rate | llm_calls | validation_runs | cost | wall_seconds |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in aggregates:
        lines.append(
            "| {variant_label} | {cases} | {success} | {failed} | {success_rate}% | {llm_calls} | {validation_runs} | {reported_cost} | {wall_seconds} |".format(**item)
        )

    lines.extend([
        "",
        "## Runs",
        "",
        "| variant | dataset | project | status | flow | branch | test_gen | validation | log_dir |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for row in rows:
        lines.append(
            "| {variant_label} | {dataset} | {project} | {status} | {flow_reasoning} | {branch_reasoning} | {test_gen} | {validation} | `{log_dir}` |".format(**row)
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def svg_bar(items, key, title, path, suffix=""):
    width = 760
    height = 110 + len(items) * 54
    left = 180
    chart_width = 450
    max_value = max([float(item[key]) for item in items] + [1.0])
    colors = {
        "full": "#2E7D32",
        "no-flow": "#1565C0",
        "no-branch": "#EF6C00",
        "no-flow-no-branch": "#6A1B9A",
    }
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="36" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#1f2933">{title}</text>',
    ]
    for index, item in enumerate(items):
        y = 74 + index * 54
        value = float(item[key])
        bar_width = 1 if max_value == 0 else chart_width * value / max_value
        color = colors.get(item["variant"], "#455A64")
        lines.extend([
            f'<text x="24" y="{y + 22}" font-family="Arial, sans-serif" font-size="15" fill="#25313f">{item["variant_label"]}</text>',
            f'<rect x="{left}" y="{y}" width="{chart_width}" height="30" fill="#eef2f7" rx="4"/>',
            f'<rect x="{left}" y="{y}" width="{bar_width:.2f}" height="30" fill="{color}" rx="4"/>',
            f'<text x="{left + bar_width + 10:.2f}" y="{y + 21}" font-family="Arial, sans-serif" font-size="14" font-weight="700" fill="#1f2933">{value:g}{suffix}</text>',
        ])
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_dashboard(rows, aggregates, path):
    cards = "".join(
        f'<div class="card"><div class="label">{item["variant_label"]}</div><div class="value">{item["success"]}/{item["cases"]}</div><div>{item["success_rate"]}% success</div></div>'
        for item in aggregates
    )
    run_rows = "".join(
        "<tr>"
        f"<td>{row['variant_label']}</td>"
        f"<td>{row['dataset']}</td>"
        f"<td>{row['project']}</td>"
        f"<td>{row['status']}</td>"
        f"<td>{row['validation']}</td>"
        f"<td>{row['wall_seconds']}</td>"
        f"<td>{row['log_dir']}</td>"
        "</tr>"
        for row in rows
    )
    path.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>FaultLine Ablation Dashboard</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 0; background: #f6f8fb; color: #17202a; }}
    header {{ background: #fff; border-bottom: 1px solid #dbe3ec; padding: 26px 34px; }}
    main {{ padding: 24px 34px 46px; }}
    h1 {{ margin: 0 0 8px; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin-top: 18px; }}
    .card, section {{ background: #fff; border: 1px solid #dbe3ec; border-radius: 8px; padding: 16px; }}
    .label {{ color: #53606f; font-size: 13px; }}
    .value {{ font-size: 30px; font-weight: 700; margin: 4px 0; }}
    section {{ margin: 18px 0; }}
    img {{ max-width: 100%; height: auto; display: block; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border-bottom: 1px solid #e4eaf1; padding: 8px 10px; text-align: left; vertical-align: top; }}
    th {{ background: #eef2f7; }}
  </style>
</head>
<body>
  <header>
    <h1>FaultLine Ablation Dashboard</h1>
    <p>Generated from <code>experiments/ablation/results/ablation_manifest.jsonl</code>.</p>
    <div class="cards">{cards}</div>
  </header>
  <main>
    <section><h2>Success by Variant</h2><img src="success_by_variant.svg" alt="Success by Variant"></section>
    <section><h2>Time by Variant</h2><img src="time_by_variant.svg" alt="Time by Variant"></section>
    <section><h2>Cost by Variant</h2><img src="cost_by_variant.svg" alt="Cost by Variant"></section>
    <section>
      <h2>Runs</h2>
      <table>
        <thead><tr><th>variant</th><th>dataset</th><th>project</th><th>status</th><th>validation</th><th>wall_seconds</th><th>log_dir</th></tr></thead>
        <tbody>{run_rows}</tbody>
      </table>
    </section>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def summarize():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    records = latest_records(read_manifest())
    rows = [summarize_log(record) for record in records]
    rows.sort(key=lambda row: (row["variant"], row["dataset"], row["project"]))
    aggregates = aggregate(rows)

    write_csv(rows, RESULTS_DIR / "ablation_runs.csv", RUN_FIELDS)
    write_csv(aggregates, RESULTS_DIR / "ablation_aggregate.csv", AGG_FIELDS)
    write_markdown(rows, aggregates, RESULTS_DIR / "ablation_comparison.md")
    svg_bar(aggregates, "success", "Success by Variant", RESULTS_DIR / "success_by_variant.svg")
    svg_bar(aggregates, "wall_seconds", "Wall Time by Variant", RESULTS_DIR / "time_by_variant.svg", "s")
    svg_bar(aggregates, "reported_cost", "Reported Cost by Variant", RESULTS_DIR / "cost_by_variant.svg")
    write_dashboard(rows, aggregates, RESULTS_DIR / "ablation_dashboard.html")

    print()
    print("== Ablation summary ==")
    for item in aggregates:
        print(
            f"{item['variant_label']}: {item['success']}/{item['cases']} "
            f"success, {item['wall_seconds']}s, cost={item['reported_cost']}"
        )
    print(f"Wrote {RESULTS_DIR / 'ablation_comparison.md'}")


def main():
    parser = argparse.ArgumentParser(description="Run and summarize FaultLine ablation experiments.")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--variant", choices=sorted(VARIANTS), required=True)
    sub.add_parser("summarize")
    args = parser.parse_args()

    if args.command == "run":
        run_variant(args.variant)
    elif args.command == "summarize":
        summarize()


if __name__ == "__main__":
    main()
