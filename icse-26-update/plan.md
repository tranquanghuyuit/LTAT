# Plan chạy FaultLine theo paper trên `icse-26`

## Phạm vi

- Chỉ làm việc trong `D:/UIT/Lap_Trinh_An_Toan/Đồ Án/icse-26`.
- Không dùng và không sửa `AutoPentest-Agent`.
- Mục tiêu: demo workflow FaultLine giống paper nhất có thể:
  `advisory/report -> flow reasoning -> branch reasoning -> test generation -> Docker validation -> repair/evaluate`.
- Không cần train hoặc finetune model. Chạy bằng LLM API.

## Trạng thái hiện tại

- Đã có đủ source benchmark:
  - CWE-Bench-Java: 70/70 processed/runnable source và 120/120 raw source.
  - PrimeVul: 39/39 source trong `processed_info.json`.
- Đã có runtime cần thiết:
  - `data/cwe-bench-java/java-env`
  - `data/cwe-bench-java/java-env/jdk-17.0.12`
  - `data/cwe-bench-java/resources/my-agent/target/agent-fat.jar`
  - `data/primevul/dataset/primevul_train.jsonl`
- Đã cấu hình API gateway trong `.env`.
- Đã chạy được LLM thật trên demo local:
  - `flow_reasoning=success`
  - `branch_reasoning=success`
  - `test_gen=success`
  - `validation=success`
- Đã sửa pipeline validation để kiểm tra đúng tinh thần paper:
  - test phải fail trên vulnerable commit;
  - test phải pass trên fixed commit;
  - validation chạy trong Docker trên code thật của project.

## Những phần đã chỉnh để chạy trên Windows

- `main.py`: khi copy benchmark vào `workdir`, tự fetch đủ `vulnerable_commit` và `fix_commit` để checkout được cả hai trạng thái.
- `main.py` và `scripts/recreate_workdir.py`: merge lại `java-env`/`resources` vào `workdir` mỗi lần chạy, để JDK/Maven mới thêm sau vẫn được copy vào Docker context.
- `scripts/recreate_workdir.py`: tái tạo workdir từ official patch trong `results/*`, tự fetch fixed commit, vá `apt update` để tránh lỗi clock skew của Docker.
- `vuln_agent/modules/validation.py`: validation của `main.py` chạy cả vulnerable và fixed version.
- `vuln_agent/modules/validation.py`: normalize `System.exit()` trong JUnit test do LLM sinh để tránh Maven Surefire fail giả.
- `vuln_agent/models/*`: hỗ trợ base URL OpenAI-compatible và Anthropic-compatible từ `.env`.
- `scripts/check_env.py`: kiểm tra Docker, Python package, API key/base URL.
- `scripts/run_demo.ps1`: chạy demo local.
- `scripts/run_paper_subset.ps1`: chạy LLM generation trên một subset nhỏ.
- `scripts/reproduce_paper_artifacts.ps1`: tái hiện official generated patches. Mặc định chạy case ổn định `zt-zip`; các case khó hơn bật bằng flag riêng.
- `scripts/summarize_faultline_results.py`: xuất bảng kết quả LLM generation.
- `scripts/summarize_validation_results.py`: xuất bảng kết quả evaluate official artifacts.

## Cách chạy giống paper nhất

### 1. Kiểm tra môi trường

```powershell
cd "D:\UIT\Lap_Trinh_An_Toan\Đồ Án\icse-26"
python scripts\check_env.py
docker ps
```

### 2. Chạy full benchmark official trên Windows

Đây là chế độ gần paper nhất trên Windows native. Script chạy toàn bộ patch official có trong repo:

- 70 case CWE-Bench-Java trong `results/faultline_java`;
- 39 case PrimeVul trong `results/faultline_primevul`;
- mỗi case chạy `recreate -> Docker build/run vulnerable -> checkout fixed -> Docker build/run fixed -> summarize`;
- case nào lỗi vì Windows path, Docker build, dependency hoặc generated test thì ghi vào report rồi chạy tiếp.

```powershell
.\scripts\reproduce_paper_full_windows.ps1 -Dataset all -Fresh
```

Nếu bị dừng giữa chừng:

```powershell
.\scripts\reproduce_paper_full_windows.ps1 -Dataset all -Resume
```

Test nhanh 1 case trước khi chạy full:

```powershell
.\scripts\reproduce_paper_full_windows.ps1 -Dataset cwe-bench-java -Filter zeroturnaround__zt-zip_CVE-2018-1002201_1.12 -Fresh
```

Kết quả full nằm ở:

```text
reports/paper_full_windows.csv
reports/paper_full_windows.md
logs/paper_full_windows_<timestamp>/
```

### 3. Tái hiện artifact official ổn định để demo live

Đây là đường gần paper nhất vì dùng test patch đã nằm trong `results/faultline_java` và `results/faultline_primevul`.

```powershell
.\scripts\reproduce_paper_artifacts.ps1 -Fresh
```

Lệnh này sẽ:

