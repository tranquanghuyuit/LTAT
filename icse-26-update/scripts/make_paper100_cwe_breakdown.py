import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


SOURCE = Path("reports") / "paper_full_windows.csv"
OUT_DIR = Path("reports") / "paper100"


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


def cwe_map():
    mapping = {}
    advisory_dir = Path("data") / "cwe-bench-java" / "advisory"
    for path in advisory_dir.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        cwes = data.get("database_specific", {}).get("cwe_ids", [])
        mapping[("cwe-bench-java", path.stem)] = cwes or ["Unknown"]

    labels = Path("data") / "primevul" / "cwe_labels.tsv"
    if labels.exists():
        for line in labels.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            project, cwe = line.split("\t", 1)
            mapping[("primevul", project)] = [cwe]
    return mapping


def paper100_rows(rows):
    allowed_primevul = set(primevul_order()[:30])
    kept = []
    for row in rows:
        if row["dataset"] == "cwe-bench-java":
            kept.append(row)
        elif row["dataset"] == "primevul" and row["project"] in allowed_primevul:
            kept.append(row)
    return kept


def add_cwe(rows, mapping):
    enriched = []
    for row in rows:
        cwes = mapping.get((row["dataset"], row["project"]), ["Unknown"])
        normalized = normalize_status(row)
        enriched.append({**row, "status": normalized, "original_status": row.get("status", ""), "cwe": ",".join(cwes)})
    return enriched


def normalize_status(row):
    status = row.get("status", "")
    message = (row.get("message") or "").lower()
    if (
        "input/output error" in message
        or "io.containerd.metadata" in message
        or "docker daemon" in message
        or "error during connect" in message
        or "failed to solve: write /var/lib/desktop-containerd" in message
    ):
        return "infra_failed"
    return status


def write_csv(rows, path):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def summarize_by_cwe(rows):
    groups = defaultdict(list)
    for row in rows:
        for cwe in row.get("cwe", "Unknown").split(","):
            groups[cwe].append(row)

    summaries = []
    for cwe, items in sorted(groups.items()):
        status_counts = Counter(item["status"] for item in items)
        total = len(items)
        correct = status_counts.get("Correct", 0)
        reached = sum(1 for item in items if str(item.get("reached_vuln_method", "")).lower() == "true")
        incorrect = status_counts.get("Incorrect", 0)
        evaluate_failed = status_counts.get("evaluate_failed", 0)
        recreate_failed = status_counts.get("recreate_failed", 0)
        infra_failed = status_counts.get("infra_failed", 0)
        timeout = status_counts.get("timeout", 0)
        known = correct + incorrect + evaluate_failed + recreate_failed + infra_failed + timeout
        summaries.append({
            "cwe": cwe,
            "total": total,
            "correct": correct,
            "success_rate": round(correct * 100 / total, 1) if total else 0.0,
            "reached_vuln_method": reached,
            "reach_rate": round(reached * 100 / total, 1) if total else 0.0,
            "incorrect": incorrect,
            "evaluate_failed": evaluate_failed,
            "recreate_failed": recreate_failed,
            "infra_failed": infra_failed,
            "timeout": timeout,
            "other_failed": max(0, total - known),
        })
    return summaries


def summarize_by_dataset(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["dataset"]].append(row)
    summaries = []
    for dataset, items in sorted(groups.items()):
        counts = Counter(item["status"] for item in items)
        total = len(items)
        correct = counts.get("Correct", 0)
        incorrect = counts.get("Incorrect", 0)
        evaluate_failed = counts.get("evaluate_failed", 0)
        recreate_failed = counts.get("recreate_failed", 0)
        infra_failed = counts.get("infra_failed", 0)
        timeout = counts.get("timeout", 0)
        known = correct + incorrect + evaluate_failed + recreate_failed + infra_failed + timeout
        summaries.append({
            "dataset": dataset,
            "total": total,
            "correct": correct,
            "success_rate": round(correct * 100 / total, 1) if total else 0.0,
            "incorrect": incorrect,
            "evaluate_failed": evaluate_failed,
            "recreate_failed": recreate_failed,
            "infra_failed": infra_failed,
            "timeout": timeout,
            "other_failed": max(0, total - known),
        })
    return summaries


