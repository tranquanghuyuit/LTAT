# Số Liệu So Sánh Demo: FaultLine Gốc Và FaultLine Cải Tiến

File này dùng cho phần thuyết trình so sánh giữa hai bản:

- **FaultLine gốc**
- **FaultLine cải tiến**

Các số liệu bên dưới được tổng hợp từ log thật đã chạy, không nhập tay.

---

## 1. Phạm Vi So Sánh Chính

So sánh công bằng hiện tại được thực hiện trên:

- Dataset: Java benchmark.
- Loại lỗi: CWE-22 Path Traversal / Zip Slip.
- Case: zt-zip CVE-2018-1002201.
- Model: freemodel-openai.
- Số biến thể: 4.

Các biến thể:

| Biến thể | Ý nghĩa |
|---|---|
| Full | Chạy đầy đủ workflow |
| No Flow | Bỏ bước flow reasoning |
| No Branch | Bỏ bước branch reasoning |
| No Flow + No Branch | Bỏ cả flow và branch |

Lưu ý:

> Đây là so sánh subset để demo phương pháp và cải tiến workflow. Không được nói đây là kết quả toàn bộ benchmark.

---

## 2. Cần Chạy Gì Khi Demo?

### Demo 1: FaultLine gốc

Mục tiêu:

- Cho thấy workflow gốc: reasoning, sinh test, validation.
- Cho thấy coverage trace trên case benchmark.

Thao tác demo:

1. Mở giao diện FaultLine gốc.
2. Chọn case demo nhỏ để chạy live ổn định.
3. Chọn mode **Full**.
4. Bấm **Run live** hoặc **Replay log**.
5. Chọn case zt-zip path traversal.
6. Bấm **Coverage trace** để chứng minh test chạy vào vulnerable method.

### Demo 2: FaultLine cải tiến

Mục tiêu:

- Cho thấy candidate discovery.
- Cho thấy PoV contract.
- Cho thấy source, sink, payload và coverage target rõ hơn.

Thao tác demo:

1. Mở giao diện FaultLine cải tiến.
2. Chọn cùng case zt-zip path traversal.
3. Chọn mode **Full** hoặc **Contract**.
4. Bấm **Replay update** để xem output nhanh và ổn định.
5. Mở phần **PoV contract** để chỉ source, sink, payload, oracle.
6. Bấm **Coverage trace** để đối chiếu với tiêu chí của paper.

### Demo 3: So sánh số liệu

Mục tiêu:

- Không chạy live lại toàn bộ vì phụ thuộc API và Docker.
- Dùng bảng số liệu được tổng hợp từ log thật.

Nội dung cần trình bày:

- Success rate.
- Test generation OK.
- Build OK.
- Vulnerable run fail.
- Coverage hit.
- Failure breakdown.
- Ablation.
- LLM calls và runtime.

---

## 3. Bảng Tổng Quan So Sánh

| Chỉ số | FaultLine gốc | FaultLine cải tiến |
|---|---:|---:|
| Số case | 1 | 1 |
| Số lượt chạy | 4 | 4 |
| Test generation OK | 1 | 2 |
| Build OK | 1 | 2 |
| Trigger lỗi trên bản vulnerable | 1 | 2 |
| Coverage hit | 0 | 2 |
| Success | 1 | 2 |
| Success rate | 25.0% | 50.0% |

Nhận xét:

- Bản cải tiến có số run thành công cao hơn trong subset này.
- Bản cải tiến có coverage hit rõ hơn.
- Coverage hit là điểm quan trọng vì nó chứng minh test chạm vùng code liên quan vulnerability.

---

## 4. Failure Breakdown

| Loại kết quả | FaultLine gốc | FaultLine cải tiến |
|---|---:|---:|
| Success | 1 | 2 |
| Build failed | 0 | 0 |
| Test passed on vulnerable | 0 | 0 |
| No coverage hit | 0 | 0 |
| LLM/API failed | 0 | 1 |
| Timeout | 0 | 0 |
| Test generation failed | 3 | 1 |
| Validation incorrect | 0 | 0 |
| Incomplete | 0 | 0 |

