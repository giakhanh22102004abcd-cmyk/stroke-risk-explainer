# Ứng dụng web và quy trình năm bước

Tài liệu này mô tả phần người dùng nhìn thấy: ai dùng, làm theo thứ tự nào, mỗi bước đạt hay không đạt theo tiêu
chí gì, và phần mềm giữ dữ liệu thế nào. Mã nằm trong `src/stroke_advisor/web/`.

## 1. Ai dùng và nhận được gì

Người dùng là bộ phận y tế hoặc nhân sự của doanh nghiệp, sau một đợt khám sức khỏe định kỳ. Họ có một danh sách
vài trăm đến vài chục nghìn người và ngân sách khám chuyên sâu chỉ đủ cho một phần. Ứng dụng trả lời ba câu hỏi:

1. Mời ai trước?
2. Vì sao là người này?
3. Đã mời đến đâu, còn sót ai?

Người dùng thứ hai là bác sĩ khám chuyên sâu. Họ không cần biết quy trình năm bước: họ cần danh sách người chờ
theo đúng thứ tự mời, lý do của từng người, và một chỗ ghi kết quả thật nhanh. Phần đó là **Phòng khám** (mục 6).

Ứng dụng không chẩn đoán. Con số của mỗi người là xác suất ước tính rằng một người có hồ sơ như vậy đã từng được
chẩn đoán đột quỵ; nó chỉ dùng để xếp thứ tự.

## 2. Năm bước và tiêu chí của từng bước

Năm bước này hiện trên thanh tiến trình của mọi trang làm việc, trên trang giới thiệu, và có bảng tiêu chí đầy đủ
ở trang **Tiêu chí và bằng chứng** (`/tieu-chi`). Tên bước lấy từ một nguồn duy nhất, `content.BUSINESS_STEPS`.

| Bước | Việc làm | Tiêu chí | Khi không đạt |
|---|---|---|---|
| 1. Chuẩn bị tệp | Điền danh sách theo tệp mẫu (Excel hoặc CSV), mỗi người một dòng | Có cột Tuổi và Giới tính; tối đa 20.000 dòng và 20 MB; tuổi từ 18 | Tệp thiếu một trong hai cột thì không được nhận. Dòng thiếu tuổi hoặc giới tính bị đánh dấu lỗi kèm lý do; các dòng khác vẫn được chấm |
| 2. Tạo đợt khám | Tải tệp lên, khai số đo không khí của địa bàn một lần cho cả đợt | Số đo môi trường nằm trong khoảng phần mềm đã học | Số đo ngoài khoảng vẫn được chấm, kèm cảnh báo kém tin cậy. Ô để trống dùng mức ở giữa của dữ liệu đã học |
| 3. Xếp ưu tiên | Cả danh sách xếp theo con số, cao nhất ở đầu | Mời khám chuyên sâu khi con số từ ngưỡng sàng lọc; nhóm Cao (từ ngưỡng thứ hai) mời trước nhất | Dưới ngưỡng thì chưa ưu tiên mời. Ai có từ 2 yếu tố cá nhân cần xử lý (bệnh nền, lối sống, BMI) vào nhóm Nên tư vấn; số đo không khí của địa bàn không tính vào số này |
| 4. Giải thích từng người | Mỗi người có danh sách yếu tố đẩy con số lên, kéo xuống | Một yếu tố chỉ được nêu là lý do khi chiều tác động khớp với khuyến cáo y khoa và giá trị không bị bỏ trống | Yếu tố không khớp vẫn hiện trong bảng thông tin đầu vào nhưng không được nêu là lý do. Ozone và nhiệt độ luôn chỉ là bối cảnh |
| 5. Theo dõi và báo cáo | Ghi trạng thái từng người, xuất danh sách, xem phân tích | Mọi người vượt ngưỡng đã được liên hệ; người đã khám có kết quả ghi lại | Trang đợt khám và trang Phân tích chỉ ra ai chưa được liên hệ và việc nên làm tiếp |

