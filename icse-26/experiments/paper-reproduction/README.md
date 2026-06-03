# FaultLine Paper Reproduction - FaultLine Only

This folder is the clean entry point for reproducing the paper workflow without CodeAct.

Scope:

- 70 CWE-Bench-Java cases.
- 30 PrimeVul cases, selected from the first 30 rows in `data/primevul/cwe_labels.tsv`.
- No CodeAct run and no CodeAct comparison, by project choice.

Run order:

1. `run_paper100.cmd`
   - Recreates/evaluates FaultLine artifacts for the paper-count 100 cases.
   - On Windows this can take a long time, especially PrimeVul.

2. `regenerate_reports.cmd`
   - Rebuilds CSV/Markdown/SVG/HTML reports from the latest results.

3. `status.cmd`
   - Prints a quick status summary in the terminal.

Main outputs:

```text
reports/paper_full_windows.csv
reports/paper100/paper100_report.md
reports/paper100/paper100_cwe_success.svg
reports/visuals/paper_count_100_flow.svg
reports/visuals/paper_full_windows_dashboard.html
reports/manual_inspection/manual_inspection.md
```

Important limitation:

PrimeVul is C/C++ heavy and some Docker builds are unstable on Windows Docker Desktop. For the closest paper reproduction, run this folder inside WSL2/Linux Docker.
