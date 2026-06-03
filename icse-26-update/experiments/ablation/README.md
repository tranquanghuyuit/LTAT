# FaultLine Ablation Experiments

This folder is the clean entry point for the ablation part of the project.

Run one variant by opening:

- `full/main.cmd`
- `no-flow/main.cmd`
- `no-branch/main.cmd`
- `no-flow-no-branch/main.cmd`

For a presentation-friendly one-case terminal demo, run:

```powershell
.\experiments\ablation\run_one_detailed.ps1 -Variant no-branch
```

or replay the latest existing run without running Docker/API again:

```powershell
.\experiments\ablation\run_one_detailed.ps1 -Variant no-branch -ReplayLatest
```

The detailed runner prints the intermediate `FLOW`, branch sequence, inferred input constraints, generated test payload/API hints, Docker validation trace, and final stage results directly in the terminal.

Each variant calls the same backend:

```text
experiments/ablation/_shared/ablation_tool.py
```

Outputs are written to:

```text
experiments/ablation/results/
```

Important outputs:

```text
ablation_runs.csv
ablation_comparison.md
ablation_dashboard.html
success_by_variant.svg
time_by_variant.svg
cost_by_variant.svg
```

Default target case is the local demo:

```text
demo-java / demo-path-traversal
```

To run on another project, edit `config.json`.

The four variants match the FaultLine ablation setup:

- `full`: flow reasoning + branch reasoning + test generation.
- `no-flow`: branch reasoning + test generation.
- `no-branch`: flow reasoning + test generation.
- `no-flow-no-branch`: test generation only.
