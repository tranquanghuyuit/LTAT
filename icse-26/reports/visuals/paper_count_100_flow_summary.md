# Paper-Style Flow Summary

Source CSV: `reports\paper_full_windows.csv`
PrimeVul rows limited to first `30` entries from `data/primevul/cwe_labels.tsv`.

The categories follow the validation funnel used in the paper:

1. generated test must build;
2. generated test must reach vulnerable functions/methods;
3. generated test must fail in the vulnerable state;
4. generated test must pass/behave correctly in the fixed state;
5. remaining successful cases are counted as `Succeeded`.

| dataset | total | build failed | after build | didn't reach vuln funcs | reached | test passed vulnerable | failed inspection | succeeded |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cwe-bench-java | 70 | 57 | 13 | 6 | 7 | 0 | 5 | 2 |
| primevul | 30 | 27 | 3 | 3 | 0 | 0 | 0 | 0 |
