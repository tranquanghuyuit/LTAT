# Paper-Mode 100 Case Report

This report filters the local artifact run to match the paper count: 70 CWE-Bench-Java + first 30 PrimeVul entries = 100 cases.

Docker/BuildKit infrastructure errors are normalized to `infra_failed` so they are not confused with semantic PoV failures.

Note: a project can have more than one CWE label, so the CWE table is a per-label breakdown rather than a disjoint partition.

## Dataset Summary

| dataset | total | correct | success_rate | incorrect | evaluate_failed | recreate_failed | infra_failed | timeout | other_failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cwe-bench-java | 70 | 2 | 2.9% | 28 | 2 | 1 | 37 | 0 | 0 |
| primevul | 30 | 0 | 0.0% | 4 | 0 | 1 | 15 | 10 | 0 |

## CWE Breakdown

| CWE | total | correct | success_rate | reached_vuln_method | reach_rate | incorrect | failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CWE-177 | 1 | 0 | 0.0% | 0 | 0.0% | 0 | 1 |
| CWE-20 | 1 | 0 | 0.0% | 0 | 0.0% | 0 | 1 |
| CWE-200 | 1 | 0 | 0.0% | 0 | 0.0% | 1 | 0 |
| CWE-22 | 47 | 2 | 4.3% | 6 | 12.8% | 19 | 26 |
| CWE-444 | 1 | 0 | 0.0% | 0 | 0.0% | 0 | 1 |
| CWE-502 | 1 | 0 | 0.0% | 0 | 0.0% | 0 | 1 |
| CWE-552 | 1 | 0 | 0.0% | 0 | 0.0% | 1 | 0 |
| CWE-78 | 11 | 0 | 0.0% | 1 | 9.1% | 1 | 10 |
| CWE-79 | 18 | 0 | 0.0% | 1 | 5.6% | 3 | 15 |
| CWE-83 | 1 | 0 | 0.0% | 0 | 0.0% | 0 | 1 |
| CWE-86 | 1 | 0 | 0.0% | 0 | 0.0% | 0 | 1 |
| CWE-917 | 2 | 0 | 0.0% | 0 | 0.0% | 1 | 1 |
| CWE-94 | 25 | 0 | 0.0% | 1 | 4.0% | 9 | 16 |
