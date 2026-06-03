import argparse
import csv
import html
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


STATUS_COLORS = {
    "Correct": "#2E7D32",
    "Incorrect": "#C62828",
    "evaluate_failed": "#EF6C00",
    "recreate_failed": "#6A1B9A",
    "infra_failed": "#1565C0",
    "missing_source": "#546E7A",
    "timeout": "#AD1457",
    "no_result": "#5D4037",
}

FALLBACK_COLORS = [
    "#2E7D32",
    "#1565C0",
    "#C62828",
    "#EF6C00",
    "#6A1B9A",
    "#00838F",
    "#5D4037",
    "#455A64",
]


def read_rows(path):
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pct(count, total):
    if not total:
        return "0.0%"
    return f"{count * 100 / total:.1f}%"


def elapsed(row):
    try:
        return float(row.get("elapsed_seconds") or 0)
    except ValueError:
        return 0.0


def reached_label(value):
    value = (value or "").strip()
    if value in {"True", "true", "1"}:
        return "True"
    if value in {"False", "false", "0"}:
        return "False"
    if value in {"None", "none", "null"}:
        return "None"
    return "Blank"


def classify_failure(row):
    status = row.get("status", "")
    message = (row.get("message") or "").lower()
    if status == "Correct":
        return "Validated PoV"
    if status == "recreate_failed":
        return "Workdir recreation failed"
    if status == "evaluate_failed":
        return "Evaluation script failed"
    if status == "timeout" or "timeout" in message:
        return "Timeout"
    if (
        "input/output error" in message
        or "io.containerd.metadata" in message
        or "docker daemon" in message
        or "error during connect" in message
        or "failed to solve: write /var/lib/desktop-containerd" in message
    ):
        return "Docker/BuildKit infrastructure"
    if "build failed" in message:
        return "Docker build failed"
    if "test did not reach the vulnerable method" in message:
        return "Did not reach vulnerable method"
    if "fixed" in message and ("fail" in message or "failed" in message):
        return "Fixed-version validation failed"
    if status == "Incorrect":
        return "Validation mismatch"
    return status or "Unknown"


