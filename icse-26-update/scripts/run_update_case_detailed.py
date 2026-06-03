import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "experiments" / "update" / "results" / "raw"

VARIANTS = {
    "full": {"label": "Coverage-Guided Full", "flags": []},
    "no-flow": {"label": "Coverage-Guided No Flow", "flags": ["--no_flow"]},
    "no-branch": {"label": "Coverage-Guided No Branch", "flags": ["--no_branch"]},
    "no-flow-no-branch": {"label": "Coverage-Guided Contract Only", "flags": ["--no_flow", "--no_branch"]},
}

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text):
    return ANSI.sub("", text or "")


def line():
    print("=" * 88)


def title(text):
    line()
    print(text)
    line()


def section(text):
    print()
    print(f"--- {text} ---")


def safe_name(text):
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in text)


def workdir_suffix(variant):
    suffix = "_update"
    if "--no_flow" in VARIANTS[variant]["flags"]:
        suffix += "_no_flow"
    if "--no_branch" in VARIANTS[variant]["flags"]:
        suffix += "_no_branch"
    return suffix


def project_workdir(dataset, project, variant):
    if dataset == "demo-java":
        return ROOT / "data" / "demo-java" / "workdir" / "project-sources" / project
    return ROOT / "data" / dataset / f"workdir{workdir_suffix(variant)}" / "project-sources" / project


def kill_stale_project_jobs(project):
    if os.name != "nt":
        return []
    escaped_project = project.replace("'", "''")
    current_pid = os.getpid()
    script = f"""
$project = '{escaped_project}'
$currentPid = {current_pid}
Get-CimInstance Win32_Process |
  Where-Object {{
    $_.ProcessId -ne $currentPid -and
    $_.CommandLine -and
    $_.CommandLine.Contains($project) -and
    ($_.CommandLine.Contains('main_update.py') -or $_.CommandLine.Contains('run_update_case_detailed.py'))
  }} |
  ForEach-Object {{
    try {{
      Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop
      "$($_.ProcessId):$($_.Name)"
    }} catch {{}}
  }}
"""
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
    except Exception:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def remove_tree_with_retries(path, project):
    last_error = None

    def onerror(func, target, exc_info):
        try:
            os.chmod(target, 0o700)
        except OSError:
            pass
        func(target)

    for attempt in range(1, 7):
        try:
            shutil.rmtree(path, onerror=onerror)
            return
        except PermissionError as exc:
            last_error = exc
            if attempt == 1:
                killed = kill_stale_project_jobs(project)
                if killed:
                    print(f"[cleanup] stopped stale job(s) holding this project: {', '.join(killed)}", flush=True)
            print(f"[cleanup] workdir is locked; retrying cleanup ({attempt}/6)...", flush=True)
            time.sleep(2)
        except OSError as exc:
            last_error = exc
            print(f"[cleanup] cleanup failed with {exc}; retrying ({attempt}/6)...", flush=True)
            time.sleep(2)
    raise RuntimeError(
        "Could not remove the existing project workdir because Windows still reports it is in use. "
        "Stop running jobs for this case, close terminals opened inside that folder, then retry. "
        f"Last error: {last_error}"
    )


def clean_workdir(dataset, project, variant):
    if dataset == "demo-java":
        return
    path = project_workdir(dataset, project, variant)
    root = path.parent
    if not path.exists():
        return
    resolved = path.resolve()
    root_resolved = root.resolve()
    if resolved == root_resolved or root_resolved not in resolved.parents:
        raise RuntimeError(f"Refusing to remove unexpected path: {resolved}")
    kill_stale_project_jobs(project)
    remove_tree_with_retries(resolved, project)


def build_command(args):
    cmd = [
        sys.executable,
        "-u",
        "main_update.py",
        "--dataset",
        args.dataset,
        "--project",
        args.project,
        "--model",
        args.model,
        "--budget",
        str(args.budget),
        "--timeout",
        str(args.timeout),
        "--top_k",
        str(args.top_k),
    ]
    if args.verbose:
        cmd.append("--verbose")
    if args.use_patch:
        cmd.append("--use_patch")
    if args.require_coverage:
        cmd.append("--require_coverage")
    cmd.extend(VARIANTS[args.variant]["flags"])
    return cmd


