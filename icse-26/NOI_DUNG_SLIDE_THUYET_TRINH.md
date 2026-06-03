# Nội Dung Slide Thuyết Trình Đồ Án FaultLine

Số lượng slide: **18 slide**

Ghi chú sử dụng:

- Phần **Nội dung trên slide** là phần nên đưa lên PowerPoint.
- Phần **Lời trình bày** là phần dùng để nói khi thuyết trình.
- File này đã hạn chế đưa tên file, đường dẫn kỹ thuật để slide gọn và dễ hiểu.

---

## Slide 1 - Tiêu Đề

**Tiêu đề slide**

Tự động sinh Proof-of-Vulnerability Test bằng LLM Agent

**Nội dung trên slide**

- Dựa trên paper **FaultLine**.
- Mục tiêu: sinh unit test chứng minh lỗ hổng bảo mật.
- Test được chạy trên source code thật của project.
- Có bản gốc và bản cải tiến để so sánh.

**Lời trình bày**

Đồ án của em tập trung vào phương pháp FaultLine. Đây là hệ thống dùng LLM agent để đọc báo cáo lỗ hổng và source code, sau đó tự động sinh unit test chứng minh vulnerability. Điểm quan trọng là test không chỉ là mô phỏng, mà được build và chạy trên project thật.

---

## Slide 2 - Bối Cảnh Bài Toán

**Tiêu đề slide**

Vấn đề của báo cáo lỗ hổng hiện nay

**Nội dung trên slide**

- Báo cáo CVE thường chỉ mô tả lỗi bằng văn bản.
- Không phải báo cáo nào cũng có test chứng minh lỗi.
- Developer phải tự đọc source code và tự tìm input khai thác.
- Thiếu test gây khó khăn cho sửa lỗi và kiểm thử hồi quy.

**Lời trình bày**

Trong thực tế, một báo cáo CVE thường cho biết project nào bị ảnh hưởng và lỗi thuộc loại gì. Nhưng nó không phải lúc nào cũng cung cấp test cụ thể để chứng minh lỗi. Vì vậy developer vẫn phải tự tìm input, tự xác định API liên quan và tự viết test sau khi sửa lỗi.

---

## Slide 3 - Proof-of-Vulnerability Test

**Tiêu đề slide**

Proof-of-Vulnerability test là gì?

**Nội dung trên slide**

- Là test chứng minh vulnerability thật sự tồn tại.
- Phải gọi API thật của project.
- Phải dùng input có khả năng kích hoạt lỗi.
- Phải có điều kiện kiểm tra kết quả lỗi.
- Không được chỉ grep source code hoặc mô phỏng bằng code riêng.

**Lời trình bày**

Proof-of-Vulnerability test, hay PoV test, là test dùng để chứng minh lỗ hổng xảy ra thật. Ví dụ với lỗi Zip Slip, test phải tạo file ZIP có payload nguy hiểm, gọi hàm giải nén thật của thư viện, rồi kiểm tra xem file có bị ghi ra ngoài thư mục cho phép hay không.

---

## Slide 4 - Mục Tiêu Của FaultLine

**Tiêu đề slide**

FaultLine muốn tự động hóa điều gì?

**Nội dung trên slide**

Đầu vào:

- Báo cáo vulnerability.
- Source code thật của project.
- Thông tin version và patch.

Đầu ra:

- Unit test PoV.
- Log suy luận trung gian.
- Kết quả build/run.
- Coverage evidence.

**Lời trình bày**

FaultLine nhận đầu vào là báo cáo vulnerability và source code thật. Hệ thống dùng LLM agent để suy luận đường đi của dữ liệu nguy hiểm, sinh test và kiểm chứng bằng Docker. Kết quả cuối cùng là một test có thể dùng để chứng minh lỗi.

---

## Slide 5 - Tổng Quan Hệ Thống

**Tiêu đề slide**

Các thành phần chính của hệ thống

**Nội dung trên slide**

- Bộ đọc báo cáo vulnerability.
- Bộ phân tích source code bằng LLM agent.
- Bộ tìm source-to-sink.
- Bộ tìm điều kiện rẽ nhánh.
- Bộ sinh unit test.
- Bộ build/run/validation bằng Docker.
- Bộ xuất báo cáo và giao diện demo.

