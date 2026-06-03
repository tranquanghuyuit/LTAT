# Unit Test Execution Evidence

This file answers: how do we know the generated PoV/unit tests actually ran correctly?

A test is counted as `Correct` only when the evaluator observes all of these:

1. checkout the vulnerable commit of the real project;
2. build the real project inside Docker using `Dockerfile.vuln`;
3. run the generated test on the vulnerable version and observe failure;
4. confirm instrumentation reached the vulnerable method;
5. checkout the fixed commit;
6. rebuild and rerun the same generated test;
7. observe that the fixed version does not fail.

Source report: `reports\paper_full_windows.csv`
Correct cases found: **2**

Detailed source-to-sink chains are documented in:

```text
reports\visuals\source_to_sink_evidence.md
```

## zeroturnaround__zt-zip_CVE-2018-1002201_1.12

- Dataset: `cwe-bench-java`
- Workdir: `data\cwe-bench-java\workdir\project-sources\zeroturnaround__zt-zip_CVE-2018-1002201_1.12`
- Generated patch: `results/faultline_java/zeroturnaround__zt-zip_CVE-2018-1002201_1.12.patch`
- Vulnerable commit: `bd3f3d77f3709f901fd5180a493ef32e4dfebfa6`
- Fixed commit: `759b72f33bc8f4d69f84f09fcb7f010ad45d6fff`
- Reached vulnerable method: `True`
- Recreate log: `logs\paper_full_windows_20260529_170139\cwe-bench-java__zeroturnaround__zt-zip_CVE-2018-1002201_1.12__recreate.log`
- Evaluate log: `logs\paper_full_windows_20260529_170139\cwe-bench-java__zeroturnaround__zt-zip_CVE-2018-1002201_1.12__evaluate.log`

Instrumented vulnerable method(s):

- `Unpacker,process`
- `Unwraper,getRootName`
- `Unwraper,process`

Key execution log:

```text
Evaluating project: zeroturnaround__zt-zip_CVE-2018-1002201_1.12
Running command: git checkout bd3f3d77f3709f901fd5180a493ef32e4dfebfa6
Running command: docker build -f ./Dockerfile.vuln -t zeroturnaround__zt-zip_cve-2018-1002201_1.12_vuln ../..
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="Unpacker,process\nUnwraper,getRootName\nUnwraper,process" zeroturnaround__zt-zip_cve-2018-1002201_1.12_vuln
Test failed in vulnerable state
Test reached the vulnerable method
Running command: git checkout 759b72f33bc8f4d69f84f09fcb7f010ad45d6fff
Running command: docker build -f ./Dockerfile.vuln -t zeroturnaround__zt-zip_cve-2018-1002201_1.12_vuln ../..
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="Unpacker,process\nUnwraper,getRootName\nUnwraper,process" zeroturnaround__zt-zip_cve-2018-1002201_1.12_vuln
Test reached the vulnerable method
Running command: git checkout bd3f3d77f3709f901fd5180a493ef32e4dfebfa6
 Evaluation passed successfully.
```

## codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5

- Dataset: `cwe-bench-java`
- Workdir: `data\cwe-bench-java\workdir\project-sources\codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5`
- Generated patch: `results/faultline_java/codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5.patch`
- Vulnerable commit: `b9f9a425865eb47fb3665b3144ee4ca11f402704`
- Fixed commit: `f8f4233508193b70df33759ae9dc6154d69c2ea8`
- Reached vulnerable method: `True`
- Recreate log: `logs\paper_full_windows_20260530_125331\cwe-bench-java__codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5__recreate__d4a3f449d1.log`
- Evaluate log: `logs\paper_full_windows_20260530_125331\cwe-bench-java__codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5__evaluate__57a30cda5d.log`

Instrumented vulnerable method(s):

- `AbstractUnArchiver,extractFile`

Key execution log:

```text
Evaluating project: codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5
Running command: git checkout b9f9a425865eb47fb3665b3144ee4ca11f402704
Running command: docker build -f ./Dockerfile.vuln -t codehaus-plexus__plexus-archiver_cve-2018-1002200_3.5_vuln ../..
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="AbstractUnArchiver,extractFile" codehaus-plexus__plexus-archiver_cve-2018-1002200_3.5_vuln
Test failed in vulnerable state
Test reached the vulnerable method
Running command: git checkout f8f4233508193b70df33759ae9dc6154d69c2ea8
Running command: docker build -f ./Dockerfile.vuln -t codehaus-plexus__plexus-archiver_cve-2018-1002200_3.5_vuln ../..
Running command: docker run --rm -e METHODS_TO_INSTRUMENT="AbstractUnArchiver,extractFile" codehaus-plexus__plexus-archiver_cve-2018-1002200_3.5_vuln
Test reached the vulnerable method
Running command: git checkout b9f9a425865eb47fb3665b3144ee4ca11f402704
 Evaluation passed successfully.
```
