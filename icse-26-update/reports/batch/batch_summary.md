# Batch FaultLine Experiment Summary

Generated: 2026-06-03T19:35:15

This report is generated from real batch manifest rows and raw terminal logs. It separates algorithmic failures from infrastructure failures such as API timeout and Docker build timeout.

## Summary by Method and Variant

| Method | Variant | Total | Success | Timeout | Build failed | LLM/API failed | Validation incorrect | Other |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| update | no-flow-no-branch | 2 | 0 | 1 | 0 | 1 | 0 | 0 |

## Status Breakdown

| Status | Count |
| --- | --- |
| llm_api_failed | 1 |
| timeout | 1 |

## Per-Case Evidence

| Method | Variant | Project | CWE | Status | Validation | Raw terminal log | Log JSON |
| --- | --- | --- | --- | --- | --- | --- | --- |
| update | no-flow-no-branch | DSpace__DSpace_CVE-2016-10726_4.4 |  | llm_api_failed | - | experiments\batch\results\raw\20260603_061942_update_no-flow-no-branch_DSpace__DSpace_CVE-2016-10726_4.4.log | logs\DSpace__DSpace_CVE-2016-10726_4.4_coverage_guided_20260603_061952\log.json |
| update | no-flow-no-branch | DSpace__DSpace_CVE-2022-31195_5.10 |  | timeout | - | experiments\batch\results\raw\20260603_062322_update_no-flow-no-branch_DSpace__DSpace_CVE-2022-31195_5.10.log | logs\DSpace__DSpace_CVE-2022-31195_5.10_coverage_guided_20260603_062334\log.json |

## How To Read This

- `success`: generated test passed the tool validation.
- `timeout`: run exceeded local timeout, usually Docker/Maven or provider latency.
- `llm_api_failed`: model provider returned unusable/empty/timeout API responses before validation could finish.
- `build_failed`: generated test or project failed to compile/build.
- `validation_incorrect`: test ran but did not satisfy the validation criteria.