- copy source thật vào `data/<dataset>/workdir`;
- apply official generated patch;
- build Docker;
- chạy test trên vulnerable commit;
- checkout fixed commit;
- build và chạy lại test;
- ghi bảng vào:
  - `logs/validation_results.jsonl`
  - `reports/paper_artifact_validation.csv`
  - `reports/paper_artifact_validation.md`

Các case mở rộng:

```powershell
.\scripts\reproduce_paper_artifacts.ps1 -Fresh -IncludeCommonsText
.\scripts\reproduce_paper_artifacts.ps1 -Fresh -IncludePrimeVul
```

Nếu chỉ muốn chạy 1 case thủ công:

```powershell
python scripts\recreate_workdir.py --dataset cwe-bench-java --diffdir results\faultline_java --filter zeroturnaround__zt-zip_CVE-2018-1002201_1.12 --overwrite
python evaluate.py --dataset cwe-bench-java --filter zeroturnaround__zt-zip_CVE-2018-1002201_1.12
```

### 4. Chạy LLM sinh PoV test mới

Đây là đường giống workflow agent của paper: LLM đọc advisory/source, reasoning, sinh test, Docker validate, rồi repair nếu sai.

```powershell
python main.py --dataset cwe-bench-java --project zeroturnaround__zt-zip_CVE-2018-1002201_1.12 --model freemodel-openai --verbose --timeout 2400 --budget 5
```

Demo local chắc chắn chạy được:

```powershell
python main.py --dataset demo-java --project demo-path-traversal --model freemodel-openai --verbose --timeout 900 --budget 2
```

### 5. Chạy ablation giống paper

```powershell
python main.py --dataset demo-java --project demo-path-traversal --model freemodel-openai --verbose --timeout 900 --budget 2
python main.py --dataset demo-java --project demo-path-traversal --model freemodel-openai --verbose --timeout 900 --budget 2 --no_flow
python main.py --dataset demo-java --project demo-path-traversal --model freemodel-openai --verbose --timeout 900 --budget 2 --no_branch
python scripts\summarize_faultline_results.py
```

Kết quả dùng để lập bảng:

- full pipeline;
- no-flow;
- no-branch;
- validation success/failure;
- số lần gọi LLM;
- số token;
- số lần validation/repair;
- thời gian chạy.

## Kết quả thực nghiệm đã thấy

- Demo local với LLM thật đã pass end-to-end.
- Official `zt-zip` hiện đã chạy `Correct` trên Windows Docker:
  - vulnerable commit fail đúng kỳ vọng;
  - fixed commit pass đúng kỳ vọng;
  - instrumentation xác nhận test chạm vulnerable method.
- Đã normalize `System.exit()` trong JUnit test official/generation, để Maven Surefire không báo lỗi VM crash giả.
- Official `commons-text` chạy được vulnerable side nhưng fixed side fail build do đường dẫn JAR trong Dockerfile official patch không khớp artifact fixed build.
- Official `radvd` PrimeVul build/run được nhưng test official hiện pass trên vulnerable side, nên evaluate ghi Incorrect.
- Đã bổ sung JDK 17 và thử thêm `srikanth-lingala__zip4j_CVE-2018-1002202_1.3.2`; build chạy được, vulnerable side fail và chạm vulnerable method, nhưng fixed side vẫn fail vì generated test official assert theo hướng "vulnerability phải tồn tại".

Các failure này vẫn có giá trị báo cáo: chúng chứng minh pipeline evaluate đang chạy trên code thật, và cho thấy hạn chế tái hiện paper trên Windows/Docker hiện tại.

## Bảng cần đưa vào báo cáo

- Bảng workflow/module:
  - Flow reasoning làm gì;
  - Branch reasoning làm gì;
  - Test generation làm gì;
  - Validation/repair làm gì.
- Bảng tái hiện official artifact:
  - dataset;
  - project;
  - status;
  - reached vulnerable method;
  - nguyên nhân pass/fail.
- Bảng LLM generation:
  - dataset/project;
  - model;
  - full/no-flow/no-branch;
  - validation result;
  - LLM calls/tokens;
  - thời gian.
- Biểu đồ nên làm:
  - bar chart số case Correct/Incorrect/Failed;
  - bar chart full vs no-flow vs no-branch;
  - bar chart token hoặc thời gian theo case.

## Việc tiếp theo

- Dùng `scripts/reproduce_paper_artifacts.ps1 -Fresh` làm demo official artifact chính.
- Chạy `scripts/run_paper_subset.ps1` cho 1-2 case bằng API thật nếu muốn demo agent sinh test mới trên benchmark official.
- Dùng demo local hoặc `main.py` trên `zt-zip` để demo agent sinh test mới; dùng các case mở rộng làm phần phân tích failure case nếu cần.

## Ablation structure moi

Da them mot mat tien gon hon cho phan ablation:

```text
experiments/ablation/
  config.json
  full/main.cmd
  no-flow/main.cmd
  no-branch/main.cmd
  compare.cmd
  run_all.cmd
  _shared/ablation_tool.py
  results/
```

Y nghia:

