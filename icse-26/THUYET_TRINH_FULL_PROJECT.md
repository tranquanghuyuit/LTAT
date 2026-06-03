# Tai Lieu Thuyet Trinh Chi Tiet Project FaultLine

Project: `icse-26` va `icse-26-update`

Paper tham khao: **FaultLine: Automated Proof-of-Vulnerability Generation Using LLM Agents**

Muc tieu tai lieu:

- Giai thich day du project dang lam.
- Trinh bay dung workflow cua paper FaultLine.
- Giai thich cac thu muc, file, module quan trong.
- Dua ra cach demo bang UI.
- Dua ra bang so lieu va cach doc so lieu.
- So sanh FaultLine goc voi ban cai tien `icse-26-update`.
- Neu ro gioi han thuc nghiem de tranh bi hoi nguoc khi thuyet trinh.

---

## 1. Gioi Thieu De Tai

### 1.1. Bai toan

Trong thuc te, mot bao cao lo hong bao mat, vi du CVE advisory, thuong chi mo ta:

- loai lo hong la gi;
- version nao bi anh huong;
- mo ta tong quan cach khai thac;
- doi khi co patch sua loi.

Tuy nhien, bao cao do thuong khong co san **unit test chung minh loi**. Dieu nay gay kho khan cho developer:

- Khong biet input nao that su kich hoat duoc loi.
- Khong biet loi xay ra qua public API nao.
- Khong biet test co cham dung vulnerable function khong.
- Khong co regression test de kiem tra ban fix.

Project nay giai quyet bai toan:

> Tu mot bao cao vulnerability va source code that cua project, tu dong sinh ra Proof-of-Vulnerability unit test chay tren project that.

### 1.2. Proof-of-Vulnerability test la gi?

Proof-of-Vulnerability, viet tat PoV, la test dung de chung minh mot lo hong ton tai.

Mot PoV test dung can thoa cac yeu cau:

1. Goi code that cua project.
2. Dung input co kha nang kich hoat lo hong.
3. Di qua duong source-to-sink lien quan den vulnerability.
4. Build va run duoc.
5. Co oracle de xac dinh loi da xay ra.
6. Neu co coverage trace, test phai cham vulnerable method.

Vi du voi Zip Slip path traversal:

- Source: ten file trong archive, vi du `../outside.txt`.
- Public API: ham extract/unpack cua thu vien.
- Sink: thao tac ghi file ra filesystem.
- Oracle: neu file duoc ghi ra ngoai thu muc dich thi test fail.

---

## 2. Project Nay La Gi?

Project hien co hai phien ban:

| Thu muc | Vai tro |
| --- | --- |
| `icse-26` | Ban FaultLine goc, bam theo workflow cua paper |
| `icse-26-update` | Ban cai tien tu FaultLine goc, them multi-candidate source-to-sink va PoV contract |

Trong bao cao, co the goi:

- `icse-26`: **FaultLine Original**
- `icse-26-update`: **FaultLine Update**

### 2.1. Muc tieu cua `icse-26`

`icse-26` dung LLM agent de:

1. Doc advisory cua CVE.
2. Doc source code that cua project.
3. Tim source-to-sink path.
4. Tim branch condition.
5. Sinh unit test PoV.
6. Build va run bang Docker.
7. Xuat log, result, coverage trace, report.

### 2.2. Muc tieu cua `icse-26-update`

`icse-26-update` cai tien workflow bang cach:

1. Index project truoc.
2. Sinh nhieu candidate source-to-sink.
3. Cham diem candidate bang static evidence.
4. Tao PoV contract.
5. Dua contract vao reasoning/test generation.
6. Dung validation va coverage feedback de chon test tot hon.

Ten phuong phap cai tien:

```text
Coverage-Guided Multi-Candidate FaultLine
```

---

## 3. Cau Truc Project `icse-26`

Thu muc chinh:

```text
icse-26/
├── main.py
├── evaluate.py
├── Dockerfile
├── requirements.txt
├── .env
├── data/
├── results/
├── vuln_agent/
├── scripts/
├── experiments/
├── reports/
├── logs/
└── web_demo/
```

### 3.1. Bang vai tro cac thanh phan

