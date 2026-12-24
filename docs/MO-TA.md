# GSTT Mở 1.2 – Mô tả chức năng, phạm vi và đối tượng sử dụng

*Bản mô tả theo mã nguồn phiên bản 1.2, lập ngày 23/12/2026. Ảnh chụp từ bản chạy thử với dữ liệu mô phỏng (mục "Dữ liệu công khai" là dữ liệu thật lấy từ nguồn chính thức).*

## 1. Giới thiệu

GSTT Mở là **bản mẫu (prototype)** phần mềm hỗ trợ giám sát giao dịch và thông tin trên thị trường chứng khoán, dựng hoàn toàn trên phần mềm nguồn mở và chạy được trên một máy chủ. Mục đích là minh họa và kiểm chứng chức năng: phát hiện dấu hiệu bất thường, hỗ trợ thẩm định có căn cứ, tra cứu văn bản có dẫn nguồn, và kiểm soát nội bộ (phân quyền, nhật ký không sửa được, duyệt hai người).

GSTT Mở **không phải hệ thống chính thức** của bất kỳ cơ quan, tổ chức nào; không thay thế nghiệp vụ hay kết luận của cán bộ có thẩm quyền. Mã được viết với sự hỗ trợ của tác nhân AI (Claude) và chưa có người rà soát độc lập.

## 2. Đối tượng sử dụng

Phần mềm thiết kế cho bốn vai trò nghiệp vụ, cộng một vai trò trình diễn tùy chọn. Quyền được kiểm tra ở máy chủ (API), không chỉ ẩn trên giao diện.

| Vai trò | Công việc chính | Quyền đáng chú ý |
|---|---|---|
| **Chuyên viên giám sát (CV)** | Xem cảnh báo, phân tích mã và tài khoản, phản hồi đúng/sai, mở và xử lý vụ việc, dùng trợ lý điều tra, bóc tách tài liệu | Xem dữ liệu định danh phải nêu lý do và được ghi nhật ký; được đề xuất thay đổi ngưỡng |
| **Trưởng phòng (TP)** | Như chuyên viên, cộng thêm duyệt | Duyệt thay đổi ngưỡng (người duyệt phải khác người đề xuất); duyệt đóng vụ việc theo nguyên tắc hai người |
| **Kiểm toán (KT)** | Kiểm tra việc sử dụng hệ thống | Xem nhật ký kiểm toán; không có thao tác nghiệp vụ |
| **Quản trị hệ thống (QT)** | Quản lý người dùng, yêu cầu nạp lại dữ liệu công khai | Không có quyền nghiệp vụ và không xem được dữ liệu định danh |
| **Trình diễn – chỉ xem (TD)** | Tài khoản dùng chung để xem thử; tên và mật khẩu hiện ở trang đăng nhập khi bật | Xem mọi màn như chuyên viên (trừ nhật ký kiểm toán, người dùng), chạy được trợ lý điều tra và bóc tách; không ghi được gì, không xem dữ liệu định danh, không đổi mật khẩu |

Đăng nhập bằng mật khẩu và mã xác thực hai lớp theo chuẩn TOTP (RFC 6238), dùng được với Google Authenticator, Microsoft Authenticator, Authy…; mã QR và mã 6 số được tạo, kiểm tra ngay trên máy chủ, không qua dịch vụ bên ngoài. Tài khoản bị khóa tạm sau nhiều lần sai (trừ tài khoản trình diễn).

## 3. Chức năng

Giao diện gồm 22 màn hình chia 6 nhóm, cộng màn "Tài khoản của tôi". Mỗi màn có nhãn "Chạy thật" (số liệu tính thật từ dữ liệu) hoặc "Chạy một phần" (phần cần mô hình ngôn ngữ nội bộ chưa được nối), và nhãn nguồn dữ liệu ("Dữ liệu mô phỏng" hoặc "Dữ liệu công khai").

### 3.1. Theo dõi

**Tổng quan** – xếp hạng mã theo số tín hiệu độc lập (giao dịch, tin đồn, công bố thông tin, quan hệ tài khoản); báo lượt nạp dữ liệu công khai bị lỗi, có thể sót hoặc quá hạn.

