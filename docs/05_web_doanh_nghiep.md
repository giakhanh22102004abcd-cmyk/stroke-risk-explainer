# Web doanh nghiệp: hướng dẫn dùng và cài đặt

Tài liệu này dành cho phòng nhân sự, bác sĩ hoặc y tá công ty và người phụ trách máy chủ.
Nó nói phần mềm làm gì, dùng thế nào và cài ra sao. Phần đánh giá kỹ thuật của mô hình
(độ chính xác, khoảng tin cậy, so sánh) nằm ở [docs/01_de_cuong_du_an.md](01_de_cuong_du_an.md)
và trang Notion của dự án, không nằm trên web.

## 1. Phần mềm giải quyết việc gì

Sau mỗi đợt khám sức khỏe định kỳ, công ty có một danh sách dài nhưng ít chỗ khám chuyên sâu.
Phần mềm đọc danh sách đó, ước tính nguy cơ đột quỵ của từng người, xếp họ từ cao xuống thấp
và chia ba nhóm. Phòng nhân sự biết nên mời ai khám chuyên sâu trước; bác sĩ là người kết luận.

| | Nội dung |
|---|---|
| **Đầu vào** | Tệp CSV hoặc Excel của đợt khám, mỗi dòng một người, tối đa 20.000 người một lần. Mười thông tin có sẵn sau khám định kỳ: giới tính, tuổi, tăng huyết áp, bệnh tim, đã kết hôn, loại công việc, nơi ở (thành thị, nông thôn), đường huyết trung bình, BMI, hút thuốc. Thêm mã nhân viên và họ tên nếu muốn (không bắt buộc). |
| **Đầu ra** | Với mỗi người: con số nguy cơ (%), nhóm (Cao, Cần lưu ý, Thấp), có vượt ngưỡng sàng lọc hay không, ba yếu tố làm tăng và làm giảm nguy cơ nhiều nhất. Cả đợt: danh sách ưu tiên, tệp Excel hoặc CSV để tải về, báo cáo từng người để in. |
| **Ứng dụng** | Lập danh sách mời khám chuyên sâu theo thứ tự ưu tiên; theo dõi ai đã được mời, ai đã khám; đưa kết quả vào phần mềm nhân sự qua API. |
| **Không làm** | Không chẩn đoán đột quỵ, không thay ý kiến bác sĩ, không cho biết thời điểm có thể xảy ra (xem mục 8). |

## 2. Ba nhóm và việc cần làm

| Nhóm | Nguy cơ ước tính | Việc nên làm |
|---|---|---|
| Cao | từ 8,8% | Mời khám chuyên sâu trước nhất trong đợt này. |
| Cần lưu ý | từ 5,6% đến dưới 8,8% | Mời khám chuyên sâu trong đợt này, sau nhóm Cao. |
| Thấp | dưới 5,6% | Chưa cần mời thêm; tiếp tục khám định kỳ như cũ. |

"Vượt ngưỡng sàng lọc" là nhóm Cao cộng nhóm Cần lưu ý. Nếu ít chỗ khám, mời nhóm Cao trước,
nhóm Cần lưu ý ở đợt sau. Hai ngưỡng 5,6% và 8,8% đi kèm mô hình; khi mô hình được cập nhật,
ngưỡng mới tự hiện ở trang giới thiệu.

## 3. Quy trình một đợt khám

1. **Tải tệp mẫu.** Trang *Tạo đợt khám* có nút tải tệp mẫu Excel tiếng Việt (tên cột tiếng Việt, ô chọn sẵn giá trị, trang hướng dẫn, ba dòng ví dụ) và bản CSV cùng nội dung.
   Dán dữ liệu đợt khám vào, giữ nguyên tên cột. Tệp có sẵn của công ty cũng dùng được nếu tên
   cột giống tên trong bảng hướng dẫn (ghi kèm đơn vị như "Đường huyết (mmol/L)" vẫn nhận).
