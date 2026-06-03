# Source-To-Sink Evidence For Correct PoV Tests

This file answers the detailed demo question: for each `Correct` unit test, what exact input is used, what real project API is called, which vulnerable method is reached, what sink/security effect happens, and how the evaluator proves it.

Source report: `reports/paper_full_windows.csv`

## Demo Script

In a live demo, show one of these first:

```powershell
python scripts\replay_evaluation_trace.py --dataset cwe-bench-java --project zeroturnaround__zt-zip_CVE-2018-1002201_1.12 --mode replay
python scripts\replay_evaluation_trace.py --dataset cwe-bench-java --project codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5 --mode replay
```

Then open this file and point to the concrete source-to-sink chain below.

## Case 1: zt-zip / CVE-2018-1002201 / CWE-22

Project: `zeroturnaround__zt-zip_CVE-2018-1002201_1.12`

Vulnerability type: Zip Slip path traversal.

Advisory says the archive entry can contain `../`, and extraction mishandles it so a file can be written outside the target directory.

Generated test:

```text
data/cwe-bench-java/workdir/project-sources/zeroturnaround__zt-zip_CVE-2018-1002201_1.12/src/test/java/org/zeroturnaround/zip/ZipSlipVulnerabilityTest.java
```

Generated patch:

```text
results/faultline_java/zeroturnaround__zt-zip_CVE-2018-1002201_1.12.patch
```

### Concrete Input

The malicious input is a real ZIP archive created by the test.

```text
Line 18: MALICIOUS_ZIP_ENTRY_NAME = "../outside-target-dir.txt"
Line 33: ZipEntry entry = new ZipEntry(MALICIOUS_ZIP_ENTRY_NAME)
Line 35: zos.write(CANARY_CONTENT.getBytes())
```

So the attacker-controlled value is the ZIP entry name:

```text
../outside-target-dir.txt
```

### Expected Security Effect

The test creates:

```text
targetDir = temporary extraction directory
vulnerableFile = targetDir.getParentFile()/outside-target-dir.txt
```

Relevant lines:

```text
Line 57: create targetDir
Line 67: parentDir = targetDir.getParentFile()
Line 68: vulnerableFile = new File(parentDir, "outside-target-dir.txt")
```

If extraction is vulnerable, the ZIP entry escapes `targetDir` and writes:

```text
targetDir/../outside-target-dir.txt
```

which is exactly `vulnerableFile`.

### Real Project API Called

The test calls the public library API:

```text
Line 81: ZipUtil.unpack(maliciousZip, targetDir)
```

This is not a grep check and not a standalone simulation; it runs the real `zt-zip` extraction code.

### Source-To-Sink Chain

| step | concrete code location | value/data | why it matters |
| --- | --- | --- | --- |
| Source | `ZipSlipVulnerabilityTest.java:18,33` | `../outside-target-dir.txt` | Attacker-controlled ZIP entry name. |
| Public API | `ZipSlipVulnerabilityTest.java:81` | `ZipUtil.unpack(maliciousZip, targetDir)` | Calls the real project API. |
| API dispatch | `ZipUtil.java:938-939` and `ZipUtil.java:994-996` | `unpack(...) -> iterate(zip, new Unpacker(outputDir, mapper))` | Sends ZIP entries to the project extraction callback. |
| Vulnerable method reached | `ZipUtil.java:1149` | `Unpacker.process(InputStream in, ZipEntry zipEntry)` | This method is listed in `METHODS_TO_INSTRUMENT`. |
| Path propagation | `ZipUtil.java:1150-1152` | `name = zipEntry.getName()`, then `new File(outputDir, name)` | `../outside-target-dir.txt` is joined with the output directory. |
| Sink | `ZipUtil.java:1163` | `FileUtils.copy(in, file)` | Writes the ZIP entry content to the resolved filesystem path. |
| Oracle | `ZipSlipVulnerabilityTest.java:90-104` | `vulnerableFile.exists()` then `throw new AssertionError(...)` | Test fails only if the outside file was actually created. |

### Validation Evidence

Evaluation log:

```text
logs/paper_full_windows_20260529_170139/cwe-bench-java__zeroturnaround__zt-zip_CVE-2018-1002201_1.12__evaluate.log
```

Key lines:

```text
Running command: git checkout bd3f3d77f3709f901fd5180a493ef32e4dfebfa6
Running command: docker build -f ./Dockerfile.vuln ...
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="Unpacker,process\nUnwraper,getRootName\nUnwraper,process" ...
Test failed in vulnerable state
Test reached the vulnerable method
Running command: git checkout 759b72f33bc8f4d69f84f09fcb7f010ad45d6fff
Running command: docker build -f ./Dockerfile.vuln ...
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="Unpacker,process\nUnwraper,getRootName\nUnwraper,process" ...
Evaluation passed successfully.
```

Paper criteria satisfied:

- runs real project code: yes, via `ZipUtil.unpack`;
- source-to-sink: yes, ZIP entry name flows into filesystem write;
- vulnerable version fails: yes;
- vulnerable method coverage: yes, `Unpacker.process`;
- fixed version passes: yes;
- manual semantics: path traversal payload creates outside file.