![Tổng quan](hinh/tong-quan.png)

**Cảnh báo** – danh sách cảnh báo; mức ưu tiên kết hợp điểm của bộ phát hiện với tỷ lệ đúng do cán bộ phản hồi.

![Danh sách cảnh báo](hinh/canh-bao.png)

Mỗi cảnh báo nêu lý do và lệnh làm bằng chứng; cán bộ có thể phát lại sổ lệnh, chạy trợ lý điều tra, mở vụ việc, hoặc đánh dấu cảnh báo đúng/sai.

![Chi tiết cảnh báo lệnh ảo](hinh/canh-bao-chi-tiet.png)

Cảnh báo học máy có bảng đóng góp của từng yếu tố (thay riêng từng yếu tố bằng trung vị rồi chấm lại điểm).

![Cảnh báo học máy](hinh/canh-bao-hoc-may.png)

**Hồ sơ 360 độ** – giá, khối lượng, công bố, báo cáo, bài đăng và cảnh báo của một mã.

![Hồ sơ 360 độ](hinh/ho-so.png)

### 3.2. Nghiệp vụ

Bộ phát hiện giao dịch gồm 8 loại: lệnh ảo, xếp lớp lệnh, khớp chéo giữa tài khoản liên quan, đẩy giá cuối phiên, bơm – xả, giao dịch trước công bố thông tin, nhóm tài khoản liên quan (đứng tên hộ), và mô hình học máy phát hiện bất thường (Isolation Forest).

**Giám sát tin đồn** – gom bài gần trùng, đối chiếu với công bố chính thức và biến động giá.

![Giám sát tin đồn](hinh/tin-don.png)

**Rà soát công bố thông tin** – kiểm tra cộng dọc, cân đối, số đầu kỳ, thời hạn công bố và biến động bất thường của báo cáo tài chính.

![Rà soát công bố thông tin](hinh/cong-bo.png)

**Phát lại sổ lệnh** – dựng lại sổ lệnh tại từng thời điểm trong phiên; lệnh thuộc cảnh báo được tô đỏ.

![Phát lại sổ lệnh](hinh/phat-lai.png)

**Đồ thị quan hệ** – nhóm tài khoản nối bằng dấu vết nhận dạng và mức đồng bộ giao dịch.

![Đồ thị quan hệ](hinh/do-thi.png)

### 3.3. Thẩm định

**Trợ lý điều tra** – chạy các bước tra cứu cố định, nêu cả căn cứ ủng hộ và phản bác, kèm vết thực hiện. Trợ lý không tự kết luận và không tự mở vụ việc; điểm là ưu tiên thẩm định, không phải xác suất vi phạm.

![Trợ lý điều tra](hinh/dieu-tra.png)

**Vụ việc** – giao việc, thời hạn, ghi chú, đính kèm bằng chứng; đóng vụ việc cần hai người duyệt.

![Vụ việc](hinh/vu-viec.png)

### 3.4. Tài liệu

**Tra cứu** – tìm kết hợp từ khóa (BM25) và ngữ nghĩa (mô hình e5-small chạy tại chỗ); trả lời bằng trích đoạn nguyên văn có mã nguồn; báo khi dẫn chiếu không tồn tại; lọc văn bản theo ngày hiệu lực.

![Tra cứu](hinh/tra-cuu.png)

**Tổng hợp và theo dõi** – tóm tắt trích đoạn có dẫn nguồn; theo dõi chủ đề, đánh dấu mục mới.

![Tổng hợp và theo dõi](hinh/tong-hop.png)

**Thu thập, bóc tách, làm sạch** – đọc PDF, ảnh, DOCX (lớp chữ hoặc OCR Tesseract), trích chỉ tiêu và kiểm tra chất lượng dữ liệu CSV; tệp chỉ xử lý trên máy chủ.

