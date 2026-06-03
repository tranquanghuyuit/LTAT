import csv
from collections import Counter
from pathlib import Path


OUT = Path("reports") / "paper_completion_report.md"


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def exists(path):
    return Path(path).exists()


def status_text(ok, partial=False):
    if ok:
        return "complete"
    if partial:
        return "partial"
    return "missing"


def main():
    paper100 = read_csv(Path("reports") / "paper100" / "paper100_results.csv")
    ablation = read_csv(Path("experiments") / "ablation" / "results" / "ablation_aggregate.csv")
    manual = read_csv(Path("reports") / "manual_inspection" / "manual_inspection.csv")

    dataset_counts = Counter(row.get("dataset", "") for row in paper100)
    status_counts = Counter(row.get("status", "") for row in paper100)
    ablation_variants = {row.get("variant", "") for row in ablation}
    expected_variants = {"full", "no-flow", "no-branch", "no-flow-no-branch"}
    manual_verified = sum(1 for row in manual if row.get("semantic_verdict") == "Correct-verified")

    checks = [
        {
            "item": "FaultLine artifact validation on paper-count benchmark",
            "status": status_text(dataset_counts.get("cwe-bench-java") == 70 and dataset_counts.get("primevul") == 30),
            "evidence": "reports/paper100/paper100_results.csv",
            "note": f"{dataset_counts.get('cwe-bench-java', 0)} CWE-Bench-Java + {dataset_counts.get('primevul', 0)} PrimeVul",
        },
        {
            "item": "Build/run/coverage validation funnel",
            "status": status_text(exists("reports/visuals/paper_count_100_flow.svg")),
            "evidence": "reports/visuals/paper_count_100_flow.svg",
            "note": "Generated from reports/paper_full_windows.csv.",
        },
        {
            "item": "CWE breakdown",
            "status": status_text(exists("reports/paper100/paper100_cwe_breakdown.csv")),
            "evidence": "reports/paper100/paper100_cwe_breakdown.csv",
            "note": "Per-label CWE success/reachability table.",
        },
        {
            "item": "Manual semantic inspection",
            "status": status_text(manual_verified > 0, partial=bool(manual)),
            "evidence": "reports/manual_inspection/manual_inspection.md",
            "note": f"{manual_verified} Correct result(s) verified semantically.",
        },
        {
            "item": "FaultLine ablation variants",
            "status": status_text(expected_variants.issubset(ablation_variants), partial=bool(ablation_variants)),
            "evidence": "experiments/ablation/results/ablation_comparison.md",
            "note": "Expected: full, no-flow, no-branch, no-flow-no-branch.",
        },
        {
            "item": "CodeAct comparison",
            "status": "skipped-by-request",
            "evidence": "N/A",
            "note": "User explicitly excluded CodeAct.",
        },
        {
            "item": "PrimeVul clean Linux-style reproduction",
            "status": "blocked-on-environment" if status_counts.get("infra_failed", 0) or status_counts.get("timeout", 0) else "complete",
            "evidence": "reports/primevul_retry_windows.md",
            "note": f"infra_failed={status_counts.get('infra_failed', 0)}, timeout={status_counts.get('timeout', 0)} on Windows Docker.",
        },
    ]

    lines = [
        "# Paper Reproduction Completion Report",
        "",
        "Scope: FaultLine only. CodeAct is intentionally excluded by request.",
        "",
        "## Checklist",
        "",
        "| paper requirement | status | evidence | note |",
        "| --- | --- | --- | --- |",
    ]
    for check in checks:
        lines.append(
            "| {item} | {status} | `{evidence}` | {note} |".format(**check)
        )

    lines.extend([
        "",
        "## Paper-Count Status",
        "",
        "| status | count |",
        "| --- | ---: |",
    ])
    for status, count in sorted(status_counts.items()):
        lines.append(f"| {status or 'Blank'} | {count} |")

    lines.extend([
        "",
        "## Ablation Status",
        "",
        "| variant | cases | success | failed | success_rate |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for row in ablation:
        lines.append(
            f"| {row.get('variant_label', row.get('variant', ''))} | {row.get('cases', '')} | {row.get('success', '')} | {row.get('failed', '')} | {row.get('success_rate', '')}% |"
        )

    lines.extend([
        "",
        "## Remaining Gap",
        "",
        "- To reproduce the paper as closely as possible, rerun `experiments/paper-reproduction/run_paper100.ps1` inside WSL2/Linux Docker so PrimeVul builds do not depend on unstable Windows Docker Desktop behavior.",
        "- To reproduce paper-scale ablation, run the four ablation variants on the 16 cases solved by a full FaultLine generation run. The current local ablation is a deterministic demo case.",
    ])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
