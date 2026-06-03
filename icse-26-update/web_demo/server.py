import csv
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import uuid
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"

VARIANTS = {
    "full": {
        "label": "Update Full",
        "description": "Multi-candidate discovery + flow + branch + test generation.",
    },
    "no-flow": {
        "label": "No Flow",
        "description": "Use multi-candidate contract, skip flow reasoning.",
    },
    "no-branch": {
        "label": "No Branch",
        "description": "Use multi-candidate contract, skip branch reasoning.",
    },
    "no-flow-no-branch": {
        "label": "Contract Only",
        "description": "Use multi-candidate contract directly for test generation.",
    },
}

ACTIONS = {
    "replay-agent": "Replay latest update log",
    "live-agent": "Run update workflow",
    "coverage-replay": "Replay paper coverage trace",
}

SECRET_PATTERNS = [
    re.compile(r"(OPENAI_API_KEY|ANTHROPIC_API_KEY|GOOGLE_API_KEY)\s*=\s*[^\s]+", re.I),
    re.compile(r"(sk-[A-Za-z0-9_\-]{20,})"),
    re.compile(r"(fe_[A-Za-z0-9_\-.]{20,})"),
]
ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")


def redact(text):
    output = ANSI_PATTERN.sub("", text or "")
    for pattern in SECRET_PATTERNS:
        output = pattern.sub(lambda match: match.group(1).split("=")[0] + "=<redacted>" if "=" in match.group(0) else "<redacted>", output)
    return output


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8", errors="replace") as handle:
        return list(csv.DictReader(handle))


def read_json(path):
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def advisory_summary(dataset, project):
    if dataset == "demo-java":
        path = ROOT / "data" / "demo-java" / "advisory" / f"{project}.json"
    elif dataset == "cwe-bench-java":
        path = ROOT / "data" / "cwe-bench-java" / "advisory" / f"{project}.json"
    else:
        info = read_json(ROOT / "data" / "primevul" / "processed_info.json").get(project, {})
        return {
            "cwe": ", ".join(info.get("cwe_ids", [])),
            "summary": info.get("cve_desc", ""),
        }

    data = read_json(path)
    database = data.get("database_specific", {})
    return {
        "cwe": ", ".join(database.get("cwe_ids", [])),
        "summary": data.get("summary") or data.get("details", ""),
    }


def project_source_exists(dataset, project):
    if dataset == "demo-java":
        return (ROOT / "data" / "demo-java" / "projects" / project).exists()
    return (ROOT / "data" / dataset / "project-sources" / project).exists()


def patch_exists(dataset, project):
    if dataset == "demo-java":
        return True
    folder = "faultline_java" if dataset == "cwe-bench-java" else "faultline_primevul"
    return (ROOT / "results" / folder / f"{project}.patch").exists()


def update_workdir_suffix(variant):
    suffix = "_update"
    if variant in {"no-flow", "no-flow-no-branch"}:
        suffix += "_no_flow"
    if variant in {"no-branch", "no-flow-no-branch"}:
        suffix += "_no_branch"
    return suffix


def update_project_workdir(dataset, project, variant="full"):
    if dataset == "demo-java":
        return ROOT / "data" / "demo-java" / "workdir" / "project-sources" / project
    return ROOT / "data" / dataset / f"workdir{update_workdir_suffix(variant)}" / "project-sources" / project


def latest_contract_path(dataset, project, variant="full"):
    candidates = [
        update_project_workdir(dataset, project, variant) / ".faultline_contract.md",
    ]
    if dataset != "demo-java":
        for name in [
            "workdir_update",
            "workdir_update_no_flow",
            "workdir_update_no_branch",
            "workdir_update_no_flow_no_branch",
        ]:
            candidates.append(ROOT / "data" / dataset / name / "project-sources" / project / ".faultline_contract.md")
    else:
        candidates.append(ROOT / "data" / "demo-java" / "workdir" / "project-sources" / project / ".faultline_contract.md")
    candidates = [item for item in candidates if item.exists()]
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def latest_candidates_path(dataset, project, variant="full"):
    contract = latest_contract_path(dataset, project, variant)
    if not contract:
        return None
    path = contract.with_name(".faultline_candidates.json")
    return path if path.exists() else None


def status_lookup():
    lookup = {}
    for row in read_csv(ROOT / "reports" / "paper100" / "paper100_results.csv"):
        lookup[(row.get("dataset"), row.get("project"))] = {
            "status": row.get("status", ""),
            "reached_vuln_method": row.get("reached_vuln_method", ""),
            "message": row.get("message", ""),
        }
    for row in read_csv(ROOT / "reports" / "paper_full_windows.csv"):
        lookup.setdefault((row.get("dataset"), row.get("project")), {
            "status": row.get("status", ""),
            "reached_vuln_method": row.get("reached_vuln_method", ""),
            "message": row.get("message", ""),
        })
    return lookup


