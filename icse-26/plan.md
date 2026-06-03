# Plan chạy demo FaultLine trên `icse-26`

## Phạm vi

- Chỉ làm việc trong thư mục `D:/UIT/Lap_Trinh_An_Toan/Đồ Án/icse-26`.
- Không đụng tới `AutoPentest-Agent`.
- Mục tiêu trước mắt: làm repo chạy được và demo được workflow FaultLine end-to-end.
- Chưa chạy LLM thật cho tới khi có API key.
- Không cần finetune model.

## Checklist

- [x] Kiểm tra cấu trúc repo và các file đã có.
- [x] Kiểm tra môi trường: Python, pip, Git, Docker.
- [x] Cài/kiểm tra dependencies Python từ `requirements.txt`.
- [x] Kiểm tra Docker Desktop đang chạy Linux containers.
- [x] Kiểm tra code Python có compile được không.
- [x] Chạy smoke test môi trường bằng script nếu có.
- [ ] Chạy demo pipeline không cần API key nếu repo có demo/replay model.
- [ ] Ghi lại log, output validation, và lệnh chạy demo.
- [ ] Xác định phần còn thiếu để chạy benchmark official từ paper.
- [ ] Chuẩn bị hướng dẫn chạy thật bằng API key sau khi người dùng cung cấp key.

## Nhật ký thực hiện

- 2026-05-28: Tạo file `plan.md` để theo dõi việc làm cho `icse-26` chạy được.
- 2026-05-28: Đã kiểm tra repo. Repo có `main.py`, `Dockerfile`, `requirements.txt`, `data/cwe-bench-java`, `data/primevul`, `results/faultline_java`, `results/faultline_primevul`.
- 2026-05-28: Repo hiện có thêm đường demo `data/   demo-java`, script `scripts/check_env.py`, `scripts/run_demo.ps1`, và model offline `demo-replay` để chạy pipeline không cần API key.
- 2026-05-28: Môi trường hiện thấy `Python 3.11.5`, `pip 26.0.1`, `git 2.51.2.windows.1`, `Docker 28.4.0`. Lệnh `docker info` đang lỗi 500 từ Docker Desktop Linux engine, cần kiểm tra context/Docker Desktop.
- 2026-05-28: Đã restart Docker Desktop backend. `docker-desktop` WSL distro chuyển sang `Running` và `docker ps` chạy thành công.
- 2026-05-28: Đã chạy `pip install -r requirements.txt`; các package cần thiết đều đã được cài sẵn.
- 2026-05-28: Đã chạy `python scripts/check_env.py`; các import chính đều OK. Chưa có `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, nên demo thật với LLM sẽ chờ API key.
- 2026-05-28: Đã chạy `python -m compileall ...`; code Python compile thành công.
- 2026-05-28: Không cần build root image `vuln_agent:latest` cho đường chạy trực tiếp trên Windows. Demo sẽ tự build image project từ `data/demo-java/projects/demo-path-traversal/Dockerfile.vuln`.
