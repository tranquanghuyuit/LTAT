import csv
import json
from pathlib import Path


def infer_dataset(project_name):
    if (Path("data") / "cwe-bench-java" / "project-sources" / project_name).exists():
        return "cwe-bench-java"
    if (Path("data") / "primevul" / "project-sources" / project_name).exists():
        return "primevul"
    return ""


def main():
    log_path = Path("logs") / "validation_results.jsonl"
    out_dir = Path("reports")
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            project_name = item.get("project_name", "")
            rows.append({
                "dataset": infer_dataset(project_name),
                "project": project_name,
                "status": item.get("status", ""),
                "reached_vuln_method": item.get("reached_vuln_method", ""),
                "message": (item.get("message", "") or "").replace("\r", " ").replace("\n", " ")[:500],
            })

    csv_path = out_dir / "paper_artifact_validation.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["dataset", "project", "status", "reached_vuln_method", "message"],
        )
        writer.writeheader()
        writer.writerows(rows)

    md_path = out_dir / "paper_artifact_validation.md"
    lines = [
        "| dataset | project | status | reached_vuln_method |",
        "| --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['dataset']} | {row['project']} | {row['status']} | {row['reached_vuln_method']} |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
