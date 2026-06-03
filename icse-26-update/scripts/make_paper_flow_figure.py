import argparse
import csv
import html
from collections import Counter, defaultdict
from pathlib import Path


BLUE = "#a8d7e6"
GREEN = "#7ee483"
GREY = "#d1d1d1"
RED = "#ef7777"
DARK = "#222222"


def read_csv(path):
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def primevul_order():
    path = Path("data") / "primevul" / "cwe_labels.tsv"
    if not path.exists():
        return []
    return [
        line.split("\t", 1)[0]
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip()
    ]


def filter_rows(rows, primevul_limit):
    if primevul_limit is None:
        return rows
    allowed_primevul = set(primevul_order()[:primevul_limit])
    kept = []
    for row in rows:
        if row.get("dataset") != "primevul" or row.get("project") in allowed_primevul:
            kept.append(row)
    return kept


def classify(row):
    status = row.get("status", "")
    reached = (row.get("reached_vuln_method") or "").strip().lower()
    message = (row.get("message") or "").lower()

    if status == "Correct":
        return "Succeeded"
    if (
        status in {"recreate_failed", "evaluate_failed", "timeout", "infra_failed", "missing_source", "no_result"}
        or "build failed" in message
        or "input/output error" in message
        or "docker daemon" in message
        or "failed to solve" in message
        or "timeout" in message
    ):
        return "Build failed"
    if reached == "false" or "test did not reach the vulnerable method" in message:
        return "Didn't reach vulnerable functions"
    if "test passed in vulnerable state" in message:
        return "Test passed in vulnerable state"
    return "Failed inspection"


def summarize(rows):
    by_dataset = defaultdict(list)
    for row in rows:
        by_dataset[row["dataset"]].append(row)

    summaries = {}
    for dataset, dataset_rows in by_dataset.items():
        total = len(dataset_rows)
        categories = Counter(classify(row) for row in dataset_rows)
        build_failed = categories["Build failed"]
        after_build = total - build_failed
        did_not_reach = categories["Didn't reach vulnerable functions"]
        reached = after_build - did_not_reach
        test_passed_vuln = categories["Test passed in vulnerable state"]
        inspected = reached - test_passed_vuln
        succeeded = categories["Succeeded"]
        failed_inspection = inspected - succeeded
        summaries[dataset] = {
            "total": total,
            "build_failed": build_failed,
            "after_build": after_build,
            "did_not_reach": did_not_reach,
            "reached": reached,
            "test_passed_vuln": test_passed_vuln,
            "inspected": inspected,
            "succeeded": succeeded,
            "failed_inspection": max(0, failed_inspection),
        }
    return summaries


def path(x1, y1, x2, y2, width, color):
    width = max(2, width)
    return (
        f'<path d="M{x1},{y1} C{x1 + 80},{y1} {x2 - 80},{y2} {x2},{y2}" '
        f'fill="none" stroke="{color}" stroke-width="{width:.1f}" stroke-linecap="round" opacity="0.95"/>'
    )


def label(x, y, text, size=14, weight="400", anchor="middle"):
    return (
        f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}" fill="{DARK}">{html.escape(str(text))}</text>'
    )


def node(x, y, h, color="#d8d8d8"):
    return f'<rect x="{x - 8}" y="{y - h / 2}" width="16" height="{h}" fill="{color}" stroke="#777" stroke-width="0.7"/>'


