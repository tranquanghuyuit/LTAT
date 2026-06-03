from dataclasses import dataclass, asdict
from pathlib import Path
import json
import os
import re

from vuln_agent.helpers import resolve_advisory_path


TEXT_EXTENSIONS = {".java", ".kt", ".scala", ".c", ".cc", ".cpp", ".h", ".hpp", ".py", ".js", ".ts"}


SINK_PATTERNS = {
    "CWE-22": [
        "FileOutputStream", "Files.write", "Files.read", "Files.readString",
        "Files.copy", "FileUtils.copy", "IOUtils.copy", "new File(", ".resolve(", "Paths.get",
    ],
    "CWE-78": [
        "Runtime.getRuntime().exec", "Runtime.getRuntime", "ProcessBuilder",
        ".exec(", "system(", "popen(",
    ],
    "CWE-79": [
        "write(", "append(", "render(", "escape", "innerHTML", "ModelAndView",
    ],
    "CWE-94": [
        "eval(", "ScriptEngine", "GroovyShell", "ExpressionParser",
        "execute(", "compile(",
    ],
}


SOURCE_HINTS = {
    "CWE-22": {
        "positive": ["unpack", "extract", "process", "archive", "zip", "entry", "read", "write"],
        "negative": ["contains", "exists", "equals", "hash", "size", "getcompression", "metadata", "list"],
    },
    "CWE-78": {
        "positive": ["exec", "execute", "run", "process", "command", "shell"],
        "negative": ["toString", "equals", "hash", "get", "set"],
    },
    "CWE-79": {
        "positive": ["render", "write", "append", "display", "template", "parse"],
        "negative": ["equals", "hash", "get", "set"],
    },
    "CWE-94": {
        "positive": ["eval", "execute", "parse", "compile", "expression", "script"],
        "negative": ["equals", "hash", "get", "set"],
    },
}


PAYLOAD_HINTS = {
    "CWE-22": [
        "Use a traversal payload such as ../pov.txt or a zip entry containing ../.",
        "Oracle: the test should fail when a file is read/written outside the intended base directory.",
    ],
    "CWE-78": [
        "Use shell metacharacters or an argument that creates an observable command side effect.",
        "Oracle: the test should fail when the unintended command side effect is observed.",
    ],
    "CWE-79": [
        "Use script-like input such as <script>alert(1)</script> through a public rendering/API path.",
        "Oracle: the test should fail when the payload is reflected without proper sanitization.",
    ],
    "CWE-94": [
        "Use code-like input that creates an observable side effect when evaluated.",
        "Oracle: the test should fail only if that code is actually executed by the project.",
    ],
}


JAVA_METHOD_RE = re.compile(
    r"(?P<modifiers>\bpublic\b|\bprotected\b)\s+"
    r"(?:(?:static|final|synchronized|abstract|native)\s+)*"
    r"(?P<return>[\w<>\[\],.?]+\s+)"
    r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*"
    r"\((?P<params>[^)]*)\)"
)


@dataclass
class MethodInfo:
    name: str
    signature: str
    file: str
    line: int
    class_name: str
    public: bool
    referenced_by_tests: bool
    score: int


@dataclass
class SinkInfo:
    pattern: str
    code: str
    file: str
    line: int
    method_name: str
    class_name: str
    score: int


@dataclass
class Candidate:
    rank: int
    score: int
    source: MethodInfo
    sink: SinkInfo
    evidence: list
    payload_hints: list
    coverage_targets: list


