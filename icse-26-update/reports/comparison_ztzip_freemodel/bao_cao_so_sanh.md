# Báo cáo số liệu so sánh FaultLine gốc và FaultLine Update

Phạm vi thực nghiệm: 1 case benchmark `zeroturnaround__zt-zip_CVE-2018-1002201_1.12` thuộc `CWE-22`, chạy trên `cwe-bench-java`, model `freemodel-openai`.

Ghi chú: cột `Manual Correct` vẫn để `manual_required` vì bước manual inspection theo paper không thể kết luận hoàn toàn bằng script. Các số liệu còn lại lấy từ log thật: `log.json`, `output.txt`, Docker build/run và coverage instrumentation.

## Bảng 1. Tổng quan

| Phương pháp | Dataset | Số case | Số run | TestGen OK | Build OK | Vulnerable run fail | Coverage hit | Correct | Success rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FaultLine gốc | CWE-Bench-Java | 1 | 4 | 1 | 1 | 1 | 0 | 1 | 25.0% |
| FaultLine Update | CWE-Bench-Java | 1 | 4 | 2 | 2 | 2 | 2 | 2 | 50.0% |

## Bảng 2. Breakdown lỗi

| Phương pháp | Số run | Correct | Build failed | Test passed on vulnerable | No coverage hit | LLM/API failed | Timeout | Test generation failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FaultLine gốc | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 3 |
| FaultLine Update | 4 | 2 | 0 | 0 | 0 | 1 | 0 | 1 |

## Bảng 3. Ablation

| Variant | FaultLine gốc | FaultLine Update | Nhận xét |
| --- | ---: | ---: | --- |
| Full | 1/1 correct | 1/1 correct | Cả hai đều sinh được PoV test. Update có coverage source-sink rõ hơn. |
| No Flow | 0/1 correct | 0/1 correct | Thiếu flow làm pipeline khó đi tới test đúng. |
| No Branch | 0/1 correct | 0/1 correct | Update bị ảnh hưởng bởi API trả SSE rỗng trong test generation. |
| No Flow + No Branch | 0/1 correct | 1/1 correct | Update vẫn chạy được nhờ multi-candidate contract. Đây là điểm cải tiến nổi bật. |

## Bảng 4. CWE breakdown

| CWE | Phương pháp | Số run | Correct | Success rate |
| --- | --- | ---: | ---: | ---: |
| CWE-22 | FaultLine gốc | 4 | 1 | 25.0% |
| CWE-22 | FaultLine Update | 4 | 2 | 50.0% |

## Bảng 5. Evidence chi tiết cho case zt-zip

| Phương pháp | Variant | Source | Sink | Payload | Build | Vulnerable fail | Coverage source | Coverage sink | Kết quả |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FaultLine gốc | Full | chưa trích tự động | chưa trích tự động | `../` traversal | OK | OK | chưa instrument trong main run | - | Correct |
| FaultLine Update | Full | `ZipUtil.unpack` | `Unpacker.process:1152` | `../faultline-pov.txt` | OK | OK | `ZipUtil,unpack` | `Unpacker,process` | Correct |
| FaultLine gốc | No Flow | - | - | - | - | - | - | - | Failed |
| FaultLine Update | No Flow | `ZipUtil.unpack` | `Unpacker.process:1152` | `../` traversal | - | - | - | - | Failed |
| FaultLine gốc | No Branch | - | - | - | - | - | - | - | Failed |
| FaultLine Update | No Branch | `ZipUtil.unpack` | `Unpacker.process:1152` | `../faultline-pov.txt` | - | - | - | - | Failed do LLM/API |
| FaultLine gốc | No Flow + No Branch | - | - | - | - | - | - | - | Failed |
| FaultLine Update | No Flow + No Branch | `ZipUtil.unpack` | `Unpacker.process:1152` | `../faultline-pov.txt` | OK | OK | `ZipUtil,unpack` | `Unpacker,process` | Correct |

## Kết luận ngắn

Trên case CWE-22 này, FaultLine Update tăng số run correct từ `1/4` lên `2/4`. Điểm mạnh nhất của cải tiến là dù tắt cả flow reasoning và branch reasoning, hệ thống vẫn có thể dùng multi-candidate contract để sinh PoV test đúng, build được, chạy trên code thật và chạm source-sink thật.

Log/bảng tự động:

- `reports/comparison_ztzip_freemodel/baseline_vs_update_tables.md`
- `reports/comparison_ztzip_freemodel/per_run_latest.csv`
- `reports/comparison_ztzip_freemodel/overview.csv`
- `reports/comparison_ztzip_freemodel/ablation.csv`
- `reports/comparison_ztzip_freemodel/failure_breakdown.csv`
- `reports/comparison_ztzip_freemodel/cwe_breakdown.csv`
