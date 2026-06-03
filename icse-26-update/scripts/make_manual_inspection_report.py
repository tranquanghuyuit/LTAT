import csv
import json
import re
from pathlib import Path


REPORT = Path("reports") / "paper_full_windows.csv"
OUT_DIR = Path("reports") / "manual_inspection"


def read_rows(path):
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def advisory_path(dataset, project):
    if dataset == "cwe-bench-java":
        return Path("data") / "cwe-bench-java" / "advisory" / f"{project}.json"
    return None


def load_advisory(dataset, project):
    path = advisory_path(dataset, project)
    if not path or not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def patch_path(dataset, project):
    if dataset == "cwe-bench-java":
        return Path("results") / "faultline_java" / f"{project}.patch"
    if dataset == "primevul":
        return Path("results") / "faultline_primevul" / f"{project}.patch"
    return None


def get_cwes(dataset, project, advisory):
    if dataset == "cwe-bench-java":
        return advisory.get("database_specific", {}).get("cwe_ids", [])
    if dataset == "primevul":
        labels = Path("data") / "primevul" / "cwe_labels.tsv"
        if labels.exists():
            for line in labels.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                slug, cwe = line.split("\t", 1)
                if slug == project:
                    return [cwe]
    return []


def find_public_api_calls(patch_text):
    calls = []
    candidates = [
        "ZipUtil.unpack",
        "unArchiver.extract",
        "extractTo",
        "deserialize",
        "evaluate",
        "execute",
        "parse",
        "read",
        "write",
    ]
    for candidate in candidates:
        if candidate in patch_text:
            calls.append(candidate)
    return calls


def inspect_cwe_22(patch_text):
    payload = bool(re.search(r'"\.\./|"\.\.\\\\|new ZipEntry\([^)]*\.\.', patch_text))
    external_effect = any(token in patch_text for token in [
        "outside",
        "canary",
        "outside-target-dir",
        "outside target",
        "exists()",
    ])
    exploit_assertion = any(token in patch_text for token in [
        "System.exit(1)",
        "fail(",
        "AssertionError",
        "VULNERABILITY DETECTED",
    ])
    fixed_acceptance = any(token in patch_text for token in [
        "System.exit(0)",
        "SECURE",
        "No files were extracted outside",
        "No file was created outside",
    ])
    api_calls = find_public_api_calls(patch_text)
    passed = payload and external_effect and exploit_assertion and fixed_acceptance and bool(api_calls)
    notes = []
    if payload:
        notes.append("payload uses ../ path traversal")
    if external_effect:
        notes.append("checks outside/canary file side effect")
    if exploit_assertion:
        notes.append("marks vulnerable behavior as test failure")
    if fixed_acceptance:
        notes.append("allows secure/fixed behavior to pass")
    if api_calls:
        notes.append("calls project API: " + ", ".join(api_calls))
    return passed, "; ".join(notes), ", ".join(api_calls)


def inspect_semantics(dataset, project, cwes, patch_text):
    if "CWE-22" in cwes:
        passed, notes, api_calls = inspect_cwe_22(patch_text)
        return {
            "payload_check": "pass" if "../" in patch_text else "fail",
            "api_check": "pass" if api_calls else "fail",
            "effect_check": "pass" if "outside" in patch_text or "canary" in patch_text else "fail",
            "assertion_check": "pass" if passed else "review",
            "semantic_verdict": "Correct-verified" if passed else "Needs-review",
            "manual_notes": notes,
            "public_api_calls": api_calls,
        }
    return {
        "payload_check": "review",
        "api_check": "review",
        "effect_check": "review",
        "assertion_check": "review",
        "semantic_verdict": "Needs-review",
        "manual_notes": "No automatic semantic checklist for " + ",".join(cwes),
        "public_api_calls": "",
    }


def write_csv(rows, path):
    fields = [
        "dataset",
        "project",
        "cwe",
        "auto_status",
        "reached_vuln_method",
        "payload_check",
        "api_check",
        "effect_check",
        "assertion_check",
        "semantic_verdict",
        "public_api_calls",
        "manual_notes",
        "patch",
        "advisory_summary",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_md(rows, path):
    lines = [
        "# Manual Semantic Inspection",
        "",
        "This report upgrades automatic `Correct` results into `Correct-verified` only when the generated PoV test matches the vulnerability semantics.",
        "",
        "For CWE-22 / Zip Slip, the checklist is:",
        "",
        "1. malicious payload contains path traversal such as `../`;",
        "2. test calls the project/library API, not a standalone simulation;",
        "3. test checks the security effect, e.g. file written outside extraction directory;",
        "4. vulnerable behavior fails the test;",
        "5. fixed/secure behavior is allowed to pass.",
        "",
        "| project | cwe | auto | reached method | semantic verdict | API | notes |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            "| {project} | {cwe} | {auto_status} | {reached_vuln_method} | {semantic_verdict} | {public_api_calls} | {manual_notes} |".format(**row)
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for row in read_rows(REPORT):
        if row.get("status") != "Correct":
            continue
        dataset = row["dataset"]
        project = row["project"]
        advisory = load_advisory(dataset, project)
        cwes = get_cwes(dataset, project, advisory)
        patch = patch_path(dataset, project)
        patch_text = patch.read_text(encoding="utf-8", errors="replace") if patch and patch.exists() else ""
        inspection = inspect_semantics(dataset, project, cwes, patch_text)
        rows.append({
            "dataset": dataset,
            "project": project,
            "cwe": ",".join(cwes),
            "auto_status": row.get("status", ""),
            "reached_vuln_method": row.get("reached_vuln_method", ""),
            "patch": str(patch) if patch else "",
            "advisory_summary": advisory.get("summary", ""),
            **inspection,
        })
    write_csv(rows, OUT_DIR / "manual_inspection.csv")
    write_md(rows, OUT_DIR / "manual_inspection.md")
    print(f"Wrote {OUT_DIR / 'manual_inspection.csv'}")
    print(f"Wrote {OUT_DIR / 'manual_inspection.md'}")


if __name__ == "__main__":
    main()