def list_cases():
    statuses = status_lookup()
    cases = []

    for path in sorted((ROOT / "data" / "demo-java" / "advisory").glob("*.json")):
        project = path.stem
        info = advisory_summary("demo-java", project)
        cases.append({
            "dataset": "demo-java",
            "project": project,
            "label": f"demo-java / {project}",
            "cwe": info["cwe"],
            "summary": info["summary"],
            "source_exists": project_source_exists("demo-java", project),
            "patch_exists": True,
            "status": "demo",
            "reached_vuln_method": "",
        })

    dataset_specs = [
        ("cwe-bench-java", ROOT / "results" / "faultline_java"),
        ("primevul", ROOT / "results" / "faultline_primevul"),
    ]
    for dataset, patch_dir in dataset_specs:
        for patch in sorted(patch_dir.glob("*.patch")):
            project = patch.stem
            info = advisory_summary(dataset, project)
            status = statuses.get((dataset, project), {})
            cases.append({
                "dataset": dataset,
                "project": project,
                "label": f"{dataset} / {project}",
                "cwe": info["cwe"],
                "summary": info["summary"],
                "source_exists": project_source_exists(dataset, project),
                "patch_exists": patch_exists(dataset, project),
                "status": status.get("status", ""),
                "reached_vuln_method": status.get("reached_vuln_method", ""),
            })
    return cases


def report_summary():
    paper_rows = read_csv(ROOT / "reports" / "paper100" / "paper100_results.csv")
    counts = {}
    for row in paper_rows:
        key = row.get("status") or "unknown"
        counts[key] = counts.get(key, 0) + 1

    ablation = read_csv(ROOT / "experiments" / "ablation" / "results" / "ablation_aggregate.csv")
    return {
        "paper100": {
            "rows": len(paper_rows),
            "counts": counts,
        },
        "ablation": ablation,
    }