def write_svg_bar(counter, title, path, width=920, bar_height=30):
    items = list(counter.items())
    max_count = max(counter.values(), default=1)
    left = 250
    right = 100
    top = 64
    gap = 14
    height = top + len(items) * (bar_height + gap) + 34
    chart_width = width - left - right
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#1f2933">{html.escape(title)}</text>',
    ]
    for index, (label, count) in enumerate(items):
        y = top + index * (bar_height + gap)
        color = STATUS_COLORS.get(label, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        bar_width = 1 if max_count == 0 else int(chart_width * count / max_count)
        lines.extend([
            f'<text x="24" y="{y + 21}" font-family="Arial, sans-serif" font-size="14" fill="#25313f">{html.escape(str(label))}</text>',
            f'<rect x="{left}" y="{y}" width="{chart_width}" height="{bar_height}" fill="#eef2f7" rx="4"/>',
            f'<rect x="{left}" y="{y}" width="{bar_width}" height="{bar_height}" fill="{color}" rx="4"/>',
            f'<text x="{left + bar_width + 10}" y="{y + 21}" font-family="Arial, sans-serif" font-size="14" font-weight="700" fill="#1f2933">{count}</text>',
        ])
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_svg_stacked_by_dataset(rows, path):
    datasets = sorted({row["dataset"] for row in rows})
    statuses = sorted({row["status"] for row in rows})
    counts = defaultdict(Counter)
    for row in rows:
        counts[row["dataset"]][row["status"]] += 1

    width = 980
    left = 170
    top = 86
    bar_height = 38
    gap = 32
    chart_width = 620
    height = top + len(datasets) * (bar_height + gap) + 95
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#1f2933">Status by Dataset</text>',
    ]

    legend_x = 24
    legend_y = 58
    for index, status in enumerate(statuses):
        color = STATUS_COLORS.get(status, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        x = legend_x + (index % 4) * 220
        y = legend_y + (index // 4) * 24
        lines.extend([
            f'<rect x="{x}" y="{y}" width="14" height="14" fill="{color}" rx="3"/>',
            f'<text x="{x + 22}" y="{y + 12}" font-family="Arial, sans-serif" font-size="13" fill="#25313f">{html.escape(status)}</text>',
        ])

    for index, dataset in enumerate(datasets):
        y = top + index * (bar_height + gap)
        total = sum(counts[dataset].values())
        lines.append(f'<text x="24" y="{y + 25}" font-family="Arial, sans-serif" font-size="15" font-weight="700" fill="#25313f">{html.escape(dataset)}</text>')
        lines.append(f'<rect x="{left}" y="{y}" width="{chart_width}" height="{bar_height}" fill="#eef2f7" rx="5"/>')
        x = left
        for status in statuses:
            count = counts[dataset][status]
            if count == 0:
                continue
            color = STATUS_COLORS.get(status, FALLBACK_COLORS[statuses.index(status) % len(FALLBACK_COLORS)])
            segment = chart_width * count / total
            lines.append(f'<rect x="{x:.2f}" y="{y}" width="{segment:.2f}" height="{bar_height}" fill="{color}"/>')
            if segment > 38:
                lines.append(f'<text x="{x + segment / 2:.2f}" y="{y + 24}" font-family="Arial, sans-serif" font-size="13" font-weight="700" text-anchor="middle" fill="#ffffff">{count}</text>')
            x += segment
        lines.append(f'<text x="{left + chart_width + 18}" y="{y + 25}" font-family="Arial, sans-serif" font-size="14" fill="#25313f">n={total}</text>')
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_table_md(lines, headers, rows):
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    lines.append("")


def write_markdown(rows, input_path, out_path, figures):
    total = len(rows)
    status_counts = Counter(row["status"] for row in rows)
    dataset_counts = Counter(row["dataset"] for row in rows)
    failure_counts = Counter(classify_failure(row) for row in rows)
    reached_counts = Counter(reached_label(row.get("reached_vuln_method")) for row in rows if row.get("stage") == "evaluate")

    lines = [
        "# FaultLine Reproduction Data Summary",
        "",
        f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Scope",
        "",
        f"- Input CSV: `{input_path}`",
        f"- Total local artifact rows: **{total}**",
        "- This local run currently contains all artifacts present in the repo.",
        "- Paper-mode evaluation should be reported as 70 CWE-Bench-Java + 30 PrimeVul = 100 cases.",
        "- The current extended local run has 70 CWE-Bench-Java + 39 PrimeVul = 109 cases because the repo contains 39 PrimeVul patch artifacts.",
        "",
        "## Dataset Size",
        "",
    ]
    write_table_md(lines, ["dataset", "count", "share"], [(k, v, pct(v, total)) for k, v in sorted(dataset_counts.items())])

    lines.extend(["## Overall Status", ""])
    write_table_md(lines, ["status", "count", "share"], [(k, v, pct(v, total)) for k, v in sorted(status_counts.items())])

    lines.extend(["## Status By Dataset", ""])
    by_dataset = defaultdict(Counter)
    for row in rows:
        by_dataset[row["dataset"]][row["status"]] += 1
    status_order = sorted(status_counts)
    table_rows = []
    for dataset in sorted(by_dataset):
        dataset_total = sum(by_dataset[dataset].values())
        table_rows.append([dataset, dataset_total] + [by_dataset[dataset][status] for status in status_order])
    write_table_md(lines, ["dataset", "total"] + status_order, table_rows)

    lines.extend(["## Vulnerable Method Reachability", ""])
    write_table_md(lines, ["reached_vuln_method", "count", "share"], [(k, v, pct(v, total)) for k, v in sorted(reached_counts.items())])

    lines.extend(["## Failure Categories", ""])
    write_table_md(lines, ["category", "count", "share"], [(k, v, pct(v, total)) for k, v in failure_counts.most_common()])

    lines.extend(["## Runtime Buckets", ""])
    buckets = Counter()
    for row in rows:
        seconds = elapsed(row)
        if seconds < 2:
            buckets["<2s"] += 1
        elif seconds < 10:
            buckets["2-10s"] += 1
        elif seconds < 60:
            buckets["10-60s"] += 1
        elif seconds < 300:
            buckets["1-5m"] += 1
        else:
            buckets[">=5m"] += 1
    bucket_order = ["<2s", "2-10s", "10-60s", "1-5m", ">=5m"]
    write_table_md(lines, ["bucket", "count", "share"], [(b, buckets[b], pct(buckets[b], total)) for b in bucket_order])

    lines.extend(["## Figures", ""])
    for title, fig_path in figures:
        rel = fig_path.relative_to(out_path.parent)
        lines.append(f"- {title}: `{rel}`")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_html_dashboard(rows, out_path, figures):
    total = len(rows)
    status_counts = Counter(row["status"] for row in rows)
    dataset_counts = Counter(row["dataset"] for row in rows)
    cards = [
        ("Total artifacts", str(total)),
        ("Correct", str(status_counts.get("Correct", 0))),
        ("Incorrect", str(status_counts.get("Incorrect", 0))),
        ("CWE-Bench-Java", str(dataset_counts.get("cwe-bench-java", 0))),
        ("PrimeVul", str(dataset_counts.get("primevul", 0))),
    ]
    card_html = "\n".join(
        f'<div class="card"><div class="label">{html.escape(label)}</div><div class="value">{html.escape(value)}</div></div>'
        for label, value in cards
    )
    fig_html = "\n".join(
        f'<section><h2>{html.escape(title)}</h2><img src="{html.escape(str(path.relative_to(out_path.parent)).replace(chr(92), "/"))}" alt="{html.escape(title)}"></section>'
        for title, path in figures
    )
    table_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(row.get('dataset', ''))}</td>"
        f"<td>{html.escape(row.get('project', ''))}</td>"
        f"<td>{html.escape(row.get('status', ''))}</td>"
        f"<td>{html.escape(row.get('reached_vuln_method', ''))}</td>"
        f"<td>{html.escape(row.get('elapsed_seconds', ''))}</td>"
        "</tr>"
        for row in rows[:109]
    )
    out_path.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>FaultLine Reproduction Dashboard</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 0; color: #17202a; background: #f6f8fb; }}
    header {{ padding: 28px 36px 18px; background: #ffffff; border-bottom: 1px solid #dbe3ec; }}
    main {{ padding: 24px 36px 48px; }}
    h1 {{ margin: 0 0 10px; font-size: 28px; }}
    h2 {{ margin: 0 0 14px; font-size: 20px; }}
    p {{ margin: 6px 0; line-height: 1.5; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; margin: 18px 0 4px; }}
    .card {{ background: #ffffff; border: 1px solid #dbe3ec; border-radius: 8px; padding: 16px; }}
    .label {{ color: #53606f; font-size: 13px; }}
    .value {{ font-size: 30px; font-weight: 700; margin-top: 6px; }}
    section {{ background: #ffffff; border: 1px solid #dbe3ec; border-radius: 8px; padding: 18px; margin: 18px 0; }}
    img {{ max-width: 100%; height: auto; display: block; }}
    table {{ width: 100%; border-collapse: collapse; background: #ffffff; font-size: 13px; }}
    th, td {{ border-bottom: 1px solid #e4eaf1; padding: 8px 10px; text-align: left; vertical-align: top; }}
    th {{ background: #eef2f7; }}
  </style>
</head>
<body>
  <header>
    <h1>FaultLine Reproduction Dashboard</h1>
    <p>Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} from <code>reports/paper_full_windows.csv</code>.</p>
    <p>This dashboard visualizes the local artifact run. Paper-mode reporting is 70 CWE-Bench-Java + 30 PrimeVul = 100 cases; the local artifact folder currently contains 109 patches.</p>
    <div class="cards">{card_html}</div>
  </header>
  <main>
    {fig_html}
    <section>
      <h2>Raw Result Preview</h2>
      <table>
        <thead><tr><th>dataset</th><th>project</th><th>status</th><th>reached_vuln_method</th><th>elapsed_seconds</th></tr></thead>
        <tbody>{table_rows}</tbody>
      </table>
    </section>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description="Create charts and summary tables for FaultLine reproduction results.")
    parser.add_argument("--input", default="reports/paper_full_windows.csv")
    parser.add_argument("--out-dir", default="reports/visuals")
    args = parser.parse_args()

    input_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = read_rows(input_path)

    status_counts = Counter(row["status"] for row in rows)
    failure_counts = Counter(classify_failure(row) for row in rows)
    reached_counts = Counter(reached_label(row.get("reached_vuln_method")) for row in rows if row.get("stage") == "evaluate")
    runtime_buckets = Counter()
    for row in rows:
        seconds = elapsed(row)
        if seconds < 2:
            runtime_buckets["<2s"] += 1
        elif seconds < 10:
            runtime_buckets["2-10s"] += 1
        elif seconds < 60:
            runtime_buckets["10-60s"] += 1
        elif seconds < 300:
            runtime_buckets["1-5m"] += 1
        else:
            runtime_buckets[">=5m"] += 1

    figures = [
        ("Overall status", out_dir / "overall_status.svg"),
        ("Status by dataset", out_dir / "status_by_dataset.svg"),
        ("Vulnerable method reachability", out_dir / "vulnerable_method_reachability.svg"),
        ("Failure categories", out_dir / "failure_categories.svg"),
        ("Runtime buckets", out_dir / "runtime_buckets.svg"),
    ]
    write_svg_bar(status_counts, "Overall Status", figures[0][1])
    write_svg_stacked_by_dataset(rows, figures[1][1])
    write_svg_bar(reached_counts, "Vulnerable Method Reachability", figures[2][1])
    write_svg_bar(failure_counts, "Failure Categories", figures[3][1])
    write_svg_bar(Counter({bucket: runtime_buckets[bucket] for bucket in ["<2s", "2-10s", "10-60s", "1-5m", ">=5m"]}), "Runtime Buckets", figures[4][1])

    summary_path = out_dir / "paper_full_windows_data_summary.md"
    dashboard_path = out_dir / "paper_full_windows_dashboard.html"
    write_markdown(rows, input_path, summary_path, figures)
    write_html_dashboard(rows, dashboard_path, figures)

    print(f"Wrote {summary_path}")
    print(f"Wrote {dashboard_path}")
    for _, path in figures:
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