| Thanh phan | Vai tro |
| --- | --- |
| `main.py` | Entrypoint chay LLM agent cho mot case |
| `evaluate.py` | Chay evaluation kieu paper: checkout, build, run, coverage |
| `Dockerfile` | Image chay agent hoac moi truong validation |
| `requirements.txt` | Python dependencies |
| `.env` | Cau hinh API key va model endpoint |
| `data/` | Benchmark, advisory, source code, workdir |
| `results/` | Generated patch/test artifact |
| `vuln_agent/` | Logic chinh cua FaultLine agent |
| `scripts/` | Script chay demo, replay, setup, report |
| `experiments/` | Ablation, paper reproduction, batch experiment |
| `reports/` | Bang so lieu, dashboard, evidence |
| `logs/` | Log chi tiet moi lan chay agent |
| `web_demo/` | Giao dien web demo |

---

## 4. Cac Module Chinh Cua FaultLine Original

Nam trong:

```text
icse-26/vuln_agent/modules/
```

Bao gom:

```text
flow_reasoning.py
branch_reasoning.py
test_gen.py
validation.py
```

### 4.1. `flow_reasoning.py`

Chuc nang:

- Yeu cau LLM doc advisory va source code.
- Tim source cua du lieu nguy hiem.
- Tim sink gay loi.
- Tim cac buoc trung gian source-to-sink.

Output mong muon:

```text
Source:
- file
- code
- variable
- role

Sink:
- file
- code
- variable
- role

Flow:
- source -> intermediate -> sink
```

Y nghia khi thuyet trinh:

> Day la buoc bien thong tin CVE thanh duong di du lieu trong chuong trinh.

### 4.2. `branch_reasoning.py`

Chuc nang:

- Doc source-to-sink path.
- Tim cac dieu kien `if`, `switch`, `try-catch`, validation check.
- Suy luan input can thoa dieu kien gi de di toi sink.

Vi du:

```text
if (value == null)
```

Neu can di tiep qua nhanh sau, input phai:

```text
value != null
```

Y nghia:

> Buoc nay giup LLM khong chi biet sink o dau, ma con biet input phai co dang nao de chay toi sink.

### 4.3. `test_gen.py`

Chuc nang:

- Dua advisory, source-to-sink path, branch condition vao prompt.
- Sinh unit test PoV.
- Test phai goi public API that cua project.
- Test khong duoc chi grep source code.
- Test khong duoc mo phong vulnerability bang code rieng.

Output:

- File test Java/C/C++ tuy dataset.
- Dockerfile hoac command can thiet de chay test.

### 4.4. `validation.py`

Chuc nang:

- Build project kem generated test.
- Run test bang Docker.
- Kiem tra test co fail dung tren vulnerable version khong.
- Neu fail do compile/runtime, tra feedback cho LLM sua test.

Y nghia:

> LLM noi dung la chua du. Test phai build/run that.

---

## 5. Workflow Cua FaultLine Original

Workflow tong quat:

```text
Advisory / CVE report
        ↓
LLM agent doc source code
        ↓
Flow reasoning
        ↓
Branch reasoning
        ↓
Test generation
        ↓
Docker build/run
        ↓
Validation / repair
        ↓
Log + result + report
```

### 5.1. Dau vao

Moi case can:

| Dau vao | Y nghia |
| --- | --- |
| Advisory JSON | Mo ta CVE, CWE, summary |
| Source code | Project that o vulnerable version |
| Patch/fix info | Dung de biet ham/vung code lien quan |
| Dockerfile | Moi truong build/run |
| Build info | Thong tin build tung case |

### 5.2. Dau ra

| Dau ra | Y nghia |
| --- | --- |
| Generated unit test | PoV test do LLM sinh |
| `log.json` | Log chi tiet cac buoc agent |
| Terminal output | Output de demo flow/branch/test/validation |
| Coverage trace | Bang chung test cham vulnerable method |
| Report CSV/Markdown | Bang so lieu |
| Dashboard HTML/SVG | Truc quan hoa |

---

## 6. Benchmark Va Du Lieu

Thu muc:

```text
icse-26/data/
├── cwe-bench-java/
├── primevul/
└── demo-java/
```

### 6.1. `cwe-bench-java`

Day la benchmark Java.

Noi dung:

```text
data/cwe-bench-java/
├── advisory/
├── project-sources/
├── workdir/
└── data/build_info.csv
```

| Thanh phan | Vai tro |
| --- | --- |
| `advisory/` | File JSON mo ta CVE |
| `project-sources/` | Source code that cua project |
| `workdir/` | Workspace khi agent chay |
| `build_info.csv` | Trang thai/cau hinh build |