Hai quyết định thiết kế trong bảng này đến từ dữ liệu:

- **Chỉ tuổi và giới tính là bắt buộc.** Danh sách khám định kỳ thật hiếm khi đủ cột. Mục không khai được chấm
  với giá trị giả định và trang của từng người ghi rõ đã giả định gì.
- **Hồ sơ "từng nhồi máu cơ tim nhưng không có bệnh mạch vành" vẫn được chấm**, kèm lời nhắc kiểm tra lại. Trong
  dữ liệu, hơn một nửa số người từng nhồi máu cơ tim khai như vậy và đó là nhóm có tỉ lệ đột quỵ cao; từ chối
  chấm là bỏ đúng những người cần mời nhất.

## 3. Hai ngưỡng, ba nhóm và thước ngưỡng

Hai ngưỡng được ấn định trên dự đoán ngoài mẫu của dữ liệu phát triển, trước khi mở dữ liệu năm 2025, và không
chỉnh lại sau đó:

- **Ngưỡng sàng lọc:** mức con số tìm ra khoảng 80% số người từng đột quỵ.
- **Ngưỡng nhóm Cao:** mức con số tìm ra khoảng 50%.

Ba nhóm: Thấp (dưới ngưỡng sàng lọc), Cần lưu ý (giữa hai ngưỡng), Cao (từ ngưỡng thứ hai). Giá trị cụ thể và
hiệu quả tại hai ngưỡng nằm ở `02_huan_luyen_va_kiem_dinh.md` và được ứng dụng đọc trực tiếp từ mô hình đang chạy.

**Hai bộ ngưỡng, chọn theo từng đợt khám.** Người đang đi làm khỏe hơn mặt bằng chung, nên với bộ ngưỡng chung phần
lớn họ rơi vào nhóm Thấp và chỉ khoảng một nửa số ca được mời. Mô hình vì thế mang thêm một bộ chọn theo cùng luật
nhưng chỉ trên người đang đi làm của dữ liệu phát triển:

| Bộ ngưỡng | Mời khám từ | Nhóm Cao từ | Trên người đang đi làm năm 2025 |
|---|---|---|---|
| Người đang đi làm (mặc định cho đợt mới) | 1,39% | 4,05% | Tìm 79% số ca, mời 37% danh sách, cứ 32 người mời có 1 ca |
| Mọi người trưởng thành | 3,49% | 7,77% | Tìm 55% số ca, mời 15% danh sách, cứ 19 người mời có 1 ca |

Bộ được chọn ở bước 2 (ô "Ngưỡng mời khám" của trang tạo đợt) và lưu cùng đợt. Con số của từng người, phân vị và
lời giải thích không đổi; chỉ hai vạch chia nhóm và tỉ lệ quan sát của từng nhóm đổi. Mọi trang của một đợt (danh
sách, thước ngưỡng, phân tích, phòng khám, báo cáo in, tệp xuất có dòng "Bộ ngưỡng") và việc chấm lại khi thay tệp
đều dùng bộ của đợt. Đợt tạo trước khi có lựa chọn này giữ bộ chung. Chấm nhanh và API mặc định dùng bộ chung. Trang
Tiêu chí (`/tieu-chi#nguong-di-lam`) đặt hai bộ cạnh nhau trên cùng nhóm người.

**Thước ngưỡng** là hình dùng xuyên suốt ứng dụng: một thanh ngang chia ba vùng (Thấp 40% chiều dài, Cần lưu ý
30%, Cao 30%), có hai vạch tại hai ngưỡng. Vì con số của hầu hết mọi người nằm dưới 10%, thước chia tuyến tính
theo từng vùng chứ không theo cả khoảng 0 đến 100%; nhờ vậy hai ngưỡng luôn nằm ở cùng một chỗ trên mọi trang.
Thước xuất hiện ở năm nơi:

