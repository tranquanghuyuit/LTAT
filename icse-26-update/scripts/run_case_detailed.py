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
MANIFEST = ROOT / "experiments" / "ablation" / "results" / "ablation_manifest.jsonl"
RAW_DIR = ROOT / "experiments" / "ablation" / "results" / "raw"

VARIANTS = {
    "full": {
        "label": "Full FaultLine",
        "flags": [],
        "flow": True,
        "branch": True,
    },
    "no-flow": {
        "label": "No Flow",
        "flags": ["--no_flow"],
        "flow": False,
        "branch": True,
    },
    "no-branch": {
        "label": "No Branch",
        "flags": ["--no_branch"],
        "flow": True,
        "branch": False,
    },
    "no-flow-no-branch": {
        "label": "No Flow + No Branch",
        "flags": ["--no_flow", "--no_branch"],
        "flow": False,
        "branch": False,
    },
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
    flags = VARIANTS[variant]["flags"]
    suffix = ""
    if "--no_flow" in flags:
        suffix += "_no_flow"
    if "--no_branch" in flags:
        suffix += "_no_branch"
    return suffix


def project_workdir(dataset, project, variant):
    if dataset == "demo-java":
        return ROOT / "data" / "demo-java" / "workdir" / "project-sources" / project
    return ROOT / "data" / dataset / f"workdir{workdir_suffix(variant)}" / "project-sources" / project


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
    shutil.rmtree(resolved, onerror=lambda func, target, exc_info: (os.chmod(target, 0o700), func(target)))


def build_command(args):
    cmd = [
        sys.executable,
        "-u",
        "main.py",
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
        "--verbose",
    ]
    if args.use_patch:
        cmd.append("--use_patch")
    cmd.extend(VARIANTS[args.variant]["flags"])
    return cmd


def latest_log_dir(project, after_ts):
    candidates = []
    for path in (ROOT / "logs").glob(f"{project}_*"):
        if (path / "log.json").exists() and path.stat().st_mtime >= after_ts - 5:
            candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def run_live(args):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{args.variant}_{safe_name(args.project)}_detailed"
    raw_log = RAW_DIR / f"{run_id}.log"
    cmd = build_command(args)

    title("LIVE FAULTLINE CASE DEMO")
    print(f"Dataset : {args.dataset}")
    print(f"Project : {args.project}")
    print(f"Variant : {VARIANTS[args.variant]['label']}")
    print(f"Model   : {args.model}")
    print(f"Command : {' '.join(cmd)}")
    print()

    clean_workdir(args.dataset, args.project, args.variant)
    started = time.time()
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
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
        line_queue = queue.Queue()

        def enqueue_output(stream):
            for item in stream:
                line_queue.put(item)

        reader = threading.Thread(target=enqueue_output, args=(proc.stdout,), daemon=True)
        reader.start()

        last_visible_output = time.time()
        while True:
            try:
                raw_line = line_queue.get(timeout=1)
            except queue.Empty:
                if proc.poll() is not None and line_queue.empty():
                    break
                if time.time() - last_visible_output >= 30:
                    elapsed = int(time.time() - started)
                    waiting = (
                        f"[waiting] child process is still running ({elapsed}s). "
                        "It may be waiting for an LLM response, tool execution, or Docker."
                    )
                    f.write(waiting + "\n")
                    f.flush()
                    print(waiting, flush=True)
                    last_visible_output = time.time()
                continue

            f.write(raw_line)
            f.flush()
            if print_live_line(raw_line.rstrip("\n")):
                last_visible_output = time.time()
        exit_code = proc.wait()

    log_dir = latest_log_dir(args.project, started)
    summarize(raw_log, log_dir, args, exit_code)
    return exit_code


def print_live_line(raw_line):
    clean = strip_ansi(raw_line)
    if not clean.strip():
        return False
    tool_summary = summarize_tool_request(clean)
    if tool_summary:
        print(tool_summary)
        return True
    markers = [
        "Running flow reasoning module",
        "Running branch reasoning module",
        "Running test generation module",
        "Flow reasoning module completed",
        "Branch reasoning module completed",
        "Test generation completed",
        "Validating test case",
        "Docker image built successfully",
        "Giving feedback to test generation module",
        "Repair completed",
        "Validation passed",
        "Validation incorrect",
        "Flow reasoning is disabled",
        "Branch reasoning is disabled",
        "Tool invocation detected",
        "Tool invocation failed",
        "Condensing conversation",
        "Current conversation length",
        "New conversation length",
        "Retained first",
        "Exceeded budget",
        "Exceeded timeout",
        "Failed to",
        "Running command:",
        "Test failed in vulnerable state",
        "Test passed in vulnerable state",
        "Test reached the vulnerable method",
        "Test did not reach the vulnerable method",
        "Test passed in fixed state",
        "Test failed in fixed state",
        "Build failed",
        "<FLOW>",
        "<SEQUENCE>",
        "<CONDITIONS>",
        "<DONE>",
    ]
    if any(marker in clean for marker in markers):
        print(clean)
        return True
    return False


def summarize_tool_request(clean):
    if "{" not in clean or '"name"' not in clean:
        return ""
    decoder = json.JSONDecoder()
    index = 0
    tool_names = {"find", "grep", "read", "write", "run", "listdir", "mkdir"}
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
            for key in ["query", "path", "file", "dir", "command", "start_line", "end_line"]:
                if key not in parsed or key == "content":
                    continue
                value = str(parsed[key]).replace("\n", "\\n")
                if len(value) > 140:
                    value = value[:137] + "..."
                details.append(f"{key}={value}")
            detail_text = " ".join(details)
            return f"[LLM tool request] {name}" + (f" {detail_text}" if detail_text else "")
        index = start + max(end, 1)
    return ""


def read_manifest():
    if not MANIFEST.exists():
        return []
    rows = []
    for line_text in MANIFEST.read_text(encoding="utf-8", errors="replace").splitlines():
        if line_text.strip():
            rows.append(json.loads(line_text))
    return rows


def latest_manifest_record(dataset, project, variant):
    matches = [
        row for row in read_manifest()
        if row.get("dataset") == dataset and row.get("project") == project and row.get("variant") == variant
    ]
    if not matches:
        return None
    return max(matches, key=lambda row: row.get("ended", ""))


def replay_latest(args):
    record = latest_manifest_record(args.dataset, args.project, args.variant)
    if not record:
        raise SystemExit(
            f"No prior ablation run found for {args.dataset}/{args.project}/{args.variant}. "
            "Run without --replay-latest first."
        )
    raw_log = ROOT / record.get("raw_log", "")
    log_dir = ROOT / record.get("log_dir", "") if record.get("log_dir") else None
    title("REPLAY FAULTLINE CASE DEMO")
    print(f"Dataset : {args.dataset}")
    print(f"Project : {args.project}")
    print(f"Variant : {VARIANTS[args.variant]['label']}")
    print(f"Raw log : {raw_log.relative_to(ROOT) if raw_log.exists() else raw_log}")
    if log_dir:
        print(f"Log dir : {log_dir.relative_to(ROOT)}")
    summarize(raw_log, log_dir, args, int(record.get("exit_code", 0) or 0))


def extract_last_tag(text, tag):
    matches = re.findall(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, flags=re.DOTALL)
    cleaned = []
    for item in matches:
        value = strip_ansi(item).strip()
        if not value:
            continue
        if value.lower() in {"and", "or"}:
            continue
        cleaned.append(value)
    matches = cleaned
    if not matches:
        return ""
    return matches[-1]


def print_block(text, max_lines=70):
    text = strip_ansi(text).strip()
    if not text:
        print("(none)")
        return
    lines_out = text.splitlines()
    for item in lines_out[:max_lines]:
        print(item)
    if len(lines_out) > max_lines:
        print(f"... ({len(lines_out) - max_lines} more line(s) omitted)")


def extract_field(block, field):
    match = re.search(rf'"{re.escape(field)}"\s*:\s*"([^"]*)"', block, flags=re.DOTALL)
    if not match:
        return ""
    return match.group(1).replace("\\n", " ").strip()


def extract_program_points(flow):
    points = []
    for block in re.findall(r"\{(.*?)\}", flow or "", flags=re.DOTALL):
        role = extract_field(block, "role")
        if not role:
            continue
        points.append({
            "role": role,
            "code": extract_field(block, "code"),
            "variable": extract_field(block, "variable"),
            "file": extract_field(block, "file"),
            "remarks": extract_field(block, "remarks"),
        })
    return points


def print_input_plan(flow, conditions):
    points = extract_program_points(flow)
    source = next((point for point in points if point["role"].lower() == "source"), None)
    sink = next((point for point in reversed(points) if point["role"].lower() == "sink"), None)
    intermediates = [point for point in points if point["role"].lower() == "intermediate"]

    if source:
        print("Source / entry point:")
        print(f"- code     : {source['code'] or '(unknown)'}")
        print(f"- variable : {source['variable'] or '(unknown)'}")
        print(f"- file     : {source['file'] or '(unknown)'}")
    else:
        print("Source / entry point: not available from FLOW.")

    if intermediates:
        print("Data propagation:")
        for point in intermediates[:5]:
            print(f"- {point['variable'] or '(variable unknown)'} via `{point['code'] or '(code unknown)'}`")

    if sink:
        print("Sink / vulnerable operation:")
        print(f"- code     : {sink['code'] or '(unknown)'}")
        print(f"- variable : {sink['variable'] or '(unknown)'}")
        print(f"- file     : {sink['file'] or '(unknown)'}")
    else:
        print("Sink / vulnerable operation: not available from FLOW.")

    if conditions.strip():
        print("Input must satisfy:")
        for line_text in conditions.splitlines():
            stripped = line_text.strip()
            if stripped:
                print(f"- {stripped.lstrip('-* ')}")
    else:
        print("Input constraints: not available.")


def summarize(raw_log, log_dir, args, exit_code):
    raw_text = raw_log.read_text(encoding="utf-8", errors="replace") if raw_log and raw_log.exists() else ""
    clean = strip_ansi(raw_text)

    section("1. Variant and expected intermediate outputs")
    variant = VARIANTS[args.variant]
    print(f"Variant: {variant['label']}")
    print(f"Flow reasoning expected   : {'yes' if variant['flow'] else 'disabled'}")
    print(f"Branch reasoning expected : {'yes' if variant['branch'] else 'disabled'}")

    section("2. LLM intermediate output: source-to-sink FLOW")
    flow = extract_last_tag(clean, "FLOW")
    print_block(flow if flow else "Flow reasoning disabled or no <FLOW> found.")

    section("3. LLM intermediate output: branch sequence")
    sequence = extract_last_tag(clean, "SEQUENCE")
    print_block(sequence if sequence else "Branch reasoning disabled or no branch sequence found.")

    section("4. LLM inferred input/method-call constraints")
    conditions = extract_last_tag(clean, "CONDITIONS")
    print_block(conditions if conditions else "Branch reasoning disabled or no <CONDITIONS> found.")

    section("5. Concrete source-to-sink input plan")
    print_input_plan(flow, conditions)

    section("6. Generated test: concrete input/API/oracle hints")
    print_generated_test_hints(project_workdir(args.dataset, args.project, args.variant), clean)

    section("7. Build/run/coverage validation trace")
    validation_markers = [
        "Running command:",
        "Test failed in vulnerable state",
        "Test passed in vulnerable state",
        "Test reached the vulnerable method",
        "Test did not reach the vulnerable method",
        "Test passed in fixed state",
        "Test failed in fixed state",
        "Validation passed",
        "Validation incorrect",
        "Build failed",
    ]
    seen = False
    coverage_seen = False
    for item in clean.splitlines():
        if any(marker in item for marker in validation_markers):
            print(item)
            seen = True
        if "METHODS_TO_INSTRUMENT" in item or "Test reached the vulnerable method" in item:
            coverage_seen = True
    if not seen:
        print("(no validation trace found in raw log)")
    if coverage_seen:
        print("Runtime coverage evidence: present in the trace above.")
    else:
        print(
            "Runtime coverage evidence: not printed by this main.py validation run. "
            "Use evaluate.py or scripts/replay_evaluation_trace.py for paper-style METHODS_TO_INSTRUMENT coverage."
        )

    section("8. Final structured result")
    print(f"Process exit code: {exit_code}")
    if log_dir and (Path(log_dir) / "log.json").exists():
        data = json.loads((Path(log_dir) / "log.json").read_text(encoding="utf-8", errors="replace"))
        results = {}
        for item in data.get("results", []):
            if isinstance(item, dict):
                results.update(item)
        print("Stage results:")
        for key in ["flow_reasoning", "branch_reasoning", "test_gen", "validation"]:
            print(f"- {key}: {results.get(key, 'skipped/unknown')}")
        actions = data.get("actions", [])
        print(f"LLM calls: {sum(1 for action in actions if action.get('type') == 'llm_call')}")
        print(f"Tool calls: {sum(1 for action in actions if action.get('type') == 'tool_call')}")
        print(f"Validation runs: {sum(1 for action in actions if action.get('type') == 'validation')}")
        print(f"Log JSON: {(Path(log_dir) / 'log.json').relative_to(ROOT)}")
    else:
        print("log.json not found.")

    section("9. Demo conclusion")
    print("Use this terminal output to show the paper-style evidence layers:")
    print("- intermediate reasoning: FLOW / SEQUENCE / CONDITIONS")
    print("- generated PoV details: concrete payload, public API, security oracle")
    print("- real execution: Docker build/run on the actual project")
    if "METHODS_TO_INSTRUMENT" in clean or "Test reached the vulnerable method" in clean:
        print("- coverage: METHODS_TO_INSTRUMENT / reached vulnerable method shown above")
    else:
        print("- coverage: use evaluate.py/replay_evaluation_trace.py for paper-style method instrumentation")
    print("- repair/validation result: final stage status above")


def extract_written_test_candidates(clean):
    candidates = []
    for payload_text in re.findall(r"<TOOL>\s*(.*?)\s*</TOOL>", clean or "", flags=re.DOTALL):
        try:
            payload = json.loads(payload_text)
        except json.JSONDecodeError:
            continue
        if payload.get("name") != "write" or "content" not in payload:
            continue
        path = Path(payload.get("file", "generated-from-log"))
        content = payload.get("content", "")
        if str(path).replace("\\", "/") in {"/path/to/file", "path/to/file"}:
            continue
        if content.strip() in {"<contents to write>", ""}:
            continue
        score = score_test_file(path, content) + 5
        if score >= 7:
            candidates.append((score, path, content, "tool-write-log"))
    return candidates


def print_generated_test_hints(workdir, clean=""):
    seen_paths = set()
    search_roots = []
    src_test = workdir / "src" / "test"
    if src_test.exists():
        search_roots.append(src_test)
    search_roots.append(workdir)

    candidates = []
    if workdir.exists():
        for root in search_roots:
            for pattern in ["*Test*.java", "*PoV*.java", "*.java", "*.py", "*.c", "*.cpp", "*.cc", "*.h"]:
                for path in root.rglob(pattern):
                    if path in seen_paths or path.is_dir():
                        continue
                    seen_paths.add(path)
                    try:
                        text = path.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue
                    score = score_test_file(path, text)
                    if score:
                        candidates.append((score, path, text, "workdir"))
    else:
        print(f"Workdir not found: {workdir}")

    candidates.extend(extract_written_test_candidates(clean))
    if any(item[3] == "tool-write-log" for item in candidates):
        candidates = [
            item for item in candidates
            if item[3] == "tool-write-log" or "src/test" in str(item[1]).replace("\\", "/")
        ]
    candidates.sort(key=lambda item: (-item[0], str(item[1])))
    if not candidates:
        print("No generated test hints found.")
        return

    printed = set()
    for _, path, text, source in candidates:
        key = (str(path), text[:120])
        if key in printed:
            continue
        printed.add(key)
        print_test_detail(path, text, source)
        if len(printed) >= 3:
            break


def score_test_file(path, text):
    lower_path = str(path).lower()
    score = 0
    if "test" in lower_path or "pov" in lower_path:
        score += 2
    markers = [
        "../", "..\\", "VULNERABILITY", "canary", "outside", "PoV",
        "ZipUtil.unpack", "unArchiver.extract", "readFile(", "setDestDirectory",
        "assert", "fail(", "throw new", "System.exit", "Runtime.getRuntime",
        "<script", "${", "#{", "calc", "/bin/sh", "cmd.exe",
    ]
    for marker in markers:
        if marker in text:
            score += 1
    return score


def java_string_literals(text):
    literals = []
    for match in re.finditer(r'"((?:\\.|[^"\\])*)"', text, flags=re.DOTALL):
        literal = match.group(1)
        literal = literal.encode("utf-8", errors="replace").decode("unicode_escape", errors="replace")
        if len(literal.strip()) >= 2:
            literals.append(literal)
    return literals


def interesting_literals(text):
    suspicious = []
    markers = [
        "../", "..\\", "VULNERABILITY", "FAULTLINE", "canary", "secret", "outside",
        "<script", "${", "#{", "T(", "Runtime", "/bin/sh", "cmd.exe", "calc",
        "file:", "http://", "https://", "%2e", "\\u002e",
    ]
    for literal in java_string_literals(text):
        if any(marker.lower() in literal.lower() for marker in markers):
            suspicious.append(literal)
    deduped = []
    for literal in suspicious:
        if literal not in deduped:
            deduped.append(literal)
    return deduped[:12]


def print_matching_lines(lines, title, predicates, max_items=18):
    matches = []
    for index, content in enumerate(lines, start=1):
        stripped = content.strip()
        if not stripped:
            continue
        if any(predicate(stripped) for predicate in predicates):
            matches.append((index, stripped))
    if not matches:
        return
    print(f"{title}:")
    for index, content in matches[:max_items]:
        print(f"- L{index}: {content}")
    if len(matches) > max_items:
        print(f"- ... {len(matches) - max_items} more line(s)")


def display_path(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def print_test_detail(path, text, source):
    print(f"Test file: {display_path(path)} ({source})")

    payloads = interesting_literals(text)
    if payloads:
        print("Concrete input / payload literals:")
        for payload in payloads:
            print(f"- {payload}")
    else:
        print("Concrete input / payload literals: no suspicious literal detected.")

    lines = text.splitlines()
    api_markers = [
        "ZipUtil.", ".unpack(", ".extract(", "readFile(", "setSourceFile(",
        "setDestDirectory(", "parse(", "validate(", "execute(", "render(",
        "fromString(", "process(",
    ]
    oracle_markers = [
        "assert", "fail(", "throw new", "System.exit", "ExpectedException",
        "assertThrows", "SecurityException", "VULNERABILITY", "DETECTED",
    ]
    setup_markers = [
        "createTemp", "Files.write", "ZipEntry", "putNextEntry", "canary",
        "secret", "outside", "mkdir", "createDirectory",
    ]

    print_matching_lines(
        lines,
        "Setup / malicious input construction",
        [lambda line: any(marker in line for marker in setup_markers)],
    )
    print_matching_lines(
        lines,
        "Project API call / source invocation",
        [lambda line: any(marker in line for marker in api_markers)],
    )
    print_matching_lines(
        lines,
        "Oracle / expected failure condition",
        [lambda line: any(marker in line for marker in oracle_markers)],
    )
    print()


def main():
    parser = argparse.ArgumentParser(description="Run or replay one FaultLine case with detailed terminal evidence.")
    parser.add_argument("--dataset", default="demo-java")
    parser.add_argument("--project", default="demo-path-traversal")
    parser.add_argument("--variant", choices=sorted(VARIANTS), default="full")
    parser.add_argument("--model", default="demo-replay")
    parser.add_argument("--budget", type=float, default=2.0)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--use-patch", action="store_true")
    parser.add_argument("--replay-latest", action="store_true", help="Do not run; replay and summarize the latest ablation raw log for this case.")
    args = parser.parse_args()

    os.chdir(ROOT)
    if args.replay_latest:
        replay_latest(args)
        return
    raise SystemExit(run_live(args))


if __name__ == "__main__":
    main()