### 6.2. `primevul`

Day la benchmark C/C++.

Trong project local, PrimeVul co the kho chay hon tren Windows vi:

- Docker/BuildKit loi voi mot so case.
- Build C/C++ mat thoi gian.
- Mot so environment khong on dinh tren Windows.

### 6.3. `demo-java`

Day la case demo nho, dung de:

- Chay live on dinh.
- Khong phu thuoc benchmark nang.
- Giai thich workflow cho nguoi xem.

Khi demo truoc giang vien, nen dung `demo-java` de chay live, sau do dung benchmark case de show evidence.

---

## 7. Cach Paper Danh Gia Ket Qua

Paper khong chi nhin xem LLM co tao file test hay khong.

Quy trinh cham test gom cac lop:

### 7.1. Lop 1: Intermediate reasoning

LLM phai xuat:

- source;
- sink;
- source-to-sink path;
- branch conditions;
- input constraints.

Muc dich:

> Cho thay LLM dang phan tich dung duong loi, khong bịa test mot cach mo ho.

### 7.2. Lop 2: Build

Test phai build duoc cung project that.

Neu:

- sai syntax;
- sai dependency;
- goi sai method;
- compile fail;

thi tinh la that bai.

### 7.3. Lop 3: Run

Test phai run tren vulnerable version.

Theo paper, PoV test tren vulnerable version phai trigger duoc loi.

Neu test pass binh thuong tren vulnerable version, no khong chung minh vulnerability.

### 7.4. Lop 4: Coverage

Paper instrument function de in ten method khi duoc goi.

Neu output co vulnerable method lien quan patch, thi test duoc tinh la cham vung loi.

Muc dich:

> Loai bo test nong, vi du chi doc source code hoac assert function ton tai.

### 7.5. Lop 5: Manual inspection

Con nguoi kiem tra:

- payload co dung ban chat vulnerability khong;
- public API co dung khong;
- oracle co hop ly khong;
- test co that su chung minh loi khong.

---

## 8. So Lieu Paper Goc

Theo paper, dataset gom:

| Dataset | So case |
| --- | ---: |
| CWE-Bench-Java | 70 |
| PrimeVul | 30 |
| Tong | 100 |

Ket qua paper neu so sanh FaultLine voi CodeAct:

| Tool | Tong success / 100 |
| --- | ---: |
| FaultLine | 16 |
| CodeAct | 9 |

Theo dataset:

| Dataset | FaultLine | CodeAct |
| --- | ---: | ---: |
| CWE-Bench-Java | 15 / 70 | 9 / 70 |
| PrimeVul | 1 / 30 | 0 / 30 |

Trong do, do yeu cau do an cua minh:

- Khong can chay CodeAct.
- Tap trung vao FaultLine va ban cai tien.
- Can co giai thich ro rang neu khong tai hien duoc y het paper do Windows/Docker/API.

---

## 9. So Lieu Local Hien Co Trong Project

Project local da co report tai:

```text
icse-26/reports/paper100/paper100_report.md
```

Day la report chuan hoa theo dung paper-count:

```text
70 CWE-Bench-Java + 30 PrimeVul = 100 cases
```

### 9.1. Dataset summary local

| Dataset | Total | Correct | Success rate | Incorrect | Evaluate failed | Recreate failed | Infra failed | Timeout |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CWE-Bench-Java | 70 | 2 | 2.9% | 28 | 2 | 1 | 37 | 0 |
| PrimeVul | 30 | 0 | 0.0% | 4 | 0 | 1 | 15 | 10 |

### 9.2. Cach giai thich so lieu nay

Can noi ro:

> Day la ket qua local tren may Windows/Docker cua do an, khong phai ket qua paper goc. Nhieu case bi `infra_failed` hoac `timeout`, nghia la bi chan boi moi truong build/Docker/API, khong duoc tinh la loi semantic cua phuong phap.

Khong nen noi:

> FaultLine chi dung 2/100 nen paper sai.

Nen noi:

> Trong moi truong local Windows, reproduction bi gioi han boi Docker/BuildKit, Maven dependency va timeout. Vi vay local report duoc dung de minh hoa pipeline va cach tinh so lieu, khong dung de thay the ket qua paper goc.

### 9.3. CWE breakdown local

Mot so dong quan trong:

