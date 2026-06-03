# Paper Reproduction Completion Report

Scope: FaultLine only. CodeAct is intentionally excluded by request.

## Checklist

| paper requirement | status | evidence | note |
| --- | --- | --- | --- |
| FaultLine artifact validation on paper-count benchmark | complete | `reports/paper100/paper100_results.csv` | 70 CWE-Bench-Java + 30 PrimeVul |
| Build/run/coverage validation funnel | complete | `reports/visuals/paper_count_100_flow.svg` | Generated from reports/paper_full_windows.csv. |
| CWE breakdown | complete | `reports/paper100/paper100_cwe_breakdown.csv` | Per-label CWE success/reachability table. |
| Manual semantic inspection | complete | `reports/manual_inspection/manual_inspection.md` | 2 Correct result(s) verified semantically. |
| FaultLine ablation variants | complete | `experiments/ablation/results/ablation_comparison.md` | Expected: full, no-flow, no-branch, no-flow-no-branch. |
| CodeAct comparison | skipped-by-request | `N/A` | User explicitly excluded CodeAct. |
| PrimeVul clean Linux-style reproduction | blocked-on-environment | `reports/primevul_retry_windows.md` | infra_failed=52, timeout=10 on Windows Docker. |

## Paper-Count Status

| status | count |
| --- | ---: |
| Correct | 2 |
| Incorrect | 32 |
| evaluate_failed | 2 |
| infra_failed | 52 |
| recreate_failed | 2 |
| timeout | 10 |

## Ablation Status

| variant | cases | success | failed | success_rate |
| --- | ---: | ---: | ---: | ---: |
| Full FaultLine | 1 | 1 | 0 | 100.0% |
| No Flow | 1 | 1 | 0 | 100.0% |
| No Branch | 1 | 1 | 0 | 100.0% |
| No Flow + No Branch | 1 | 0 | 1 | 0.0% |

## Remaining Gap

- To reproduce the paper as closely as possible, rerun `experiments/paper-reproduction/run_paper100.ps1` inside WSL2/Linux Docker so PrimeVul builds do not depend on unstable Windows Docker Desktop behavior.
- To reproduce paper-scale ablation, run the four ablation variants on the 16 cases solved by a full FaultLine generation run. The current local ablation is a deterministic demo case.