2. **Tạo đợt khám.** Đặt tên (ví dụ "Khám định kỳ tháng 12"), ngày khám, chọn tệp. Phần mềm
   kiểm tra từng dòng: dòng thiếu hoặc sai thông tin được đánh dấu *Lỗi* kèm lý do, các dòng còn
   lại vẫn được chấm. Tệp nhận các cách ghi thường gặp:
   - Tăng huyết áp, bệnh tim, tình trạng hôn nhân: *Có/Không* hoặc *1/0*.
   - Đường huyết theo mg/dL hoặc mmol/L. Giá trị mmol/L (khoảng 2,3 đến 22,2, hoặc cả cột khi
     tiêu đề ghi mmol) được đổi sang mg/dL (nhân 18); trang của người đó ghi rõ đã đổi.
   - Số thập phân dùng dấu phẩy hay dấu chấm; hút thuốc bỏ trống là *Không rõ*.
   - BMI bắt buộc: dòng thiếu BMI được ghi *Thiếu BMI* và chưa xếp hạng (điền tạm một BMI làm sai thứ tự
     mời khám); bổ sung BMI rồi thay bằng tệp đã sửa.

   Tải lại đúng tệp đã dùng cho một đợt thì phần mềm báo đợt đó và không tạo đợt trùng.
3. **Sửa dòng lỗi.** Bấm *Xem các dòng lỗi*, sửa trong tệp gốc, lưu lại, rồi bấm *Thay bằng
   tệp đã sửa* trên trang đợt khám. Cả đợt được chấm lại; tên, ngày khám và ghi chú giữ nguyên;
   nhật ký ghi việc thay tệp. Chỉ thay được khi chưa ghi nhận theo dõi ai trong đợt (chưa đổi
   trạng thái, chưa ghi chú); sau đó hãy tạo đợt mới với tệp đã sửa.
   Người dưới 18 tuổi được nêu riêng (thẻ *Dưới 18 tuổi*) để kiểm tra lại cột tuổi, vì danh sách
   người lao động thường không có người dưới 18 tuổi.
4. **Xem danh sách ưu tiên.** Người có nguy cơ cao nhất ở đầu. Lọc theo nhóm, trạng thái theo
   dõi, hoặc tìm theo mã, họ tên. Mỗi trang 50 người.
5. **Mời khám và cập nhật trạng thái.** Chọn nhiều người một lúc rồi đặt trạng thái: *Chưa liên
   hệ*, *Đã mời khám*, *Đã khám chuyên sâu*, *Không tham gia*. Trang một người cho thêm ghi chú
   theo dõi và báo cáo để in.
6. **Xuất kết quả.** Tải Excel, cả đợt hoặc chỉ danh sách mời khám, để gửi phòng khám đối tác
   hoặc lưu hồ sơ. Nút *CSV cho phần mềm khác* tạo tệp văn bản để nhập vào phần mềm nhân sự hoặc
   phần mềm y tế: tuổi, đường huyết, BMI, nguy cơ là số thuần với dấu chấm thập phân, đơn vị ghi ở
   tiêu đề cột; để đọc bằng mắt, dùng tệp Excel.
7. **Phân tích đợt khám.** Nút *Phân tích đợt khám* mở trang tổng hợp cho người phụ trách:
   việc nên làm tiếp, các vấn đề sức khỏe cần xử lý xếp từ nhiều đến ít (kèm việc nên làm và
   nguồn), phân theo nhóm tuổi, giới tính và phòng ban (nếu tệp có cột *Phòng ban*, *Bộ phận*,
   *Đơn vị* hoặc *Chi nhánh*), tiến độ mời khám, và so với đợt liền trước. Mọi con số đếm trực
   tiếp từ danh sách đã chấm. Thẻ lọc *Nên tư vấn* liệt kê người không vượt ngưỡng nhưng có từ
   hai yếu tố cần xử lý. Tệp Excel *Tải tất cả* có thêm trang tính *Phân tích* cùng nội dung.
8. **Ghi kết quả khám chuyên sâu.** Khi một người khám xong, mở trang của người đó và chọn một
   trong ba mức: *Không phát hiện vấn đề*, *Có yếu tố nguy cơ cần điều trị hoặc theo dõi*,
   *Phát hiện bệnh tim mạch hoặc mạch máu não*. Trang *Phân tích* lập bảng đối chiếu theo nhóm
   Cao, Cần lưu ý, Thấp: đây là cách công ty tự kiểm chứng phần mềm trên nhân viên của mình.
   Muốn so sánh công bằng, hãy mời khám cả một số người nhóm Thấp.