| CWE | Total | Correct | Success rate | Reached vulnerable method | Reach rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| CWE-22 | 47 | 2 | 4.3% | 6 | 12.8% |
| CWE-78 | 11 | 0 | 0.0% | 1 | 9.1% |
| CWE-79 | 18 | 0 | 0.0% | 1 | 5.6% |
| CWE-94 | 25 | 0 | 0.0% | 1 | 4.0% |

Y nghia:

- CWE-22 la nhom path traversal/Zip Slip, co case demo tot.
- Mot so CWE khac co reach vulnerable method nhung chua thanh cong semantic.
- Reach vulnerable method khong dong nghia correct, no chi la mot lop evidence.

---

## 10. Case Demo Quan Trong

### 10.1. Case 1: zt-zip

Project:

```text
zeroturnaround__zt-zip_CVE-2018-1002201_1.12
```

Loai loi:

```text
CWE-22 Path Traversal / Zip Slip
```

Y tuong khai thac:

- Tao ZIP archive co entry:

```text
../outside-target-dir.txt
```

- Goi API that:

```text
ZipUtil.unpack(maliciousZip, targetDir)
```

- Neu vulnerable, file bi ghi ra ngoai `targetDir`.

Source-to-sink:

| Buoc | Code/vai tro | Y nghia |
| --- | --- | --- |
| Source | ZIP entry `../outside-target-dir.txt` | Input do attacker kiem soat |
| Public API | `ZipUtil.unpack(...)` | Goi code that cua project |
| Vulnerable method | `Unpacker.process(...)` | Method lien quan patch |
| Sink | `FileUtils.copy(in, file)` | Ghi file ra filesystem |
| Oracle | Kiem tra outside file ton tai | Chung minh path traversal |

Lenh replay coverage:

```powershell
python scripts\replay_evaluation_trace.py --dataset cwe-bench-java --project zeroturnaround__zt-zip_CVE-2018-1002201_1.12 --mode replay
```

### 10.2. Case 2: plexus-archiver

Project:

```text
codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5
```

Loai loi:

```text
CWE-22 Zip Slip path traversal
```

Payload:

```text
../canary.txt
```

Y nghia:

- Day la case benchmark that.
- Dung de demo paper-style coverage trace.
- Phu hop de chung minh test khong chi la mo phong.

Lenh replay:

```powershell
python scripts\replay_evaluation_trace.py --dataset cwe-bench-java --project codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5 --mode replay
```

---

## 11. Giao Dien Web Demo

### 11.1. FaultLine Original UI

Chay:

```powershell
cd "D:\UIT\Lap_Trinh_An_Toan\Đồ Án\icse-26"
.\web_demo\run_web_demo.ps1
```

Mo:

```text
http://127.0.0.1:8765
```

Chuc nang:

- Chon dataset.
- Chon case.
- Chon mode:
  - Full
  - No Flow
  - No Branch
- Replay log.
- Run live.
- Coverage trace.
- Xem terminal output trong browser.

### 11.2. FaultLine Update UI

Chay:

```powershell
cd "D:\UIT\Lap_Trinh_An_Toan\Đồ Án\icse-26-update"
.\web_demo\run_web_demo.ps1
```

Mo:

```text
http://127.0.0.1:8766
```

Chuc nang them:

- Chon update mode:
  - Full
  - No Flow
  - No Branch
  - Contract
- Xem candidate discovery.
- Xem PoV contract.
- Xem validation output.

### 11.3. Trang thai smoke test

Hai web demo da duoc smoke test:

| UI | Port | Ket qua |
| --- | ---: | --- |
| FaultLine Original | 8765 | Pass |
| FaultLine Update | 8766 | Pass |

Smoke test da kiem tra:

- Load home page.
- Load danh sach case.
- Load paper100 summary.
- Replay cac mode.
- Live demo voi `demo-java`.
- Coverage trace cho 2 benchmark case.

Luu y:

> Smoke test khong co nghia moi benchmark case deu live pass. No chi chung minh UI va cac nut demo chinh hoat dong.

---

## 12. FaultLine Update: Phuong Phap Cai Tien

### 12.1. Van de cua FaultLine goc

FaultLine goc phu thuoc nhieu vao mot lan suy luan source-to-sink cua LLM.

Neu LLM:

- chon sai public API;
- chon sai source;
- chon sai sink;
- bo sot branch condition;
- viet test theo duong khong cham vulnerable method;

thi ca pipeline de fail.

### 12.2. Y tuong cai tien