**Lời trình bày**

Hệ thống có nhiều thành phần liên kết với nhau. LLM agent không hoạt động một mình mà được hỗ trợ bởi các công cụ đọc file, tìm kiếm code, ghi test và chạy lệnh. Sau mỗi lần sinh test, hệ thống kiểm tra test bằng build/run thật.

---

## Slide 6 - Workflow FaultLine Gốc

**Tiêu đề slide**

Workflow của FaultLine gốc

**Nội dung trên slide**

```text
Báo cáo CVE
    ↓
Đọc source code
    ↓
Tìm source-to-sink
    ↓
Tìm điều kiện rẽ nhánh
    ↓
Sinh unit test
    ↓
Build/run bằng Docker
    ↓
Đánh giá kết quả
```

**Lời trình bày**

Workflow gốc bắt đầu từ báo cáo CVE, sau đó agent đọc source code để tìm đường dữ liệu từ source đến sink. Tiếp theo hệ thống phân tích điều kiện rẽ nhánh, sinh test, rồi build và chạy test bằng Docker để xác nhận kết quả.

---

## Slide 7 - Source-To-Sink Reasoning

**Tiêu đề slide**

Tìm đường đi dữ liệu nguy hiểm

**Nội dung trên slide**

- **Source**: nơi dữ liệu nguy hiểm đi vào.
- **Sink**: nơi dữ liệu gây ra lỗi.
- **Path**: chuỗi các bước dữ liệu đi qua.
- Mục tiêu: test phải đi từ source đến sink thật.

**Ví dụ**

```text
Tên file trong ZIP → API giải nén → tạo đường dẫn file → ghi file
```

**Lời trình bày**

Source-to-sink reasoning là phần quan trọng nhất trong FaultLine. Nếu source hoặc sink bị xác định sai, test sinh ra có thể chạy được nhưng không chứng minh đúng vulnerability. Vì vậy paper yêu cầu LLM ghi rõ source, sink và các bước trung gian.

---

## Slide 8 - Branch Reasoning

**Tiêu đề slide**

Tìm điều kiện để input đi tới sink

**Nội dung trên slide**

- Code thật thường có nhiều nhánh `if`, `switch`, `try-catch`.
- Input phải thỏa điều kiện để đi tới vulnerable sink.
- LLM phải suy ra ràng buộc input.

**Ví dụ**

```text
Nếu code kiểm tra input không được null
→ test phải tạo input khác null
```

**Lời trình bày**

Biết source và sink vẫn chưa đủ. Trong code thật, dữ liệu có thể bị chặn bởi nhiều điều kiện. Branch reasoning giúp LLM hiểu input phải có dạng gì để đi qua các nhánh cần thiết và chạm tới sink.

---

## Slide 9 - Sinh Test Và Validation

**Tiêu đề slide**

Từ reasoning đến unit test chạy thật

**Nội dung trên slide**

- LLM sinh unit test dựa trên source, sink và điều kiện input.
- Test phải gọi API thật của project.
- Project được build cùng test.
- Test được chạy trên bản vulnerable.
- Nếu lỗi build/run, hệ thống đưa feedback để sửa.

**Lời trình bày**

Sau khi có reasoning, LLM sinh unit test. Nhưng test chỉ được chấp nhận nếu build và run được. Nếu test sai cú pháp, gọi sai API hoặc không trigger lỗi, hệ thống sẽ lấy lỗi đó làm feedback để sửa test.

---

## Slide 10 - Tiêu Chí Đánh Giá Theo Paper

**Tiêu đề slide**

Khi nào một PoV test được xem là đúng?

**Nội dung trên slide**

Một test không được đánh giá chỉ bằng việc “có file test”.

Các lớp kiểm tra:

1. Có reasoning trung gian.
2. Build thành công.
3. Run trên bản vulnerable.
4. Chạm vulnerable method.
5. Kiểm tra thủ công semantic exploit.

**Lời trình bày**