Tệp không có cột BMI vẫn dùng được nếu có hai cột *Chiều cao (cm)* và *Cân nặng (kg)*: phần mềm
tự tính BMI cho những dòng chưa có.

Tệp có thể thêm hai cột *Huyết áp tâm thu* và *Huyết áp tâm trương* (mmHg), hoặc một cột *Chỉ số
huyết áp* ghi dạng 130/85. Hai trị số này không bắt buộc và không làm thay đổi thứ tự mời khám.
Phần mềm dùng chúng để chỉ ra người có số đo từ 140/90 nhưng tệp ghi không tăng huyết áp (thẻ
lọc *Cần đo lại huyết áp* và mục *Huyết áp đo được* ở trang Phân tích).

Một số cách ghi của tệp nhân sự được nhận sẵn: tệp có *Năm sinh* hoặc *Ngày sinh* thay cho
*Tuổi* (tuổi tính đến ngày tải tệp); cột *Huyết áp* ghi dạng 130/80 được hiểu là số đo, không
phải mục có hay không tăng huyết áp; mã nhân viên, số điện thoại giữ nguyên số 0 ở đầu; cột
*STT* chỉ được dùng làm mã khi tệp không có cột mã nào khác. Mã xuất hiện hơn một lần được
cảnh báo trên trang đợt khám. Phần *So với đợt trước* chỉ so với đợt gần nhất có chung ít nhất
nửa số mã nhân viên của đợt lớn hơn, để không so nhầm giữa hai cơ sở hay với một phòng ban khám riêng.

Cần kiểm tra nhanh một người (khám lẻ, người mới vào)? Trang *Chấm một người*: nhập 10 thông
tin, xem kết quả ngay, không lưu. Đường huyết nhập theo mg/dL hoặc mmol/L; số thập phân dùng
dấu phẩy hay dấu chấm đều được.

## 4. Các trang

| Đường dẫn | Trang | Ai dùng |
|---|---|---|
| `/` | Giới thiệu phần mềm (công khai) | mọi người |
| `/dang-nhap` | Đăng nhập | mọi người |
| `/tong-quan` | Tổng quan: các đợt khám, số người mỗi nhóm, số đã mời, đã khám | nhân viên, quản trị |
| `/dot-kham/moi` | Tạo đợt khám, tải tệp mẫu | nhân viên, quản trị |
| `/dot-kham/{id}` | Danh sách ưu tiên của một đợt, cập nhật trạng thái, tải kết quả | nhân viên, quản trị |
| `/dot-kham/{id}/thay-tep` | Thay bằng tệp đã sửa và chấm lại (khi chưa ghi nhận theo dõi ai) | nhân viên, quản trị |
| `/dot-kham/{id}/xoa` | Xóa một đợt (phải gõ đúng tên đợt) | quản trị |
| `/nguoi/{id}` | Hồ sơ một người, ghi chú, báo cáo để in | nhân viên, quản trị |
| `/cham-nhanh` | Chấm một người, không lưu | nhân viên, quản trị |
| `/tai-khoan` | Đổi mật khẩu, tạo và thu hồi khoá API | nhân viên, quản trị |
| `/tai-lieu-api` | Hướng dẫn API kèm ví dụ | nhân viên, quản trị |
| `/quan-tri/nguoi-dung` | Tạo, khoá, đặt lại mật khẩu tài khoản | quản trị |
| `/quan-tri/nhat-ky` | Nhật ký truy cập | quản trị |

## 5. Tài khoản và an toàn dữ liệu

- **Hai vai trò.** *Quản trị* tạo tài khoản, xóa đợt khám, xem nhật ký. *Nhân viên y tế, nhân
  sự* tạo và xem đợt khám, cập nhật trạng thái, tải kết quả.
- **Mật khẩu.** Ít nhất 10 ký tự, có cả chữ và số. Tài khoản mới và tài khoản vừa đặt lại nhận
  mật khẩu tạm, phải đổi ở lần đăng nhập đầu. Sai mật khẩu 5 lần trong 5 phút thì tạm khoá
  đăng nhập (theo tên đăng nhập và theo máy). Phiên đăng nhập hết hạn sau 10 giờ.
- **Dữ liệu ở lại trong công ty.** Phần mềm chạy trên máy chủ của doanh nghiệp; việc chấm điểm
  chạy ngay trên máy đó, không gọi dịch vụ bên ngoài. Dữ liệu nằm trong một tệp SQLite.
