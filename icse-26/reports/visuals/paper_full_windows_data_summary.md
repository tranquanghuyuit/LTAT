# FaultLine Reproduction Data Summary

Generated at: 2026-06-01 12:23:15

## Scope

- Input CSV: `reports\paper_full_windows.csv`
- Total local artifact rows: **109**
- This local run currently contains all artifacts present in the repo.
- Paper-mode evaluation should be reported as 70 CWE-Bench-Java + 30 PrimeVul = 100 cases.
- The current extended local run has 70 CWE-Bench-Java + 39 PrimeVul = 109 cases because the repo contains 39 PrimeVul patch artifacts.

## Dataset Size

| dataset | count | share |
| --- | --- | --- |
| cwe-bench-java | 70 | 64.2% |
| primevul | 39 | 35.8% |

## Overall Status

| status | count | share |
| --- | --- | --- |
| Correct | 2 | 1.8% |
| Incorrect | 78 | 71.6% |
| evaluate_failed | 2 | 1.8% |
| infra_failed | 15 | 13.8% |
| recreate_failed | 2 | 1.8% |
| timeout | 10 | 9.2% |

## Status By Dataset

| dataset | total | Correct | Incorrect | evaluate_failed | infra_failed | recreate_failed | timeout |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cwe-bench-java | 70 | 2 | 65 | 2 | 0 | 1 | 0 |
| primevul | 39 | 0 | 13 | 0 | 15 | 1 | 10 |

## Vulnerable Method Reachability

| reached_vuln_method | count | share |
| --- | --- | --- |
| Blank | 89 | 81.7% |
| False | 9 | 8.3% |
| True | 9 | 8.3% |

## Failure Categories

| category | count | share |
| --- | --- | --- |
| Docker/BuildKit infrastructure | 61 | 56.0% |
| Docker build failed | 16 | 14.7% |
| Timeout | 12 | 11.0% |
| Did not reach vulnerable method | 7 | 6.4% |
| Fixed-version validation failed | 5 | 4.6% |
| Validated PoV | 2 | 1.8% |
| Workdir recreation failed | 2 | 1.8% |
| Validation mismatch | 2 | 1.8% |
| Evaluation script failed | 2 | 1.8% |

## Runtime Buckets

| bucket | count | share |
| --- | --- | --- |
| <2s | 65 | 59.6% |
| 2-10s | 3 | 2.8% |
| 10-60s | 8 | 7.3% |
| 1-5m | 21 | 19.3% |
| >=5m | 12 | 11.0% |

## Figures

- Overall status: `overall_status.svg`
- Status by dataset: `status_by_dataset.svg`
- Vulnerable method reachability: `vulnerable_method_reachability.svg`
- Failure categories: `failure_categories.svg`
- Runtime buckets: `runtime_buckets.svg`
