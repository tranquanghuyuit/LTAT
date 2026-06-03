# ICSE-26 Update: Coverage-Guided Multi-Candidate FaultLine

This folder is a copied and modified version of `icse-26`.

The original FaultLine workflow is still available through `main.py`.
The improved workflow is available through `main_update.py`.

## Improved Workflow

```text
Advisory + patch/source
  -> Project indexing
  -> Multi-candidate source-to-sink discovery
  -> Static evidence scoring
  -> PoV contract generation
  -> Flow/branch reasoning with contract context
  -> Test generation with contract context
  -> Coverage-guided validation and typed repair feedback
```

## What Is Improved

- The tool no longer relies on only one source-to-sink guess at the start.
- It indexes public APIs, sink-like lines, patch-touched files/methods, and existing test/example references.
- It ranks multiple candidate source-to-sink paths and writes:
  - `.faultline_candidates.json`
  - `.faultline_contract.md`
- The selected contract is injected into flow reasoning and test generation.
- Validation can provide typed feedback:
  - compile repair
  - oracle repair
  - coverage repair

## Demo Commands

Start the web UI:

```powershell
.\web_demo\run_web_demo.ps1
```

Then open:

```text
http://127.0.0.1:8766
```

Run the improved full workflow on the bundled offline demo:

```powershell
python -u main_update.py --dataset demo-java --project demo-path-traversal --model demo-replay --budget 2 --timeout 900
```

Run a reduced workflow that relies mainly on the multi-candidate contract:

```powershell
python -u main_update.py --dataset demo-java --project demo-path-traversal --model demo-replay --budget 2 --timeout 900 --no_flow --no_branch
```

Run with a real API model:

```powershell
python -u main_update.py --dataset cwe-bench-java --project zeroturnaround__zt-zip_CVE-2018-1002201_1.12 --model freemodel-openai --budget 4.5 --timeout 2400
```

Use `--require_coverage` only when the benchmark Docker image supports runtime method instrumentation.