def render_panel(dataset, summary, y0):
    total = max(1, summary["total"])
    scale = 76 / total
    xs = [60, 220, 390, 560, 730]
    y = {
        "total": y0 + 110,
        "after_build": y0 + 85,
        "build_failed": y0 + 170,
        "reached": y0 + 76,
        "did_not_reach": y0 + 154,
        "inspected": y0 + 66,
        "test_passed_vuln": y0 + 126,
        "succeeded": y0 + 52,
        "failed_inspection": y0 + 104,
    }
    parts = [label(360, y0 + 24, f"Local FaultLine flow - {dataset}", 20, "700")]
    parts.extend([
        path(xs[0], y["total"], xs[1], y["after_build"], summary["after_build"] * scale, BLUE),
        path(xs[0], y["total"], xs[1], y["build_failed"], summary["build_failed"] * scale, GREY),
        path(xs[1], y["after_build"], xs[2], y["reached"], summary["reached"] * scale, BLUE),
        path(xs[1], y["after_build"], xs[2], y["did_not_reach"], summary["did_not_reach"] * scale, GREY),
        path(xs[2], y["reached"], xs[3], y["inspected"], summary["inspected"] * scale, BLUE),
        path(xs[2], y["reached"], xs[3], y["test_passed_vuln"], summary["test_passed_vuln"] * scale, GREY),
        path(xs[3], y["inspected"], xs[4], y["succeeded"], summary["succeeded"] * scale, GREEN),
        path(xs[3], y["inspected"], xs[4], y["failed_inspection"], summary["failed_inspection"] * scale, GREY),
    ])
    for key, x in [
        ("total", xs[0]),
        ("after_build", xs[1]),
        ("reached", xs[2]),
        ("inspected", xs[3]),
    ]:
        parts.append(node(x, y[key], max(18, summary[key] * scale), "#d7d7d7"))

    terminal_nodes = [
        ("build_failed", xs[1], RED, "Build failed"),
        ("did_not_reach", xs[2], RED, "Didn't reach\nvulnerable functions"),
        ("test_passed_vuln", xs[3], RED, "Test passed\nin vulnerable state"),
        ("succeeded", xs[4], "#008c13", "Succeeded"),
        ("failed_inspection", xs[4], RED, "Failed\ninspection"),
    ]
    for key, x, color, text in terminal_nodes:
        if summary[key] > 0:
            parts.append(node(x + 36, y[key], max(12, summary[key] * scale), color))
        lines = text.split("\n")
        for i, line_text in enumerate(lines):
            parts.append(label(x + 82, y[key] + i * 17, line_text, 14, "400", "start"))
        mark = "OK" if key == "succeeded" else "X"
        mark_color = "#008c13" if key == "succeeded" else "#e70d23"
        parts.append(label(x + 178, y[key] + 4, mark, 20, "700", "start").replace(f'fill="{DARK}"', f'fill="{mark_color}"'))

    count_labels = [
        ("total", xs[0] - 34),
        ("after_build", (xs[0] + xs[1]) / 2),
        ("build_failed", xs[1] - 48),
        ("reached", (xs[1] + xs[2]) / 2),
        ("did_not_reach", (xs[1] + xs[2]) / 2),
        ("inspected", (xs[2] + xs[3]) / 2),
        ("test_passed_vuln", (xs[2] + xs[3]) / 2),
        ("succeeded", (xs[3] + xs[4]) / 2),
        ("failed_inspection", (xs[3] + xs[4]) / 2),
    ]
    for key, x in count_labels:
        if summary[key] > 0 or key == "total":
            parts.append(label(x, y[key] + 5, summary[key], 14, "700"))
    return parts


def write_svg(summaries, path_out):
    dataset_order = [dataset for dataset in ["cwe-bench-java", "primevul"] if dataset in summaries]
    panel_height = 250
    width = 980
    height = 35 + panel_height * len(dataset_order)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    for i, dataset in enumerate(dataset_order):
        parts.extend(render_panel(dataset, summaries[dataset], 15 + i * panel_height))
    parts.append("</svg>")
    path_out.write_text("\n".join(parts), encoding="utf-8")


def write_md(summaries, path_out, source, primevul_limit):
    lines = [
        "# Paper-Style Flow Summary",
        "",
        f"Source CSV: `{source}`",
    ]
    if primevul_limit is not None:
        lines.append(f"PrimeVul rows limited to first `{primevul_limit}` entries from `data/primevul/cwe_labels.tsv`.")
    lines.extend([
        "",
        "The categories follow the validation funnel used in the paper:",
        "",
        "1. generated test must build;",
        "2. generated test must reach vulnerable functions/methods;",
        "3. generated test must fail in the vulnerable state;",
        "4. generated test must pass/behave correctly in the fixed state;",
        "5. remaining successful cases are counted as `Succeeded`.",
        "",
    ])
    headers = [
        "dataset",
        "total",
        "build failed",
        "after build",
        "didn't reach vuln funcs",
        "reached",
        "test passed vulnerable",
        "failed inspection",
        "succeeded",
    ]
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join("---" for _ in headers) + " |")
    for dataset, summary in summaries.items():
        values = [
            dataset,
            summary["total"],
            summary["build_failed"],
            summary["after_build"],
            summary["did_not_reach"],
            summary["reached"],
            summary["test_passed_vuln"],
            summary["failed_inspection"],
            summary["succeeded"],
        ]
        lines.append("| " + " | ".join(str(value) for value in values) + " |")
    lines.append("")
    path_out.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Create a paper-style validation flow figure from reproduction CSV.")
    parser.add_argument("--input", default="reports/paper_full_windows.csv")
    parser.add_argument("--out-dir", default="reports/visuals")
    parser.add_argument("--primevul-limit", type=int, help="Limit PrimeVul rows for a paper-count 70+30 view.")
    args = parser.parse_args()

    source = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = filter_rows(read_csv(source), args.primevul_limit)
    summaries = summarize(rows)

    suffix = "paper_count_100" if args.primevul_limit == 30 else "local_artifact"
    svg_path = out_dir / f"{suffix}_flow.svg"
    md_path = out_dir / f"{suffix}_flow_summary.md"
    write_svg(summaries, svg_path)
    write_md(summaries, md_path, source, args.primevul_limit)
    print(f"Wrote {svg_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
