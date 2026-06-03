# ICSE-26-Update: Evidence-Guided FaultLine Demo

This directory is an improved copy of `icse-26`. The original `icse-26`
directory is kept unchanged.

## What Changed

The original FaultLine pipeline is:

```text
advisory -> flow reasoning -> branch reasoning -> test generation -> validation/repair
```

This update keeps that pipeline and adds an evidence-guided localization stage
before LLM reasoning:

```text
advisory -> CWE source/sink candidate mining -> evidence report
         -> flow reasoning -> branch reasoning -> test generation
         -> validation/repair
```

The new stage does not use the fix patch. It statically mines candidate
sources, sinks, nearby guards, and existing tests/helpers from the project, then
passes that evidence to the LLM as a prioritized map. Static search is only used
to guide reasoning; the final proof is still a PoV unit test that runs real
project code.

The old `--use_patch` flag is left only as a legacy/debug switch. The commands
below do not use it.

## Why This Can Improve FaultLine

- The LLM starts from concrete candidate source/sink locations instead of
  freely exploring the whole repository.
- CWE-specific sink profiles help identify likely dangerous APIs, such as
  filesystem reads for CWE-22 or `Runtime.exec` for CWE-78.
- Existing tests/helpers are surfaced so generated PoV tests can reuse the
  project's real setup style.
- Candidate source-to-sink paths are ranked before flow reasoning, reducing
  wrong-entrypoint test generation.

This is not always better. Static candidate mining can still miss framework
entrypoints, and noisy projects can produce many false candidates. That is why
the LLM must verify candidates by reading code, and Docker validation remains
the final check.

## Demo Dataset

`data/demo-java` contains a tiny CWE-22 Path Traversal project:

- vulnerable version: `FileServer.readFile()` resolves user input without a
  containment check.
- fixed version: normalizes the path and rejects escapes from the base
  directory.
- `demo-replay` is an offline deterministic model for classroom demo runs when
  no LLM API key is available.

Run the deterministic demo:

```powershell
python main.py --dataset demo-java --project demo-path-traversal --model demo-replay --verbose
```

Run ablations:

```powershell
python main.py --dataset demo-java --project demo-path-traversal --model demo-replay --no_evidence --verbose
python main.py --dataset demo-java --project demo-path-traversal --model demo-replay --no_flow --verbose
python main.py --dataset demo-java --project demo-path-traversal --model demo-replay --no_branch --verbose
```

The demo still exercises the same stage structure and Docker validation logic.
For real experiments, use `claude37`, `gpt4o`, or another configured model.

## Official Artifact Reproduction

The paper artifacts are still in:

```text
results/faultline_java/
results/faultline_primevul/
```

Recommended cases for presentation:

- `zeroturnaround__zt-zip_CVE-2018-1002201_1.12`
- `asf__commons-text_CVE-2022-42889_1.9`

Use these to explain the generated test patch, Dockerfile changes, and
vulnerable/fixed behavior even if the full Java environment is not available.

## Rubric Mapping

- Context: PoV tests prove vulnerable behavior in the project, not just source
  code patterns.
- Method: explain evidence-guided localization, flow reasoning, branch
  reasoning, tool-augmented test generation, and validation/repair.
- Implementation: run the bundled `demo-java` case and inspect official
  generated patches.
- Bonus: compare evidence-guided runs with `--no_evidence`, `--no_flow`, and
  `--no_branch` ablations.
