import re
from pathlib import Path

from vuln_agent.modules.validation import Validation
from vuln_agent.helpers import *


class CoverageGuidedValidation(Validation):
    def __init__(self, dataset, project_name, workdir, logger, coverage_targets=None, require_coverage=False):
        super().__init__(dataset, project_name, workdir, logger)
        self.coverage_targets = coverage_targets or []
        self.require_coverage = require_coverage

    def validate(self):
        self.logger.log_status("Validating test case with coverage-guided feedback...")

        commit_info = self.get_commit_info()
        if not commit_info:
            return {"status": "Failed", "error": "No commit info found."}

        context_root = "../.." if self.dataset == "cwe-bench-java" else "."
        os.chdir(self.workdir)

        try:
            run(f"git checkout {commit_info['vulnerable_commit']}", timeout=200, logger=self.logger)
        except RunException as e:
            error = f"Checkout failed: {truncate_reverse(str(e), 10000)}"
            self.logger.log_failure(error)
            return {"status": "Failed", "error": error}

        try:
            run(
                f"docker build -f ./Dockerfile.vuln -t {self.project_name.lower()}_vuln {context_root}",
                timeout=600,
                logger=self.logger,
            )
        except RunException as e:
            error = f"Build failed: {truncate_reverse(str(e), 10000)}"
            self.logger.log_failure(error)
            deterministic_fix = self._deterministic_compile_repair(error)
            if deterministic_fix:
                self.logger.log_success(deterministic_fix)
                return {
                    "status": "Retry",
                    "error": self._typed_feedback("compile", deterministic_fix),
                }
            return {
                "status": "Incorrect",
                "error": self._typed_feedback("compile", error),
            }

        docker_cmd = f"docker run --rm {self.project_name.lower()}_vuln"
        env_value = self._coverage_env_value()
        if env_value:
            docker_cmd = f'docker run --rm -e METHODS_TO_INSTRUMENT="{env_value}" {self.project_name.lower()}_vuln'
            self.logger.log_status(f"Coverage targets: {env_value}")

        failed = False
        output = ""
        try:
            stdout = run(docker_cmd, timeout=240, logger=self.logger)
            output = stdout or ""
        except RunException as e:
            failed = True
            output = str(e)
            self.logger.log_success("Test failed in vulnerable state")

        if not failed:
            self.logger.log_failure("Test passed in vulnerable state")
            return {
                "status": "Incorrect",
                "error": self._typed_feedback(
                    "oracle",
                    "Test passed in vulnerable state instead of failing.\n"
                    f"STDOUT:\n\n{truncate_reverse(output, 10000)}",
                ),
            }

        reached = self._reached_targets(output)
        if self.coverage_targets:
            if reached:
                self.logger.log_success("Coverage-guided target reached: " + ", ".join(reached))
            else:
                self.logger.log_status("Coverage-guided target was not observed in runtime output.")
                if self.require_coverage:
                    self.logger.log_failure("Coverage target is required for this run, so validation will request repair.")
                    return {
                        "status": "Incorrect",
                        "error": self._typed_feedback(
                            "coverage",
                            "The test fails on the vulnerable version, but runtime output did not show any selected coverage target.\n"
                            f"Expected one of: {', '.join(self.coverage_targets)}\n"
                            f"Runtime output:\n{truncate_reverse(output, 10000)}",
                        ),
                    }
                self.logger.log_status("Coverage target is advisory for this run, so vulnerable-state failure is accepted.")

        return {"status": "Correct"}

    def _coverage_env_value(self):
        formatted = []
        for target in self.coverage_targets:
            if "," in target:
                formatted.append(target)
        return "\\n".join(formatted[:8])

    def _reached_targets(self, output):
        reached = []
        for target in self.coverage_targets:
            class_method = target.replace(",", ".")
            method_only = target.split(",", 1)[1] if "," in target else target
            if target in output or class_method in output or method_only in output:
                reached.append(target)
        return reached

    def _typed_feedback(self, kind, details):
        if kind == "compile":
            prefix = (
                "Compile repair needed. Fix imports, method signatures, constructor calls, dependency setup, "
                "or Dockerfile command before changing the vulnerability oracle.\n"
            )
        elif kind == "coverage":
            prefix = (
                "Coverage repair needed. The test must call a public API and payload that reaches the selected "
                "source-to-sink path or one of the coverage targets from the multi-candidate contract.\n"
            )
        elif kind == "oracle":
            prefix = (
                "Oracle repair needed. The generated test ran but did not fail on the vulnerable version. "
                "Adjust the payload and assertion so the real vulnerability is observed.\n"
            )
        else:
            prefix = "Repair needed.\n"
        return prefix + details

    def _deterministic_compile_repair(self, error):
        match = re.search(
            r"(?P<path>/project/[^\s:\]]+\.java):\[\d+,\d+\]\s+error:\s+exception\s+"
            r"(?P<exception>[A-Za-z_$][\w.$]*)\s+is never thrown in body of corresponding try statement",
            error,
        )
        if not match:
            return None

        rel_path = match.group("path").replace("/project/", "", 1)
        exception_name = match.group("exception").split(".")[-1]
        java_file = Path(self.workdir) / Path(*rel_path.split("/"))
        if not java_file.exists():
            return None

        original = java_file.read_text(encoding="utf-8")
        repaired = self._remove_unthrown_catch(original, exception_name)
        if repaired == original:
            return None

        java_file.write_text(repaired, encoding="utf-8")
        return (
            "Applied deterministic compile repair: removed `catch "
            f"({exception_name} ...)` from {rel_path} because Maven reported that "
            "the checked exception is never thrown by the protected API call. "
            "Validation will retry without asking the LLM."
        )

    def _remove_unthrown_catch(self, source, exception_name):
        pattern = re.compile(
            r"(?m)^[ \t]*catch\s*\(\s*" + re.escape(exception_name) + r"\s+[A-Za-z_$][\w$]*\s*\)\s*\{"
        )
        match = pattern.search(source)
        if not match:
            return source

        brace_index = source.find("{", match.start(), match.end())
        if brace_index < 0:
            return source

        depth = 0
        end = None
        for index in range(brace_index, len(source)):
            char = source[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        if end is None:
            return source

        while end < len(source) and source[end] in "\r\n":
            end += 1

        return source[:match.start()] + source[end:]