Ví dụ dưới đây dùng tệp [`mau/bctc-mau.pdf`](mau/bctc-mau.pdf) – bảng cân đối của một công ty giả định, số liệu mô phỏng, có cài sẵn hai lỗi. Hệ thống trích 13 chỉ tiêu và phát hiện cả hai: tài sản ngắn hạn (mã 100) lệch 20.000 so với tổng các khoản con, và tổng tài sản không bằng tổng nguồn vốn.

![Thu thập, bóc tách, làm sạch](hinh/boc-tach.png)

### 3.5. Kiểm soát

**Hiệu chỉnh ngưỡng** – thử tham số trên dữ liệu có sẵn trước khi áp dụng; chỉ có hiệu lực khi một trưởng phòng khác người đề xuất duyệt.

![Hiệu chỉnh ngưỡng](hinh/hieu-chinh.png)

**Đánh giá** – đo độ nhạy và độ chính xác của từng bộ phát hiện trên tập hiệu chỉnh và trên tập giữ kín (xem mục 6).

![Đánh giá](hinh/danh-gia.png)

**Cổng mô hình** – tự nhận diện dữ liệu cá nhân trong yêu cầu gửi mô hình ngôn ngữ và định tuyến về mô hình nội bộ; mã nguồn không có đường gửi ra dịch vụ bên ngoài. (Số giấy tờ trong ảnh là ví dụ giả.)

![Cổng mô hình](hinh/cong-mo-hinh.png)

**Nhật ký kiểm toán** (vai trò Kiểm toán, Quản trị) – chỉ thêm, không sửa hay xóa được; các dòng nối bằng HMAC có khóa và đối chiếu điểm neo ngoài cơ sở dữ liệu.

![Nhật ký kiểm toán](hinh/nhat-ky.png)

**Người dùng** (vai trò Quản trị) – quản lý tài khoản và vai trò.

![Người dùng](hinh/nguoi-dung.png)

### 3.6. Dữ liệu công khai

Bộ nạp chạy trong container riêng, là thành phần duy nhất được ra Internet; giãn nhịp từ 1,2 giây mỗi lời gọi, tối đa 60 lời gọi mỗi nguồn mỗi lượt, tôn trọng robots.txt. Mỗi bản ghi lưu URL, thời điểm lấy và mã băm SHA-256. Lịch tự động hằng ngày cho vbpl, UBCKNN, HNX (mặc định tắt, bật bằng `NAP_LICH`).

**Văn bản pháp luật** (vbpl.vn) – chọn theo từ khoá trong địa chỉ văn bản (chứng khoán, trái phiếu, cổ phiếu, quỹ đầu tư, niêm yết, chào bán, công ty đại chúng, phòng chống rửa tiền, Luật Doanh nghiệp, đầu tư gián tiếp, kiểm toán, kế toán, báo cáo tài chính, cổ phần hoá, tài sản mã hoá, thuế thu nhập, quản lý thuế, ngoại hối, tổ chức tín dụng); tình trạng hiệu lực do nguồn ghi; phải đối chiếu bản chính thức trước khi viện dẫn.

![Văn bản pháp luật](hinh/mo-van-ban.png)

**Tin công bố của doanh nghiệp** (HNX, HOSE) – tên cá nhân được che; công cụ không đánh giá đúng sai nội dung công bố.

![Tin công bố của doanh nghiệp](hinh/mo-cong-bo.png)

**Quyết định xử phạt** (Cổng thông tin UBCKNN) – quyết định có thể bị khiếu nại hoặc thay đổi sau ngày đăng.

![Quyết định xử phạt](hinh/mo-xu-phat.png)

**Giá theo ngày** (HOSE, mẫu nhỏ) – chưa điều chỉnh cổ tức, chia tách.

![Giá theo ngày](hinh/mo-gia.png)

**Nguồn và lượt nạp** – trạng thái từng nguồn, từng lượt nạp; nguồn lỗi thì dừng riêng nguồn đó và giữ dữ liệu cũ.

![Nguồn và lượt nạp](hinh/mo-nguon.png)

### 3.7. Trên điện thoại

Giao diện dùng được trên điện thoại (thử ở khổ rộng 390 px).

<img src="hinh/dien-thoai.png" alt="Tổng quan trên điện thoại" width="300">