def latest_update_log(project, after_ts=0):
    candidates = []
    for path in (ROOT / "logs").glob(f"{project}_coverage_guided_*"):
        if (path / "log.json").exists() and path.stat().st_mtime >= after_ts - 5:
            candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def latest_update_log_any(project):
    candidates = []
    for path in (ROOT / "logs").glob(f"{project}_coverage_guided_*"):
        if (path / "log.json").exists():
            candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def latest_contract(dataset, project, variant):
    candidates = [
        project_workdir(dataset, project, variant) / ".faultline_contract.md",
        ROOT / "data" / dataset / "workdir_update" / "project-sources" / project / ".faultline_contract.md",
        ROOT / "data" / dataset / "workdir_update_no_flow" / "project-sources" / project / ".faultline_contract.md",
        ROOT / "data" / dataset / "workdir_update_no_branch" / "project-sources" / project / ".faultline_contract.md",
        ROOT / "data" / dataset / "workdir_update_no_flow_no_branch" / "project-sources" / project / ".faultline_contract.md",
    ]
    candidates = [item for item in candidates if item.exists()]
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def latest_candidates(dataset, project, variant):
    contract = latest_contract(dataset, project, variant)
    if contract:
        candidates = contract.with_name(".faultline_candidates.json")
        if candidates.exists():
            return candidates
    return None


def print_live_line(raw_line):
    clean = strip_ansi(raw_line)
    if not clean.strip():
        return False
    tool = summarize_tool_request(clean)
    if tool:
        print(tool, flush=True)
        return True
    markers = [
        "Running updated workflow",
        "Coverage-Guided Multi-Candidate discovery",
        "Indexed ",
        "Candidate #",
        "Flow reasoning is disabled",
        "Branch reasoning is disabled",
        "Running flow reasoning module",
        "Flow reasoning module completed",
        "Running branch reasoning module",
        "Branch reasoning module completed",
        "Running test generation module",
        "Tool invocation detected",
        "Tool invocation failed",
        "File written successfully",
        "Docker image built successfully",
        "Validating test case with coverage-guided feedback",
        "Coverage targets:",
        "Coverage-guided target",
        "Giving typed coverage-guided feedback",
        "Coverage-guided validation passed",
        "Validation passed",
        "Build failed",
        "Test failed in vulnerable state",
        "Test passed in vulnerable state",
        "Updated workflow artifacts",
        "<FLOW>",
        "<SEQUENCE>",
        "<CONDITIONS>",
        "<DONE>",
    ]
    if any(marker in clean for marker in markers):
        print(clean, flush=True)
        return True
    return False


def summarize_tool_request(clean):
    if "{" not in clean or '"name"' not in clean:
        return ""
    decoder = json.JSONDecoder()
    index = 0
    tool_names = {"find", "grep", "read", "write", "run", "listdir", "mkdir", "reset"}
    while index < len(clean):
        start = clean.find("{", index)
        if start == -1:
            return ""
        try:
            parsed, end = decoder.raw_decode(clean[start:])
        except json.JSONDecodeError:
            index = start + 1
            continue
        if isinstance(parsed, dict) and parsed.get("name") in tool_names:
            name = parsed.get("name")
            details = []
            for key in ["query", "path", "file", "directory", "command", "start_line", "end_line"]:
                if key not in parsed:
                    continue
                value = str(parsed[key]).replace("\n", "\\n")
                if len(value) > 140:
                    value = value[:137] + "..."
                details.append(f"{key}={value}")
            return f"[LLM tool request] {name}" + (f" {' '.join(details)}" if details else "")
        index = start + max(end, 1)
    return ""


def run_live(args):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{args.variant}_{safe_name(args.project)}_update"
    raw_log = RAW_DIR / f"{run_id}.log"
    cmd = build_command(args)

    title("LIVE COVERAGE-GUIDED FAULTLINE UPDATE DEMO")
    print(f"Dataset : {args.dataset}")
    print(f"Project : {args.project}")
    print(f"Variant : {VARIANTS[args.variant]['label']}")
    print(f"Model   : {args.model}")
    print(f"Top-K   : {args.top_k}")
    print(f"Require coverage : {args.require_coverage}")
    print(f"Command : {' '.join(cmd)}")
    print()

    clean_workdir(args.dataset, args.project, args.variant)
    started = time.time()
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"

    with raw_log.open("w", encoding="utf-8", errors="replace") as handle:
        handle.write("$ " + " ".join(cmd) + "\n\n")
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
        line_queue = queue.Queue()

        def enqueue_output(stream):
            for item in stream:
                line_queue.put(item)

        threading.Thread(target=enqueue_output, args=(proc.stdout,), daemon=True).start()
        last_visible = time.time()
        last_evidence_tail = ""
        while True:
            try:
                raw_line = line_queue.get(timeout=1)
            except queue.Empty:
                if proc.poll() is not None and line_queue.empty():
                    break
                if time.time() - last_visible >= 30:
                    log_dir = latest_update_log(args.project, started) or latest_update_log_any(args.project)
                    waiting = (
                        f"[waiting] update workflow is still running ({int(time.time() - started)}s). "
                        "It may be waiting for LLM, Docker, or Maven."
                    )
                    handle.write(waiting + "\n")
                    handle.flush()
                    print(waiting, flush=True)
                    progress = progress_snapshot(log_dir)
                    if progress:
                        handle.write(progress + "\n")
                        handle.flush()
                        print(progress, flush=True)
                    evidence_tail = agent_evidence_tail(log_dir, last_evidence_tail)
                    if evidence_tail:
                        last_evidence_tail = evidence_tail
                        block = "[agent evidence tail]\n" + evidence_tail
                        handle.write(block + "\n")
                        handle.flush()
                        print(block, flush=True)
                    last_visible = time.time()
                continue

            handle.write(raw_line)
            handle.flush()
            if print_live_line(raw_line.rstrip("\n")):
                last_visible = time.time()
        exit_code = proc.wait()

    summarize(raw_log, latest_update_log(args.project, started), args, exit_code)
    return exit_code


