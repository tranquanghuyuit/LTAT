# Baseline vs Update Experiment Tables

Scope: latest log per method/dataset/project/variant/model.
`manual_correct` is marked `manual_required` because paper-style manual inspection cannot be fully automated.

## Table 1. Overview
| method | dataset | cases | runs | test_gen_ok | build_ok | vulnerable_run_fail | coverage_hit | success | success_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine Original | cwe-bench-java | 1 | 4 | 1 | 1 | 1 | 0 | 1 | 25.0% |
| FaultLine Update | cwe-bench-java | 4 | 7 | 2 | 3 | 2 | 2 | 2 | 28.6% |

## Table 2. Failure Breakdown
| method | runs | success | build failed | test passed on vulnerable | no coverage hit | llm/api failed | timeout | test generation failed | validation incorrect | incomplete |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine Original | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 |
| FaultLine Update | 7 | 2 | 0 | 0 | 0 | 1 | 0 | 4 | 0 | 0 |

## Table 3. Ablation
| variant | method | runs | success | success_rate | avg_llm_calls | avg_runtime |
| --- | --- | --- | --- | --- | --- | --- |
| Full | FaultLine Original | 1 | 1 | 100.0% | 104.0 | 1390.4s |
| Full | FaultLine Update | 4 | 1 | 25.0% | 37.2 | 646.6s |
| No Flow | FaultLine Original | 1 | 0 | 0.0% | 0.0 | 0.0s |
| No Flow | FaultLine Update | 1 | 0 | 0.0% | 0.0 | 0.0s |
| No Branch | FaultLine Original | 1 | 0 | 0.0% | 1.0 | 7.6s |
| No Branch | FaultLine Update | 1 | 0 | 0.0% | 7.0 | 292.2s |
| No Flow + No Branch | FaultLine Original | 1 | 0 | 0.0% | 8.0 | 321.5s |
| No Flow + No Branch | FaultLine Update | 1 | 1 | 100.0% | 19.0 | 769.0s |

## Table 4. CWE Breakdown
| cwe | method | runs | success | success_rate |
| --- | --- | --- | --- | --- |
| CWE-22 | FaultLine Original | 4 | 1 | 25.0% |
| CWE-22 | FaultLine Update | 5 | 2 | 40.0% |
| CWE-79 | FaultLine Update | 2 | 0 | 0.0% |

## Table 5. Per-Case Evidence
| method | dataset | project | cwe | variant | model | source | sink | payload | build_ok | vulnerable_fail | coverage_hit | coverage_source | coverage_sink | validation | manual_correct | log_dir |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine Original | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | full | freemodel-openai | - | - | ../ traversal payload | OK | OK | - | - | - | success | manual_required | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_20260602_001815 |
| FaultLine Update | cwe-bench-java | OWASP__json-sanitizer_CVE-2020-13973_1.2.0 | CWE-79 | full | freemodel-openai | JsonSanitizer.sanitize | JsonSanitizer.(unknown):36 | ../ traversal payload | OK | - | - | - | - | - | - | OWASP__json-sanitizer_CVE-2020-13973_1.2.0_coverage_guided_20260602_094235 |
| FaultLine Update | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | full | freemodel-openai | ZipUtil.unpack | Unpacker.process:1152 | ../faultline-pov.txt | OK | OK | OK | ZipUtil | unpack, Unpacker, process | success | manual_required | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_coverage_guided_20260603_004211 |
| FaultLine Original | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | no-flow | freemodel-openai | - | - | ../ traversal payload | - | - | - | - | - | - | - | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_20260603_003349 |
| FaultLine Original | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | no-branch | freemodel-openai | - | - | ../ traversal payload | - | - | - | - | - | - | - | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_20260603_003411 |
| FaultLine Original | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | no-flow-no-branch | freemodel-openai | - | - | ../ traversal payload | - | - | - | - | - | - | - | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_20260603_003434 |
| FaultLine Update | cwe-bench-java | xuxueli__xxl-job_CVE-2020-29204_2.2.0 | CWE-79 | full | freemodel-openai | - | - | - | - | - | - | - | - | - | - | xuxueli__xxl-job_CVE-2020-29204_2.2.0_coverage_guided_20260603_004428 |
| FaultLine Update | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | no-flow | freemodel-openai | ZipUtil.unpack | Unpacker.process:1152 | ../ traversal payload | - | - | - | - | - | - | - | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_coverage_guided_20260603_005355 |
| FaultLine Update | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | no-branch | freemodel-openai | ZipUtil.unpack | Unpacker.process:1152 | ../faultline-pov.txt | - | - | - | - | - | - | - | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_coverage_guided_20260603_005840 |
| FaultLine Update | cwe-bench-java | apache__sling-org-apache-sling-servlets-resolver_CVE-2024-23673_2.10.0 | CWE-22 | full | freemodel-openai | SlingServletResolver.isPathAllowed | SlingServletResolver.onEvent:459 | - | - | - | - | - | - | - | - | apache__sling-org-apache-sling-servlets-resolver_CVE-2024-23673_2.10.0_coverage_guided_20260603_010200 |
| FaultLine Update | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | no-flow-no-branch | freemodel-openai | ZipUtil.unpack | Unpacker.process:1152 | ../faultline-pov.txt | OK | OK | OK | ZipUtil | unpack, Unpacker, process | success | manual_required | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_coverage_guided_20260603_010411 |