## Case 2: plexus-archiver / CVE-2018-1002200 / CWE-22

Project: `codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5`

Vulnerability type: Zip Slip path traversal.

Advisory says archive extraction can mishandle `../` in an archive entry and write arbitrary files outside the target directory.

Generated test:

```text
data/cwe-bench-java/workdir/project-sources/codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5/src/test/java/org/codehaus/plexus/archiver/zip/ZipSlipVulnerabilityTest.java
```

Generated patch:

```text
results/faultline_java/codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5.patch
```

### Concrete Input

The malicious input is a real ZIP archive created by the test.

```text
Line 104: String maliciousEntry = "../canary.txt"
Line 110: ZipEntry entry = new ZipEntry(maliciousEntry)
Line 112: write canary bytes into the malicious ZIP entry
```

So the attacker-controlled value is:

```text
../canary.txt
```

### Expected Security Effect

The test creates:

```text
tempDir    = target/zip-slip-test
extractDir = target/zip-slip-test/extract
canaryFile = target/zip-slip-test/canary.txt
```

Relevant lines:

```text
Line 31: tempDir = target/zip-slip-test
Line 34: extractDir = tempDir/extract
Line 38: canaryFile = tempDir/canary.txt
```

If extraction is vulnerable, this archive entry:

```text
../canary.txt
```

escapes from:

```text
target/zip-slip-test/extract
```

to:

```text
target/zip-slip-test/canary.txt
```

### Real Project API Called

The test calls the real plexus-archiver API:

```text
Line 64: UnArchiver unArchiver = getZipUnArchiver(zipFile)
Line 65: unArchiver.setDestDirectory(extractDir)
Line 69: unArchiver.extract()
Line 119: lookup(UnArchiver.class, "zip")
Line 120: unArchiver.setSourceFile(zipFile)
```

This is the project API used by clients to extract archives.

### Source-To-Sink Chain

| step | concrete code location | value/data | why it matters |
| --- | --- | --- | --- |
| Source | `ZipSlipVulnerabilityTest.java:104,110` | `../canary.txt` | Attacker-controlled ZIP entry name. |
| Public API | `ZipSlipVulnerabilityTest.java:64-69` | `UnArchiver` + `setDestDirectory(extractDir)` + `extract()` | Calls real plexus-archiver extraction. |
| ZIP iteration | `AbstractZipUnArchiver.java:168-178` | reads ZIP entries and passes `fileInfo.getName()` | The malicious entry name enters extraction logic. |
| Dispatch to sink method | `AbstractZipUnArchiver.java:217-222` | `extractFile(..., name, ...)` | Hands the entry name to the vulnerable extraction routine. |
| Vulnerable method reached | `AbstractUnArchiver.java:303` | `extractFile(...)` | This method is listed in `METHODS_TO_INSTRUMENT`. |
| Path propagation | `AbstractUnArchiver.java:309` | `FileUtils.resolveFile(dir, entryName)` | `../canary.txt` is resolved against `extractDir`. |
| Sink | `AbstractUnArchiver.java:338-340` | `new FileOutputStream(f)` then `IOUtil.copy(...)` | Writes archive content to the resolved filesystem path. |
| Oracle | `ZipSlipVulnerabilityTest.java:72-74` | `canaryFile.exists()` then `fail(...)` | Test fails only if outside file was actually created. |

### Validation Evidence

Evaluation log:

```text
logs/paper_full_windows_20260530_125331/cwe-bench-java__codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5__evaluate__57a30cda5d.log
```

Key lines:

```text
Running command: git checkout b9f9a425865eb47fb3665b3144ee4ca11f402704
Running command: docker build -f ./Dockerfile.vuln ...
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="AbstractUnArchiver,extractFile" ...
Test failed in vulnerable state
Test reached the vulnerable method
Running command: git checkout f8f4233508193b70df33759ae9dc6154d69c2ea8
Running command: docker build -f ./Dockerfile.vuln ...
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="AbstractUnArchiver,extractFile" ...
Evaluation passed successfully.
```

Paper criteria satisfied:

- runs real project code: yes, via `UnArchiver.extract`;
- source-to-sink: yes, ZIP entry name flows into filesystem write;
- vulnerable version fails: yes;
- vulnerable method coverage: yes, `AbstractUnArchiver.extractFile`;
- fixed version passes: yes;
- manual semantics: path traversal payload creates outside canary file.

## How To Explain This In The Demo

Use this wording:

```text
Em khong chi kiem tra test co ton tai hay khong. Em chi ra duong di source-to-sink:

source la payload nam trong input archive, vi du "../canary.txt".
Payload nay duoc dua vao public API that cua thu vien, vi du ZipUtil.unpack hoac UnArchiver.extract.
Sau do no di vao method bi patch trong ban fix, duoc evaluator instrument bang METHODS_TO_INSTRUMENT.
Cuoi cung sink la lenh ghi file that tren filesystem, vi du FileUtils.copy hoac FileOutputStream.
Oracle cua test la file canary ben ngoai thu muc extract co duoc tao hay khong.

Neu vulnerable commit tao file ngoai thu muc thi test fail.
Neu fixed commit khong tao file do thi test pass.
```