def progress_snapshot(log_dir):
    if not log_dir:
        return ""
    log_json = Path(log_dir) / "log.json"
    if not log_json.exists():
        return ""
    try:
        data = json.loads(log_json.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        return ""
    actions = data.get("actions", [])
    results = {}
    for item in data.get("results", []):
        if isinstance(item, dict):
            results.update(item)
    latest = actions[-1] if actions else {}
    llm_calls = sum(1 for action in actions if action.get("type") == "llm_call")
    tool_calls = [action for action in actions if action.get("type") == "tool_call"]
    validations = sum(1 for action in actions if action.get("type") == "coverage_guided_validation")
    stage = current_stage(results)
    latest_bits = []
    if latest:
        latest_bits.append(f"latest={latest.get('type')}")
        if latest.get("tool_name"):
            latest_bits.append(f"tool={latest.get('tool_name')}")
        if latest.get("elapsed_time") is not None:
            latest_bits.append(f"elapsed={latest.get('elapsed_time'):.1f}s")
    return (
        f"[progress] stage={stage}; llm_calls={llm_calls}; tool_calls={len(tool_calls)}; "
        f"validation_runs={validations}; {'; '.join(latest_bits)}"
    )


def current_stage(results):
    if results.get("validation"):
        return "validation"
    if results.get("test_gen"):
        return "validation/repair"
    if results.get("branch_reasoning"):
        return "test generation"
    if results.get("flow_reasoning"):
        return "branch reasoning"
    if results.get("multi_candidate_discovery"):
        return "flow reasoning"
    return "startup"


def agent_evidence_tail(log_dir, previous_tail):
    if not log_dir:
        return ""
    output_path = Path(log_dir) / "output.txt"
    if not output_path.exists():
        return ""
    text = strip_ansi(output_path.read_text(encoding="utf-8", errors="replace"))
    interesting = []
    for raw in text.splitlines():
        item = raw.strip()
        if not item:
            continue
        if item.startswith("{") and '"name"' in item:
            summary = summarize_tool_request(item)
            if summary:
                interesting.append(summary)
            continue
        markers = [
            "FILES READ:",
            "CODE SUMMARY:",
            "COMPLETED:",
            "PENDING:",
            "public static void unpack",
            "public void process",
            "String name = mapper.map",
            "zipEntry.getName",
            "new File(outputDir, name)",
            "FileUtils.copy",
            "<FLOW>",
            "<SEQUENCE>",
            "<CONDITIONS>",
        ]
        if any(marker in item for marker in markers):
            interesting.append(item)
    tail = "\n".join(interesting[-14:])
    if not tail or tail == previous_tail:
        return ""
    return tail


def replay_latest(args):
    log_dir = latest_update_log(args.project)
    if not log_dir:
        raise SystemExit(f"No previous update log found for {args.project}. Run live first.")
    raw_logs = sorted(RAW_DIR.glob(f"*_{safe_name(args.project)}_update.log"), key=lambda item: item.stat().st_mtime)
    raw_log = raw_logs[-1] if raw_logs else None

    title("REPLAY COVERAGE-GUIDED FAULTLINE UPDATE DEMO")
    print(f"Dataset : {args.dataset}")
    print(f"Project : {args.project}")
    print(f"Variant : {VARIANTS[args.variant]['label']}")
    print(f"Log dir : {log_dir.relative_to(ROOT)}")
    if raw_log:
        print(f"Raw log : {raw_log.relative_to(ROOT)}")
    summarize(raw_log, log_dir, args, 0)


def summarize(raw_log, log_dir, args, exit_code):
    raw_text = raw_log.read_text(encoding="utf-8", errors="replace") if raw_log and raw_log.exists() else ""
    clean = strip_ansi(raw_text)

    section("1. Improved workflow")
    print("Coverage-Guided Multi-Candidate FaultLine")
    print("- project indexing")
    print("- multi-candidate source-to-sink discovery")
    print("- static evidence scoring")
    print("- PoV contract injection into reasoning/test generation")
    print("- typed compile/oracle/coverage repair feedback")

    section("2. Candidate discovery and scoring")
    printed = print_current_candidates(args.dataset, args.project, args.variant)
    if not printed:
        for item in clean.splitlines():
            if "Indexed " in item or "Candidate #" in item:
                print(item)
                printed = True
    if not printed:
        print("(candidate discovery lines not found)")

    section("3. Selected PoV contract")
    contract = latest_contract(args.dataset, args.project, args.variant)
    if contract:
        print(f"Contract file: {contract.relative_to(ROOT)}")
        text = contract.read_text(encoding="utf-8", errors="replace")
        for line_text in text.splitlines()[:90]:
            print(line_text)
    else:
        print("(no .faultline_contract.md found)")

    section("4. Build/run/coverage-guided validation")
    markers = [
        "Running command:",
        "Test failed in vulnerable state",
        "Test passed in vulnerable state",
        "Coverage targets:",
        "Coverage-guided target",
        "Coverage target is advisory",
        "Coverage-guided validation passed",
        "Build failed",
    ]
    seen = False
    for item in clean.splitlines():
        if any(marker in item for marker in markers):
            print(item)
            seen = True
    if not seen:
        print("(no validation lines found)")

    section("5. Final structured result")
    print(f"Process exit code: {exit_code}")
    if log_dir and (Path(log_dir) / "log.json").exists():
        data = json.loads((Path(log_dir) / "log.json").read_text(encoding="utf-8", errors="replace"))
        results = {}
        for item in data.get("results", []):
            if isinstance(item, dict):
                results.update(item)
        for key in ["multi_candidate_discovery", "flow_reasoning", "branch_reasoning", "test_gen", "validation"]:
            print(f"- {key}: {results.get(key, 'skipped/unknown')}")
        actions = data.get("actions", [])
        print(f"LLM calls: {sum(1 for action in actions if action.get('type') == 'llm_call')}")
        print(f"Tool calls: {sum(1 for action in actions if action.get('type') == 'tool_call')}")
        print(f"Coverage-guided validation runs: {sum(1 for action in actions if action.get('type') == 'coverage_guided_validation')}")
        print(f"Log JSON: {(Path(log_dir) / 'log.json').relative_to(ROOT)}")
    else:
        print("log.json not found.")


def print_current_candidates(dataset, project, variant):
    candidates_path = latest_candidates(dataset, project, variant)
    if not candidates_path:
        return False
    data = json.loads(candidates_path.read_text(encoding="utf-8", errors="replace"))
    print(f"Candidate file: {candidates_path.relative_to(ROOT)}")
    print(
        f"Indexed {data.get('methods_indexed', '?')} callable methods and "
        f"{data.get('sinks_indexed', '?')} sink-like lines; selected "
        f"{len(data.get('candidates', []))} candidate(s)."
    )
    patch_ranges = data.get("patch_ranges") or {}
    if patch_ranges:
        print("Patch hunk ranges used for scoring:")
        for file_name, ranges in patch_ranges.items():
            compact = ", ".join(f"{start}-{end}" for start, end in ranges[:4])
            if len(ranges) > 4:
                compact += ", ..."
            print(f"- {file_name}: {compact}")
    for candidate in data.get("candidates", [])[:8]:
        source = candidate.get("source", {})
        sink = candidate.get("sink", {})
        print(
            f"Candidate #{candidate.get('rank')}: score={candidate.get('score')}, "
            f"source={source.get('class_name')}.{source.get('name')}, "
            f"sink={sink.get('class_name')}.{sink.get('method_name')}:"
            f"{sink.get('line')}"
        )
        print(f"  source API : {source.get('signature')}")
        print(f"  sink code  : {sink.get('code')}")
        evidence = candidate.get("evidence") or []
        if evidence:
            print(f"  evidence   : {'; '.join(evidence[:5])}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Run/replay one Coverage-Guided Multi-Candidate FaultLine case.")
    parser.add_argument("--dataset", default="demo-java")
    parser.add_argument("--project", default="demo-path-traversal")
    parser.add_argument("--variant", choices=sorted(VARIANTS), default="full")
    parser.add_argument("--model", default="demo-replay")
    parser.add_argument("--budget", type=float, default=2.0)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--top-k", dest="top_k", type=int, default=3)
    parser.add_argument("--use-patch", action="store_true")
    parser.add_argument("--require-coverage", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--replay-latest", action="store_true")
    args = parser.parse_args()

    os.chdir(ROOT)
    if args.replay_latest:
        replay_latest(args)
        return
    raise SystemExit(run_live(args))


if __name__ == "__main__":
    main()