Paper đánh giá test theo nhiều lớp. Test phải build được, chạy được, chạm vùng code liên quan vulnerability và có ý nghĩa exploit đúng. Điều này giúp loại bỏ các test nông, ví dụ chỉ kiểm tra source code có chuỗi nguy hiểm hoặc chỉ assert một function tồn tại.

---

## Slide 11 - Số Liệu Cần So Sánh

**Tiêu đề slide**

Các chỉ số cần so sánh trong đồ án

**Nội dung trên slide**

| Nhóm số liệu | Ý nghĩa |
|---|---|
| Success rate | Tỷ lệ sinh PoV test đúng |
| Build OK | Test có build được không |
| Vulnerable fail | Test có trigger lỗi trên bản vulnerable không |
| Coverage hit | Test có chạm vulnerable method không |
| Failure breakdown | Lỗi do build, LLM, timeout hay validation |
| Ablation | Bỏ từng module thì kết quả thay đổi thế nào |
| Chi phí chạy | Số lần gọi LLM và thời gian chạy |

**Lời trình bày**

Để so sánh có ý nghĩa, không nên chỉ nhìn số test thành công. Cần tách thêm test có build được không, có chạm vulnerable method không, lỗi thất bại thuộc loại nào và khi bỏ từng thành phần thì hiệu quả thay đổi ra sao.

---

## Slide 12 - So Sánh Với Kết Quả Paper

**Tiêu đề slide**

Kết quả paper gốc

**Nội dung trên slide**

Tập đánh giá trong paper:

| Dataset | Số case |
|---|---:|
| Java benchmark | 70 |
| C/C++ benchmark | 30 |
| Tổng | 100 |

Kết quả paper:

| Phương pháp | Test đúng |
|---|---:|
| FaultLine | 16/100 |
| Baseline CodeAct | 9/100 |

**Lời trình bày**

Paper đánh giá trên 100 case. FaultLine đạt 16 test đúng, cao hơn baseline CodeAct là 9 test đúng. Trong đồ án này, em không tập trung chạy lại CodeAct mà tập trung tái hiện FaultLine và xây dựng bản cải tiến để so sánh.

---

## Slide 13 - Số Liệu Local Khi Tái Hiện

**Tiêu đề slide**

Kết quả tái hiện local trên Windows

**Nội dung trên slide**

| Dataset | Tổng case | Correct | Success rate | Lỗi hạ tầng | Timeout |
|---|---:|---:|---:|---:|---:|
| Java benchmark | 70 | 2 | 2.9% | 37 | 0 |
| C/C++ benchmark | 30 | 0 | 0.0% | 15 | 10 |

**Điểm cần nhấn mạnh**

- Đây là kết quả local, không phải kết quả paper gốc.
- Nhiều lỗi đến từ Docker, Maven, BuildKit hoặc timeout.

**Lời trình bày**

Khi tái hiện trên máy Windows, kết quả thấp hơn paper. Lý do chính là nhiều case bị lỗi hạ tầng hoặc timeout, đặc biệt với C/C++. Vì vậy em tách riêng lỗi hạ tầng và timeout để không nhầm với lỗi semantic của phương pháp.

---

## Slide 14 - Case Demo Chính

**Tiêu đề slide**

Case demo: Zip Slip path traversal

**Nội dung trên slide**

- Loại lỗi: Path Traversal / Zip Slip.
- Payload: tên file trong ZIP chứa `../`.
- API thật: hàm giải nén của thư viện.
- Sink: thao tác ghi file ra filesystem.
- Oracle: file bị ghi ra ngoài thư mục đích.

**Source-to-sink**

```text
ZIP entry nguy hiểm
→ hàm giải nén thật
→ tạo đường dẫn file
→ ghi file ra ngoài thư mục cho phép
```

**Lời trình bày**

Case demo chính là lỗi Zip Slip. Test tạo một file ZIP thật với tên entry có `../`, sau đó gọi hàm giải nén thật. Nếu thư viện bị lỗi, file sẽ bị ghi ra ngoài thư mục đích. Đây là ví dụ dễ hiểu vì source, sink và oracle đều rõ ràng.