- **Nhật ký truy cập.** Ghi ai đăng nhập, ai xem hồ sơ, ai tải tệp, ai sửa trạng thái, lúc nào.
  Nhật ký không chứa dữ liệu sức khỏe.
- **Trang web.** Chống giả mạo biểu mẫu (CSRF), không cho nhúng trang vào trang khác, chỉ chạy
  mã của chính phần mềm (Content-Security-Policy). Mật khẩu và khoá API chỉ lưu dạng băm.

## 6. API cho phần mềm khác

Mỗi người dùng tự tạo khoá API ở trang *Tài khoản*; khoá chỉ hiện một lần và thu hồi được bất
cứ lúc nào. Gửi khoá trong tiêu đề `Authorization: Bearer <khoá>`. Mô tả máy đọc được (OpenAPI)
ở `/api/v1/openapi.json`; trang `/tai-lieu-api` có ví dụ sẵn.

| Phương thức | Đường dẫn | Việc |
|---|---|---|
| GET | `/api/v1/health` | Máy chủ và mô hình đang chạy (không cần khoá) |
| POST | `/api/v1/score` | Chấm một hoặc nhiều hồ sơ (tối đa 1.000), không lưu |
| GET | `/api/v1/campaigns` | Danh sách đợt khám và số liệu tổng hợp |
| GET | `/api/v1/campaigns/{id}/people` | Người trong một đợt, nguy cơ cao nhất trước; lọc `flagged_only`, `status`, `page` |
| PATCH | `/api/v1/people/{id}` | Cập nhật trạng thái theo dõi và ghi chú của một người |

Ví dụ chấm một hồ sơ:

```bash
curl -X POST http://may-chu:8000/api/v1/score \
  -H "Authorization: Bearer sa_..." -H "Content-Type: application/json" \
  -d '{"profiles": [{"gender": "Male", "age": 58, "hypertension": 1, "heart_disease": 0,
       "ever_married": "Yes", "work_type": "Self-employed", "Residence_type": "Rural",
       "avg_glucose_level": 140, "bmi": 29.5, "smoking_status": "smokes"}]}'
```

Ví dụ đánh dấu một người đã được mời khám:

```bash
curl -X PATCH http://may-chu:8000/api/v1/people/141 \
  -H "Authorization: Bearer sa_..." -H "Content-Type: application/json" \
  -d '{"status": "da_moi", "note": "Hẹn khám ngày 15/12"}'
```

Trạng thái hợp lệ: `chua_lien_he`, `da_moi`, `da_kham`, `khong_tham_gia`.
Mã trả về: 200 thành công; 400 dữ liệu sai (kèm lý do bằng tiếng Việt); 401 thiếu hoặc sai khoá;
404 không có đợt hoặc người đó; 422 thiếu trường bắt buộc.

## 7. Cài đặt

### Dùng thử trên một máy Windows

Cần mô hình đã huấn luyện (`models/prediction_engine.joblib`, tạo bằng `.\run pipeline`).

```powershell
.venv\Scripts\pip install -e ".[web]"
.venv\Scripts\python -m stroke_advisor.web demo
.venv\Scripts\python -m stroke_advisor.web serve --db instance\demo.db
```

Lệnh `demo` tạo cơ sở dữ liệu thử với hai tài khoản (quản trị, nhân viên) và một đợt khám 50 hồ sơ mẫu; tên đăng nhập và mật
khẩu được ghi vào `instance\demo-tai-khoan.txt` (không đưa lên git). Mở http://localhost:8000.

### Cài cho công ty

```powershell
.venv\Scripts\python -m stroke_advisor.web create-admin --username quantri --full-name "Quản trị"
.venv\Scripts\python -m stroke_advisor.web serve --host 0.0.0.0 --port 8000
```

`create-admin` hỏi mật khẩu (hoặc đọc từ biến môi trường với `--password-env TEN_BIEN`). Sau đó
quản trị đăng nhập và tạo tài khoản cho nhân viên ở trang *Người dùng*.

### Bằng Docker

```bash
docker compose up -d --build
docker compose run --rm web python -m stroke_advisor.web create-admin --username quantri --full-name "Quản trị"
```