## 4. Phạm vi

**Trong phạm vi**
- Phát hiện dấu hiệu bất thường để cán bộ xem xét; hỗ trợ thẩm định, quản lý vụ việc và tra cứu văn bản có dẫn nguồn.
- Kiểm soát nội bộ: phân quyền theo vai trò, xác thực hai lớp, nhật ký không sửa được, duyệt hai người với thay đổi ngưỡng và đóng vụ việc.
- Thu thập một số dữ liệu công khai từ nguồn chính thức, tách riêng khỏi dữ liệu mô phỏng.

**Ngoài phạm vi**
- Không kết luận vi phạm, không đề xuất xử phạt. Cảnh báo chỉ là dấu hiệu cần xem xét.
- Không kết nối dữ liệu giao dịch, tài khoản thật của sở giao dịch hay công ty chứng khoán.
- Không đánh giá đúng sai nội dung công bố thông tin của doanh nghiệp.
- Mục "Phiên biến động khác thường" trên mã thật mặc định tắt và không phải dấu hiệu vi phạm.

## 5. Dữ liệu

- **Mô phỏng**: tài khoản, lệnh, khớp lệnh, bài đăng, báo cáo tài chính do bộ sinh dữ liệu tạo (700 tài khoản, 20 mã, 50 phiên), có cài sẵn các hành vi để đo bộ phát hiện. Mọi mã, tài khoản trong các màn nghiệp vụ là mô phỏng.
- **Công khai**: văn bản pháp luật, tin công bố, quyết định xử phạt và giá như mục 3.6.

## 6. Kết quả đánh giá (trên dữ liệu mô phỏng)

Đo trên tập giữ kín gồm 5 bộ dữ liệu thường và 5 bộ "biến thể khó" (hành vi kín đáo hơn), chưa từng dùng để chỉnh ngưỡng. Độ chính xác 100% ở mọi loại. Độ nhạy (số hành vi cài sẵn được phát hiện / tổng số):

| Loại | Thường | Khó |
|---|---|---|
| Lệnh ảo | 40/40 | 33/40 |
| Xếp lớp lệnh | 40/40 | 39/40 |
| Khớp chéo | 59/60 | 59/60 |
| Đẩy giá cuối phiên | 25/40 | 29/40 |
| Bơm – xả | 17/20 | 19/20 |
| Trước công bố thông tin | 24/25 | 24/25 |
| Tin đồn | 45/45 | 45/45 |
| Rà soát công bố | 56/60 | 55/60 |

Bộ sinh dữ liệu và bộ phát hiện do cùng một bên viết, nên các số này chỉ kiểm chứng chức năng, không đại diện cho hiệu quả trên dữ liệu thật.

## 7. Kiến trúc và triển khai

- Ba container Docker: ứng dụng (FastAPI, SQLite; mạng nội bộ, không ra Internet, hệ tệp chỉ đọc, bỏ mọi đặc quyền), cổng web, và bộ nạp dữ liệu công khai.
- Mô hình ngôn ngữ nội bộ là tùy chọn (API tương thích OpenAI); khi chưa nối, các màn liên quan chạy một phần và chỉ trả trích đoạn nguyên văn.
- 45 bài kiểm thử tự động. Cách chạy, kiểm thử và danh sách thành phần nguồn mở: xem [README](../README.md).

## 8. Giới hạn

- Dữ liệu cấp tài khoản là mô phỏng vì không có nguồn mở.
- Giá chưa điều chỉnh cổ tức, chia tách; tin HNX, HOSE chỉ có tiêu đề hoặc tóm tắt.
- Chưa có bộ nối dữ liệu thật, đăng nhập một lần (SSO), kiểm thử xâm nhập độc lập hay xác định cấp độ an toàn hệ thống thông tin.
- Khóa HMAC và tệp neo nhật ký nằm cùng máy chủ; triển khai thật phải đặt ở hệ thống riêng.
- Quyền sử dụng dữ liệu giá từ HOSE chưa được làm rõ nên chỉ nạp mẫu nhỏ, không đặt lịch.