- `full/main.cmd`: chay FaultLine day du flow reasoning + branch reasoning.
- `no-flow/main.cmd`: chay FaultLine bo buoc flow reasoning.
- `no-branch/main.cmd`: chay FaultLine bo buoc branch reasoning.
- `run_all.cmd`: chay lan luot ca 3 bien the.
- `compare.cmd`: chi tong hop lai ket qua da chay, khong goi LLM.
- `_shared/ablation_tool.py`: backend chung de tranh tao nhieu file lap lai.

Output:

```text
experiments/ablation/results/ablation_runs.csv
experiments/ablation/results/ablation_aggregate.csv
experiments/ablation/results/ablation_comparison.md
experiments/ablation/results/ablation_dashboard.html
experiments/ablation/results/success_by_variant.svg
experiments/ablation/results/time_by_variant.svg
experiments/ablation/results/cost_by_variant.svg
```

Mac dinh config dang chay demo local:

```text
dataset: demo-java
project: demo-path-traversal
model: demo-replay
```

Neu muon goi API that hoac chay tren benchmark official, sua `experiments/ablation/config.json`.

## Current checkpoint - 2026-06-01

Da hoan thanh cac phan sau:

- Ablation demo co 3 entrypoint rieng:
  - `experiments/ablation/full/main.cmd`
  - `experiments/ablation/no-flow/main.cmd`
  - `experiments/ablation/no-branch/main.cmd`
  - `experiments/ablation/run_all.cmd`
- Ket qua ablation hien tai:
  - Full FaultLine: 1/1 validation success.
  - No Flow: 1/1 validation success.
  - No Branch: 1/1 validation success.
  - Bao cao: `experiments/ablation/results/ablation_comparison.md`.
  - Dashboard: `experiments/ablation/results/ablation_dashboard.html`.
- Manual semantic inspection:
  - 2 case automatic `Correct` da duoc kiem tra semantics va gan `Correct-verified`.
  - Bao cao: `reports/manual_inspection/manual_inspection.md`.
- Paper-mode 100 case:
  - Bao cao dung 70 CWE-Bench-Java + 30 PrimeVul, khong dung 39 PrimeVul artifact du.
  - Bao cao: `reports/paper100/paper100_report.md`.
  - CWE chart: `reports/paper100/paper100_cwe_success.svg`.
  - Paper-style flow: `reports/visuals/paper_count_100_flow.svg`.
- PrimeVul Windows retry:
  - Da retry nhieu case PrimeVul tren Docker Windows.
  - Mot so case da chuyen tu Docker/BuildKit infra failure sang ket qua semantic `Incorrect` hoac `timeout`.
  - Bulk retry bi gioi han boi Docker Windows, nen cac row bi mat da duoc khoi phuc tu snapshot `reports/paper100/paper100_results.csv`.
  - Bao cao: `reports/primevul_retry_windows.md`.
- Local artifact dashboard:
  - Bao cao 109 artifact local: `reports/visuals/paper_full_windows_data_summary.md`.
  - Dashboard: `reports/visuals/paper_full_windows_dashboard.html`.

Ghi chu demo:

- CodeAct khong chay theo yeu cau.
- Ablation local hien dung `demo-replay` de demo on dinh, khong ton token API.
- Khi muon chay bang API that, sua `experiments/ablation/config.json` ve `freemodel-openai`.
- Docker CLI co the bi treo sau khi build PrimeVul nang tren Windows; neu gap, restart Docker Desktop roi chay lai tung case nho.

## Paper reproduction checkpoint - 2026-06-01 noon

Da bo sung tiep de bam sat paper hon:

- Them ablation variant thu tu:
  - `experiments/ablation/no-flow-no-branch/main.cmd`
  - flag thuc te: `--no_flow --no_branch`
  - `experiments/ablation/run_all.cmd` nay chay du 4 bien the.
- Ket qua ablation hien tai:
  - Full FaultLine: 1/1 success.
  - No Flow: 1/1 success.
  - No Branch: 1/1 success.
  - No Flow + No Branch: 0/1 success, validation incorrect do Docker build timeout trong local demo.
- Them paper reproduction entrypoint:
  - `experiments/paper-reproduction/run_paper100.cmd`
  - `experiments/paper-reproduction/regenerate_reports.cmd`
  - `experiments/paper-reproduction/status.cmd`
  - README: `experiments/paper-reproduction/README.md`
- `scripts/reproduce_paper_full_windows.py` nay co:
  - `--paper-mode`: chay dung paper-count 70 CWE-Bench-Java + 30 PrimeVul.
  - `--primevul-limit N`: gioi han PrimeVul theo thu tu `data/primevul/cwe_labels.tsv`.
- Them completion report:
  - `reports/paper_completion_report.md`
  - muc dich: kiem tra objective nao da complete, objective nao bi chan boi Windows Docker/PrimeVul.

Trang thai hien tai theo `experiments/paper-reproduction/status.ps1`:

- Paper-count result: 100 rows = 70 CWE-Bench-Java + 30 PrimeVul.
- CodeAct: bo qua theo yeu cau.
- PrimeVul clean reproduction: van bi chan mot phan boi Windows Docker, nen neu muon sat paper nhat thi chay `experiments/paper-reproduction/run_paper100.ps1` trong WSL2/Linux Docker.