Nhận xét:

- Bản gốc thất bại chủ yếu ở bước sinh test.
- Bản cải tiến giảm số lỗi test generation từ 3 xuống 1.
- Bản cải tiến vẫn có 1 lỗi do LLM/API, đây là lỗi hạ tầng model chứ không phải lỗi build.

---

## 5. So Sánh Ablation

| Biến thể | FaultLine gốc | FaultLine cải tiến |
|---|---:|---:|
| Full | 1/1 | 1/1 |
| No Flow | 0/1 | 0/1 |
| No Branch | 0/1 | 0/1 |
| No Flow + No Branch | 0/1 | 1/1 |

Nhận xét:

- Ở mode Full, cả hai bản đều thành công.
- Khi bỏ cả Flow và Branch, bản gốc thất bại.
- Bản cải tiến vẫn thành công ở mode No Flow + No Branch vì còn có PoV contract.
- Điều này minh họa giá trị của bước multi-candidate và contract.

---

## 6. So Sánh Chi Phí Chạy

| Biến thể | Bản | LLM calls | Tool calls | Runtime |
|---|---|---:|---:|---:|
| Full | Gốc | 104 | 50 | 1390.37s |
| Full | Cải tiến | 25 | 19 | 629.57s |
| No Flow + No Branch | Gốc | 8 | 6 | 321.47s |
| No Flow + No Branch | Cải tiến | 19 | 17 | 768.99s |

Nhận xét:

- Ở mode Full, bản cải tiến dùng ít LLM calls hơn và chạy nhanh hơn trong log hiện có.
- Ở mode No Flow + No Branch, bản cải tiến tốn nhiều hơn bản gốc nhưng đổi lại tạo được test thành công.
- Không nên kết luận tối ưu tuyệt đối vì mới là subset 1 case.

---

## 7. Evidence Của Bản Cải Tiến

Trong các run thành công, bản cải tiến có evidence rõ:

| Thành phần | Giá trị |
|---|---|
| Source | API giải nén của thư viện |
| Sink | Method xử lý entry trong quá trình giải nén |
| Payload | `../faultline-pov.txt` |
| Coverage source | Hàm public API được gọi |
| Coverage sink | Method xử lý entry được chạm |

Ý nghĩa:

- Test không chỉ build/run thành công.
- Test còn có bằng chứng chạm đúng vùng code liên quan vulnerability.

---

## 8. Batch Run Nhiều Case

Batch run hiện có 2 attempt bổ sung cho bản cải tiến:

| Tổng attempt | Success | Timeout | LLM/API failed | Build failed |
|---:|---:|---:|---:|---:|
| 2 | 0 | 1 | 1 | 0 |

Diễn giải:

- Hai attempt này không dùng làm kết luận chính về chất lượng phương pháp.
- Một case lỗi do API model.
- Một case lỗi do Docker/Maven timeout.
- Chúng chỉ chứng minh hệ thống batch runner có phân loại failure rõ ràng.

---

## 9. Không Nên Nói Gì Khi Thuyết Trình

Không nên nói:

- "Bản cải tiến tốt hơn trên toàn bộ benchmark."
- "Tất cả case đều chạy live thành công."
- "Kết quả local giống paper gốc."

Nên nói:

- "Bản cải tiến cho kết quả tốt hơn trong subset demo đã chạy."
- "Số liệu được lấy từ log thật, gồm 8 run trên cùng một case và cùng model."
- "Kết quả nhiều case còn bị giới hạn bởi API, Docker, Maven và timeout."

---

## 10. Kết Luận So Sánh

Kết luận hợp lý:

> Trên case demo path traversal đã chạy, FaultLine cải tiến tăng số run thành công từ 1/4 lên 2/4, tăng coverage hit từ 0 lên 2, và giảm lỗi test generation từ 3 xuống 1. Điểm khác biệt chính là bản cải tiến có bước multi-candidate và PoV contract, giúp test generator có source, sink, payload và coverage target rõ hơn.

