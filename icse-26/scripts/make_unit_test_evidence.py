import csv
import json
from pathlib import Path


REPORT = Path("reports") / "paper_full_windows.csv"
OUT = Path("reports") / "visuals" / "unit_test_evidence.md"


def read_report():
    with REPORT.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_latest_log(project, stage):
    candidates = []
    for path in Path("logs").rglob("*.log"):
        if project in path.name and f"__{stage}" in path.name:
            candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def read_json(path):
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def important_log_lines(path):
    if path is None or not path.exists():
        return ["Log file not found."]
    keep = []
    markers = [
        "Evaluating project:",
        "Running command: git checkout",
        "Running command: docker build",
        "Running command: docker run",
        "Test failed in vulnerable state",
        "Test passed in vulnerable state",
        "Test failed in fixed state",
        "Test reached the vulnerable method",
        "Test did not reach the vulnerable method",
        "Evaluation passed successfully",
    ]
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(marker in line for marker in markers):
            keep.append(line.replace("\x1b[92m", "").replace("\x1b[00m", ""))
    return keep


def project_workdir(dataset, project):
    return Path("data") / dataset / "workdir" / "project-sources" / project


def main():
    rows = read_report()
    correct_rows = [row for row in rows if row.get("status") == "Correct"]
    OUT.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Unit Test Execution Evidence",
        "",
        "This file answers: how do we know the generated PoV/unit tests actually ran correctly?",
        "",
        "A test is counted as `Correct` only when the evaluator observes all of these:",
        "",
        "1. checkout the vulnerable commit of the real project;",
        "2. build the real project inside Docker using `Dockerfile.vuln`;",
        "3. run the generated test on the vulnerable version and observe failure;",
        "4. confirm instrumentation reached the vulnerable method;",
        "5. checkout the fixed commit;",
        "6. rebuild and rerun the same generated test;",
        "7. observe that the fixed version does not fail.",
        "",
        f"Source report: `{REPORT}`",
        f"Correct cases found: **{len(correct_rows)}**",
        "",
    ]

    for row in correct_rows:
        dataset = row["dataset"]
        project = row["project"]
        workdir = project_workdir(dataset, project)
        commit_info = read_json(workdir / ".commit_info.json")
        method_info_path = workdir / ".method_info.csv"
        methods = []
        if method_info_path.exists():
            methods = [
                line.strip()
                for line in method_info_path.read_text(encoding="utf-8", errors="replace").splitlines()
                if line.strip()
            ]
        recreate_log = find_latest_log(project, "recreate")
        evaluate_log = find_latest_log(project, "evaluate")

        lines.extend([
            f"## {project}",
            "",
            f"- Dataset: `{dataset}`",
            f"- Workdir: `{workdir}`",
            f"- Generated patch: `results/faultline_java/{project}.patch`" if dataset == "cwe-bench-java" else f"- Generated patch: `results/faultline_primevul/{project}.patch`",
            f"- Vulnerable commit: `{commit_info.get('vulnerable_commit', 'unknown')}`",
            f"- Fixed commit: `{commit_info.get('fix_commit', 'unknown')}`",
            f"- Reached vulnerable method: `{row.get('reached_vuln_method')}`",
            f"- Recreate log: `{recreate_log}`",
            f"- Evaluate log: `{evaluate_log}`",
            "",
            "Instrumented vulnerable method(s):",
            "",
        ])
        if methods:
            lines.extend([f"- `{method}`" for method in methods])
        else:
            lines.append("- No method info file found.")

        lines.extend([
            "",
            "Key execution log:",
            "",
            "```text",
        ])
        lines.extend(important_log_lines(evaluate_log))
        lines.extend([
            "```",
            "",
        ])

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