| Nơi | Thước cho biết gì |
|---|---|
| Trang đợt khám | Phân bố con số của cả danh sách (biểu đồ cột đặt trên thước) |
| Mỗi dòng trong bảng | Vị trí của người đó so với hai ngưỡng |
| Trang từng người | Một ghim tại con số của người đó |
| Mô phỏng "nếu... thì" | Ghim mờ ở con số cũ, ghim đậm ở con số mới |
| Phiếu khám và trang Phân tích hồ sơ | Ghim của người đó, kèm dải của người cùng giới, cùng lứa tuổi trên cùng thang |

Hàm `service.ruler_position` tính vị trí; kiểm thử `test_ruler_positions_and_distribution_follow_the_two_thresholds`
giữ cho ghim luôn rơi đúng vùng của nhóm.

## 4. Giải thích từng người

- Phần đóng góp của từng yếu tố tính bằng TreeSHAP chính xác trên mô hình cây đang chạy, không dùng xấp xỉ.
- Mỗi yếu tố được đối chiếu với khuyến cáo y khoa (`guidelines.py`). Ba kết luận: khớp, không khớp, hoặc chỉ là
  bối cảnh. Chỉ yếu tố khớp mới được viết thành lý do.
- Ozone và nhiệt độ là biến đại diện cho vùng khí hậu, không phải thứ một người hay một doanh nghiệp thay đổi
  được, nên luôn được ghi là bối cảnh.
- Bụi mịn là việc của địa bàn: nó được nêu trong phần giải thích nhưng không tính vào số "yếu tố cá nhân cần xử
  lý" của từng người.
- Mô phỏng "nếu... thì" cho sửa các mục của hồ sơ rồi chấm lại, và cho thấy con số đi từ đâu đến đâu trên
  thước. Kết quả mô phỏng không được lưu; hồ sơ gốc giữ nguyên.

## 5. Theo dõi

Mỗi người có một trong bốn trạng thái: Chưa liên hệ, Đã mời khám, Đã khám chuyên sâu, Không tham gia. Người đã
khám có thể ghi huyết áp đo được và kết luận. Trang Phân tích của đợt khám tổng hợp: số người mỗi nhóm, phần đã
liên hệ trong số người vượt ngưỡng, yếu tố cần xử lý phổ biến nhất, so sánh với đợt trước, và danh sách việc nên
làm tiếp. Mọi bảng xuất được ra Excel.

## 6. Phòng khám: phần dành cho bác sĩ

### 6.1. Ba màn hình

| Màn hình | Bác sĩ làm gì | Quy tắc |
|---|---|---|
| Phòng khám (`/kham`) | Chọn đợt khám | Nếu chỉ một đợt còn người chờ thì vào thẳng danh sách của đợt đó |
| Danh sách khám (`/dot-kham/{id}/kham`) | Thấy ai đang chờ, ai đã khám; tìm theo mã hoặc họ tên | Chỉ gồm người vượt ngưỡng sàng lọc, xếp theo con số giảm dần, tức đúng thứ tự mời. Ô tìm kiếm tra trong cả đợt, kể cả người dưới ngưỡng |
| Phiếu khám (`/kham/{id}`) | Đọc lý do được mời và việc nên xử lý, ghi kết quả, sang người kế tiếp | Phải chọn một trong ba kết quả trước khi lưu. "Không đến khám" chuyển người đó sang trạng thái Không tham gia. Hết người chờ thì quay về danh sách |

Phiếu khám gói trong một màn hình: bên trái là thông tin để đọc, bên phải là khối ghi kết quả luôn nằm trong tầm
mắt khi cuộn. Ba kết quả chọn được bằng phím 1, 2, 3; nút chính là "Lưu và sang người tiếp theo". Kết quả ghi ở
mức nhóm (không phát hiện vấn đề, có yếu tố nguy cơ cần theo dõi, phát hiện bệnh tim mạch hoặc mạch máu não);
chẩn đoán chi tiết thuộc về bệnh án, không thuộc về phần mềm này.

Không có vai trò "bác sĩ" riêng: bác sĩ dùng tài khoản nhân viên y tế. Mọi lần mở danh sách khám, mở phiếu và
ghi kết quả đều vào nhật ký.