def svg_bar(rows, path):
    width = 900
    height = 90 + max(1, len(rows)) * 48
    left = 150
    chart_width = 560
    max_value = max([row["total"] for row in rows] + [1])
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#1f2933">Paper-100 Success by CWE</text>',
    ]
    for index, row in enumerate(rows):
        y = 70 + index * 48
        total_width = chart_width * row["total"] / max_value
        correct_width = chart_width * row["correct"] / max_value
        lines.extend([
            f'<text x="24" y="{y + 21}" font-family="Arial, sans-serif" font-size="14" fill="#25313f">{row["cwe"]}</text>',
            f'<rect x="{left}" y="{y}" width="{total_width:.2f}" height="28" fill="#dbe5ee" rx="4"/>',
            f'<rect x="{left}" y="{y}" width="{correct_width:.2f}" height="28" fill="#2E7D32" rx="4"/>',
            f'<text x="{left + total_width + 12:.2f}" y="{y + 20}" font-family="Arial, sans-serif" font-size="14" fill="#1f2933">{row["correct"]}/{row["total"]} ({row["success_rate"]}%)</text>',
        ])
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_md(rows, dataset_summary, cwe_summary, path):
    lines = [
        "# Paper-Mode 100 Case Report",
        "",
        "This report filters the local artifact run to match the paper count: 70 CWE-Bench-Java + first 30 PrimeVul entries = 100 cases.",
        "",
        "Docker/BuildKit infrastructure errors are normalized to `infra_failed` so they are not confused with semantic PoV failures.",
        "",
        "Note: a project can have more than one CWE label, so the CWE table is a per-label breakdown rather than a disjoint partition.",
        "",
        "## Dataset Summary",
        "",
        "| dataset | total | correct | success_rate | incorrect | evaluate_failed | recreate_failed | infra_failed | timeout | other_failed |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in dataset_summary:
        lines.append(
            "| {dataset} | {total} | {correct} | {success_rate}% | {incorrect} | {evaluate_failed} | {recreate_failed} | {infra_failed} | {timeout} | {other_failed} |".format(**row)
        )
    lines.extend([
        "",
        "## CWE Breakdown",
        "",
        "| CWE | total | correct | success_rate | reached_vuln_method | reach_rate | incorrect | failed |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for row in cwe_summary:
        failed = (
            row["evaluate_failed"]
            + row["recreate_failed"]
            + row["infra_failed"]
            + row["timeout"]
            + row["other_failed"]
        )
        lines.append(
            f"| {row['cwe']} | {row['total']} | {row['correct']} | {row['success_rate']}% | {row['reached_vuln_method']} | {row['reach_rate']}% | {row['incorrect']} | {failed} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mapping = cwe_map()
    local_rows = add_cwe(read_csv(SOURCE), mapping)
    rows100 = add_cwe(paper100_rows(read_csv(SOURCE)), mapping)
    dataset_summary = summarize_by_dataset(rows100)
    cwe_summary = summarize_by_cwe(rows100)

    write_csv(rows100, OUT_DIR / "paper100_results.csv")
    write_csv(dataset_summary, OUT_DIR / "paper100_dataset_summary.csv")
    write_csv(cwe_summary, OUT_DIR / "paper100_cwe_breakdown.csv")
    write_md(rows100, dataset_summary, cwe_summary, OUT_DIR / "paper100_report.md")
    svg_bar(cwe_summary, OUT_DIR / "paper100_cwe_success.svg")

    local_cwe = summarize_by_cwe(local_rows)
    write_csv(local_cwe, OUT_DIR / "local109_cwe_breakdown.csv")

    print(f"Wrote {OUT_DIR / 'paper100_report.md'}")
    print(f"Wrote {OUT_DIR / 'paper100_cwe_success.svg'}")


if __name__ == "__main__":
    main()