Máy chủ nghe cổng 8000 chỉ trên chính máy đó (`127.0.0.1:8000`). Dữ liệu nằm trong volume
`stroke-data`. Dockerfile và docker-compose.yml có trong dự án nhưng chưa được build thử trên
máy phát triển; hãy build thử một lần trước khi dùng thật.

### Biến môi trường

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `STROKE_WEB_DB` | `instance/stroke_web.db` | Đường dẫn tệp cơ sở dữ liệu |
| `STROKE_WEB_SECURE_COOKIES` | `0` | Đặt `1` khi trang chạy sau HTTPS |
| `STROKE_WEB_WEBFONTS` | `1` | Đặt `0` nếu máy chủ không ra Internet: trang dùng phông hệ thống |

### Mở cho mạng nội bộ

Đặt một reverse proxy có HTTPS (nginx, IIS, Caddy) trước cổng 8000, rồi đặt
`STROKE_WEB_SECURE_COOKIES=1`. Không mở thẳng cổng 8000 ra Internet.

### Sao lưu

Toàn bộ dữ liệu là một tệp SQLite. Dừng máy chủ rồi chép tệp đó (cùng các tệp `-wal`, `-shm`
nếu có); chép khi máy chủ đang chạy có thể được bản thiếu các thay đổi mới nhất. Với Docker:

```bash
docker compose stop web
docker compose run --rm -v "${PWD}:/sao-luu" web cp /app/instance/stroke_web.db /sao-luu/
docker compose start web
```

### Cập nhật mô hình

Chạy lại `.\run pipeline` (hoặc nhận tệp `models/prediction_engine.joblib` mới), rồi khởi động
lại máy chủ (với Docker: `docker compose up -d --build`). Các đợt khám đã chấm giữ nguyên kết
quả cũ; đợt mới dùng mô hình mới.

## 8. Giới hạn khi dùng

- Với người dưới 60 tuổi, phần mềm bỏ sót phần lớn ca khi thử lại (tìm ra 2/12 ca). Trên hồ sơ
  thử lại, xếp danh sách đơn giản theo tuổi tìm ra số ca tương đương. Vì vậy hãy coi thứ tự mời
  khám là gợi ý ban đầu, dùng thêm thẻ *Nên tư vấn* và bảng đối chiếu kết quả khám để tự đánh giá.
- Kết quả để xếp thứ tự mời khám, không phải chẩn đoán. Người ở nhóm Thấp vẫn có thể bị đột
  quỵ; người có triệu chứng phải đi khám ngay, không chờ phần mềm.
- Con số nguy cơ không gắn với một khoảng thời gian (ví dụ 10 năm), vì dữ liệu huấn luyện
  không ghi thời điểm.
- Mô hình chỉ thấy 10 thông tin. Mỡ máu, rung nhĩ, tiền sử đột quỵ, thuốc đang dùng không có
  trong đầu vào; bác sĩ cần xem thêm khi khám.
- Tỉ lệ ba nhóm ở công ty có thể khác số liệu mẫu trên trang giới thiệu.
- Một máy chủ, một tệp dữ liệu: phù hợp quy mô một công ty, chưa có đăng nhập một lần (SSO).

Đánh giá kỹ thuật chi tiết của mô hình và của bản web nằm trên trang Notion của dự án.

## 9. Nguồn

Ngưỡng, cách chia nhóm và các khuyến cáo y khoa dẫn theo danh mục ở
[docs/04_tai_lieu_tham_khao.md](04_tai_lieu_tham_khao.md); trang giới thiệu có khối *Nguồn*
với liên kết trực tiếp.

Trang *Phân tích đợt khám* dẫn thêm hai nghiên cứu, con số chép đúng phần tóm tắt bài báo gốc:

- O'Donnell và cộng sự, INTERSTROKE, Lancet 2016;388:761-775
  (<https://doi.org/10.1016/S0140-6736(16)30506-2>): mười yếu tố thay đổi được gắn với 90,7%
  nguy cơ đột quỵ trong dân số; riêng tăng huyết áp 47,9%.
- Ettehad và cộng sự, Lancet 2016;387:957-967
  (<https://doi.org/10.1016/S0140-6736(15)01225-8>): hạ huyết áp tâm thu mỗi 10 mmHg, nguy cơ
  đột quỵ còn 0,73 lần (khoảng tin cậy 95%: 0,68 đến 0,77).
