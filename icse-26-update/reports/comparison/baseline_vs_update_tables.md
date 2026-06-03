# Baseline vs Update Experiment Tables

Scope: latest log per method/dataset/project/variant/model.
`manual_correct` is marked `manual_required` because paper-style manual inspection cannot be fully automated.

## Table 1. Overview
| method | dataset | cases | runs | test_gen_ok | build_ok | vulnerable_run_fail | coverage_hit | success | success_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine Update | cwe-bench-java | 2 | 2 | 1 | 2 | 1 | 1 | 1 | 50.0% |
| FaultLine gốc | cwe-bench-java | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 100.0% |
| FaultLine gốc | demo-java | 1 | 3 | 2 | 1 | 2 | 0 | 0 | 0.0% |

## Table 2. Failure Breakdown
| method | runs | success | build failed | test passed on vulnerable | no coverage hit | llm/api failed | timeout | test generation failed | validation incorrect | incomplete |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine Update | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| FaultLine gốc | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 2 | 0 |

## Table 3. Ablation
| variant | method | runs | success | success_rate | avg_llm_calls | avg_runtime |
| --- | --- | --- | --- | --- | --- | --- |
| Full | FaultLine gốc | 2 | 1 | 50.0% | 70.5 | 994.7s |
| Full | FaultLine Update | 2 | 1 | 50.0% | 75.0 | 1426.4s |
| No Flow | FaultLine gốc | 1 | 0 | 0.0% | 1.0 | 16.8s |
| No Flow | FaultLine Update | 0 | 0 | - | - | - |
| No Branch | FaultLine gốc | 1 | 0 | 0.0% | 8.0 | 177.4s |
| No Branch | FaultLine Update | 0 | 0 | - | - | - |
| No Flow + No Branch | FaultLine gốc | 0 | 0 | - | - | - |
| No Flow + No Branch | FaultLine Update | 0 | 0 | - | - | - |

## Table 4. CWE Breakdown
| cwe | method | runs | success | success_rate |
| --- | --- | --- | --- | --- |
| CWE-22 | FaultLine Update | 1 | 1 | 100.0% |
| CWE-79 | FaultLine Update | 1 | 0 | 0.0% |
| CWE-22 | FaultLine gốc | 1 | 1 | 100.0% |
| demo | FaultLine gốc | 3 | 0 | 0.0% |

## Table 5. Per-Case Evidence
| method | dataset | project | cwe | variant | model | source | sink | payload | build_ok | vulnerable_fail | coverage_hit | coverage_source | coverage_sink | validation | manual_correct | log_dir |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine gốc | demo-java | demo-path-traversal | demo | full | freemodel-openai | - | - | ../ traversal payload | OK | OK | - | - | - | incorrect | - | demo-path-traversal_20260531_160931 |
| FaultLine gốc | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | full | freemodel-openai | - | - | ../ traversal payload | OK | OK | - | - | - | success | manual_required | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_20260602_001815 |
| FaultLine gốc | demo-java | demo-path-traversal | demo | no-flow | freemodel-openai | - | - | ../ traversal payload | - | - | - | - | - | - | - | demo-path-traversal_20260531_160312 |
| FaultLine gốc | demo-java | demo-path-traversal | demo | no-branch | freemodel-openai | - | - | ../ traversal payload | - | OK | - | - | - | incorrect | - | demo-path-traversal_20260531_160334 |
| FaultLine Update | cwe-bench-java | OWASP__json-sanitizer_CVE-2020-13973_1.2.0 | CWE-79 | full | freemodel-openai | JsonSanitizer.sanitize | JsonSanitizer.(unknown):36 | ../ traversal payload | OK | - | - | - | - | - | - | OWASP__json-sanitizer_CVE-2020-13973_1.2.0_coverage_guided_20260602_094235 |
| FaultLine Update | cwe-bench-java | zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | full | freemodel-openai | ZipUtil.unpack | ZipUtil.process:1152 | ../faultline-pov.txt | OK | OK | OK | ZipUtil | unpack | success | manual_required | zeroturnaround__zt-zip_CVE-2018-1002201_1.12_coverage_guided_20260602_215931 |