Thay vi tin ngay vao mot source-to-sink path, ban update lam:

```text
Project indexing
        ↓
Multi-candidate source-to-sink discovery
        ↓
Static evidence scoring
        ↓
PoV contract
        ↓
LLM reasoning/test generation
        ↓
Coverage-guided validation
        ↓
Chon test tot nhat
```

### 12.3. Cac file quan trong trong `icse-26-update`

| File | Vai tro |
| --- | --- |
| `main_update.py` | Entrypoint cua workflow update |
| `vuln_agent/modules/multi_candidate.py` | Sinh va cham diem candidate source-to-sink |
| `vuln_agent/modules/coverage_validation.py` | Validation co coverage feedback |
| `scripts/run_update_case_detailed.py` | Chay 1 case update, output chi tiet |
| `scripts/batch_run_faultline.py` | Chay nhieu case |
| `scripts/summarize_batch_results.py` | Tong hop ket qua batch |
| `web_demo/` | UI update |

### 12.4. PoV contract la gi?

PoV contract la artifact trung gian, ghi ro:

- source API;
- sink;
- payload hint;
- oracle hint;
- coverage target;
- vi sao candidate duoc chon.

Vi du voi `zt-zip`:

| Thanh phan | Gia tri |
| --- | --- |
| Source API | `ZipUtil.unpack(File zip, File outputDir)` |
| Sink | `new File(outputDir, name)` va `FileUtils.copy(in, file)` |
| Payload | `../faultline-pov.txt` |
| Oracle | File bi ghi ra ngoai target directory |
| Coverage target | `ZipUtil,unpack`, `Unpacker,process` |

Y nghia:

> Contract ep LLM sinh test bam vao evidence cu the, thay vi viet test tu do.

---

## 13. So Sanh FaultLine Original Va FaultLine Update

Ket qua subset hien co nam tai:

```text
icse-26-update/reports/comparison_ztzip_freemodel/baseline_vs_update_tables.md
```

Scope:

- Dataset: `cwe-bench-java`
- Case: `zeroturnaround__zt-zip_CVE-2018-1002201_1.12`
- Model: `freemodel-openai`
- Variants: full, no-flow, no-branch, no-flow-no-branch

### 13.1. Overview

| Method | Dataset | Cases | Runs | Test gen OK | Build OK | Vulnerable run fail | Coverage hit | Success | Success rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FaultLine Original | cwe-bench-java | 1 | 4 | 1 | 1 | 1 | 0 | 1 | 25.0% |
| FaultLine Update | cwe-bench-java | 1 | 4 | 2 | 2 | 2 | 2 | 2 | 50.0% |

Cach giai thich:

- Ban goc co 1/4 run thanh cong.
- Ban update co 2/4 run thanh cong.
- Ban update co coverage hit ro hon vi co candidate/contract.
- Day la subset 1 case, khong du de ket luan toan benchmark, nhung du de demo cai tien workflow.

### 13.2. Failure breakdown

| Method | Runs | Success | Build failed | LLM/API failed | Timeout | Test generation failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FaultLine Original | 4 | 1 | 0 | 0 | 0 | 3 |
| FaultLine Update | 4 | 2 | 0 | 1 | 0 | 1 |

Nhan xet:

- Ban goc fail chu yeu o test generation khi bo bot reasoning.
- Ban update co 1 loi API va 1 loi test generation.
- Khi thanh cong, ban update cung cap source/sink/payload/coverage ro hon.

### 13.3. Ablation

| Variant | Original success | Update success |
| --- | ---: | ---: |
| Full | 1/1 | 1/1 |
| No Flow | 0/1 | 0/1 |
| No Branch | 0/1 | 0/1 |
| No Flow + No Branch | 0/1 | 1/1 |

Nhan xet:

- Ban update co loi the o mode `No Flow + No Branch` vi van con PoV contract.
- Dieu nay minh hoa gia tri cua contract: ngay ca khi bo flow/branch reasoning, test generator van co source, sink, payload, oracle.

### 13.4. Per-case evidence

| Method | Variant | Source | Sink | Payload | Coverage hit | Validation |
| --- | --- | --- | --- | --- | --- | --- |
| Original | Full | Khong trich xuat ro | Khong trich xuat ro | `../` traversal | No | Success |
| Update | Full | `ZipUtil.unpack` | `Unpacker.process:1152` | `../faultline-pov.txt` | Yes | Success |
| Update | Contract | `ZipUtil.unpack` | `Unpacker.process:1152` | `../faultline-pov.txt` | Yes | Success |

