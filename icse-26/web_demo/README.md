# FaultLine Web Demo

Run this from the `icse-26` folder:

```powershell
.\web_demo\run_web_demo.ps1
```

Then open:

```text
http://127.0.0.1:8765
```

The web UI lets you:

- choose one ablation mode: `Full`, `No Flow`, or `No Branch`;
- choose one benchmark/demo case;
- replay the latest detailed agent log without API/Docker;
- run the live LLM agent for one case;
- replay the paper-style coverage trace for benchmark cases;
- watch the terminal output in the browser.

Recommended demo order:

1. Select `demo-java / demo-path-traversal`.
2. Select `Full`.
3. Click `Replay log` for a fast explanation of FLOW, branch conditions, generated test, and validation.
4. Select a known correct CWE-Bench-Java case, for example `zeroturnaround__zt-zip_CVE-2018-1002201_1.12`.
5. Click `Coverage trace` to show paper-style build/run/coverage evidence.

`Run live` may call the configured LLM API and Docker, so use it only when the API key and Docker are ready. For benchmark cases with the current `.env`, prefer `freemodel-openai`; `demo-replay` is only for `demo-java`.

Before presenting, you can run the smoke test:

```powershell
.\web_demo\smoke_test.ps1
```

It checks the home page, case loading, Paper100 summary, replay for all three UI modes, live demo runs for all three modes using `demo-replay`, and coverage replay for the two currently Correct CWE-Bench-Java cases.
