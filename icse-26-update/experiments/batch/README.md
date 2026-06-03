# Batch Runs For More Benchmark Cases

Muc tieu cua thu muc nay la chay nhieu case benchmark that nhat co the tren Windows, luu log that cho tung case, roi tong hop thanh bang so lieu.

## Quick Start

Chay nhieu case update truoc:

```bat
experiments\batch\run_update_many_cases.cmd
```

Chay ca FaultLine goc va FaultLine Update tren cung danh sach case:

```bat
experiments\batch\run_baseline_vs_update_many_cases.cmd
```

Chi tong hop lai ket qua da co:

```bat
experiments\batch\summarize_results.cmd
```

## Output Quan Trong

- `experiments/batch/results/batch_manifest.jsonl`: moi dong la mot lan chay that.
- `experiments/batch/results/raw/*.log`: terminal output that cua tung case.
- `reports/batch/batch_summary.csv`: bang CSV de dua vao bao cao.
- `reports/batch/batch_summary.md`: bang Markdown de doc nhanh.

## Cach Doc Ket Qua

- `success`: test duoc sinh ra va validation thanh cong.
- `timeout`: Docker/Maven/model provider qua cham, chua ket luan phuong phap sai.
- `llm_api_failed`: API model tra output rong/khong dung/timeout.
- `build_failed`: project hoac generated test build fail.
- `validation_incorrect`: test chay nhung khong dat tieu chi validation.

## Vi Sao Dung Danh Sach Recommended

File `recommended_cwe22_fast_cases.txt` uu tien cac CWE-22 case co kha nang demo tren Windows tot hon. Day van la benchmark case that, khong phai case tu che. Muc dich la tranh de batch bi chan ngay dau boi cac project qua nang nhu DSpace hoac repo co Maven build rat lau.

## Lenh Tuy Chinh

Chay 8 case update:

```bat
python scripts\batch_run_faultline.py --dataset cwe-bench-java --methods update --variants no-flow-no-branch --model freemodel-openai --budget 5 --agent-timeout 2400 --run-timeout 3600 --top-k 3 --require-coverage --cases-file experiments\batch\recommended_cwe22_fast_cases.txt --only-build-success --limit 8 --resume success --echo
python scripts\summarize_batch_results.py
```

Chay 5 case de so sanh FaultLine goc va FaultLine Update:

```bat
python scripts\batch_run_faultline.py --dataset cwe-bench-java --methods baseline update --variants full --model freemodel-openai --budget 5 --agent-timeout 2400 --run-timeout 3600 --top-k 3 --require-coverage --cases-file experiments\batch\recommended_cwe22_fast_cases.txt --only-build-success --limit 5 --resume success --echo
python scripts\summarize_batch_results.py
```

Neu API `freemodel-openai` hay bi `empty SSE stream` hoac `Gateway Time-out`, chay nhieu case van se that bai o trang thai `llm_api_failed`. Khi do can doi sang provider/model on dinh hon truoc khi ket luan ve chat luong phuong phap.