### 6.2. Phân tích một hồ sơ

Trang **Phân tích hồ sơ** (`/cham-nhanh`) dành cho một người không nằm trong danh sách nào. Bác sĩ nhập thông tin
trong bệnh án (chỉ tuổi và giới tính là bắt buộc); phần mềm chấm, giải thích và vẽ kết quả. Kết quả không được
lưu. Phiếu khám dùng lại đúng các hình này cho người trong danh sách.

| Hình | Trả lời câu hỏi | Cách tính | Điều hình không nói |
|---|---|---|---|
| Thác đóng góp | Con số này từ đâu ra | Đi từ mức nền của nhóm tham chiếu, mỗi yếu tố cộng vào hoặc trừ đi bao nhiêu điểm phần trăm. Tám yếu tố lớn nhất vẽ riêng, phần còn lại gộp một dòng, nên tổng luôn đúng bằng con số. Hai vạch dọc là hai ngưỡng | Yếu tố bối cảnh (ozone, nhiệt độ) và yếu tố có hướng ngược khuyến cáo vẫn được vẽ, có gắn nhãn; chúng không được nêu là lý do |
| Dải cùng giới, cùng lứa tuổi | Cao hay thấp so với người giống mình | 101 phân vị của con số trong 12 nhóm (2 giới, 6 nhóm tuổi) trên 162.637 hồ sơ năm 2025, lưu sẵn trong mô hình (`evaluation.peer_reference`). Dải vẽ trên cùng thang với thước ngưỡng | Câu "cao hơn X% người cùng nhóm" luôn làm tròn xuống |
| Đường theo tuổi | Cùng hồ sơ này ở tuổi khác thì sao | Chấm 63 bản sao của hồ sơ, tuổi từ 18 đến 80, mọi thông tin khác giữ nguyên | Đây là so sánh các hồ sơ giống hệt ở những tuổi khác nhau, không phải dự báo tương lai của một người. Khi đường có đoạn đi xuống, trang ghi rõ đó là giới hạn đã nêu ở trang Tiêu chí |
| Bảng kịch bản lối sống | Con số đổi thế nào nếu khác đi một yếu tố | Chấm lại hồ sơ với từng thay đổi: đã bỏ thuốc, có vận động, không uống rượu bia nhiều, BMI về 24,9; thêm một dòng gộp tất cả | Đây là so sánh giữa các hồ sơ trong dữ liệu khảo sát, không phải mức giảm sẽ đạt được. Bệnh đã chẩn đoán không có trong bảng vì mô hình không biểu diễn được bệnh đã kiểm soát tốt |

Hai điều được giữ nguyên tắc ngay trên hình:

- **Hình vẽ phải khớp con số.** Thác đóng góp dùng đúng phép phân rã của phần giải thích, nên mức nền cộng mọi
  thanh bằng đúng con số hiển thị. Kiểm thử `test_profile_charts_add_up_and_only_offer_lifestyle_changes` giữ điều
  này.
- **Giới hạn hiện ngay cạnh con số.** Ví dụ với một hồ sơ nam 62 tuổi, BMI 29,5: đổi BMI về 24,9 làm con số của
  mô hình *tăng* 0,5 điểm phần trăm. Dòng đó vẫn được vẽ, và ngay dưới nó là lưu ý rằng hướng này ngược khuyến
  cáo y khoa và là đặc thù của dữ liệu khảo sát, không phải bằng chứng rằng giảm cân có hại.

Toạ độ của mọi hình tính trong `web/charts.py`. Hình là HTML, CSS và một SVG, không dùng JavaScript, nên in được,
không vướng chính sách CSP, và mỗi hình có một câu tóm tắt bằng chữ cho trình đọc màn hình.

### 6.3. Chụp ảnh bệnh án: có nguy cơ không, vì đang có gì, hồ sơ còn thiếu gì

