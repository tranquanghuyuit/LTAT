import argparse
import csv
import os
import subprocess
import sys
import time
from pathlib import Path


GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"


def color(text, code):
    if os.environ.get("NO_COLOR"):
        return text
    return f"{code}{text}{RESET}"


def read_report():
    report = Path("reports") / "paper_full_windows.csv"
    if not report.exists():
        return []
    with report.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def default_project(dataset):
    for row in read_report():
        if row.get("dataset") == dataset and row.get("status") == "Correct":
            return row["project"]
    raise SystemExit(f"No Correct project found for dataset {dataset}. Pass --project explicitly.")


def latest_log(project, stage):
    matches = [
        path for path in Path("logs").rglob("*.log")
        if project in path.name and f"__{stage}" in path.name
    ]
    if not matches:
        return None
    return max(matches, key=lambda path: path.stat().st_mtime)


def phase_for_command(command):
    if "git checkout" in command:
        return "CHECKOUT"
    if "docker build" in command:
        return "BUILD"
    if "docker run" in command:
        return "RUN TEST"
    if "git apply" in command:
        return "PATCH"
    return "COMMAND"


def print_trace_line(line):
    clean = line.replace("\x1b[92m", "").replace("\x1b[91m", "").replace("\x1b[00m", "")
    if clean.startswith("Evaluating project:"):
        print(color(clean, BOLD))
    elif clean.startswith("Running command:"):
        command = clean.removeprefix("Running command:").strip()
        print(color(f"[{phase_for_command(command)}]", BLUE), color(command, YELLOW))
    elif "Test failed in vulnerable state" in clean:
        print(color("[EXPECTED]", GREEN), "test fails on vulnerable version")
    elif "Test passed in vulnerable state" in clean:
        print(color("[BAD]", RED), "test passed on vulnerable version")
    elif "Test reached the vulnerable method" in clean:
        print(color("[COVERAGE]", GREEN), "instrumentation reached vulnerable method")
    elif "Test did not reach the vulnerable method" in clean:
        print(color("[COVERAGE]", RED), "test did not reach vulnerable method")
    elif "Test failed in fixed state" in clean:
        print(color("[BAD]", RED), "test still fails after fix")
    elif "Evaluation passed successfully" in clean:
        print(color("[RESULT]", GREEN), "Correct: vulnerable fails, fixed passes, method reached")
    elif clean.strip():
        print(clean)


def replay(project, speed):
    log = latest_log(project, "evaluate")
    if log is None:
        raise SystemExit(f"No evaluate log found for {project}.")

    print(color("FaultLine evaluation trace replay", BOLD))
    print(f"Project: {project}")
    print(f"Log: {log}")
    print()

    interesting = [
        "Evaluating project:",
        "Running command:",
        "Build failed",
        "Test failed in vulnerable state",
        "Test passed in vulnerable state",
        "Test reached the vulnerable method",
        "Test did not reach the vulnerable method",
        "Test failed in fixed state",
        "Evaluation passed successfully",
    ]
    seen = {
        "build": False,
        "run": False,
        "coverage": False,
        "result": False,
    }
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(token in line for token in interesting):
            print_trace_line(line)
            clean = line.replace("\x1b[92m", "").replace("\x1b[91m", "").replace("\x1b[00m", "")
            if "docker build" in clean:
                seen["build"] = True
            if "docker run" in clean:
                seen["run"] = True
            if "Test reached the vulnerable method" in clean or "Test did not reach the vulnerable method" in clean:
                seen["coverage"] = True
            if "Evaluation passed successfully" in clean or "Build failed" in clean:
                seen["result"] = True
            time.sleep(speed)

    print()
    if seen["coverage"]:
        print(color("[TRACE SUMMARY]", GREEN), "coverage evidence was present in this log")
    elif seen["run"]:
        print(color("[TRACE SUMMARY]", YELLOW), "test ran, but this log did not show vulnerable-method coverage")
    elif seen["build"]:
        print(color("[TRACE SUMMARY]", YELLOW), "this replay stopped at Docker build; no run/coverage evidence was recorded for this case")
    else:
        print(color("[TRACE SUMMARY]", YELLOW), "this replay log did not contain build/run/coverage markers")


def stream_command(command):
    print(color("[EXEC]", BLUE), " ".join(command))
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        print_trace_line(line.rstrip("\n"))
    return proc.wait()


def run_real(dataset, project, diffdir, skip_recreate):
    print(color("FaultLine live evaluation run", BOLD))
    print(f"Dataset: {dataset}")
    print(f"Project: {project}")
    print()

    if not skip_recreate:
        recreate = [
            sys.executable,
            "scripts/recreate_workdir.py",
            "--dataset",
            dataset,
            "--diffdir",
            diffdir,
            "--filter",
            project,
            "--overwrite",
        ]
        code = stream_command(recreate)
        if code != 0:
            raise SystemExit(code)

    evaluate = [
        sys.executable,
        "evaluate.py",
        "--dataset",
        dataset,
        "--filter",
        project,
    ]
    raise SystemExit(stream_command(evaluate))


def main():
    parser = argparse.ArgumentParser(description="Show a terminal-friendly FaultLine evaluation trace.")
    parser.add_argument("--dataset", default="cwe-bench-java", choices=["cwe-bench-java", "primevul"])
    parser.add_argument("--project", help="Project slug. Defaults to the first Correct case in the report.")
    parser.add_argument("--mode", choices=["replay", "run"], default="replay")
    parser.add_argument("--speed", type=float, default=0.35, help="Delay between replayed log lines.")
    parser.add_argument("--skip-recreate", action="store_true", help="In run mode, skip recreate_workdir.py.")
    args = parser.parse_args()

    project = args.project or default_project(args.dataset)
    diffdir = "results/faultline_java" if args.dataset == "cwe-bench-java" else "results/faultline_primevul"

    if args.mode == "replay":
        replay(project, args.speed)
    else:
        run_real(args.dataset, project, diffdir, args.skip_recreate)


if __name__ == "__main__":
    main()