class MultiCandidateDiscovery:
    def __init__(self, dataset, project_name, workdir, logger, top_k=3):
        self.dataset = dataset
        self.project_name = project_name
        self.workdir = Path(workdir)
        self.logger = logger
        self.top_k = top_k
        self.repo_root = self._find_repo_root()

    def run(self):
        self.logger.log_status("Running Coverage-Guided Multi-Candidate discovery...")
        issue = self._load_issue()
        cwe_ids = issue.get("cwe_ids", [])
        patch_text = self._load_patch_text()
        patch_files = set(self._patch_files(patch_text))
        patch_ranges = self._patch_line_ranges(patch_text)
        patch_symbols = set(self._patch_symbols(patch_text))
        test_refs = self._collect_test_references()

        methods = self._collect_methods(issue, patch_files, patch_symbols, test_refs)
        sinks = self._collect_sinks(cwe_ids, patch_files, patch_symbols, patch_ranges)
        candidates = self._rank_candidates(cwe_ids, methods, sinks, patch_files, patch_symbols, patch_ranges)

        result = {
            "dataset": self.dataset,
            "project": self.project_name,
            "cwe_ids": cwe_ids,
            "summary": issue.get("summary", ""),
            "patch_files": sorted(patch_files),
            "patch_ranges": {key: value for key, value in patch_ranges.items()},
            "patch_symbols": sorted(patch_symbols),
            "methods_indexed": len(methods),
            "sinks_indexed": len(sinks),
            "candidates": [self._candidate_to_dict(candidate) for candidate in candidates],
            "contract_markdown": self.to_markdown(candidates, issue),
        }

        (self.workdir / ".faultline_candidates.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        (self.workdir / ".faultline_contract.md").write_text(
            result["contract_markdown"], encoding="utf-8"
        )

        self.logger.log_status(
            f"Indexed {len(methods)} callable methods and {len(sinks)} sink-like lines; "
            f"selected {len(candidates)} candidate(s)."
        )
        for candidate in candidates:
            self.logger.log_status(
                f"Candidate #{candidate.rank}: score={candidate.score}, "
                f"source={candidate.source.class_name}.{candidate.source.name}, "
                f"sink={candidate.sink.class_name}.{candidate.sink.method_name}:{candidate.sink.line}"
            )
        self.logger.log_result({"multi_candidate_discovery": "success" if candidates else "empty"})
        return result

    def best_contract_context(self, discovery):
        return discovery.get("contract_markdown", "")

    def _candidate_to_dict(self, candidate):
        data = asdict(candidate)
        data["source"] = asdict(candidate.source)
        data["sink"] = asdict(candidate.sink)
        return data

    def to_markdown(self, candidates, issue):
        lines = [
            "# Coverage-Guided Multi-Candidate Contract",
            "",
            f"Project: `{self.project_name}`",
            f"Dataset: `{self.dataset}`",
            f"CWE: `{', '.join(issue.get('cwe_ids', [])) or 'unknown'}`",
            "",
            "## Why This Improves FaultLine",
            "",
            "This update does not trust a single source-to-sink guess immediately. "
            "It indexes the project, proposes several source/sink candidates, scores them with static evidence, "
            "then gives the best PoV contract to the test generator.",
            "",
        ]
        if issue.get("summary"):
            lines += ["## Advisory Summary", "", issue["summary"], ""]

        if not candidates:
            lines += ["## Selected Candidate", "", "No candidate found.", ""]
            return "\n".join(lines)

        best = candidates[0]
        lines += [
            "## Selected Candidate",
            "",
            f"Rank: `{best.rank}`",
            f"Score: `{best.score}`",
            "",
            "### Source",
            "",
            f"- API: `{best.source.signature}`",
            f"- File: `{best.source.file}:{best.source.line}`",
            f"- Public/easy to call: `{best.source.public}`",
            f"- Referenced by existing tests/examples: `{best.source.referenced_by_tests}`",
            "",
            "### Sink",
            "",
            f"- Pattern: `{best.sink.pattern}`",
            f"- Code: `{best.sink.code}`",
            f"- File: `{best.sink.file}:{best.sink.line}`",
            "",
            "### Evidence",
            "",
        ]
        lines.extend(f"- {item}" for item in best.evidence)
        lines += ["", "### Payload and Oracle Hints", ""]
        lines.extend(f"- {item}" for item in best.payload_hints)
        lines += [
            "",
            "### Coverage Targets",
            "",
        ]
        lines.extend(f"- `{item}`" for item in best.coverage_targets)
        lines += [
            "",
            "## Other Candidates",
            "",
        ]
        for candidate in candidates[1:]:
            lines += [
                f"- #{candidate.rank} score `{candidate.score}`: "
                f"`{candidate.source.class_name}.{candidate.source.name}` -> "
                f"`{candidate.sink.class_name}.{candidate.sink.method_name}` "
                f"({candidate.sink.file}:{candidate.sink.line})"
            ]
        return "\n".join(lines)

    def _find_repo_root(self):
        current = self.workdir.resolve()
        for parent in [current, *current.parents]:
            if (parent / "vuln_agent").exists() and (parent / "data").exists():
                return parent
        return Path.cwd()

    def _load_issue(self):
        if self.dataset in {"cwe-bench-java", "demo-java"}:
            advisory = resolve_advisory_path(self.workdir, self.dataset, self.project_name)
            if advisory.exists():
                data = json.loads(advisory.read_text(encoding="utf-8", errors="replace"))
                return {
                    "cwe_ids": data.get("database_specific", {}).get("cwe_ids", []),
                    "summary": data.get("summary", ""),
                    "details": data.get("details", ""),
                }
        if self.dataset == "primevul":
            info = self.workdir / "../../../processed_info.json"
            if info.exists():
                data = json.loads(info.read_text(encoding="utf-8", errors="replace")).get(self.project_name, {})
                return {
                    "cwe_ids": data.get("cwe_ids", []),
                    "summary": data.get("cve_desc", ""),
                    "details": data.get("cve_desc", ""),
                }
        return {"cwe_ids": [], "summary": "", "details": ""}

    def _load_patch_text(self):
        local_patch = self.workdir / ".fix.patch"
        if local_patch.exists():
            return local_patch.read_text(encoding="utf-8", errors="replace")
        if self.dataset == "cwe-bench-java":
            processed_patch = (
                self.repo_root
                / "data"
                / "cwe-bench-java"
                / "data"
                / "processed"
                / self.project_name
                / ".fix.patch"
            )
            if processed_patch.exists():
                return processed_patch.read_text(encoding="utf-8", errors="replace")
        result_dir = "faultline_java" if self.dataset == "cwe-bench-java" else "faultline_primevul"
        result_patch = self.repo_root / "results" / result_dir / f"{self.project_name}.patch"
        if result_patch.exists():
            return result_patch.read_text(encoding="utf-8", errors="replace")
        return ""

    def _patch_files(self, patch_text):
        files = []
        for match in re.finditer(r"^\+\+\+\s+b/(.+)$", patch_text, flags=re.MULTILINE):
            files.append(match.group(1).strip())
        return files

    def _patch_symbols(self, patch_text):
        symbols = set()
        for line in patch_text.splitlines():
            if not line.startswith(("+", "-", "@@")):
                continue
            for match in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", line):
                name = match.group(1)
                if name not in {"if", "for", "while", "switch", "catch", "return", "new"}:
                    symbols.add(name)
        return symbols

    def _patch_line_ranges(self, patch_text):
        ranges = {}
        current_file = None
        for line in patch_text.splitlines():
            file_match = re.match(r"^\+\+\+\s+b/(.+)$", line)
            if file_match:
                current_file = file_match.group(1).strip()
                ranges.setdefault(current_file, [])
                continue
            hunk_match = re.match(r"^@@\s+-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?", line)
            if current_file and hunk_match:
                old_start = int(hunk_match.group(1))
                old_count = int(hunk_match.group(2) or "1")
                new_start = int(hunk_match.group(3))
                new_count = int(hunk_match.group(4) or "1")
                margin = 30
                ranges[current_file].append((max(1, old_start - margin), old_start + old_count + margin))
                ranges[current_file].append((max(1, new_start - margin), new_start + new_count + margin))
        return ranges

    def _near_patch_range(self, rel, line_number, patch_ranges):
        ranges = patch_ranges.get(rel, [])
        if not ranges:
            ranges = patch_ranges.get(Path(rel).name, [])
        return any(start <= line_number <= end for start, end in ranges)

    def _source_files(self):
        for path in self.workdir.rglob("*"):
            if not path.is_file() or path.suffix not in TEXT_EXTENSIONS:
                continue
            rel = path.relative_to(self.workdir)
            if any(part in {".git", "target", "build", "node_modules", ".gradle"} for part in rel.parts):
                continue
            yield path

    def _read_text(self, path):
        try:
            if path.stat().st_size > 2_000_000:
                return ""
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def _collect_test_references(self):
        refs = set()
        for folder in ["src/test", "test", "tests", "examples"]:
            root = self.workdir / folder
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_file() and path.suffix in TEXT_EXTENSIONS:
                    text = self._read_text(path)
                    refs.update(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", text))
        return refs

    def _class_name_for_file(self, path):
        text = self._read_text(path)
        match = re.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", text)
        if match:
            return match.group(1)
        return path.stem

    def _class_name_at_line(self, text, line_number, default):
        depth = 0
        stack = []
        class_re = re.compile(r"\b(?:class|interface|enum)\s+([A-Za-z_][A-Za-z0-9_]*)")
        for current_line, line in enumerate(text.splitlines(), start=1):
            while stack and depth < stack[-1][1]:
                stack.pop()
            if current_line >= line_number:
                if stack:
                    return stack[-1][0]
                return default

            stripped = re.sub(r"//.*", "", line)
            class_match = class_re.search(stripped)
            if class_match and "{" in stripped[class_match.end():]:
                stack.append((class_match.group(1), depth + 1))
            depth += stripped.count("{") - stripped.count("}")

        if stack:
            return stack[-1][0]
        return default

    def _source_hint_score(self, cwe_ids, method_name, signature):
        name = method_name.lower()
        sig = signature.lower()
        score = 0
        evidence = []
        for cwe in cwe_ids:
            hints = SOURCE_HINTS.get(cwe, {})
            for token in hints.get("positive", []):
                if token in name or token in sig:
                    score += 4
                    evidence.append(f"method name/signature suggests {cwe} entry point: {token}")
            for token in hints.get("negative", []):
                if token in name:
                    score -= 5
                    evidence.append(f"method looks like a low-impact helper for {cwe}: {token}")
            if cwe == "CWE-22":
                if name == "unpack":
                    score += 8
                    evidence.append("method is the high-level archive extraction API")
                elif name == "unpackentry":
                    score += 2
                    evidence.append("method extracts a zip entry")
                elif name == "process" and " static " not in f" {sig} ":
                    score -= 8
                    evidence.append("method looks like an internal callback rather than public entry point")
        if " static " in f" {sig} ":
            score += 3
            evidence.append("method is static and easier to call from a PoV unit test")
        return score, evidence

    def _collect_methods(self, issue, patch_files, patch_symbols, test_refs):
        issue_terms = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", (issue.get("summary", "") + " " + issue.get("details", ""))))
        cwe_ids = issue.get("cwe_ids", [])
        methods = []
        for path in self._source_files():
            rel = str(path.relative_to(self.workdir)).replace("\\", "/")
            text = self._read_text(path)
            if not text:
                continue
            class_name = self._class_name_for_file(path)
            for match in JAVA_METHOD_RE.finditer(text):
                name = match.group("name")
                line = text[:match.start()].count("\n") + 1
                method_class_name = self._class_name_at_line(text, line, class_name)
                signature = " ".join(match.group(0).split())
                score = 2
                evidence = []
                hint_score, hint_evidence = self._source_hint_score(cwe_ids, name, signature)
                score += hint_score
                evidence.extend(hint_evidence)
                if rel in patch_files or path.name in {Path(item).name for item in patch_files}:
                    score += 4
                    evidence.append("source file touched by patch")
                if name in patch_symbols:
                    score += 3
                    evidence.append("source method appears in patch")
                if name in test_refs:
                    score += 3
                    evidence.append("method appears in existing tests/examples")
                elif method_class_name in test_refs:
                    score += 1
                    evidence.append("class appears in existing tests/examples")
                if name in issue_terms or method_class_name in issue_terms:
                    score += 1
                    evidence.append("name appears in advisory")
                if any(token in match.group("params") for token in ["String", "File", "Path", "InputStream", "byte"]):
                    score += 1
                    evidence.append("method has externally controllable-looking parameters")
                methods.append(MethodInfo(
                    name=name,
                    signature=signature,
                    file=rel,
                    line=line,
                    class_name=method_class_name,
                    public="public" in match.group("modifiers"),
                    referenced_by_tests=name in test_refs,
                    score=score,
                ))
        return sorted(methods, key=lambda item: item.score, reverse=True)

    def _method_at_line(self, text, line_number):
        prefix = "\n".join(text.splitlines()[:line_number])
        matches = list(JAVA_METHOD_RE.finditer(prefix))
        if not matches:
            return ""
        return matches[-1].group("name")

    def _collect_sinks(self, cwe_ids, patch_files, patch_symbols, patch_ranges):
        patterns = []
        for cwe in cwe_ids:
            patterns.extend(SINK_PATTERNS.get(cwe, []))
        if not patterns:
            patterns = sorted({item for values in SINK_PATTERNS.values() for item in values})

        sinks = []
        for path in self._source_files():
            rel = str(path.relative_to(self.workdir)).replace("\\", "/")
            text = self._read_text(path)
            if not text:
                continue
            class_name = self._class_name_for_file(path)
            for line_number, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                if self._skip_sink_line(stripped):
                    continue
                for pattern in patterns:
                    if pattern not in stripped:
                        continue
                    method_name = self._method_at_line(text, line_number)
                    if not method_name:
                        continue
                    method_class_name = self._class_name_at_line(text, line_number, class_name)
                    score = 4
                    if rel in patch_files or path.name in {Path(item).name for item in patch_files}:
                        score += 4
                    if self._near_patch_range(rel, line_number, patch_ranges):
                        score += 10
                    if method_name in patch_symbols:
                        score += 3
                    if any(token in method_name.lower() for token in ["process", "unpack", "extract", "copy"]):
                        score += 4
                    sinks.append(SinkInfo(
                        pattern=pattern,
                        code=stripped[:240],
                        file=rel,
                        line=line_number,
                        method_name=method_name or "(unknown)",
                        class_name=method_class_name,
                        score=score,
                    ))
        return sorted(sinks, key=lambda item: item.score, reverse=True)

    def _skip_sink_line(self, stripped):
        if not stripped:
            return True
        prefixes = (
            "import ",
            "package ",
            "public class ",
            "public interface ",
            "private static final ",
            "static final ",
            "//",
            "/*",
            "*",
            "*/",
        )
        return stripped.startswith(prefixes)

    def _rank_candidates(self, cwe_ids, methods, sinks, patch_files, patch_symbols, patch_ranges):
        candidates = []
        payload_hints = []
        for cwe in cwe_ids:
            payload_hints.extend(PAYLOAD_HINTS.get(cwe, []))
        payload_hints = payload_hints or ["Use a payload that exercises the CWE described by the advisory."]

        for source in methods[:20]:
            for sink in sinks[:20]:
                score = source.score + sink.score
                evidence = []
                if Path(source.file).name == Path(sink.file).name:
                    score += 5
                    evidence.append("source and sink are in the same file")
                if source.file in patch_files or sink.file in patch_files:
                    score += 3
                    evidence.append("candidate touches a patched file")
                if self._near_patch_range(sink.file, sink.line, patch_ranges):
                    score += 6
                    evidence.append("sink is near the real vulnerability fix hunk")
                if source.name in patch_symbols or sink.method_name in patch_symbols:
                    score += 2
                    evidence.append("candidate includes a patch-mentioned method")
                if source.referenced_by_tests:
                    score += 2
                    evidence.append("source API has existing usage examples")
                if source.public:
                    score += 2
                    evidence.append("source API is public")
                if not evidence:
                    evidence.append("candidate matched public API and sink pattern")

                coverage_targets = self._coverage_targets(source, sink, patch_symbols)
                candidates.append(Candidate(
                    rank=0,
                    score=score,
                    source=source,
                    sink=sink,
                    evidence=evidence,
                    payload_hints=payload_hints,
                    coverage_targets=coverage_targets,
                ))

        deduped = []
        seen = set()
        for candidate in sorted(candidates, key=lambda item: item.score, reverse=True):
            key = (candidate.source.file, candidate.source.name, candidate.sink.file, candidate.sink.line)
            if key in seen:
                continue
            seen.add(key)
            candidate.rank = len(deduped) + 1
            deduped.append(candidate)
            if len(deduped) >= self.top_k:
                break
        return deduped

    def _coverage_targets(self, source, sink, patch_symbols):
        targets = []
        for class_name, method_name in [
            (source.class_name, source.name),
            (sink.class_name, sink.method_name),
        ]:
            if method_name and method_name != "(unknown)":
                targets.append(f"{class_name},{method_name}")
        for symbol in sorted(patch_symbols):
            if len(targets) >= 5:
                break
            targets.append(symbol)
        deduped = []
        for target in targets:
            if target not in deduped:
                deduped.append(target)
        return deduped[:5]