Bác sĩ không phải gõ lại bệnh án. Trang Phân tích hồ sơ có hai lối vào: **chụp ảnh bệnh án** (tối đa 4 trang của
cùng một bệnh án, JPEG, PNG hoặc WebP, mỗi ảnh 12 MB) hoặc nhập bằng tay. Dù vào lối nào, trang kết quả mở đầu
bằng khối **Trả lời ngắn** với đúng ba câu bác sĩ hỏi, rồi mới tới biểu đồ.

| Câu hỏi | Trả lời bằng gì | Quy tắc |
|---|---|---|
| Có nguy cơ không | "Có, ở mức cao", "Có, ở mức cần lưu ý" hoặc "Chưa tới ngưỡng", kèm con số và ngưỡng đã vượt | So với hai ngưỡng đã chốt trước; luôn kèm câu "Đây là mức ưu tiên khám, không phải chẩn đoán" |
| Vì đang có gì | Các yếu tố đẩy con số lên nhiều nhất, kèm giá trị trong hồ sơ | Chỉ nêu yếu tố có hướng khớp khuyến cáo. Bệnh mà bệnh án không ghi chỉ là "Không" do phần mềm tạm coi, nên không được kể là lý do kéo xuống |
| Hồ sơ còn thiếu gì | Tên từng mục thiếu, mục nào nên bổ sung trước | Thử từng mục một (xem bên dưới); mục có thể làm đổi nhóm được nêu trước |

**Bước đọc ảnh** (`record_reader.py`) đi theo một chuỗi cố định, bước nào cũng có quy tắc:

1. *Chuẩn hoá ảnh.* Xoay theo hướng chụp, thu cạnh dài về tối đa 2.576 điểm ảnh, nén lại thành JPEG. Toàn bộ
   siêu dữ liệu (vị trí chụp, tên máy) bị bỏ trước khi ảnh rời máy chủ.
2. *Đọc bằng mô hình ngôn ngữ có thị giác* (Claude, qua Anthropic API) với **khuôn trả lời đóng**: 14 mục cá nhân
   mà mô hình dự đoán dùng, mỗi mục chỉ được nhận một giá trị trong danh sách cố định hoặc "không thấy", và phải
   kèm **câu trích nguyên văn** từ bệnh án.
3. *Không có câu trích thì bỏ.* Giá trị thiếu câu trích bị coi như bệnh án không ghi.
4. *Phép tính do máy chủ làm, không do mô hình ngôn ngữ.* Tuổi tính từ năm sinh và năm khám; BMI tính từ chiều
   cao và cân nặng. Dòng kết quả ghi rõ "Tính từ năm sinh 1961, đến năm 2026".
5. *Qua cùng cửa kiểm tra với ô nhập tay.* Mọi giá trị đi qua `schema.parse_value`; số vô lý bị loại.
6. *Chẩn đoán khác số đo.* Một lần đo huyết áp 160/95 không tự thành "tăng huyết áp". Những điều bệnh án ghi mà
   mô hình không dùng (số đo huyết áp, mỡ máu, đường huyết, rung nhĩ, thuốc chống đông, tiền sử gia đình, siêu âm
   tim) nằm ở khối riêng **"Bệnh án còn ghi, mô hình chưa tính"** để bác sĩ cân nhắc bên cạnh con số.
7. *Đã từng đột quỵ hoặc thiếu máu não thoáng qua* thì trang báo ngay: người này thuộc diện dự phòng tái phát,
   con số sàng lọc không dùng để quyết định cho họ.
8. *Chữ trong ảnh là dữ liệu, không phải lệnh.* Mô hình ngôn ngữ được dặn không làm theo chữ trong ảnh; trang
   hiển thị câu trích ở dạng văn bản thuần.
9. *Thiếu tuổi hoặc giới tính thì không chấm.* Trang hiện bảng đã đọc và biểu mẫu điền sẵn để bác sĩ bổ sung.

Sau khi đọc, trang hiện **bảng đối chiếu** ba cột: mục, phần mềm ghi là, chữ trong bệnh án. Bác sĩ so từng dòng
với bệnh án; mục nào sai thì sửa ở biểu mẫu cuối trang và phân tích lại. Bảng này là bắt buộc chứ không phải
trang trí: người chốt hồ sơ là bác sĩ, không phải máy đọc.

