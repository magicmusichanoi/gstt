# GSTT Mở 1.2

Bản mẫu giám sát thị trường chứng khoán dựng trên phần mềm nguồn mở. **Dữ liệu tài khoản, lệnh, bài đăng, báo cáo tài chính là mô phỏng**; mục "Dữ liệu công khai" lấy từ nguồn chính thức và tách riêng; không phải hệ thống chính thức của cơ quan nào.

- **Mô tả chức năng, phạm vi, đối tượng sử dụng (có ảnh minh họa): [docs/MO-TA.md](docs/MO-TA.md)**
- Chạy: `docker compose up -d --build` (cổng `127.0.0.1:8774`). Mật khẩu ban đầu nằm ở `data/mat_khau_ban_dau.txt`; đổi mật khẩu rồi xóa tệp này.
- Tài khoản trình diễn (tùy chọn): đặt `TRINH_DIEN_MAT_KHAU` thì có tài khoản `trinhdien` vai trò "Trình diễn (chỉ xem)"; tên và mật khẩu hiện công khai ở trang đăng nhập. Xem được mọi màn như chuyên viên (trừ nhật ký kiểm toán, người dùng), chạy được trợ lý điều tra, bóc tách; không ghi được gì, không xem được dữ liệu định danh, không đổi mật khẩu hay bật hai lớp, không bị khóa khi người khác nhập sai. Bỏ biến này thì tài khoản bị tắt.
- Kiểm thử: `docker build --target test -t gstt-mo:test . && docker run --rm gstt-mo:test`
- Mô hình ngôn ngữ nội bộ (tùy chọn): đặt `INTERNAL_LLM_URL`, `INTERNAL_LLM_MODEL` (API tương thích OpenAI). Không đặt thì dùng trích đoạn. Ứng dụng chính nằm trong mạng Docker nội bộ, không có đường ra Internet; chỉ bộ nạp riêng được ra ngoài.
- `app/gen.py` sinh dữ liệu và khớp lệnh; `app/detect.py` phát hiện; `app/text.py` tin đồn, công bố, tìm kiếm; `app/store.py` phân quyền, nhật ký; `app/main.py` API; `app/static/` giao diện.

## Dữ liệu công khai
| Mã nguồn | Nơi lấy | Nội dung | Ghi chú |
|---|---|---|---|
| `vbpl` | vbpl.vn (sitemap, trang chi tiết) | Văn bản pháp luật về chứng khoán | robots.txt cấm `/api/`, `/Pages/`; bộ nạp không dùng hai nhánh này |
| `ubcknn` | ssc.gov.vn, mục Thanh tra - giám sát | Thông báo xử phạt | Không có robots.txt |
| `hnx` | hnx.vn, RSS chính thức | Tiêu đề tin công bố | Máy chủ thiếu chứng chỉ trung gian; đã bổ sung, vẫn xác minh đầy đủ |
| `hose_tin` | API công khai của trang hsx.vn | Tiêu đề, tóm tắt tin | Trang điều khoản của HOSE chưa có nội dung |
| `gia` | API công khai của trang hsx.vn | Giá, khối lượng theo ngày | Như trên: chỉ nạp mẫu nhỏ, không đặt lịch, không phát lại ra ngoài |

