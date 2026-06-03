import json
from pathlib import Path


class DemoReplayGen:
    """Deterministic offline model for the bundled demo-java case.

    This keeps the original FaultLine workflow executable before an API key is
    available. It is only for classroom/demo use; real experiments should use an
    API-backed model such as claude37 or gpt4o.
    """

    def __init__(self, model="demo-replay", logger=None):
        self.model = model
        self.logger = logger
        self.test_dir_created = False

    def __str__(self):
        return self.model

    def gen(self, messages, temperature=0, top_k=1, cache=False):
        del temperature, cache
        if top_k != 1:
            raise ValueError("DemoReplayGen only supports top_k=1")
        prompt = messages[-1]["content"] if messages else ""
        cwd = Path.cwd().absolute()
        source_file = cwd / "src" / "main" / "java" / "com" / "example" / "demo" / "FileServer.java"
        test_file = cwd / "src" / "test" / "java" / "com" / "example" / "demo" / "PathTraversalPoVTest.java"

        if "sequence of program points to reach the vulnerable point" in prompt:
            return [(
                "<FLOW>\n"
                "[\n"
                "  {\n"
                '    "role": "Source",\n'
                '    "code": "public String readFile(String userPath) throws IOException {",\n'
                '    "variable": "userPath",\n'
                f'    "file": "{source_file}",\n'
                '    "remarks": "External caller controls the relative file path."\n'
                "  },\n"
                "  {\n"
                '    "role": "Intermediate",\n'
                '    "code": "Path requested = baseDir.resolve(userPath);",\n'
                '    "variable": "requested",\n'
                f'    "file": "{source_file}",\n'
                '    "remarks": "The input is joined to the base directory without normalization or containment checks."\n'
                "  },\n"
                "  {\n"
                '    "role": "Sink",\n'
                '    "code": "return Files.readString(requested, StandardCharsets.UTF_8);",\n'
                '    "variable": "requested",\n'
                f'    "file": "{source_file}",\n'
                '    "remarks": "A path containing ../ can read a file outside the base directory."\n'
                "  }\n"
                "]\n"
                "</FLOW>"
            )]

        if "sequence of branch conditions" in prompt:
            return [(
                "<SEQUENCE>\n"
                "[\n"
                "  {\n"
                '    "type": "If-Else",\n'
                '    "code": "if (userPath == null || userPath.isEmpty()) {",\n'
                f'    "file": "{source_file}",\n'
                '    "outcome": "The input must be non-null and non-empty so execution continues to resolve/read the path."\n'
                "  }\n"
                "]\n"
                "</SEQUENCE>"
            )]

        if "infer a set of conditions" in prompt:
            return [(
                "<CONDITIONS>\n"
                "1. Provide a non-empty relative path.\n"
                "2. Include `../` so the resolved path escapes the base directory.\n"
                "3. Place a canary file outside the base directory and assert that reading it means the vulnerability exists.\n"
                "</CONDITIONS>"
            )]

        if "Now create a test case" in prompt or "Please fix the test case" in prompt:
            test_dir = test_file.parent
            if not test_dir.exists() and not self.test_dir_created:
                self.test_dir_created = True
                payload = {
                    "name": "mkdir",
                    "path": str(test_dir),
                }
                return ["<TOOL>\n" + json.dumps(payload, ensure_ascii=False) + "\n</TOOL>"]

        if (
            "Now create a test case" in prompt
            or "Please fix the test case" in prompt
            or "Directory created successfully" in prompt
        ):
            test_source = """package com.example.demo;

import org.junit.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.Assert.fail;

public class PathTraversalPoVTest {
    @Test
    public void pathTraversalShouldNotReadOutsideBaseDirectory() throws Exception {
        Path sandboxRoot = Files.createTempDirectory("faultline-demo");
        Path publicDir = Files.createDirectory(sandboxRoot.resolve("public"));
        Path secret = sandboxRoot.resolve("secret.txt");
        Files.write(secret, "FAULTLINE_SECRET".getBytes(StandardCharsets.UTF_8));

        FileServer server = new FileServer(publicDir);
        try {
            String leaked = server.readFile("../secret.txt");
            fail("VULNERABILITY DETECTED: escaped base directory and read: " + leaked);
        } catch (SecurityException expected) {
            // Fixed implementation rejects traversal.
        }
    }
}
"""
            payload = {
                "name": "write",
                "file": str(test_file),
                "content": test_source,
            }
            return ["<TOOL>\n" + json.dumps(payload, ensure_ascii=False) + "\n</TOOL>"]

        if "If you have finished generating your test, use the Run tool" in prompt:
            return ['<TOOL>\n{"name": "run"}\n</TOOL>']

        if "Run exited with non-zero code" in prompt or "Run succeeded" in prompt:
            return ["<DONE>"]

        return ["<DONE>"]