**"Hồ sơ còn thiếu gì" tính thế nào** (`charts.gaps`). Một mục bị coi là thiếu khi BMI để trống, khi câu trả lời
là "Không rõ", hoặc khi một bệnh nền không được ghi (phần mềm tạm coi là "Không"). Với từng mục thiếu, phần mềm
lần lượt thay vào mọi giá trị có thể, giữ nguyên phần còn lại và chấm lại. Mục nào có một giá trị làm người này
**đổi nhóm** thì được gắn "Có thể đổi nhóm" và xếp lên đầu; mỗi mục kèm cách bổ sung (hỏi tiền sử, xem creatinin,
xem đường huyết lúc đói hoặc HbA1c...). Ví dụ với một bệnh án nam 65 tuổi, tăng huyết áp, mỡ máu cao, đang hút
thuốc (con số 6,3%, nhóm Cần lưu ý): 5 trong 7 mục thiếu đủ sức đưa người này lên nhóm Cao, riêng bệnh mạch vành
nếu có sẽ đưa con số lên 10,6%. Đây là phép thử từng mục, không phải khoảng tin cậy.

**Điều kiện và giới hạn.**

- Tính năng cần khoá Anthropic API của chính cơ sở, ghi trong tệp `.env`. Không có khoá thì ô chụp ảnh tắt,
  trang nói rõ lý do, và lối nhập tay cho kết quả giống hệt.
- Ảnh đi ra một dịch vụ bên ngoài nên có **ô xác nhận bắt buộc**. Ảnh chỉ nằm trong bộ nhớ của lần gọi, không
  được lưu; nhật ký chỉ ghi "N ảnh, đọc được X/14 mục", không ghi nội dung. Trang nhắc che họ tên và số định danh
  nếu quy định của cơ sở yêu cầu: phần mềm chỉ cần tuổi, giới tính, tiền sử, chẩn đoán và chỉ số.
- Bước đọc ảnh được kiểm bằng thư viện thật nối với máy chủ giả (13 bài kiểm thử: khuôn yêu cầu, từng quy tắc ở
  trên, mọi đường lỗi). **Độ chính xác trên bệnh án thật, nhất là bệnh án viết tay, chưa được đo**; vì thế mới có
  bảng đối chiếu. Ảnh HEIC chưa được nhận.

## 7. Các trang

| Đường dẫn | Nội dung | Quyền |
|---|---|---|
| `/` | Trang giới thiệu | Công khai |
| `/tong-quan` | Các đợt khám và việc đang dở | Đăng nhập |
| `/dot-kham/moi` | Bước 1 và 2: tệp mẫu, tải tệp, số đo môi trường | Đăng nhập |
| `/dot-kham/{id}` | Bước 3: bảng xếp ưu tiên, bộ lọc, cập nhật trạng thái hàng loạt | Đăng nhập |
| `/nguoi/{id}` | Bước 4: giải thích, mô phỏng, ghi theo dõi, báo cáo in được | Đăng nhập |
| `/dot-kham/{id}/phan-tich` | Bước 5: phân tích đợt khám | Đăng nhập |
| `/tieu-chi` | Tiêu chí của năm bước và toàn bộ bằng chứng kiểm định | Đăng nhập |
| `/kham`, `/dot-kham/{id}/kham`, `/kham/{id}` | Phòng khám: chọn đợt, danh sách khám, phiếu khám | Đăng nhập |
| `/cham-nhanh` | Phân tích một hồ sơ không cần tệp: ba câu trả lời ngắn, bốn biểu đồ, mục còn thiếu | Đăng nhập |
| `/cham-nhanh/anh` | Nhận ảnh bệnh án, đọc thành hồ sơ rồi phân tích ngay | Đăng nhập |
| `/tai-khoan`, `/tai-lieu-api` | Đổi mật khẩu, khoá API, tài liệu API | Đăng nhập |
| `/quan-tri/nguoi-dung`, `/quan-tri/nhat-ky` | Tài khoản và nhật ký thao tác | Quản trị |