class Job:
    def __init__(self, command, cwd, payload=None):
        self.id = uuid.uuid4().hex[:12]
        self.command = command
        self.cwd = cwd
        self.payload = payload or {}
        self.created = time.time()
        self.finished = None
        self.exit_code = None
        self.lines = []
        self.events = queue.Queue()
        self.process = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def publish(self, event, data):
        payload = {
            "event": event,
            "data": data,
            "time": time.time(),
        }
        self.events.put(payload)

    def _run(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"
        command_text = " ".join(self.command)
        self.publish("line", f"$ {command_text}")
        try:
            self.process = subprocess.Popen(
                self.command,
                cwd=self.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
            )
            assert self.process.stdout is not None
            for line in self.process.stdout:
                clean = redact(line.rstrip("\n"))
                self.lines.append(clean)
                self.publish("line", clean)
            self.exit_code = self.process.wait()
            self.finished = time.time()
            self.publish("done", {"exit_code": self.exit_code})
        except Exception as exc:
            self.exit_code = 1
            self.finished = time.time()
            self.publish("line", f"[web-demo-error] {exc}")
            self.publish("done", {"exit_code": self.exit_code})

    def stop(self):
        if self.process and self.process.poll() is None:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self.process.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                self.process.terminate()


JOBS = {}
JOBS_LOCK = threading.Lock()


def stop_conflicting_jobs(payload):
    action = payload.get("action", "replay-agent")
    if action != "live-agent":
        return []
    dataset = payload.get("dataset", "demo-java")
    project = payload.get("project", "demo-path-traversal")
    stopped = []
    with JOBS_LOCK:
        jobs = list(JOBS.values())
    for job in jobs:
        if job.finished is not None:
            continue
        if job.payload.get("dataset") != dataset or job.payload.get("project") != project:
            continue
        job.publish("line", "[web-demo] A newer live run for this case was started; stopping this older job.")
        job.stop()
        stopped.append(job.id)
    return stopped


def validate_case(dataset, project):
    for case in list_cases():
        if case["dataset"] == dataset and case["project"] == project:
            return case
    raise ValueError(f"Unknown case: {dataset} / {project}")


def build_command(payload):
    variant = payload.get("variant", "full")
    action = payload.get("action", "replay-agent")
    dataset = payload.get("dataset", "demo-java")
    project = payload.get("project", "demo-path-traversal")
    model = payload.get("model", "demo-replay").strip() or "demo-replay"
    budget = str(payload.get("budget", 2))
    timeout = str(payload.get("timeout", 900))
    top_k = str(payload.get("top_k", 3))

    if variant not in VARIANTS:
        raise ValueError(f"Unknown variant: {variant}")
    if action not in ACTIONS:
        raise ValueError(f"Unknown action: {action}")
    case = validate_case(dataset, project)

    if action == "live-agent" and model == "demo-replay" and dataset != "demo-java":
        raise ValueError(
            "demo-replay is only valid for the bundled demo-java case. "
            "For benchmark cases, use Replay log / Coverage trace, or choose a real API model such as freemodel-openai or gpt4o."
        )
    if action == "live-agent" and not case.get("source_exists"):
        raise ValueError(
            "This case does not have project source code in data/<dataset>/project-sources, "
            "so Run live cannot build/run it. Use a case with source: yes."
        )

    if action == "coverage-replay":
        if dataset not in {"cwe-bench-java", "primevul"}:
            raise ValueError("Coverage replay is available for benchmark cases, not demo-java.")
        return [
            sys.executable,
            "scripts/replay_evaluation_trace.py",
            "--dataset",
            dataset,
            "--project",
            project,
            "--mode",
            "replay",
            "--speed",
            "0.05",
        ]

    command = [
        sys.executable,
        "-u",
        "scripts/run_update_case_detailed.py",
        "--dataset",
        dataset,
        "--project",
        project,
        "--variant",
        variant,
        "--model",
        model,
        "--budget",
        budget,
        "--timeout",
        timeout,
        "--top-k",
        top_k,
    ]
    if payload.get("use_patch"):
        command.append("--use-patch")
    if payload.get("require_coverage"):
        command.append("--require-coverage")
    if action == "replay-agent":
        command.append("--replay-latest")
    return command


class WebDemoHandler(SimpleHTTPRequestHandler):
    server_version = "FaultLineWebDemo/1.0"

    def translate_path(self, path):
        parsed = urlparse(path)
        clean = parsed.path
        if clean == "/":
            clean = "/index.html"
        return str(STATIC_DIR / clean.lstrip("/"))

    def log_message(self, fmt, *args):
        print(f"[web-demo] {self.address_string()} - {fmt % args}")

    def send_json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        return json.loads(raw or "{}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/cases":
            self.send_json({"cases": list_cases(), "variants": VARIANTS, "actions": ACTIONS})
            return
        if parsed.path == "/api/summary":
            self.send_json(report_summary())
            return
        if parsed.path == "/api/evidence":
            query = parse_qs(parsed.query)
            path = ROOT / "reports" / "visuals" / "source_to_sink_evidence.md"
            text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
            self.send_json({"path": str(path.relative_to(ROOT)), "markdown": text, "project": query.get("project", [""])[0]})
            return
        if parsed.path == "/api/contract":
            query = parse_qs(parsed.query)
            dataset = query.get("dataset", ["demo-java"])[0]
            project = query.get("project", ["demo-path-traversal"])[0]
            variant = query.get("variant", ["full"])[0]
            contract = latest_contract_path(dataset, project, variant)
            candidates = latest_candidates_path(dataset, project, variant)
            candidate_data = {}
            if candidates:
                candidate_data = read_json(candidates)
            self.send_json({
                "dataset": dataset,
                "project": project,
                "variant": variant,
                "contract_path": str(contract.relative_to(ROOT)) if contract else "",
                "contract_markdown": contract.read_text(encoding="utf-8", errors="replace") if contract else "",
                "candidates_path": str(candidates.relative_to(ROOT)) if candidates else "",
                "candidates": candidate_data,
            })
            return
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{12})", parsed.path)
        if match:
            job = JOBS.get(match.group(1))
            if not job:
                self.send_json({"error": "job not found"}, HTTPStatus.NOT_FOUND)
                return
            self.send_json({
                "id": job.id,
                "command": job.command,
                "exit_code": job.exit_code,
                "finished": job.finished,
                "line_count": len(job.lines),
            })
            return
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{12})/events", parsed.path)
        if match:
            self.stream_events(match.group(1))
            return
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/run":
            try:
                payload = self.read_body()
                stopped = stop_conflicting_jobs(payload)
                command = build_command(payload)
                job = Job(command, ROOT, payload)
                with JOBS_LOCK:
                    JOBS[job.id] = job
                job.start()
                self.send_json({"job_id": job.id, "command": command, "stopped_jobs": stopped})
            except Exception as exc:
                self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{12})/stop", parsed.path)
        if match:
            job = JOBS.get(match.group(1))
            if not job:
                self.send_json({"error": "job not found"}, HTTPStatus.NOT_FOUND)
                return
            job.stop()
            self.send_json({"ok": True})
            return
        self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def stream_events(self, job_id):
        job = JOBS.get(job_id)
        if not job:
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        def send(event, data):
            payload = json.dumps(data, ensure_ascii=False)
            self.wfile.write(f"event: {event}\n".encode("utf-8"))
            self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
            self.wfile.flush()

        try:
            for line in job.lines:
                send("line", line)
            while True:
                if job.finished is not None and job.events.empty():
                    send("done", {"exit_code": job.exit_code})
                    break
                try:
                    item = job.events.get(timeout=0.5)
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    continue
                send(item["event"], item["data"])
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return


def main():
    port = int(os.environ.get("FAULTLINE_WEB_PORT", "8766"))
    host = os.environ.get("FAULTLINE_WEB_HOST", "127.0.0.1")
    os.chdir(ROOT)
    server = ThreadingHTTPServer((host, port), WebDemoHandler)
    print(f"FaultLine update web demo running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web demo.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
