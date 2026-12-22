# GSTT Mở 1.0

Bản mẫu giám sát thị trường chứng khoán dựng trên phần mềm nguồn mở. **Toàn bộ dữ liệu là mô phỏng**; không phải hệ thống chính thức của cơ quan nào.

- Chạy: `docker compose up -d --build` (cổng `127.0.0.1:8774`). Mật khẩu ban đầu nằm ở `data/mat_khau_ban_dau.txt`; đổi mật khẩu rồi xóa tệp này.
- Kiểm thử: `docker build --target test -t gstt-mo:test . && docker run --rm gstt-mo:test`
- Mô hình ngôn ngữ nội bộ (tùy chọn): đặt `INTERNAL_LLM_URL`, `INTERNAL_LLM_MODEL` (API tương thích OpenAI). Không đặt thì dùng trích đoạn. Không có đường gọi dịch vụ bên ngoài.
- `app/gen.py` sinh dữ liệu và khớp lệnh; `app/detect.py` phát hiện; `app/text.py` tin đồn, công bố, tìm kiếm; `app/store.py` phân quyền, nhật ký; `app/main.py` API; `app/static/` giao diện.

## Giới hạn
- Bộ sinh dữ liệu và bộ phát hiện cùng một người viết, nên số đo chỉ kiểm chứng chức năng.
- Chưa có bộ nối dữ liệu thật, đăng nhập một lần, kiểm thử xâm nhập độc lập hay xác định cấp độ an ninh mạng.
- Khóa HMAC và tệp neo nằm cùng máy chủ; triển khai thật phải đặt ở hệ thống riêng.
- Kho tra cứu chưa có văn bản pháp luật; phải nạp bản chính thức.
- Mã được viết với sự hỗ trợ của tác nhân AI (Claude), chưa có người rà soát độc lập.

## Thành phần nguồn mở
FastAPI, pandas, scikit-learn, NetworkX, RapidFuzz, Tesseract, pypdfium2, ONNX Runtime, multilingual-e5-small (MIT), Apache ECharts (Apache-2.0), IBM Plex (OFL-1.1). Phiên bản và mã băm: `requirements.txt`, `scripts/vendor.py`.