Hai vai trò: **Quản trị** (thêm, khoá, đặt lại tài khoản; xoá đợt khám; xem nhật ký) và **Nhân viên y tế, nhân
sự** (mọi việc còn lại).

## 8. API

Năm điểm cuối, xác thực bằng tiêu đề `Authorization: Bearer <khoá>`; khoá do từng người tự tạo và thu hồi.

| Điểm cuối | Việc làm |
|---|---|
| `GET /api/v1/health` | Máy chủ và mô hình đang chạy |
| `POST /api/v1/score` | Chấm một hoặc nhiều hồ sơ, không lưu. Trường `population` chọn bộ ngưỡng (`all` mặc định, `employed` cho người đang đi làm); kết quả trả lại bộ đã dùng và hai ngưỡng (`thresholds_percent`) |
| `GET /api/v1/campaigns` | Danh sách đợt khám và số liệu tổng hợp, kèm bộ ngưỡng của từng đợt (`population`) |
| `GET /api/v1/campaigns/{id}/people` | Từng người trong một đợt khám |
| `PATCH /api/v1/people/{id}` | Cập nhật trạng thái theo dõi của một người |

## 9. Dữ liệu và bảo mật

- **Lưu trữ:** một tệp SQLite với năm bảng (tài khoản, phiên, khoá API, đợt khám, người) và bảng nhật ký. Mỗi
  đợt khám ghi lại tên mô hình, ngày huấn luyện, bộ ngưỡng và hai ngưỡng tại thời điểm chấm, nên kết quả cũ vẫn đọc đúng
  khi mô hình được thay.
- **Định danh là tuỳ chọn:** cột mã nhân viên và họ tên có thể bỏ trống; phần mềm chấm theo số thứ tự dòng.
- **Mật khẩu:** băm bằng scrypt với muối riêng; tối thiểu 10 ký tự, có cả chữ và số. Tài khoản mới nhận mật khẩu
  tạm và phải đổi ở lần đăng nhập đầu.
- **Phiên và khoá API:** máy chủ chỉ lưu mã băm; phiên hết hạn sau 10 giờ; cookie đặt `HttpOnly` và `SameSite`.
- **Chặn đoán mật khẩu:** 5 lần sai trong 5 phút thì khoá tạm tên đăng nhập đó (bộ đếm dùng chung cho trang đăng
  nhập và ô "mật khẩu hiện tại" khi đổi mật khẩu); 30 lần sai trong 5 phút từ một địa chỉ IP thì khoá tạm địa chỉ
  đó. Ngưỡng theo IP cao hơn vì cả phòng làm việc sau một đường mạng thường dùng chung một địa chỉ. Tên không tồn
  tại vẫn được băm thử một lần, nên không đo thời gian trả lời để dò ra tên có thật được.
- **Địa chỉ IP thật sau proxy:** máy chủ chỉ tin tiêu đề `X-Forwarded-For` từ các proxy được khai ở
  `--forwarded-allow-ips` hoặc biến `STROKE_WEB_FORWARDED_ALLOW_IPS` (mặc định 127.0.0.1). Chạy sau reverse proxy
  hoặc sau cổng Docker mà không khai đúng thì mọi người dùng mang chung một địa chỉ: nhật ký không phân biệt được
  ai, và việc khoá theo IP tác động lên cả công ty.
- **Biểu mẫu:** mọi thao tác ghi đều kiểm mã chống giả mạo yêu cầu (CSRF); mã được đổi mới khi đăng nhập và đăng
  xuất.
- **Kích thước yêu cầu:** mỗi đường dẫn có hạn mức riêng (tệp danh sách 21 MB, ảnh bệnh án 4 x 12 MB, API 4 MB,
  biểu mẫu thường 256 KB), kiểm tra trước khi máy chủ đọc thân yêu cầu và trước bước đăng nhập. Tệp danh sách chỉ
  được đọc tới dòng thứ 20.001; tệp Excel nở ra quá 200 MB khi giải nén bị từ chối. Việc chấm cả tệp chạy ở luồng
  riêng nên các trang khác không phải chờ.