- Nạp một lần: `docker compose run --rm nap python -m app.nap --mot-lan --gioi-han 10 [--nguon vbpl,hnx]`. Quản trị cũng có nút "Yêu cầu nạp lại" (mỗi giờ một lần).
- Lịch hằng ngày mặc định **tắt**. Bật bằng `NAP_LICH=19:30`; khi đó chỉ chạy `vbpl,ubcknn,hnx`.
- Số văn bản lấy mỗi lượt đặt riêng cho từng nguồn bằng `NAP_GIOI_HAN_<NGUỒN>` (vd `NAP_GIOI_HAN_VBPL=500`); trần lời gọi tự nâng theo. vbpl chỉ lấy văn bản thị trường chứng khoán, nhận theo địa chỉ: chứng khoán, trái phiếu, cổ phiếu, quỹ đầu tư, niêm yết, chào bán, công ty đại chúng, phòng chống rửa tiền, Luật Doanh nghiệp, đầu tư gián tiếp nước ngoài; cùng kiểm toán, kế toán, báo cáo tài chính, cổ phần hoá, tài sản mã hoá, thuế thu nhập, quản lý thuế, ngoại hối, tổ chức tín dụng (đếm 24/12/2026).
- Giãn nhịp từ 1,2 giây mỗi lời gọi, mặc định tối đa 60 lời gọi mỗi nguồn mỗi lượt, có khóa chống chạy chồng, chỉ gọi máy chủ trong danh sách.
- Mỗi bản ghi lưu URL, thời điểm lấy, SHA-256. Mỗi lượt nạp được ghi vào nhật ký HMAC.
- Tên cá nhân được che ở mọi vai trò; chuyên viên, trưởng phòng xem bản gốc phải nêu lý do và được ghi nhật ký. Bộ che dựa trên quy tắc nên có thể sót hoặc che thừa.
- `MO_BIEN_DONG=1` bật mục "Phiên biến động khác thường" trên mã thật cho CV, TP. Chỉ dùng ở bản nội bộ; đây không phải dấu hiệu vi phạm.
- Trên vbpl.vn, văn bản "hết hiệu lực một phần" có thể kèm ngày hết hiệu lực. Bộ nạp không coi đó là ngày cả văn bản hết hiệu lực.

## Đánh giá
- Màn "Đánh giá" có hai phần. **Tập hiệu chỉnh** (hạt giống 2026) là dữ liệu đã dùng để chỉnh ngưỡng, nên số đo ở đây đẹp hơn thực tế.
- **Tập giữ kín** gồm 5 hạt giống cài hành vi như tập hiệu chỉnh và 5 hạt giống "biến thể khó" (hành vi kín đáo hơn, bộ phát hiện chưa được chỉnh theo; xem `gen.KHO`). Ngưỡng được chốt trước rồi mới chạy; kết quả báo trung bình ± độ lệch chuẩn và thấp – cao. Mã: `app/danhgia.py`.
- Chạy ở tiến trình con mức ưu tiên thấp mỗi khi tham số đổi (khoảng 3–4 phút), lưu `data/giu_kin_<khóa>.json`. Tắt bằng `GIU_KIN=0`.
- Hạt giống đã được xem để sửa bộ phát hiện thì thôi dùng làm tập giữ kín và được ghi lại (`DA_DUNG`), hiện trên màn hình.
- Cảnh báo học máy có bảng đóng góp từng yếu tố: thay riêng từng yếu tố bằng trung vị rồi chấm lại điểm.

## Giới hạn
- Dữ liệu cấp tài khoản vẫn là mô phỏng vì không có nguồn mở. Số đo ở mục Đánh giá chỉ tính trên phần mô phỏng.
- Giá chưa điều chỉnh cổ tức, chia tách. Tin HNX, HOSE chỉ có tiêu đề hoặc tóm tắt, chưa đọc tệp đính kèm.
- Bộ sinh dữ liệu và bộ phát hiện cùng một người viết, nên số đo chỉ kiểm chứng chức năng.
- Chưa có bộ nối dữ liệu thật, đăng nhập một lần, kiểm thử xâm nhập độc lập hay xác định cấp độ an ninh mạng.
- Khóa HMAC và tệp neo nằm cùng máy chủ; triển khai thật phải đặt ở hệ thống riêng.
- Mã được viết với sự hỗ trợ của tác nhân AI (Claude), chưa có người rà soát độc lập.

## Giấy phép
Mã nguồn của GSTT Mở phát hành theo giấy phép MIT (tệp `LICENSE`). Các thành phần bên dưới giữ giấy phép riêng của chúng.

## Thành phần nguồn mở
FastAPI, pandas, scikit-learn, NetworkX, RapidFuzz, Tesseract, pypdfium2, ONNX Runtime, multilingual-e5-small (MIT), Apache ECharts (Apache-2.0), IBM Plex (OFL-1.1). Phiên bản và mã băm: `requirements.txt`, `scripts/vendor.py`.