Ket luan subset:

> Ban update khong chi tang so run thanh cong trong subset zt-zip, ma con tao evidence ro hon: source, sink, payload va coverage target.

---

## 14. Batch Run Nhieu Case

Ban update co batch runner:

```text
icse-26-update/scripts/batch_run_faultline.py
```

Va summary:

```text
icse-26-update/scripts/summarize_batch_results.py
```

File ket qua:

```text
icse-26-update/reports/batch/batch_summary.md
```

### 14.1. Ket qua batch hien tai

| Method | Variant | Total | Success | Timeout | Build failed | LLM/API failed | Validation incorrect |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| update | no-flow-no-branch | 2 | 0 | 1 | 0 | 1 | 0 |

Per-case:

| Project | Status | Giai thich |
| --- | --- | --- |
| `DSpace__DSpace_CVE-2016-10726_4.4` | `llm_api_failed` | Provider LLM tra output loi/timeout |
| `DSpace__DSpace_CVE-2022-31195_5.10` | `timeout` | Docker/Maven build qua lau |

### 14.2. Cach giai thich batch result

Khong nen noi:

> Ban update fail 2 case nen method kem.

Nen noi:

> Batch runner da chay that tung case va luu raw terminal log. Hai case nay chua ket luan semantic vi bi chan boi API va Docker timeout. Dieu nay cho thay project co co che phan loai failure de tach loi ha tang khoi loi phuong phap.

### 14.3. Cach chay batch

Chay update nhieu case:

```powershell
cd "D:\UIT\Lap_Trinh_An_Toan\Đồ Án\icse-26-update"
experiments\batch\run_update_many_cases.cmd
```

Chay so sanh original vs update:

```powershell
cd "D:\UIT\Lap_Trinh_An_Toan\Đồ Án\icse-26-update"
experiments\batch\run_baseline_vs_update_many_cases.cmd
```

Tong hop lai:

```powershell
experiments\batch\summarize_results.cmd
```

---

## 15. Cach Demo De On Dinh

### 15.1. Demo 1: FaultLine Original UI

Mo:

```text
http://127.0.0.1:8765
```

Lua chon:

```text
Dataset: demo-java
Case: demo-path-traversal
Mode: Full
Action: Run live hoac Replay log
```

Muc dich:

- Show workflow day du.
- Show output FLOW, CONDITIONS, TEST, VALIDATION.
- Chay on dinh hon benchmark live.

### 15.2. Demo 2: Coverage trace benchmark

Lua chon:

```text
Dataset: cwe-bench-java
Case: zeroturnaround__zt-zip_CVE-2018-1002201_1.12
Action: Paper coverage trace
```

Muc dich:

- Show build/run/coverage theo paper.
- Chung minh test chay tren project that.
- Show vulnerable method reached.

### 15.3. Demo 3: FaultLine Update UI

Mo:

```text
http://127.0.0.1:8766
```

Lua chon:

```text
Dataset: cwe-bench-java
Case: zeroturnaround__zt-zip_CVE-2018-1002201_1.12
Mode: Contract hoac Full
Action: Replay update hoac Run update live
```

Muc dich:

- Show candidate discovery.
- Show PoV contract.
- Show source/sink/payload/oracle.
- So sanh workflow update voi original.

---

## 16. Diem Can Nhan Manh Khi Thuyet Trinh

### 16.1. Khong phai pentest scanner

Noi:

> Cong cu nay khong phai la scanner quet endpoint. No doc advisory va source code, sau do sinh unit test PoV de chung minh vulnerability trong project.

### 16.2. Test phai chay code that

Noi:

> Paper khong chap nhan test chi grep source code, chi assert function ton tai, hoac mo phong loi bang code rieng. Test phai goi API that cua project va build/run bang Docker.

### 16.3. Correct khong chi dua vao LLM

Noi:

> Correct duoc xac dinh qua nhieu lop: intermediate reasoning, build, run, coverage trace va manual inspection.

### 16.4. So lieu local khac paper la hop ly

Noi:

> Ket qua paper duoc chay trong moi truong tac gia. Local Windows reproduction bi anh huong boi Docker, Maven, BuildKit va API. Do do em tach `infra_failed`, `timeout`, `llm_api_failed` ra khoi semantic failure.

---