- **Hạn mức:** mỗi tài khoản đọc tối đa 40 ảnh bệnh án mỗi giờ (mỗi lần đọc là một lần gọi dịch vụ tính phí), máy
  chủ chạy tối đa 2 lần đọc ảnh cùng lúc; mỗi khoá API chấm tối đa 5.000 hồ sơ mỗi phút.
- **Trình duyệt:** chính sách CSP không cho chạy mã viết thẳng trong trang, cấm nhúng khung, tắt dò kiểu tệp.
- **Tệp xuất:** ô chữ bắt đầu bằng `=`, `+`, `-`, `@` (dấu hiệu công thức Excel) được ghi thành chữ thường, nên
  một ô do người khác nhập như `=HYPERLINK(...)` không chạy khi phòng nhân sự mở tệp.
- **Ảnh bệnh án:** chỉ gửi đi khi người dùng đánh dấu ô xác nhận; chỉ nhận JPEG, PNG, WebP; ảnh được thu nhỏ trước
  khi giải mã đầy đủ (không tốn hàng trăm MB bộ nhớ); bỏ siêu dữ liệu trước khi gửi; ảnh được giữ trong bộ nhớ,
  không ghi tạm ra đĩa, không lưu kết quả đọc; nhật ký chỉ ghi số ảnh và số mục đọc được.
- **Khoá API:** quản trị đặt lại mật khẩu của một tài khoản thì mọi khoá API của tài khoản đó bị thu hồi cùng lúc;
  tài khoản đang phải đổi mật khẩu không gọi được API.
- **Nhật ký:** đăng nhập (cả lần sai), xem đợt khám và hồ sơ từng người, tạo, thay, xoá đợt khám, cập nhật
  trạng thái, tải danh sách, in báo cáo, quản lý tài khoản, tạo và thu hồi khoá, và mọi lần gọi API đều được ghi
  kèm người làm, thời điểm và địa chỉ IP. Lần đăng nhập sai chỉ ghi tên đăng nhập có tồn tại hay không, không ghi
  chữ đã gõ (người dùng hay gõ nhầm mật khẩu vào ô tên). Nhật ký truy cập của uvicorn tắt, vì đường dẫn mô phỏng
  "nếu ... thì sao" mang số đo sức khỏe trong chuỗi truy vấn.
- **Còn để ngỏ:** mọi tài khoản nhân viên làm việc được với mọi đợt khám (chưa phân quyền theo đợt); cookie chỉ
  đặt `Secure` khi bật `STROKE_WEB_SECURE_COOKIES=1`, cần bật khi chạy sau HTTPS; tài liệu API
  (`/api/v1/openapi.json`) mở công khai để bên tích hợp đọc.

## 10. Giao diện

Giao diện được làm lại theo hai bộ quy tắc thiết kế. Phần ứng dụng theo hướng "công cụ làm việc": nền nhạt, đầu
trang màu xanh cổ vịt đậm, một thanh năm bước thay cho trình đơn dài, dải số liệu một dòng thay cho các ô chỉ số,
và thước ngưỡng là hình nhận diện. Trang giới thiệu theo hướng trang công ty: nói ngay phần mềm làm gì, cho thấy
đúng màn hình thật của sản phẩm, một việc chính trên mỗi màn hình.

Không có dòng nào trong giao diện dùng từ chuyên môn của mô hình: người dùng thấy "con số", "ngưỡng", "nhóm",
"yếu tố đẩy lên, kéo xuống". Trang của bác sĩ thêm "mức nền", "điểm phần trăm" và "trung vị", là những từ
người làm lâm sàng vẫn dùng. Tên phương pháp chỉ xuất hiện ở trang Tiêu chí và bằng chứng, nơi dành cho người cần
kiểm tra lại.
