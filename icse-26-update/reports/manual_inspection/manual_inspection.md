# Manual Semantic Inspection

This report upgrades automatic `Correct` results into `Correct-verified` only when the generated PoV test matches the vulnerability semantics.

For CWE-22 / Zip Slip, the checklist is:

1. malicious payload contains path traversal such as `../`;
2. test calls the project/library API, not a standalone simulation;
3. test checks the security effect, e.g. file written outside extraction directory;
4. vulnerable behavior fails the test;
5. fixed/secure behavior is allowed to pass.

| project | cwe | auto | reached method | semantic verdict | API | notes |
| --- | --- | --- | --- | --- | --- | --- |
| zeroturnaround__zt-zip_CVE-2018-1002201_1.12 | CWE-22 | Correct | True | Correct-verified | ZipUtil.unpack, read, write | payload uses ../ path traversal; checks outside/canary file side effect; marks vulnerable behavior as test failure; allows secure/fixed behavior to pass; calls project API: ZipUtil.unpack, read, write |
| codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5 | CWE-22 | Correct | True | Correct-verified | unArchiver.extract, write | payload uses ../ path traversal; checks outside/canary file side effect; marks vulnerable behavior as test failure; allows secure/fixed behavior to pass; calls project API: unArchiver.extract, write |