---

## Slide 15 - Bản Cải Tiến Workflow

**Tiêu đề slide**

Coverage-Guided Multi-Candidate FaultLine

**Nội dung trên slide**

Vấn đề của bản gốc:

- LLM có thể chọn sai source hoặc sink.
- Một đường source-to-sink sai có thể làm cả pipeline fail.

Cải tiến:

```text
Index project
→ Sinh nhiều candidate
→ Chấm điểm candidate
→ Tạo PoV contract
→ Sinh test
→ Dùng coverage feedback
```

**Lời trình bày**

Bản cải tiến không để LLM chọn một source-to-sink duy nhất ngay từ đầu. Thay vào đó, hệ thống sinh nhiều candidate, chấm điểm bằng evidence tĩnh rồi tạo một PoV contract. Contract này giúp LLM biết rõ API nào cần gọi, payload nào nên dùng và coverage target là gì.

---

## Slide 16 - So Sánh Original Và Update

**Tiêu đề slide**

So sánh kết quả bản gốc và bản cải tiến

**Nội dung trên slide**

Phạm vi: một case path traversal, chạy 4 biến thể.

| Chỉ số | FaultLine gốc | FaultLine cải tiến |
|---|---:|---:|
| Số lượt chạy | 4 | 4 |
| Test generation OK | 1 | 2 |
| Build OK | 1 | 2 |
| Trigger lỗi vulnerable | 1 | 2 |
| Coverage hit | 0 | 2 |
| Success | 1 | 2 |
| Success rate | 25.0% | 50.0% |

**Lời trình bày**

Trên subset demo, bản cải tiến có kết quả tốt hơn bản gốc: số run thành công tăng từ 1 lên 2, coverage hit tăng từ 0 lên 2. Điểm quan trọng không chỉ là tăng success rate, mà còn là bản cải tiến tạo evidence rõ hơn về source, sink, payload và coverage target.

---

## Slide 17 - So Sánh Ablation Và Lỗi Thất Bại

**Tiêu đề slide**

Ablation và failure breakdown

**Nội dung trên slide**

So sánh ablation:

| Biến thể | Bản gốc | Bản cải tiến |
|---|---:|---:|
| Full | 1/1 | 1/1 |
| No Flow | 0/1 | 0/1 |
| No Branch | 0/1 | 0/1 |
| No Flow + No Branch | 0/1 | 1/1 |

Failure breakdown:

| Loại lỗi | Bản gốc | Bản cải tiến |
|---|---:|---:|
| Test generation failed | 3 | 1 |
| LLM/API failed | 0 | 1 |
| Build failed | 0 | 0 |
| Timeout | 0 | 0 |

**Lời trình bày**

Ablation cho thấy khi bỏ cả flow và branch, bản gốc thất bại, nhưng bản cải tiến vẫn có thể thành công nhờ PoV contract. Bảng lỗi thất bại cũng cho thấy bản cải tiến giảm lỗi test generation, dù vẫn có thể bị ảnh hưởng bởi lỗi API LLM.

---

## Slide 18 - Demo, Hạn Chế Và Kết Luận

**Tiêu đề slide**

Demo và kết luận

**Nội dung trên slide**

Demo:

- Chạy live trên case nhỏ để minh họa workflow.
- Replay coverage trên case benchmark.
- So sánh bản gốc và bản cải tiến bằng bảng số liệu.

Hạn chế:

- Không phải mọi benchmark case đều live pass.
- Kết quả phụ thuộc LLM API, Docker, Maven và timeout.
- Local reproduction khác môi trường paper.

Kết luận:

- Đã tái hiện workflow chính của FaultLine.
- Có evidence build/run/coverage.
- Có bản cải tiến giúp tăng candidate evidence và kết quả subset.

**Lời trình bày**

Khi demo, em sẽ chạy một case nhỏ để minh họa workflow ổn định, sau đó replay coverage trên case benchmark để chứng minh test chạy trên code thật. Kết luận là đồ án đã tái hiện được ý tưởng chính của FaultLine và bổ sung một cải tiến giúp workflow có nhiều evidence hơn khi sinh test.

