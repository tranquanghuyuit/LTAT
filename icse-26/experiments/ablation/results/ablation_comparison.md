# FaultLine Ablation Comparison

This report compares the three local ablation variants:

- Full FaultLine
- No Flow
- No Branch
- No Flow + No Branch

Each row is generated from `logs/<project>_<timestamp>/log.json` and the run manifest.

## Aggregate

| variant | cases | success | failed | success_rate | llm_calls | validation_runs | cost | wall_seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full FaultLine | 1 | 1 | 0 | 100.0% | 0 | 1 | 0.0 | 55.777 |
| No Flow | 1 | 1 | 0 | 100.0% | 0 | 1 | 0.0 | 57.384 |
| No Branch | 1 | 1 | 0 | 100.0% | 0 | 1 | 0.0 | 56.38 |
| No Flow + No Branch | 1 | 0 | 1 | 0.0% | 0 | 1 | 0.0 | 1026.469 |

## Runs

| variant | dataset | project | status | flow | branch | test_gen | validation | log_dir |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Full FaultLine | demo-java | demo-path-traversal | success | success | success | success | success | `logs\demo-path-traversal_20260531_162022` |
| No Branch | demo-java | demo-path-traversal | success | success | skipped | success | success | `logs\demo-path-traversal_20260531_162215` |
| No Flow | demo-java | demo-path-traversal | success | skipped | success | success | success | `logs\demo-path-traversal_20260531_162117` |
| No Flow + No Branch | demo-java | demo-path-traversal | failed | skipped | skipped | success | incorrect | `logs\demo-path-traversal_20260601_120304` |