## 17. Han Che Hien Tai

| Han che | Nguyen nhan |
| --- | --- |
| Khong phai moi benchmark case deu live pass | API LLM, Docker, Maven, timeout |
| PrimeVul kho chay tren Windows | C/C++ build va Docker/BuildKit |
| Local result khac paper | Khac moi truong thuc nghiem |
| Manual inspection chua tu dong 100% | Can con nguoi kiem tra semantic exploit |
| Subset so sanh update con nho | Moi co zt-zip va mot so batch attempt |

Day la diem can noi thang khi bi hoi.

---

## 18. Mapping Voi Tieu Chi Cham Diem

### 18.1. Tieu chi 1: Hieu ngu canh va bai toan

Can trinh bay:

- Vulnerability report thieu PoV test.
- Developer can test that de chung minh va regression.
- FaultLine dung LLM agent de sinh PoV unit test.

### 18.2. Tieu chi 2: Giai thich phuong phap

Can trinh bay:

- LLM agent.
- Tool-augmented code reading.
- Source-to-sink reasoning.
- Branch-condition reasoning.
- Test generation.
- Docker validation.
- Coverage trace.
- Feedback repair.

### 18.3. Tieu chi 3: Hien thuc va demo

Can demo:

- UI `icse-26`.
- UI `icse-26-update`.
- Case `demo-java` live.
- Case `zt-zip` coverage trace.
- Report/bang so lieu.

### 18.4. Tieu chi 4: Diem cong cai tien

Can trinh bay:

- `Coverage-Guided Multi-Candidate FaultLine`.
- Multi-candidate discovery.
- Static evidence scoring.
- PoV contract.
- Contract giup mode `no-flow-no-branch` van co kha nang thanh cong trong subset zt-zip.

---

## 19. Cau Tra Loi Cho Cac Cau Hoi De Bi Hoi

### Hoi: Vi sao khong chay duoc tat ca case live?

Tra loi:

> Vi moi case la mot project that, co build system va dependency rieng. Khi chay live can LLM API, Docker, Maven va timeout du on dinh. Tren Windows, mot so case bi Docker/BuildKit hoac Maven timeout. Vi vay project co batch runner de phan loai ro `timeout`, `infra_failed`, `llm_api_failed`, khong tron voi semantic failure.

### Hoi: Lam sao biet test dung?

Tra loi:

> Khong dua vao loi noi cua LLM. Test dung phai build duoc, run tren project that, trigger loi tren vulnerable version, cham vulnerable method qua coverage trace, va duoc manual inspection ve payload/API/oracle.

### Hoi: Neu LLM bịa source/sink thi sao?

Tra loi:

> Ban goc co rui ro do. Ban update giam rui ro bang cach index project, sinh nhieu candidate, cham diem bang static evidence, tao PoV contract roi moi dua cho LLM sinh test.

### Hoi: Ban update tot hon o dau?

Tra loi:

> Tot hon o workflow va evidence. No khong tin vao mot source-to-sink duy nhat, ma sinh nhieu candidate, cham diem, tao contract. Trong subset zt-zip, update thanh cong 2/4 run so voi original 1/4 va co coverage hit ro hon.

### Hoi: Ket qua local 2/100 co mau thuan paper 16/100 khong?

Tra loi:

> Khong. Ket qua paper chay trong moi truong tac gia. Local reproduction tren Windows co nhieu case bi infra_failed va timeout, nen khong phai semantic comparison truc tiep. Em dung local result de minh hoa quy trinh tinh so lieu va tach ro loi ha tang.

---

## 20. Ket Luan

Project da hien thuc duoc cac thanh phan chinh cua FaultLine:

- Doc advisory va source code.
- LLM agent reasoning.
- Source-to-sink analysis.
- Branch-condition reasoning.
- Sinh PoV unit test.
- Docker build/run validation.
- Coverage trace.
- Report va dashboard.
- UI demo.

Ban update them cai tien:

- Multi-candidate discovery.
- Static evidence scoring.
- PoV contract.
- Coverage-guided validation.
- Batch runner va summary ro hon.

Ket luan co the noi:

> Do an da tai hien workflow cot loi cua FaultLine va bo sung mot cai tien theo huong Coverage-Guided Multi-Candidate. He thong co the demo bang UI, replay coverage trace theo paper, sinh va validation PoV test tren case demo/local, dong thoi co report de so sanh original va update tren subset thuc nghiem.

