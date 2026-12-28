# Ứng dụng web và quy trình năm bước

Cả ứng dụng phục vụ một câu hỏi: **khi số suất khám chuyên sâu có hạn, nên mời ai trước và vì sao?** Tài liệu này mô
tả phần người dùng nhìn thấy: ai dùng, làm theo thứ tự nào, mỗi bước đạt hay không đạt theo tiêu chí gì, và phần mềm
giữ dữ liệu thế nào. Mã nằm trong `src/stroke_advisor/web/`. Mở thử với dữ liệu mẫu: `stroke-advisor app --demo`.

## 1. Ai dùng và nhận được gì

Người dùng là bộ phận y tế hoặc nhân sự của doanh nghiệp, sau một đợt khám sức khỏe định kỳ. Họ có một danh sách
vài trăm đến vài chục nghìn người và ngân sách khám chuyên sâu chỉ đủ cho một phần. Ứng dụng trả lời ba câu hỏi:

1. Có chừng này suất thì mời ai trước?
2. Vì sao là người này?
3. Đã mời đến đâu, ai vượt ngưỡng mà chưa có suất?

Người dùng thứ hai là bác sĩ khám chuyên sâu. Họ không cần biết quy trình năm bước: họ cần danh sách người chờ
theo đúng thứ tự mời, lý do của từng người, và một chỗ ghi kết quả thật nhanh. Phần đó là **Phòng khám** (mục 7).

Người thứ ba là chính **bệnh nhân**. Họ mở trang riêng của mình trên điện thoại, thấy mình có những bệnh gì, bệnh nằm ở
đâu trong cơ thể, dẫn tới đột quỵ ra sao, chặn lại thế nào, rồi chọn một việc để bắt đầu (mục 5). Bảy ngày sau có người hỏi lại
đúng việc đó (mục 6).

Ứng dụng không chẩn đoán. Con số của mỗi người là xác suất ước tính rằng một người có hồ sơ như vậy đã từng được
chẩn đoán đột quỵ; nó chỉ dùng để xếp thứ tự.

## 2. Năm bước và tiêu chí của từng bước

Năm bước này hiện trên thanh tiến trình của các trang về một đợt khám (macro `flow` trong `_ui.html`); bước đang làm ghi
kèm tiêu chí của nó. Bảng tiêu chí đầy đủ nằm ở trang **Tiêu chí và bằng chứng** (`/tieu-chi#cac-buoc`).

| Bước | Việc làm | Tiêu chí | Khi không đạt |
|---|---|---|---|
| 1. Chuẩn bị tệp | Điền danh sách theo tệp mẫu (Excel hoặc CSV), mỗi người một dòng | Có cột Tuổi và Giới tính; tối đa 20.000 dòng và 20 MB; tuổi từ 18 | Tệp thiếu một trong hai cột thì không được nhận. Dòng thiếu tuổi hoặc giới tính bị đánh dấu lỗi kèm lý do; các dòng khác vẫn được chấm |
| 2. Tạo đợt khám | Tải tệp lên, nhập số suất khám chuyên sâu nếu đã biết. Số đo không khí của địa bàn không bắt buộc, khai một lần cho cả đợt | Số suất là số nguyên từ 1. Số đo môi trường, nếu khai, nằm trong khoảng phần mềm đã học | Số đo ngoài khoảng vẫn được chấm, kèm cảnh báo kém tin cậy. Ô để trống dùng mức ở giữa của dữ liệu đã học |
| 3. Chọn người mời | Cả danh sách xếp theo con số, cao nhất ở đầu; phần mềm lấy vừa đủ số suất từ trên xuống | Có số suất thì mời đúng chừng ấy người. Chưa có thì mời khi con số từ ngưỡng sàng lọc; nhóm Cao (từ ngưỡng thứ hai) mời trước nhất | Vượt ngưỡng mà hết suất thì trang ghi rõ còn bao nhiêu người như vậy. Dưới ngưỡng mà có từ 2 yếu tố cá nhân cần xử lý (bệnh nền, lối sống, BMI) thì vào nhóm Nên tư vấn; số đo không khí của địa bàn không tính vào số này |
| 4. Giải thích từng người | Mỗi người có danh sách yếu tố đẩy con số lên, kéo xuống | Một yếu tố chỉ được nêu là lý do khi chiều tác động khớp với khuyến cáo y khoa và giá trị không bị bỏ trống | Yếu tố không khớp vẫn hiện trong bảng thông tin đầu vào nhưng không được nêu là lý do. Ozone và nhiệt độ luôn chỉ là bối cảnh |
| 5. Theo dõi và báo cáo | Ghi trạng thái từng người, xuất danh sách, xem phân tích | Mọi người được mời đã được liên hệ; người đã khám có kết quả ghi lại | Người không tham gia thì suất sang người kế tiếp. Trang đợt khám và trang Phân tích chỉ ra ai chưa được liên hệ và việc nên làm tiếp |

**Tệp không cần dọn trước.** Phần mềm tự tìm dòng tiêu đề, dù phía trên có tên công ty, quốc hiệu, tên danh sách, hay bảng nằm ở
trang tính thứ hai (`layout.py`). Tiêu đề hai tầng được ghép lại ("Huyết áp" và "Tâm thu"); năm sinh viết vào cột Nam hay cột Nữ
thì đọc ra cả tuổi lẫn giới tính. Dòng tên phòng ban, dòng tổng cộng và chữ ký được bỏ qua, và mục "Ghi chú của đợt khám" kể rõ đã
bỏ dòng nào. Dòng nào có tuổi hoặc giới tính thì không bao giờ bị bỏ. Nhiều trang tính cùng có danh sách thì phần mềm chỉ đọc
trang đầu và báo ngay ở đầu trang. Số dòng ghi trong ứng dụng là số dòng thật khi mở tệp bằng Excel. Trang Tạo đợt khám có một tệp như
vậy để tải về thử (`web/real_list.py`); hình trong README vẽ từ chính tệp ấy.

**Bệnh ghi chung một ô cũng đọc được.** Phần lớn danh sách ở Việt Nam chỉ có một cột Tiền sử bệnh, Bệnh nền hay Kết luận: "THA 5 năm,
ĐTĐ type 2". Bỏ qua ô ấy thì người đang có bệnh bị xếp như người khỏe. Phần mềm nhận tên bệnh và chữ viết tắt quen dùng
(`history.py`), nhưng thận trọng:

| Trong ô viết | Phần mềm hiểu |
|---|---|
| "THA 5 năm, ĐTĐ type 2", "TBMMN cũ 2019", "NMN", "nghẽn mạch não" | Có bệnh; ghi chú của người đó trích lại đúng chữ này |
| "Không THA", "Bố THA, mẹ ĐTĐ", "ĐTĐ: nhịp xoang" (điện tâm đồ) | Không tính |
| "Theo dõi THA", "Nghi đái tháo đường", "Không THA, ĐTĐ" | Chưa chắc: không tính, và nhờ bác sĩ xem lại |
| "Bệnh huyết áp", "đặt stent 4 năm", "liệt nửa người", "rối loạn nhịp tim" | Chưa nói đủ: không tính, và nhờ bác sĩ hỏi lại |

Cột riêng của một bệnh đã điền thì cột ấy được ưu tiên; hai cột nói ngược nhau thì phần mềm nói ra để người đọc kiểm lại.

Bộ đọc được thử trên chữ người bệnh thật viết khi hỏi bác sĩ, từ hai bộ dữ liệu công khai của VinBrain
([ViHealthBERT](https://github.com/demdecuong/vihealthbert), [ViMQ](https://github.com/tadeephuy/ViMQ)). Khoảng 900 cụm được dùng để tìm
chỗ sai. 47 cụm khác để dành, gắn nhãn trước rồi mới chấm: bản 2.17 im lặng bỏ sót 7 trên 50 ý ("ghép thận", "viêm cầu thận", "bệnh tim"),
bản này không sót ý nào và không nhận nhầm ý nào. Nhãn do người viết phần mềm tự gắn, chưa phải bác sĩ, và đây là câu hỏi tư vấn, chưa phải
sổ khám. Chữ viết tắt chuyên môn (NMN, XHN, ĐQN, RLLM, BPTNMT) đối chiếu với luận văn và tài liệu của Bộ Y tế.

Hai quyết định thiết kế trong bảng này đến từ dữ liệu:

- **Chỉ tuổi và giới tính là bắt buộc.** Danh sách khám định kỳ thật hiếm khi đủ cột. Mục không khai được chấm
  với giá trị giả định và trang của từng người ghi rõ đã giả định gì.
- **Hồ sơ "từng nhồi máu cơ tim nhưng không có bệnh mạch vành" vẫn được chấm**, kèm lời nhắc kiểm tra lại. Trong
  dữ liệu, hơn một nửa số người từng nhồi máu cơ tim khai như vậy và đó là nhóm có tỉ lệ đột quỵ cao; từ chối
  chấm là bỏ đúng những người cần mời nhất.

### Số suất khám và diện mời

![Trang của một đợt khám có 10 suất: ô nhập số suất, mức mời đó tìm ra bao nhiêu người, và danh sách theo thứ tự mời](anh/02_dot_kham.png)

Khung ở đầu trang đợt khám là nơi trả lời câu hỏi của dự án. Người dùng nhập số suất (hoặc kéo thanh trượt) rồi bấm
**Lập danh sách mời**. *Diện mời* là câu trả lời đang lưu của đợt; tiến độ, danh sách của bác sĩ và tệp mời khám đều
dựa vào nó (`service.refresh_plan`):

- **Có số suất:** đúng chừng ấy người đứng đầu danh sách. Ai được ghi là không tham gia thì suất của họ sang người kế
  tiếp. Trong bảng, một vạch "Hết 10 suất" màu cam nằm ngay dưới người cuối cùng được mời; dưới vạch chỉ hiện thêm ba
  người, phần còn lại bấm mới mở ra.
- **Chưa có số suất:** mọi người vượt ngưỡng sàng lọc.
- **Người mà tệp ghi đã từng đột quỵ** (cột Tiền sử đột quỵ, không bắt buộc) luôn đứng đầu, không xét theo con số. Con
  số chỉ đo mức *giống* người từng đột quỵ nên không nói thêm gì cho họ; họ cần được theo dõi để phòng tái phát. Trang riêng của họ cũng kể điều này trước tiên: vết cũ trong
  não, vì sao dễ bị lần nữa, và vì sao đừng tự ngưng thuốc.
- **Người có rung nhĩ** (cột Rung nhĩ, hoặc cột Điện tim có ghi "rung nhĩ") đứng ngay sau. Khảo sát làm ra mô hình không hỏi bệnh này
  nên con số của họ thấp hơn thực tế, trong khi thuốc chống đông chặn được phần lớn đột quỵ do nó. Điện tim chỉ ghi "nghi" hay "theo dõi
  rung nhĩ" thì phần mềm không tự kết luận, chỉ nhắc bác sĩ xem lại (`batch.has_afib`).

**Danh sách lẫn người trẻ và người già.** Phần mềm học từ người còn sống sau đột quỵ nên coi nhẹ tuổi ở người già. Khi đợt có cả
người dưới 60 lẫn người từ 75 tuổi (mỗi bên từ 5%), trang hiện nút **Xếp lại, tính thêm tuổi**. Bấm thì chỉ thứ tự đổi
(`service.set_by_age`): con số, nhóm và lý do của từng người giữ nguyên, thay tệp hay thêm người thì thứ tự vẫn theo cách này,
và có nút quay về. Nút chỉ có khi phép thử ở mục 8.6 của `docs/02` qua luật đã hẹn trên đúng mô hình đang chạy; nếu không thì trang chỉ nhắc.

Bên phải khung là bằng chứng cho đúng mức mời đang chọn: khi thử lại trên người đang đi làm năm 2025, mời chừng ấy phần
danh sách thì mỗi cách xếp (mô hình, đếm yếu tố nguy cơ, theo tuổi) gặp bao nhiêu phần số người từng đột quỵ, và một câu
nói mức đó có đáng dùng mô hình không. Các con số đọc từ `models/goal_evidence.json`, tệp đi kèm mô hình; nếu mô hình đổi
mà tệp chưa được đo lại thì khung này ẩn phần bằng chứng thay vì hiện số cũ.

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
đều dùng bộ của đợt. Đợt tạo trước khi có lựa chọn này giữ bộ chung. Bệnh nhân nhập từng người, phần xem thử và API mặc
định dùng bộ chung, vì họ không nhất thiết đang đi làm. Trang Tiêu chí (`/tieu-chi#nguong-di-lam`) đặt hai bộ cạnh nhau trên cùng nhóm người.

**Thước ngưỡng** là hình dùng xuyên suốt ứng dụng: một thanh ngang chia ba vùng (Thấp 40% chiều dài, Cần lưu ý
30%, Cao 30%), có hai vạch tại hai ngưỡng. Vì con số của hầu hết mọi người nằm dưới 10%, thước chia tuyến tính
theo từng vùng chứ không theo cả khoảng 0 đến 100%; nhờ vậy hai ngưỡng luôn nằm ở cùng một chỗ trên mọi trang.
Thước chỉ hiện khi người dùng mở phần giải thích con số, vì để biết *mời ai* thì thứ tự là đủ:

| Nơi | Thước cho biết gì |
|---|---|
| Trang đợt khám, mục "Cách đọc con số" | Phân bố con số của cả danh sách (biểu đồ cột đặt trên thước) |
| Trang từng người, mục "Vì sao ra thứ tự này" | Một ghim tại con số của người đó |
| Mô phỏng "Thử thay đổi" | Ghim mờ ở con số cũ, ghim đậm ở con số mới |
| Phiếu khám và phần xem thử một hồ sơ | Ghim của người đó, kèm dải của người cùng giới, cùng lứa tuổi trên cùng thang |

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
- Mô phỏng "Thử thay đổi" cho sửa các mục của hồ sơ rồi chấm lại, và cho thấy con số đi từ đâu đến đâu trên
  thước. Kết quả mô phỏng không được lưu; hồ sơ gốc giữ nguyên.
- Dòng đầu trang nói ngay người này có được mời không và đứng thứ mấy. Con số, nhóm và câu "vì sao được mời, hoặc vì sao
  chưa" (`service.invite_note`) nằm trong mục gập lại "Vì sao ra thứ tự này".

![Trang của một người: được mời hay chưa, bệnh của họ trên cơ thể 3D, và việc nên xử lý theo khuyến cáo](anh/03_ho_so.jpg)

### Hình 3D: bệnh này dẫn tới đột quỵ thế nào

![Sáu cảnh của hình 3D: tim đẩy máu với áp lực cao, tụy thiếu insulin, phổi ám khói thuốc, mảng xơ vữa ở mạch cổ, cục máu đông trong tim khi rung nhĩ, vùng não chết dần](anh/10_co_che_3d.jpg)

Con số trả lời "mời ai trước". Hình 3D trả lời nửa sau của câu hỏi, "và vì sao", cho người không học y. Bấm vào một bệnh thì
hình bay tới đúng cơ quan đó, theo dòng máu tới động mạch cổ rồi lên não, và dừng ở cách chặn lại. Có 19 câu chuyện, mỗi câu
chuyện bốn hoặc năm đoạn, mỗi đoạn một câu ngắn (`mechanism.py`):

| Đường tới đột quỵ | Bệnh, thói quen | Năm đoạn |
|---|---|---|
| Mảng xơ vữa ở động mạch cảnh | Tăng huyết áp, mỡ máu cao, đái tháo đường, hút thuốc, ít vận động, béo phì, bệnh thận mạn, phổi tắc nghẽn mạn, bệnh mạch vành, trầm cảm, tuổi từ 55, không khí ô nhiễm | Cơ quan bị bệnh, mạch cổ, cục máu đông, não, cách chặn |
| Cục máu đông từ tim | Rung nhĩ, từng nhồi máu cơ tim | Tim, tiểu nhĩ hoặc buồng tim, cục máu đông, não, cách chặn |
| Mảng xơ vữa ở mạch ngay trong sọ | Tăng huyết áp, đái tháo đường (thêm một đường) | Mạch trong sọ hẹp dần, máu đông tại chỗ, não, cách chặn |
| Bị lần nữa, vì điều làm tắc mạch lần trước vẫn còn | Đã từng đột quỵ | Vết cũ thành sẹo, máu lại đông ở mảng xơ vữa, não, cách chặn |
| Mạch nhỏ trong não bị tắc | Tăng huyết áp (đường thứ ba) | Tim, mạch nhỏ dày lên, ổ chết nhỏ giữa đường vận động rồi nửa người yếu, cách chặn |
| Mạch nhỏ trong não bị vỡ | Tăng huyết áp (đường thứ hai), uống nhiều rượu bia | Tim hoặc gan, mạch nhỏ, mạch vỡ, não, cách chặn |

**Nếu đột quỵ vẫn xảy ra.** Phim "Gọi 115 sớm cứu được gì" (`mechanism.RESCUE`) không thuộc bệnh nào, nên ai cũng mở được: từ nút dưới các
bệnh, từ phần gọi 115, hay sau phim cuối cùng của mình. Ba đoạn: nhận ra và gọi, bác sĩ luồn ống nhỏ kéo cục máu ra, rồi khung hình chia đôi, bên
trái đến muộn, bên phải đến sớm. Dưới nút gọi 115 có ba dòng cho lúc chờ xe, cũng in trên tờ mang về. Vì sao cần phần này: ở Thanh Hóa, trong
328 người đột quỵ, 55,4% tới viện sau 4,5 giờ, chỉ 8 người đi xe cấp cứu, 34 người đi xe máy, 62 người được cho uống thuốc, và 91,4% chưa từng
nghe về ba dấu hiệu ([Truong và cộng sự 2024](04_tai_lieu_tham_khao.md#gọi-115-sớm)).

**Vì sao người này liệt tay, người kia chỉ nói khó.** Phim "Tắc ở đâu, mất gì?" (`mechanism.MAP`, gần một phút) chiếu ngay sau phim trên. Mở đầu là ba cặp động mạch và phần vỏ não mỗi cặp nuôi (`supplied` trong `mechanism.js`), rồi nhấc nửa não trái lên cho thấy mặt trong. Rồi màu tô thẳng lên các hồi não của lưới giải phẫu (`mapped`): cử động, cảm giác, nói,
hiểu lời, nhìn, thăng bằng. Rồi từng vùng chết đi, và người xem thấy mất việc gì; tới vùng nhìn thì nửa bên phải của khung hình tối đen, đúng như người bệnh thấy. Ở mọi cảnh có não, bấm vào một hồi não là đọc được tên và việc của nó
([số liệu và giới hạn](04_tai_lieu_tham_khao.md#tắc-ở-đâu-mất-gì-ở-đó)).

**Dấu hiệu tự hết thì sao.** Phim "Méo miệng rồi tự hết?" (`mechanism.PASSING`, 40 giây) chiếu ngay sau phim trên, hoặc bấm từ phần gọi 115. Tay phải rơi xuống, vài phút sau
cục máu tự tan, tay giơ lại được; nhưng mảng xơ vữa ở cổ vẫn còn nứt. Lúc đã hết là lúc người ta hay bỏ qua nhất, mà nửa số ca đột quỵ sau đó tới ngay trong hai ngày
đầu ([số liệu và giới hạn](04_tai_lieu_tham_khao.md#méo-miệng-rồi-tự-hết)).

**Miệng không méo thì sao.** Phim "Đột ngột mất thăng bằng?" (`mechanism.BALANCE`, gần một phút) đi từ sau gáy: hai động mạch đốt sống chui qua xương cổ, lớp lót rách ở chỗ uốn vòng dưới sọ (`Tear` trong
`vessel.js`), máu chui vào thành mạch, cục máu trôi lên tiểu não. Rồi người trong hình ngã về một bên, miệng vẫn cân, hai tay vẫn giơ được. Vì cứ 100 ca nhồi máu não thì khoảng 14 ca không có ba dấu hiệu quen thuộc,
"mất thăng bằng" thành dấu hiệu thứ tư ở mọi chỗ nhắc gọi 115 ([bằng chứng và giới hạn](04_tai_lieu_tham_khao.md#đột-ngột-mất-thăng-bằng)).

Bệnh có trong hồ sơ của một người (`mechanism.present_stories`) thành các nút lớn, bệnh góp vào con số nhiều hơn đứng trước. Đã từng đột quỵ và
rung nhĩ, nếu có, luôn đứng đầu và không kèm con số, vì mô hình không dùng hai điều này (`guidelines.OUTSIDE`).
Cùng một khối này dùng ở bốn nơi: trang của từng người, trang riêng của bệnh nhân, mục **Cơ thể 3D** (`/co-che`) và trang
xem thử.

![Màn hình lớn ở phòng chờ đang chạy phim 3D về tăng huyết áp, chữ to, năm chặng của phim nằm dưới cùng](anh/35_phong_cho.jpg)

**Màn hình phòng chờ.** Mở `/co-che` rồi bấm "Chiếu ở phòng chờ"; máy nối với TV thì mở thẳng địa chỉ `/co-che#phong-cho`. Mười một phim bản ngắn tự chạy
vòng, khoảng 14 phút một vòng, giữa hai phim là bốn dấu hiệu gọi 115. Không cần đăng nhập, không có hồ sơ của ai. Chuột nằm yên ba giây thì các nút ẩn đi,
bấm Esc để thoát. Mở bằng `localhost` hoặc HTTPS thì màn hình không tự tắt; mở qua địa chỉ mạng nội bộ thì nhớ tắt chế độ ngủ của máy. Máy yếu, hay máy đã
tắt hiệu ứng chuyển động, thì hiện lần lượt từng hình. Mã: `lobby.js`. Chỉ chiếu phim thì chưa đủ: [hai thử nghiệm](04_tai_lieu_tham_khao.md#xem-phim-ở-phòng-chờ).

**Áp phích treo tường.** In ngay từ [tệp PDF](ap-phich-goi-115.pdf), hoặc mở `/co-che` rồi bấm "In áp phích": một tờ A4 có bốn dấu hiệu gọi 115 với hình 3D, dòng nhắc về cơn đau đầu dữ dội, và ba việc lúc chờ xe.
Cần khổ A3 thì in tệp PDF, phóng 141%. Câu chữ lấy nguyên từ khối "gọi 115" của trang bệnh nhân, là những câu bác sĩ đọc trong phiếu 10 phút;
nhờ bác sĩ nơi bạn đọc lại trước khi treo. Không có hồ sơ của ai nên không cần đăng nhập. Mã: `wall` trong `take.js`, giữ bởi `tests/test_wall_poster.py`.

![Rung nhĩ: sóng điện chạy loạn trên tâm nhĩ và đường điện tim không đều, máu đọng thành cục trong tiểu nhĩ trái, và khung chia đôi có hay không có thuốc chống đông](anh/17_rung_nhi.jpg)

**Vết đột quỵ cũ.** Cảnh `prior_stroke` vẽ vết cũ ngay trong phần tô màu của vỏ não (`uScar`, `uHealed`, `uRelearn`): vùng chết trước tiên khi
tắc động mạch não giữa trái lún xuống chừng 1 cm, trơn, vàng nâu, mạch máu vẫn bắc ngang phía trên. Viền xanh ngọc là vùng đang tập làm thay, chỉ là
cách tô để thấy. Vết này đi theo tới cuối phim, và cả trong phim gộp. Vết thật của mỗi người một khác, lời kể nói rõ điều đó
([nguồn và giới hạn](04_tai_lieu_tham_khao.md#đã-từng-đột-quỵ)).

**Rung nhĩ.** Lưới tâm nhĩ trái của Z-Anatomy có sẵn tiểu nhĩ. Tim trái được bổ theo một mặt phẳng đi qua tiểu nhĩ, giữa van hai lá và mỏm
tim, đúng mặt cắt "hai buồng" mà bác sĩ siêu âm tim hay dùng (`chamber`, `ventricle` trong `mechanism.js`; `section`, `Valve` trong
`vessel.js`). Thành tâm nhĩ dày chừng 2 mm, chỉ tiểu nhĩ có gờ cơ lược. Van hai lá có hai lá, dây chằng và hai cơ nhú, đầu cơ nhú cách vòng van
đúng như số đo trên tim người (`tests/test_left_heart.py`). Máu chỉ qua van khi van mở, còn trong cái túi thì xoay tại chỗ. Tâm nhĩ thôi bóp và
chỉ còn rung, tâm thất đập lúc nhanh lúc chậm; đường điện tim bên dưới chạy đúng nhịp của quả tim trong hình, không còn sóng P. Cục máu đông nằm
trong tiểu nhĩ, và đường nó đi là qua van hai lá, tâm thất trái, van động mạch chủ rồi mới lên cổ. Bên có thuốc chống đông tim vẫn rung: thuốc không chữa nhịp, chỉ giữ cho máu không đông lại.
Sau cảnh cái túi là cảnh nhìn gần, phóng to 4.000 lần (`StillBlood`): máu chậm lại rồi đứng yên, hồng cầu dính thành chồng, sợi tơ mọc từ thành tim ra và giữ chúng lại. Đoạn "Cách chặn" cũng có cảnh nhìn gần, chia đôi: có thuốc chống đông thì
hồng cầu vẫn dính thành chồng nhưng sợi tơ khó dệt, máu vẫn lỏng (`tests/test_still_blood.py`).

**Mạch vành.** Câu chuyện "Bệnh mạch vành" có thêm cảnh nhìn gần chỗ hẹp (`Coronary`), trả lời điều người bệnh hay thắc mắc: vì sao ngồi thì bình thường mà leo cầu thang lại đau ngực. Lúc nghỉ, máu
lách qua chỗ hẹp vẫn đủ. Gắng sức thì tim đập nhanh, mạch lành mở rộng thêm, còn phía sau chỗ hẹp thì không thêm được, cơ tim tím dần từ lớp trong ra (`tests/test_coronary.py`).

**Mạch nhỏ trong não.** Hai câu chuyện "Huyết áp cao làm vỡ mạch" và "Tắc mạch nhỏ vì huyết áp" có thêm cảnh nhìn gần một mạch xuyên, phóng to 1.000 lần (`Perforator`): cùng một thành mạch mục dần, một đường thì rách ra
gần chỗ chia nhánh và máu tràn vào mô não, đường kia thì dày lên tới khi lòng mạch tắc và vùng phía sau hết máu (`tests/test_small_vessel.py`).

**Một phim cho cả người.** 71% trong 810.100 hồ sơ của dự án có từ hai điều trở lên. Xem lần lượt từng điều thì từ đoạn "Mạch cổ" trở đi
gần như lặp lại, nên người có từ hai điều được thêm nút "Xem cả N điều" (`TOGETHER` trong `mechanism.py`, `together` trong
`mechanism.js`). Máy quay ghé từng cơ quan có bệnh của đúng người đó, mỗi chỗ hơn năm giây. Rồi mọi thứ theo máu về tim và cùng lên động
mạch cảnh trái (cảnh `hop-luu`), sau đó mới tới cục máu đông, não và cách chặn. Năm điều thì khoảng hai phút. Trong mọi cảnh, cơ
thể mang đủ dấu vết của các bệnh: phổi ám khói, thận hỏng, vùng cơ tim đã chết. Phim đi theo đường
thường gặp nhất, mảng xơ vữa ở cổ. Người từng nhồi máu cơ tim, tăng huyết áp hay uống nhiều rượu bia còn đường khác (cục máu đông từ
tim, mạch máu trong não bị vỡ), nên hết phim thì nút "Tiếp theo" mời xem đường đó. Vẫn bấm riêng từng điều được.

![Ba cảnh: não trái hỏng nên khoé miệng phải trễ xuống, tay phải rơi còn tay trái vẫn giơ, và khung hình chia đôi, bên trái để yên, bên phải đã hạ huyết áp](anh/15_yeu_liet_va_cach_chan.jpg)

**Não hỏng thì cơ thể ra sao.** Đoạn "Não" nào cũng có thêm cảnh `yeu-liet`: hai tay giơ ngang, tín hiệu từ vỏ vận động hai bên chạy
xuống, bắt chéo ở phần thấp của hành não, qua tuỷ cổ và đám rối cánh tay tới ngón tay. Vỏ vận động trái đã hỏng nên tín hiệu bên
đó tắt dần từ trên xuống: khoé miệng phải trễ, trán vẫn nhăn được (liệt mặt trung ương), tay phải rơi, tay trái vẫn giơ. Ở câu
chuyện vỡ mạch, tín hiệu tắt từ chỗ khối máu ép vào bao trong, không phải từ vỏ não. Từ tuỷ cổ trở đi là đường tâm của chính dây giữa, dây trụ, dây quay và dây mặt trong
Z-Anatomy; khúc trong não nối qua các mốc đo trên lưới (bao trong, cuống não, tháp hành não). Bộ kiểm thử giữ chỗ bắt chéo, bên bị
yếu, và dây luôn nằm trong cánh tay ở 12 dáng người, tay buông hay tay giơ.

![Cùng một lát cắt não, ba kiểu đột quỵ. Tắc mạch lớn: vùng đen ăn từ vỏ não vào sâu. Tắc mạch nhỏ: một ổ chết nhỏ nằm giữa đường vận động. Vỡ mạch: khối máu đẩy lệch não. Hình cuối: cả ba kiểu đều có thể làm nửa người yếu, miệng méo](anh/20_nao_bo_doi.jpg)

**Não bổ đôi.** Câu chuyện tắc mạch có thêm cảnh `vung-chet`, câu chuyện vỡ mạch có cảnh `chen-ep`: não được cắt theo mặt đứng ngang, như một lát
phim cộng hưởng từ (`brainSlice` trong `mechanism.js`). Chất xám và các nhân sâm là chỗ mặt phẳng cắt qua lưới giải phẫu (nhân sâm bên phải soi gương từ bên trái); chất trắng, thuỳ đảo, bao trong,
hải mã và não thất thì lưới gốc không có hoặc không cắt được, nên vẽ thêm theo vị trí giải phẫu. Tắc mạch: vùng chết ăn từ vỏ não qua thuỳ đảo vào chất trắng, cùng
số liệu với mặt ngoài; nhân bèo và bao trong vẫn sống, vì chín mạch nhỏ nuôi chúng rời động mạch não giữa trước chỗ cục máu kẹt. Vỡ mạch: khối máu
khoảng 27 ml nằm ở bờ ngoài nhân bèo, mô quanh đó dời ra cho vừa chỗ của máu, nên não thất trái bẹp, bao trong bị ép và đường giữa lệch hơn 4 mm.
Tắc mạch nhỏ (cảnh `o-khuyet`): một mạch đậu vân bị bít, ổ chết hình ống dọc theo chính mạch đó, bề ngang khoảng 7 mm, vắt qua bao trong.
Bấm vào chỗ nào trên mặt cắt cũng đọc được tên. `tests/test_brain_slice.py` giữ các điều này; [nguồn](04_tai_lieu_tham_khao.md#não-bổ-đôi).

![Động mạch não giữa mở ra, ngay trong sọ. Bên trái, mảng xơ vữa làm lòng mạch hẹp lại, máu vẫn còn chảy qua. Bên phải, máu đông bám vào chỗ hẹp, phía sau không còn máu tới](anh/23_hep_mach_trong_so.jpg)

**Hẹp mạch trong sọ.** Các cảnh `noi-so`, `noi-tac` và `noi-yen` mở đoạn đầu của động mạch não giữa, dùng lại cách dựng mảng xơ vữa của mạch cổ ở cỡ nhỏ hơn.
Chỗ hẹp dài khoảng 7 mm, lòng mạch còn chừng bốn phần mười bề ngang, máu chảy nhanh lên khi qua đó. `tests/test_plaque.py` giữ các số này;
[nguồn](04_tai_lieu_tham_khao.md#hẹp-mạch-trong-sọ).

**Để yên hay chặn lại.** Đoạn "Cách chặn" chia đôi khung hình: cùng một chỗ trong cơ thể, bên trái để yên, bên phải đã làm theo lời khuyên.
Hai bên bắt đầu giống hệt nhau, rồi khác dần: mảng xơ vữa lớn lên và nứt, hoặc chậm lại; máu trong tim đông thành cục, hoặc không; mạch
nhỏ trong não căng rồi vỡ, hoặc được nghỉ (`pair` trong `mechanism.py` và `mechanism.js`). Xoay hay phóng to thì cả hai bên cùng xoay, để
luôn so cùng một góc. Đây là hình minh hoạ hướng thay đổi; mức thay đổi trung bình là con số nằm ngay bên dưới.

**Chặn được bao nhiêu.** Dưới hình là một con số, đọc từ đúng một nghiên cứu (`Proof` trong `mechanism.py`). Nghiên cứu đo số
ca đột quỵ thì hình vẽ 100 chấm, ca tránh được tắt đi còn vòng xanh. Thử nghiệm chia nhóm ngẫu nhiên mới được viết "tránh được";
nghiên cứu quan sát viết "ít bị hơn"; chưa có bằng chứng, như thuốc hít cho phổi tắc nghẽn mạn hay chữa trầm cảm, thì hình nói
thẳng là chưa thấy, chưa rõ. Bật "Tên chuyên môn" thì hiện con số gốc kèm khoảng tin cậy. Bảng đủ 16 con số ở
[tài liệu tham khảo](04_tai_lieu_tham_khao.md#chặn-được-bao-nhiêu-con-số-ở-đoạn-cách-chặn).

**Dáng người của chính họ.** Lưới da gốc là một người nam vóc trung bình. Có giới tính và BMI thì hàm `figure` (`vessel.js`) nắn
lại: nữ có vai, eo hẹp hơn, hông rộng hơn và có ngực; càng thừa cân thì bụng, hông, cổ và cánh tay càng đầy. Chỉ lớp da đổi, nội
tạng là mẫu chung; bộ kiểm thử kiểm 12 dáng người, từ BMI 16 tới 45, để chắc da luôn bao trọn nội tạng.

**Nghe thay vì đọc.** Máy có giọng tiếng Việt thì cạnh lời kể hiện nút Nghe. Lời kể nói rõ bệnh của người xem, nên trang chỉ dùng
giọng chạy ngay trên máy (`localService`), không dùng giọng phải gửi chữ lên mạng. Đang đọc dở câu thì cảnh chờ đọc xong mới đi tiếp.

**Máy yếu, hoặc người xem đã tắt chuyển động** trong máy: hình đứng yên, mỗi lần bấm nút ở góc trái là sang cảnh kế tiếp, không bỏ
sót cảnh nào.

**Đúng tới đâu.** Lưới giải phẫu lấy từ [Z-Anatomy](https://www.z-anatomy.com/), dựng trên
[BodyParts3D](https://lifesciencedb.jp/bp3d/) (CC BY-SA 4.0), rút gọn bằng `scripts/09_anatomy.py`. Kích thước đo lại trên chính
các tệp trang đang dùng, và `tests/test_mechanism.py` giữ chúng trong khoảng của người lớn khoẻ mạnh:

| Bộ phận | Trên hình |
|---|---|
| Động mạch chủ, cảnh chung, cảnh trong, não giữa (đường kính ngoài) | 24,9 mm, 6,8 mm, 4,2 mm, 3,6 mm |
| Não (rộng, cao, dài) | 13,8 x 11,8 x 18,1 cm |
| Phổi trái, phổi phải (hai thuỳ và ba thuỳ) | 1,6 lít, 1,9 lít |
| Gan | 1,5 lít |
| Hai thận | dài 10,4 và 10,6 cm |

Bài kiểm tra còn giữ: cơ quan nằm đúng bên và đúng tầng (gan bên phải, thận phải thấp hơn thận trái, tĩnh mạch chủ dưới ở
bên phải động mạch chủ...); đường, rượu và mỡ từ bụng đi qua tĩnh mạch mạc treo tràng trên, tĩnh mạch cửa và gan rồi mới về
tim; đường máu từ động mạch cảnh chung lên động mạch não giữa liền mạch; vùng não chết nằm gọn trong vùng nuôi của động mạch
não giữa trái, nên người bệnh yếu nửa người **bên phải** và khó nói; vùng Broca và Wernicke chỉ ghi tên ở bán cầu trái. Bật
"Tên chuyên môn" thì mỗi nhãn kèm tên tiếng Anh theo danh pháp giải phẫu.

**Mặt cắt của thành mạch** vẽ theo từng điểm ảnh, như nhìn một tiêu bản (`CUT` trong `vessel.js`): nội mạc, áo giữa, áo ngoài; mảng xơ
vữa có vỏ xơ, lõi mỡ, tế bào bọt và tinh thể cholesterol. Vỏ xơ dày khoảng 0,5 mm, chỗ nứt còn khoảng 0,3 mm, theo số đo trên 526 mảng
thật. Vôi nằm chủ yếu trong mảng xơ vữa: khoảng 7% mảng, và 17% ở người bệnh thận mạn, đúng như đo được trên mảng thật; trong áo giữa chỉ có
vài phiến mỏng dọc màng đàn hồi trong. `tests/test_plaque.py` giữ các con số này. Nguồn ở `04_tai_lieu_tham_khao.md`, mục 5.

**Quả tim và mỡ trong bụng.** Lưới gốc cho hình khối của tim; bề mặt thì dựng lúc chạy: mỡ vàng nằm theo mạch vành, bên thất phải nhiều hơn,
và thớ cơ lớp ngoài xoắn từ đáy tim xuống mỏm. Bệnh mạch vành làm hẹp thân chính của nhánh gian thất trước, ngay dưới tiểu nhĩ trái. Hai động
mạch phổi được dựng tiếp từ gốc tới rốn phổi. Với người từng nhồi máu, tâm thất trái được bổ dọc: mặt cắt là chỗ mặt phẳng đi qua mặt trong và
mặt ngoài của thành cơ trong lưới giải phẫu; vết sẹo ở mỏm trắng, mỏng còn khoảng 4 mm và không bóp, cục máu bám ngay trên đó, máu quẩn
chậm phía trên và không xuyên qua thành cơ (`tests/test_ventricle.py`). Người béo phì có thêm đại tràng ngang và tấm mỡ bám vào đó, rủ trước ruột (mạc nối lớn).
Lưới gốc cắt cụt mạch thận ở giữa đường, nên phần còn lại được dựng
tiếp vào tới rốn thận, cùng hai niệu quản. Ở người bệnh thận mạn, thận trái được bổ đôi qua bể thận (`kidneySlice`): viền ngoài và bể thận là chỗ mặt phẳng cắt qua
lưới, còn tám tháp thận, đài thận và mỡ quanh đó thì vẽ thêm; vỏ thận chỉ còn khoảng 6 mm, đúng mức đo được trên người bệnh, có sẹo và vài nang nhỏ (`tests/test_kidney.py`).
Ở người hút thuốc và người mắc phổi tắc nghẽn mạn, phổi phải được bổ dọc qua khí quản và phế quản chính (`lungSlice`). Viền ba thuỳ và hướng đi của các phế quản
lớn lấy từ lưới; tiểu thuỳ, nhánh nhỏ, động mạch đi kèm và tĩnh mạch trong vách thì vẽ thêm. Đốm than và hốc khí nằm giữa tiểu thuỳ, cách vách 2,5 mm, dày ở thuỳ
trên, như phổi mổ ra. Người chỉ hút thuốc thì hình chỉ có đốm than; hốc khí, thành phế quản dày và đờm chỉ có ở người mắc phổi tắc nghẽn mạn (`tests/test_lung_slice.py`).
Người chỉ hít không khí ô nhiễm thì phổi cũng có đốm than, ít hơn người hút thuốc.
Riêng đái tháo đường và ít vận động có một cảnh phóng to 1.000 lần (`Muscle` trong `vessel.js`): một mao mạch nằm giữa hai sợi cơ. Hồng cầu đi hàng một và bị ép thành hình
dù; sợi cơ có vân sáng tối, mỗi đốt 2,9 µm. Cửa cho đường vào (GLUT4) nằm trên những túi nhỏ bên trong, insulin tới hoặc cơ co lại thì túi mới ra dính vào màng. Số cửa ra
màng vẽ đúng tỉ lệ đo được: gấp 2,8 lần ở người khoẻ, 1,5 lần ở người đái tháo đường, 1,74 lần khi vận động (`tests/test_muscle.py`).
Tăng huyết áp, mỡ máu cao, đái tháo đường, hút thuốc, không khí ô nhiễm, và phim gộp của người có nhiều điều, có cảnh phóng to 500 lần vào thành động mạch cổ (`Wall` trong `vessel.js`), đặt đúng chỗ và
đúng hướng nơi mảng xơ vữa sẽ mọc ở cảnh kế tiếp. Lớp lót một tầng tế bào, áo trong, lá đàn hồi trong, áo giữa với cơ trơn và lá đàn hồi; bấm vào lớp nào thì đọc được tên lớp đó. Khói thuốc, đường, huyết
áp làm hại lớp lót trước rồi mỡ mới vào nhiều; mỡ máu cao thì mỡ vào trước rồi lớp lót mới viêm (`tests/test_wall.py`). Người từ 55 tuổi thấy cũng thành mạch đó nhưng các lá đàn hồi đứt dần, và
thành mạch giãn ít hơn theo nhịp tim.
Vì sao huyết áp cao: một động mạch nhỏ ở cẳng tay, nửa trên mở ra (`Arteriole` trong `vessel.js`). Cơ trơn quấn vòng quanh, mỗi tế bào là một con thoi nằm so le; dây thần kinh giao cảm chạy bên ngoài. Thành mạch
dày lên đúng tỉ lệ đo trên người, vạch trắng cho thấy lòng mạch lúc khoẻ rộng tới đâu, máu chậm lại, rồi tim phải đẩy mạnh hơn. Trầm cảm và uống nhiều rượu bia dùng chung cảnh này, nhưng chưa có số đo riêng
nên không ghi số (`tests/test_arteriole.py`).
Vì sao mỡ máu cao: mặt một tế bào gan phóng to 100.000 lần, cắt dọc để thấy bên trong (`Hepatocyte` trong `vessel.js`). Thụ thể LDL, trên trang gọi là "tay bắt mỡ", giữ hạt mỡ xấu; hố lõm xuống thành túi, túi nhập vào
túi tiêu, tay bắt lại lên mặt tế bào. Ít tay bắt thì mỡ ở lại trong máu. Đoạn "Cách chặn" chia đôi: có thuốc thì tay bắt nhiều gấp 2,8 lần và mỡ xấu ít hơn 39%, đúng số đo trên gan người (`tests/test_liver_cell.py`).
Khói và bụi vào máu thế nào: túi phổi phóng to 500 lần (`Alveoli` trong `vessel.js`). Túi là hình đa giác sát nhau, vách chung có mao mạch; máy quay lại gần một vách để thấy hạt đi qua lớp ngăn 2 µm vào hàng hồng cầu.
Người hút thuốc thấy lòng túi có đốm than, người ở nơi nhiều bụi thấy chỉ hạt nhỏ nhất lọt qua, người bị phổi tắc nghẽn mạn thấy vách vỡ, nhiều túi thông thành một hốc (`tests/test_lung_sacs.py`).
Béo phì: mô mỡ phóng to 500 lần (`Fat`). Cũng ngần ấy tế bào, từng cái phình to, một cái chết, bạch cầu kéo tới vây quanh rồi chất gây viêm và mỡ theo mao mạch vào máu. Bệnh thận mạn: cầu thận phóng to 500 lần (`Glomerulus`),
nước và muối thấm qua búi mao mạch xuống ống thận; quai mạch nào xơ thì tắt, nước lọc ra còn một phần ba, muối ở lại trong máu (`tests/test_fat_kidney.py`).
Đái tháo đường: một đảo tụy phóng to 1.000 lần (`Islet`). Tế bào beta tô xanh, xen với tế bào alpha và delta; insulin ra từ từng tế bào beta, vào mao mạch gần nhất. Tế bào beta mất dần thì insulin thưa đi,
rồi đường trong máu mới dồn lại (`tests/test_islet.py`). Sau đó là sợi cơ mở ít cửa cho đường (`Muscle`).
Cục máu đông mọc ra sao: chỗ nứt của mảng xơ vữa phóng to 4.000 lần (`Thrombus`), chiếu giữa cảnh mảng xơ vữa nứt và cảnh mẩu máu trôi lên não. Tiểu cầu theo dòng máu tới bám vào sợi collagen lộ ra, mọc gai;
sợi tơ mọc dần từng sợi rồi thành lưới, hồng cầu mắc lại và bị ép méo; máu còn lại phải đi vòng qua. Ở người từng nhồi máu cơ tim, đoạn "Cách chặn" chia đôi cùng chỗ đó để thấy aspirin làm được gì (`tests/test_clot.py`).
Vì sao từng phút đều quý: tế bào não phóng to 2.000 lần (`Neurons`), chiếu ngay sau cảnh cả bán cầu ở mọi câu chuyện tắc mạch lớn. Máu còn chảy thì oxy thấm ra, tín hiệu vàng chạy dọc các sợi.
Máu ngừng thì hết oxy, tín hiệu tắt (tím), gai mất, sợi nhánh nổi hạt, rồi từng tế bào chết (đen), mỗi tế bào chịu được tới một mức riêng (`doom`). Phim "Gọi 115 sớm" chia đôi cùng chỗ đó: máu về sớm thì tín hiệu
chạy lại, về muộn thì chết hết (`tests/test_nerve_cells.py`). Dòng "khoảng mấy phút" cạnh nút xem phim được cộng từ độ dài thật của các cảnh.
Bên phải có nút **Bản ngắn**, chừng một phút: bỏ các cảnh nhìn gần (`CLOSER` trong `mechanism.py`), giữ cảnh chính và lời dặn cuối của từng đoạn. Nút chỉ hiện khi bản ngắn thật sự ngắn hơn (`tests/test_brief_film.py`).
Danh sách "Nguồn y khoa" không viết sẵn trong trang: có người mở ra thì `player.js` mới dựng từ dữ liệu của phần 3D, nhờ vậy trang nhẹ đi gần 10 KB.
`tests/test_heart.py` giữ mỡ không cách mạch vành quá 1 cm, thớ cơ xoắn đúng chiều, động mạch phổi không xuyên qua động mạch chủ hay phế quản,
và tấm mỡ nằm trong thành bụng.

![Tim và thận bổ đôi. Bên trái, sau nhồi máu cơ tim: phần cơ ở mỏm đã chết thành sẹo mỏng, máu xoáy chậm và cục máu đông bám ngay trên đó. Bên phải, bệnh thận mạn: vỏ thận mỏng và có sẹo, các tháp thận, đài và bể thận](anh/21_tim_than_bo_doi.jpg)

![Phổi phải bổ dọc. Bên trái, người hút thuốc: đốm than đen nằm giữa các tiểu thuỳ, dày ở thuỳ trên. Bên phải, phổi tắc nghẽn mạn: phế nang vỡ thành hốc khí, thành phế quản dày lên và có đờm](anh/22_phoi_bo_doc.jpg)

**Bề mặt tròn trịa.** Lưới gốc đã giảm số tam giác cho nhẹ nên nhìn sát thì lộ góc cạnh. Lúc mở trang, chỗ nào lệch khỏi mặt cong quá mức thì
được thêm đỉnh; đỉnh cũ giữ nguyên chỗ, màn hình nhỏ thì thêm ít hơn. Mạch máu phồng theo bán kính của chính nó khi máu ép, nên mạch nhỏ trong
não không phình thành khúc. Mạch đã cứng thì phồng ít hơn: cảnh "Tuổi từ 55" tua mấy chục năm trong vài giây, động mạch chủ lúc trẻ giãn 15%
bề ngang mỗi nhịp, về già chỉ còn hơn 4%, theo số đo bằng cộng hưởng từ (`tests/test_pulse.py`). Các động mạch đậu vân, nơi hay vỡ khi huyết áp cao, được dựng lại cả nhánh theo số đo trên não người.
`tests/test_shapes.py` giữ lưới không rách, mặt và bàn tay không đổi, và các số đo đó.

**Những chỗ vẽ khác thật**, ghi ngay dưới hình hoặc trong `GIAY-PHEP.md`: hồng cầu, các hạt trong máu, insulin và cửa cho đường, tinh thể cholesterol và tế bào bọt vẽ to hơn thật để dễ
thấy; mỡ trên mặt tim ít hơn thật để còn thấy thớ cơ; ruột chỉ vẽ đại tràng ngang, ở người béo phì; hai nhánh động mạch cảnh tách xa hơn một chút; thời gian mảng xơ vữa lớn lên bị rút từ hàng chục năm còn vài giây. Hình
là giải phẫu chung, không phải ảnh chụp của ai.

**Nguồn.** Mỗi câu chuyện hiện nguồn y khoa của riêng nó (`mechanism.SOURCES`, danh sách ở `04_tai_lieu_tham_khao.md`, mục 5).
Chỗ y văn chưa chắc, như phổi tắc nghẽn mạn và trầm cảm, câu chữ nói "có thể"; một bài kiểm tra giữ điều đó. Cơ chế là kiến
thức y khoa chung, không phải điều mô hình học được: mô hình chỉ xếp hạng.

**Kỹ thuật.** Tải khoảng 1,5 MB (máy chủ nén gzip mã và lưới, `PackedFiles` trong `app.py`), phục vụ từ chính máy chủ của ứng dụng,
không tải gì từ nơi khác. Dựng cả cơ thể mất vài giây trên điện thoại rẻ, nên việc đó chia thành gần 40 đoạn ngắn, giữa hai đoạn trang vẫn
cuộn và bấm được; tim bổ dọc chỉ dựng cho người cần xem nó. Thử trên máy bị làm chậm 4 lần, lúc trang đứng im lâu nhất giảm từ 3,4 giây
còn 1 giây (`tests/test_ready.py`). Máy yếu thì hình tự giảm độ nét và chuyển động; trình duyệt không có WebGL thì hiện ảnh tĩnh, mỗi lần bấm
nút là sang câu kế tiếp nên vẫn đọc đủ. Giấy phép của từng
tệp: `src/stroke_advisor/web/static/mechanism/GIAY-PHEP.md`.

## 5. Nhập một bệnh nhân, và trang riêng của họ

![Biểu mẫu nhập một bệnh nhân: tên, tuổi, giới tính, chiều cao, cân nặng, và các nút bấm cho bệnh nền](anh/14_nhap_benh_nhan.jpg)

Không phải lúc nào cũng có cả danh sách. Trang **Nhập bệnh nhân** (`/cham-nhanh`) dành cho một người ngồi trước mặt:

1. **Nhập.** Tên hoặc mã, tuổi, giới tính, chiều cao, cân nặng, rồi bấm vào những bệnh người đó có. Chỉ tuổi và giới tính là
   bắt buộc để chấm. Bệnh không bấm được coi là không có; mỡ máu, hút thuốc, rượu bia và vận động không bấm thì là "chưa rõ".
2. **Lưu, sau khi họ đồng ý.** Ô đồng ý không được đánh dấu sẵn, và chưa đánh dấu thì phần mềm không lưu; phiếu để đọc và ký nằm ở
   `/dong-y`. Họ không đồng ý thì bấm "Chỉ xem thử". Lưu xong, trang của người đó mở ra với bệnh của họ trên cơ thể 3D. Bệnh nhân nhập tay nằm chung trong đợt "Bệnh nhân nhập
   từng người", nên cũng được xếp thứ tự, có số suất và phiếu khám như một danh sách tải lên.
3. **Cho bệnh nhân xem.** Có hai cách: **Đưa bệnh nhân xem** mở trang của họ ngay trên màn hình này; **Lấy đường dẫn để gửi**
   tạo một đường dẫn riêng kèm mã QR. Ứng dụng chỉ chạy riêng trên một máy (`127.0.0.1`) thì đường dẫn không gửi đi được, và
   trang nói thẳng điều đó. Chạy với `--host 0.0.0.0` thì lệnh in ra địa chỉ để điện thoại cùng mạng mở được.

![Trang của bệnh nhân trên điện thoại: năm điều làm họ dễ bị đột quỵ, phổi ám khói, để yên hay sửa dần đặt cạnh nhau, và một việc được chọn để làm trong tuần này](anh/13_trang_benh_nhan.jpg)

Trang của bệnh nhân (`/toi/...`) viết cho người không học y, mỗi phần một câu và một hình:

| Phần | Câu | Hình |
|---|---|---|
| Đầu trang | "5 điều làm bạn dễ bị đột quỵ." | Cơ thể 3D, chỗ bị ảnh hưởng màu cam; xem cả phim một lượt, hoặc bấm riêng từng điều |
| Bắt đầu từ một điều | "Chọn một việc để làm trong tuần này. Đừng tự thêm, đổi hay ngưng thuốc." | Mỗi bệnh một việc cụ thể, có nguồn (`guidelines.FIRST_STEPS`) |
| Khi nào gọi 115 | "Một trong bốn dấu hiệu này: gọi 115 ngay." | Méo miệng, yếu tay chân, nói khó, mất thăng bằng |

Vài quyết định có chủ ý:

- **Một việc, không phải mười việc.** Hết phim, nút "Chọn một việc để bắt đầu" đưa xuống danh sách. Mỗi việc làm được ngay trong tuần, như
  "Đo huyết áp 7 ngày liền", chứ không chung chung kiểu "theo dõi huyết áp định kỳ". Không việc nào nêu liều thuốc hay bảo đổi thuốc. Bệnh
  nhân bấm chọn một việc thì việc đó lên đầu trang của họ, và nhân viên hỏi lại đúng việc đó sau bảy ngày ([mục 6](#6-theo-dõi)). Họ
  cũng tự bấm được "Tôi làm xong rồi" hoặc "Tôi cần giúp". Việc đã làm xuống cuối trang, và trang mời chọn việc tiếp theo. Lời khuyên đầy đủ theo khuyến cáo (`guidelines.action_items`) vẫn nằm ở trang của nhân viên.
- **Xem xong thì hỏi lại.** Hết phim có nút "Thử nhớ lại": hai hoặc ba câu, bấm thẳng lên cơ thể 3D hoặc bấm nút. Bệnh làm hại chỗ nào, khi nào gọi 115, thuốc có
  được tự ngưng không. Trả lời xong, hình chiếu lại đúng đoạn đó. Trang báo trước rằng nơi khám sẽ thấy câu nào còn chưa rõ; nhân viên thấy "Nên nói lại: …" ở
  trang của người đó, ở phiếu khám và ở danh sách Hỏi thăm. Chỉ lưu lần gần nhất: câu nào đúng ngay, câu nào chưa. Trang giới thiệu cũng có phần này nhưng không
  gửi gì đi. Câu hỏi nằm ở `mechanism.ASKS`; [vì sao hỏi như vậy](04_tai_lieu_tham_khao.md#hỏi-lại-sau-phim).
- **Lưu huyết áp ngay trên trang.** Ai chọn "Đo huyết áp 7 ngày liền" thì có chỗ lưu số ngay dưới việc đó: số trên, số dưới, buổi đo (lưu bù
  được 14 buổi gần nhất). Mỗi lần đo là một vạch trên bảng bảy ngày. Đủ 3 ngày và 12 lần thì trang nói trung bình, không tính ngày đầu: từ
  135/85 thì đưa bác sĩ xem, dưới 90/60 thì hỏi bác sĩ. Một lần từ 180/120 thì trang nhắc nghỉ một phút rồi đo lại, hai lần liền thì gặp bác
  sĩ ngay hôm đó, có dấu hiệu nguy hiểm thì gọi 115 ([các mốc và nguồn](04_tai_lieu_tham_khao.md#sổ-huyết-áp)). Trang không bảo ai đổi thuốc.
- **Một ảnh để gửi người nhà.** Ngay dưới phần gọi 115 có nút "Lưu ảnh gửi người nhà", vì lúc đột quỵ có thể người bệnh không tự gọi được. Trang vẽ một ảnh dọc
  vừa màn hình điện thoại: họ đang có gì, để yên thì ra sao, việc đã chọn, bốn dấu hiệu và việc làm lúc chờ xe. Ảnh vẽ ngay trên máy, không gửi đi đâu, và
  không ghi tên hay tuổi. Máy nào gửi được thẳng qua Zalo thì có nút gửi; máy nào cũng tải về hoặc nhấn giữ để lưu được (`picture` trong `take.js`).
- **Không dùng điện thoại thì có tờ mang về.** Nhân viên bấm "In tờ mang về" ở trang của bệnh nhân, hoặc bấm một lần cho cả danh sách được
  mời (`/dot-kham/{id}/to-mang-ve`). Mỗi người một trang A4: hình 3D của chính họ, đường đi tới não, cách chặn, việc để bắt đầu, và ba dấu
  hiệu gọi 115. Hình vẽ ngay trên máy của nhân viên, đúng giới tính và vóc người; không gửi đi đâu. Câu chữ lấy nguyên từ phim và từ trang
  của họ, nên phiếu duyệt của bác sĩ đã hỏi đủ. Dài quá một trang thì tờ giấy thu hình lại, rồi bớt việc ở cuối danh sách, không bao giờ
  bớt phần gọi 115. In đen trắng vẫn đọc được: nhãn không nhắc tới màu. Mã: `mechanism/take.js`.

  ![Ba tờ A4 in cho ba bệnh nhân: hình 3D của chính họ, đường từ bệnh lên não, cách chặn, việc để bắt đầu, và ba dấu hiệu gọi 115](anh/19_to_mang_ve.jpg)

- **Nói rõ khi chưa có bác sĩ duyệt.** Lúc lấy đường dẫn để gửi, trang nhắc nhân viên rằng chữ và hình chưa có bác sĩ duyệt. Bác sĩ
  duyệt xong thì dán kết quả vào `/quan-tri/duyet`: lời nhắc tự mất, và trang của bệnh nhân hiện tên người đó (mục 12).
- **Không nêu con số.** Con số chỉ để xếp thứ tự; bệnh nhân rất dễ đọc nó thành xác suất bị đột quỵ.
- **Không cần tài khoản, nhưng kín.** Đường dẫn dài 43 ký tự ngẫu nhiên, hết hạn sau 30 ngày, đóng lại được bất cứ lúc nào, và
  chỉ hiện đúng một lần cho nhân viên. Cách giữ kín: mục 10.
- **Sửa được.** Nhập nhầm thì mở "Thêm", "Sửa hồ sơ": bệnh nhân mở lại đường dẫn cũ là thấy bản đã sửa, ghi nhận theo dõi giữ
  nguyên. Mỗi mã chỉ thuộc về một bệnh nhân: nhập lại mã cũ thì trang dẫn tới hồ sơ đang có.
- **Hồ sơ là của họ.** Cuối trang có hai nút "Xin sửa thông tin" và "Xin xoá hồ sơ". Bấm xong họ thấy ngay hạn mà nơi khám phải trả lời
  (mục 10). Quản trị xoá được từng người, kể cả người nằm trong một danh sách tải lên; trang riêng của họ đóng theo.
- **Người trong danh sách tải lên cũng có trang riêng.** Muốn sửa thông tin của họ thì sửa trong tệp rồi thay tệp.

## 6. Theo dõi

Mỗi người có một trong bốn trạng thái: Chưa liên hệ, Đã mời khám, Đã khám chuyên sâu, Không tham gia. Người đã
khám có thể ghi huyết áp đo được và kết luận. Trang Phân tích của đợt khám tổng hợp: số người mỗi nhóm, phần đã
liên hệ trong diện mời, yếu tố cần xử lý phổ biến nhất, so sánh với đợt trước, và danh sách việc nên làm tiếp. Mọi bảng
xuất được ra Excel.

![Trang Phân tích của một đợt khám: việc nên làm tiếp và vấn đề sức khỏe thường gặp](anh/04_phan_tich.png)

**Hỏi thăm (`/hoi-tham`).** Bệnh nhân chọn một việc thì bảy ngày sau tên họ hiện ở đây, kèm đúng việc cần hỏi và số điện thoại để bấm
gọi. Nhân viên ghi một trong ba câu: Đã làm, Chưa làm, Cần giúp. Chưa làm thì bảy ngày nữa hỏi lại; ai cần giúp đứng đầu danh sách, kể cả
khi họ tự bấm trên trang của mình và chưa đủ bảy ngày. Con số cạnh chữ "Hỏi thăm" trên thanh của mọi trang là số người đang chờ, nên không ai
bị quên (`web/follow.py`). Số điện thoại lấy từ ô Điện thoại khi nhập tay, hoặc từ cột Số điện thoại, SĐT, Di động của tệp.

**Điều nhiều người chưa rõ nhất.** Cũng ở trang Hỏi thăm: gộp mọi câu trả lời sau phim, điều nào nhiều người chưa rõ thì đứng đầu, ví dụ "22 trong 47 người" chưa rõ
khi nào gọi 115. Nhân viên biết buổi khám tới nên nói lại điều gì trước, và bấm được tên từng người cần nghe lại (`follow.unclear`).

**Phim có giúp họ hiểu hơn không: đo được ngay tại nơi khám.** Bấm "Bắt đầu đo" ở trang Hỏi thăm. Từ lúc đó, trang của bệnh nhân hỏi một, hai câu trước khi
xem (khi nào gọi 115, thuốc có được tự ngưng không), không nói đúng sai và bỏ qua được. Hết phim, trang hỏi lại đúng câu đó. Mỗi người chỉ tính lần đầu.

- **So cùng một người, trước và sau** (`follow.helped`), nên tuổi hay học vấn không làm lệch kết quả. Phép thử McNemar chính xác, hai phía: chỉ những người đổi câu trả
  lời mới cho biết điều gì.
- **Đủ 40 người mới kết luận.** Số này định trước, để không xem đi xem lại tới lúc ra kết quả đẹp. Nếu cứ 10 người có 3 đến 4 người từ chưa rõ thành rõ, và hiếm ai ngược
  lại (cứ 20 người có một), thì 40 người cho 74% đến 94% khả năng nhận ra; 30 người thì chỉ 57% đến 82% (`tests/test_before_after.py` tính lại các số này).
- **Đừng để lộ câu trả lời trước.** Trong lúc đo thì chưa treo áp phích gọi 115, chưa chiếu phim ở phòng chờ; trang nhắc điều này ngay trên nút bấm.
- **Bảy ngày sau còn nhớ không.** Khi gọi hỏi thăm việc họ đã chọn, nhân viên hỏi thêm đúng một câu về việc gọi 115 rồi bấm "Nói gọi 115 ngay" hoặc "Trả lời khác". Kết quả thành
  thanh thứ ba, "Bảy ngày sau". Chỉ người đã chọn một việc mới được gọi, nên con số này có thể đẹp hơn thật.
- **Chưa nói được gì:** chưa có nhóm không xem phim để so; riêng việc bị hỏi trước cũng làm người ta để ý hơn; và biết phải gọi 115 chưa chắc đã gọi.

**Huyết áp đo ở nhà.** Số bệnh nhân lưu trên trang của họ hiện ở trang của từng người, ở phiếu khám và trong tệp xuất ra: một câu ("Tự đo ở nhà 7
ngày, 28 lần: trung bình 141/87, cao"), hình bảy ngày và bảng từng số. Ai lưu số từ 180/120 thì đứng đầu danh sách Hỏi thăm ngay lúc đó, kèm số
đo ấy; họ bỏ số gõ nhầm thì lời báo tự rút lại. Họ đọc số qua điện thoại thì nhân viên lưu hộ ở "Đưa bệnh nhân xem" (`web/pressure.py`). Không ai
trực trang này cả ngày đêm, nên lời nhắc trên trang của bệnh nhân luôn bảo họ tự đi khám hoặc gọi 115, không bảo họ đợi.

Vì sao phải hỏi: gộp dữ liệu 25 thử nghiệm tự đo huyết áp, tự đo một mình thì sau 12 tháng huyết áp tâm thu coi như không đổi (−1,0 mmHg,
khoảng tin cậy 95% từ −3,3 đến 1,2), có người theo sát suốt thì −6,1 mmHg (−9,0 đến −3,2), một phần nhờ bác sĩ chỉnh thuốc theo số đo
([Tucker 2017](https://doi.org/10.1371/journal.pmed.1002389)). Một cuộc gọi sau bảy ngày nhẹ hơn mức theo sát trong các thử nghiệm đó, nên đây
là lý do để hỏi, không phải lời hứa về kết quả.

**Trang gửi công ty (`/dot-kham/{id}/cho-cong-ty`).** Công ty trả tiền cho đợt khám và muốn biết nên làm gì ở nơi làm việc; họ không cần biết ai có bệnh gì. Trang này gộp
cả đợt vào một tờ A4: cứ 100 người thì mấy người có bệnh hoặc thói quen làm dễ bị đột quỵ, ba điều gặp nhiều nhất kèm hình 3D, vài việc công ty làm được, và kết quả ở nơi đã làm
([nguồn và giới hạn](04_tai_lieu_tham_khao.md#công-ty-làm-được-gì)). Bấm "In hoặc lưu PDF" để gửi. Để không ai bị đoán ra (`company.py`): danh sách dưới 30 người thì không lập
trang; nhóm dưới 5 người không nêu; gần như ai cũng có thì chỉ nói "hơn"; trầm cảm và rượu bia không nêu và không tính. Đường vào: nút trên trang Phân tích.

**Phần mềm tự chấm mình.** Danh sách nào ghi ai từng đột quỵ thì trang Phân tích nói phần mềm gặp được mấy người trong số họ khi mời
10% danh sách, làm như không biết điều đó, so với xếp theo tuổi. Trang Tiêu chí gộp mọi danh sách và chỉ kết luận từ 100 ca, theo
luật chốt trước khi có dữ liệu ([cách tính](02_huan_luyen_va_kiem_dinh.md#82-tự-chấm-trên-danh-sách-của-chính-nơi-dùng)).

## 7. Phòng khám: phần dành cho bác sĩ

### 7.1. Ba màn hình

| Màn hình | Bác sĩ làm gì | Quy tắc |
|---|---|---|
| Phòng khám (`/kham`) | Chọn đợt khám | Nếu chỉ một đợt còn người chờ thì vào thẳng danh sách của đợt đó |
| Danh sách khám (`/dot-kham/{id}/kham`) | Thấy ai đang chờ, ai đã khám; tìm theo mã hoặc họ tên | Chỉ gồm người trong diện mời, theo đúng thứ tự mời. Ô tìm kiếm tra trong cả đợt, kể cả người ngoài diện mời |
| Phiếu khám (`/kham/{id}`) | Đọc lý do được mời và việc nên xử lý, ghi kết quả, sang người kế tiếp | Phải chọn một trong ba kết quả trước khi lưu. "Không đến khám" chuyển người đó sang trạng thái Không tham gia. Hết người chờ thì quay về danh sách |

Phiếu khám gói trong một màn hình: bên trái là thông tin để đọc, bên phải là khối ghi kết quả luôn nằm trong tầm
mắt khi cuộn. Ba kết quả chọn được bằng phím 1, 2, 3; nút chính là "Lưu và sang người tiếp theo". Kết quả ghi ở
mức nhóm (không phát hiện vấn đề, có yếu tố nguy cơ cần theo dõi, phát hiện bệnh tim mạch hoặc mạch máu não);
chẩn đoán chi tiết thuộc về bệnh án, không thuộc về phần mềm này.

![Phiếu khám: vì sao được mời và việc nên xử lý ở bên trái, khối ghi kết quả ở bên phải](anh/07_phieu_kham.png)

Không có vai trò "bác sĩ" riêng: bác sĩ dùng tài khoản nhân viên y tế. Mọi lần mở danh sách khám, mở phiếu và
ghi kết quả đều vào nhật ký.

### 7.2. Xem thử một hồ sơ, không lưu

Ở trang **Nhập bệnh nhân**, nút "Chỉ xem thử, không lưu" chấm một hồ sơ rồi trả lời ngay trên cùng một trang: nên mời khám
chuyên sâu hay chưa cần ưu tiên, bệnh trên cơ thể 3D, việc nên xử lý, và hồ sơ còn thiếu gì. Ai muốn biết con số từ đâu ra thì
mở mục "Con số và biểu đồ"; phiếu khám dùng lại đúng các hình này cho người trong danh sách.

![Con số từ đâu ra, so với người cùng lứa, cùng hồ sơ ở các tuổi khác, và nếu khác đi một yếu tố lối sống](anh/08_bieu_do_ho_so.png)

| Hình | Trả lời câu hỏi | Cách tính | Điều hình không nói |
|---|---|---|---|
| Thác đóng góp | Con số này từ đâu ra | Đi từ mức nền của nhóm tham chiếu, mỗi yếu tố cộng vào hoặc trừ đi bao nhiêu điểm phần trăm. Tám yếu tố lớn nhất vẽ riêng, phần còn lại gộp một dòng, nên tổng luôn đúng bằng con số. Hai vạch dọc là hai ngưỡng | Yếu tố bối cảnh (ozone, nhiệt độ) và yếu tố có hướng ngược khuyến cáo vẫn được vẽ, có gắn nhãn; chúng không được nêu là lý do |
| Dải cùng giới, cùng lứa tuổi | Cao hay thấp so với người giống mình | 101 phân vị của con số trong 12 nhóm (2 giới, 6 nhóm tuổi) trên 162.637 hồ sơ năm 2025, lưu sẵn trong mô hình (`evaluation.peer_reference`). Dải vẽ trên cùng thang với thước ngưỡng | Câu "cao hơn X% người cùng nhóm" luôn làm tròn xuống |
| Đường theo tuổi | Cùng hồ sơ này ở tuổi khác thì sao | Chấm 63 bản sao của hồ sơ, tuổi từ 18 đến 80, mọi thông tin khác giữ nguyên | Đây là so sánh các hồ sơ giống hệt ở những tuổi khác nhau, không phải dự báo tương lai của một người. Khi đường có đoạn đi xuống, trang ghi rõ đó là giới hạn đã nêu ở trang Tiêu chí |
| Bảng kịch bản lối sống | Con số đổi thế nào nếu khác đi một yếu tố | Chấm lại hồ sơ với từng thay đổi: đã bỏ thuốc, có vận động, không uống rượu bia nhiều, BMI về 24,9; thêm một dòng gộp tất cả | Đây là so sánh giữa các hồ sơ trong dữ liệu khảo sát, không phải mức giảm sẽ đạt được. Bệnh đã chẩn đoán không có trong bảng vì mô hình không biểu diễn được bệnh đã kiểm soát tốt |

Hai nguyên tắc được giữ ngay trên hình:

- **Hình vẽ phải khớp con số.** Thác đóng góp dùng đúng phép phân rã của phần giải thích, nên mức nền cộng mọi
  thanh bằng đúng con số hiển thị. Kiểm thử `test_profile_charts_add_up_and_only_offer_lifestyle_changes` giữ điều
  này.
- **Giới hạn hiện ngay cạnh con số.** Ví dụ với hồ sơ nam 62 tuổi, BMI 29,4 trong hình trên: đổi BMI về 24,9 làm con số của
  mô hình *tăng* 0,4 điểm phần trăm. Dòng đó vẫn được vẽ, và ngay dưới nó là lưu ý rằng hướng này ngược khuyến
  cáo y khoa và là đặc thù của dữ liệu khảo sát, không phải bằng chứng rằng giảm cân có hại.

Toạ độ của mọi hình tính trong `web/charts.py`. Hình là HTML, CSS và một SVG, không dùng JavaScript, nên in được,
không vướng chính sách CSP, và mỗi hình có một câu tóm tắt bằng chữ cho trình đọc màn hình.

### 7.3. Chụp ảnh bệnh án: có nguy cơ không, vì đang có gì, hồ sơ còn thiếu gì

Bác sĩ không phải gõ lại bệnh án. Trang Nhập bệnh nhân có hai lối vào: nhập bằng tay, hoặc **đọc từ ảnh bệnh án** (tối đa 4
trang của cùng một bệnh án, JPEG, PNG hoặc WebP, mỗi ảnh 12 MB). Dù vào lối nào, trang kết quả trả lời đúng ba câu bác sĩ hỏi:

| Câu hỏi | Trả lời bằng gì | Quy tắc |
|---|---|---|
| Có nguy cơ không | Dòng đầu trang: "Nên mời khám chuyên sâu" hoặc "Chưa cần ưu tiên khám chuyên sâu" | So với ngưỡng đã chốt trước. Đây là mức ưu tiên khám, không phải chẩn đoán |
| Vì đang có gì | Bệnh của người đó trên cơ thể 3D, bệnh góp nhiều nhất đứng trước | Chỉ nêu yếu tố có hướng khớp khuyến cáo. Bệnh mà bệnh án không ghi chỉ là "Không" do phần mềm tạm coi, nên không được kể là lý do kéo xuống |
| Hồ sơ còn thiếu gì | Tên từng mục thiếu, mục nào nên hỏi trước | Thử từng mục một (xem bên dưới); mục có thể đổi kết quả được nêu trước |

**Bước đọc ảnh** (`record_reader.py`) đi theo một chuỗi cố định, bước nào cũng có quy tắc:

1. *Chuẩn hoá ảnh.* Xoay theo hướng chụp, thu cạnh dài về tối đa 2.576 điểm ảnh, nén lại thành JPEG. Toàn bộ
   siêu dữ liệu (vị trí chụp, tên máy) bị bỏ trước khi ảnh rời máy chủ.
2. *Đọc bằng mô hình ngôn ngữ có thị giác* (mặc định Claude Opus 5.6, qua Anthropic API) với **khuôn trả lời đóng**: 14
   mục cá nhân mà mô hình dự đoán dùng, mỗi mục chỉ được nhận một giá trị trong danh sách cố định hoặc "không thấy", và
   phải kèm **câu trích nguyên văn** từ bệnh án. Câu trả lời lệch khuôn thì hỏi lại đúng một lần, rồi báo lỗi.
3. *Không có câu trích thì bỏ.* Giá trị thiếu câu trích bị coi như bệnh án không ghi.
4. *Phép tính do máy chủ làm, không do mô hình ngôn ngữ.* Tuổi tính từ năm sinh và năm khám; BMI tính từ chiều
   cao và cân nặng. Dòng kết quả ghi rõ "Tính từ năm sinh 1961, đến năm 2026".
5. *Qua cùng cửa kiểm tra với ô nhập tay.* Mọi giá trị đi qua `schema.parse_value`; số vô lý bị loại.
6. *Chẩn đoán khác số đo.* Một lần đo huyết áp 160/95 không tự thành "tăng huyết áp". Những điều bệnh án ghi mà
   mô hình không dùng (số đo huyết áp, mỡ máu, đường huyết, rung nhĩ, thuốc chống đông, tiền sử gia đình, siêu âm
   tim) nằm ở khối riêng **"Bệnh án còn ghi, phần mềm chưa tính"** để bác sĩ cân nhắc bên cạnh con số.
7. *Đã từng đột quỵ hoặc thiếu máu não thoáng qua* thì trang báo ngay: người này thuộc diện dự phòng tái phát,
   con số sàng lọc không dùng để quyết định cho họ. Hai ô "Đã từng đột quỵ" và "Rung nhĩ" của biểu mẫu được đánh dấu sẵn.
8. *Chữ trong ảnh là dữ liệu, không phải lệnh.* Mô hình ngôn ngữ được dặn không làm theo chữ trong ảnh; trang
   hiển thị câu trích ở dạng văn bản thuần.
9. *Thiếu tuổi hoặc giới tính thì không chấm.* Trang hiện bảng đã đọc và biểu mẫu điền sẵn để bác sĩ bổ sung.

![Kết quả đọc một bệnh án ví dụ: nên mời khám hay không, bảng đối chiếu với chữ trong bệnh án, và bệnh trên cơ thể 3D](anh/06_phan_tich_ho_so.jpg)

*Ảnh minh hoạ: câu trả lời của bước đọc ảnh được soạn sẵn; mọi bước sau đó là phần mềm thật.*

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

![Hồ sơ còn thiếu gì: mỗi mục thiếu được thử mọi giá trị, mục đủ sức đổi nhóm xếp lên đầu](anh/09_muc_con_thieu.png)

**Điều kiện và giới hạn.**

- Tính năng cần khoá Anthropic API của chính cơ sở, ghi trong tệp `.env`. Không có khoá thì ô chụp ảnh tắt,
  trang nói rõ lý do, và lối nhập tay cho kết quả giống hệt.
- Claude Opus 5.6 yêu cầu tổ chức cho phép Anthropic lưu dữ liệu 30 ngày. Cơ sở không chấp nhận điều đó thì đổi
  `STROKE_ADVISOR_MODEL` trong `.env` (xem `.env.example`) trước khi bật tính năng cho bệnh án thật.
- Ảnh đi ra một dịch vụ bên ngoài nên có **ô xác nhận bắt buộc**. Ảnh chỉ nằm trong bộ nhớ của lần gọi, không
  được lưu; nhật ký chỉ ghi "N ảnh, đọc được X/14 mục", không ghi nội dung. Trang nhắc che họ tên và số định danh
  nếu quy định của cơ sở yêu cầu: phần mềm chỉ cần tuổi, giới tính, tiền sử, chẩn đoán và chỉ số.
- Bước đọc ảnh được kiểm bằng thư viện thật nối với máy chủ giả (khuôn yêu cầu, từng quy tắc ở trên, mọi đường lỗi). **Độ chính xác trên bệnh án thật, nhất là bệnh án viết tay, chưa được đo**; vì thế mới có
  bảng đối chiếu. Ảnh HEIC chưa được nhận.

## 8. Các trang

| Đường dẫn | Nội dung | Quyền |
|---|---|---|
| `/` | Trang giới thiệu, cùng nội dung với trang xem thử | Công khai |
| `/co-che` | Cơ thể 3D: bấm một bệnh, xem nó dẫn tới đột quỵ ra sao | Công khai (không có dữ liệu của ai) |
| `/co-che#phong-cho` | Màn hình phòng chờ: phim tự chạy vòng, chữ to (mục 4). Áp phích treo tường cũng in từ trang này | Công khai (không có dữ liệu của ai) |
| `/toi/{đường dẫn}` | Trang riêng của một bệnh nhân | Ai có đường dẫn, trong 30 ngày |
| `/tong-quan` | Các đợt khám và việc đang dở | Đăng nhập |
| `/dot-kham/moi` | Bước 1 và 2: tệp mẫu, tải tệp, số suất khám, số đo môi trường | Đăng nhập |
| `/dot-kham/{id}` | Bước 3: số suất và diện mời, bảng theo thứ tự mời, bộ lọc, cập nhật trạng thái hàng loạt | Đăng nhập |
| `/dot-kham/{id}/to-mang-ve` | In tờ mang về cho nhiều người được mời một lần, mỗi người một trang A4 | Đăng nhập |
| `/dot-kham/{id}/quyen` | Ai xem được đợt này, và giữ hồ sơ tới khi nào | Quản trị |
| `/dot-kham/{id}/het-han` | Bệnh nhân nhập tay đã hết hạn giữ hồ sơ | Quản trị |
| `/nguoi/{id}` | Bước 4: bệnh trên cơ thể 3D, việc nên xử lý, giải thích, mô phỏng, ghi theo dõi, báo cáo in được | Đăng nhập |
| `/nguoi/{id}/trang-benh-nhan` | Trang của bệnh nhân, mở tại chỗ cho họ xem | Đăng nhập |
| `/nguoi/{id}/sua` | Sửa một bệnh nhân nhập tay | Đăng nhập |
| `/nguoi/{id}/xoa` | Xoá một người, cùng ghi nhận và trang riêng của họ | Quản trị |
| `/dot-kham/{id}/phan-tich` | Bước 5: phân tích đợt khám | Đăng nhập |
| `/dot-kham/{id}/cho-cong-ty` | Bước 5: một trang A4 gửi công ty, không có tên ai | Đăng nhập |
| `/hoi-tham` | Việc bệnh nhân đã chọn mà tới lượt hỏi, và yêu cầu của họ về hồ sơ | Đăng nhập |
| `/dong-y` | Phiếu đồng ý để in | Công khai (không có dữ liệu của ai) |
| `/tieu-chi` | Bảy tiêu chí của mục tiêu, phần mềm tự chấm mình trên danh sách ở đây, và toàn bộ bằng chứng kiểm định | Đăng nhập |
| `/kham`, `/dot-kham/{id}/kham`, `/kham/{id}` | Phòng khám: chọn đợt, danh sách khám, phiếu khám | Đăng nhập |
| `/cham-nhanh` | Nhập một bệnh nhân rồi lưu, hoặc chỉ xem thử: bệnh trên cơ thể 3D, mục còn thiếu, bốn biểu đồ | Đăng nhập |
| `/cham-nhanh/anh` | Nhận ảnh bệnh án, đọc thành hồ sơ rồi phân tích ngay | Đăng nhập |
| `/tai-khoan`, `/tai-lieu-api` | Đổi mật khẩu, khoá API, tài liệu API | Đăng nhập |
| `/quan-tri/nguoi-dung`, `/quan-tri/du-lieu`, `/quan-tri/nhat-ky` | Tài khoản, bản sao lưu và nhật ký thao tác | Quản trị |
| `/quan-tri/duyet` | Dán kết quả bác sĩ duyệt, đổi câu theo lời bác sĩ | Quản trị |

Hai vai trò: **Quản trị** (thêm, khoá, đặt lại tài khoản; giao đợt khám cho đúng người và đặt hạn giữ; xoá đợt khám, xoá
một người; tải bản sao lưu; xem nhật ký) và **Nhân viên y tế, nhân sự** (mọi việc còn lại, trong những đợt họ được xem).

## 9. API

Năm điểm cuối, xác thực bằng tiêu đề `Authorization: Bearer <khoá>`; khoá do từng người tự tạo và thu hồi.

| Điểm cuối | Việc làm |
|---|---|
| `GET /api/v1/health` | Máy chủ và mô hình đang chạy |
| `POST /api/v1/score` | Chấm một hoặc nhiều hồ sơ, không lưu. Trường `population` chọn bộ ngưỡng (`all` mặc định, `employed` cho người đang đi làm); kết quả trả lại bộ đã dùng và hai ngưỡng (`thresholds_percent`). Hồ sơ có `prior_stroke` hay `atrial_fibrillation` bằng 1 thì con số không đổi, nhưng `invite_first` nói vì sao người đó được mời trước |
| `GET /api/v1/campaigns` | Các đợt khám mà chủ khoá được xem và số liệu tổng hợp, kèm bộ ngưỡng (`population`), số suất (`slots`) và số người trong diện mời (`planned`) của từng đợt |
| `GET /api/v1/campaigns/{id}/people` | Từng người trong một đợt khám, theo thứ tự mời. `planned_only=true` chỉ lấy diện mời; mỗi người kèm `in_plan`, `prior_stroke`, `atrial_fibrillation`, việc họ chọn (`first_step`, `asked`) và việc đã làm (`done_steps`) |
| `PATCH /api/v1/people/{id}` | Cập nhật trạng thái theo dõi của một người |

## 10. Dữ liệu và bảo mật

- **Lưu trữ:** một tệp SQLite với các bảng tài khoản, phiên, khoá API, đợt khám và ai được giao, người, huyết áp họ tự đo, đường dẫn của bệnh nhân và
  nhật ký. Mỗi đợt khám ghi lại tên mô hình, ngày huấn luyện, bộ ngưỡng và hai ngưỡng tại thời điểm chấm, nên kết quả cũ vẫn đọc đúng
  khi mô hình được thay.
- **Sao lưu:** máy chủ tự chép mỗi ngày một bản vào thư mục `sao-luu` cạnh cơ sở dữ liệu và giữ 14 bản (`--backup-dir` đổi nơi để, nên là
  một ổ khác; `--backup-dir khong` để tắt). Lấy ngay một bản: trang Quản trị, Sao lưu, hoặc `python -m stroke_advisor.web backup`. Phục hồi:
  `python -m stroke_advisor.web restore <tệp>`; dữ liệu đang có được sao lưu trước, bản của phiên bản cũ vẫn dùng được, và mọi người phải đăng
  nhập lại. Đừng chép thẳng tệp `.db` khi máy chủ đang chạy: phần vừa ghi còn nằm trong tệp `-wal` bên cạnh, bản chép sẽ thiếu
  (`tests/test_privacy.py` dựng lại đúng lỗi này). Bản sao có hồ sơ sức khỏe của mọi người, nên cất như hồ sơ bệnh án.
- **Giờ Việt Nam:** mọi ngày giờ hiện trên trang là giờ Việt Nam, kể cả khi máy chủ hay Docker chạy giờ khác.
- **Định danh là tuỳ chọn:** cột mã nhân viên và họ tên có thể bỏ trống; phần mềm chấm theo số thứ tự dòng.
- **Mật khẩu:** băm bằng scrypt với muối riêng; tối thiểu 10 ký tự, có cả chữ và số. Tài khoản mới nhận mật khẩu
  tạm và phải đổi ở lần đăng nhập đầu.
- **Phiên và khoá API:** máy chủ chỉ lưu mã băm; phiên hết hạn sau 10 giờ; cookie đặt `HttpOnly` và `SameSite`.
- **Trang riêng của bệnh nhân:** đường dẫn mang 256 bit ngẫu nhiên, cơ sở dữ liệu chỉ giữ mã băm nên không ai đọc lại được nó
  từ đó. Lấy đường dẫn mới thì đường dẫn cũ đóng ngay. Trang không cho máy tìm kiếm lập chỉ mục, không cho trình duyệt lưu lại,
  không để lộ địa chỉ của nó cho trang khác, và không có lối vào phần còn lại của ứng dụng. Mở sai nhiều lần từ một địa chỉ IP
  thì địa chỉ đó bị khoá tạm. Mỗi lần tạo, mở và đóng đều vào nhật ký. Ai có đường dẫn đều xem được, và trang nói rõ điều đó.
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
  riêng; phần giải thích tính từng phần nhỏ, và chia cho các nhân của máy khi danh sách từ 800 người. Nhờ vậy các trang khác không
  phải chờ: 6.000 người mất khoảng 25 giây trên máy 2 nhân.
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
- **Ai xem được đợt nào:** mặc định mọi nhân viên. Quản trị giao riêng một đợt cho vài người, hoặc người tải tệp đánh dấu "Chỉ tôi và quản
  trị xem được" ngay lúc tải. Với người không được giao, đợt đó như không có: mọi đường dẫn có mã đợt hay mã người, kể cả API, trả lời
  "Không tìm thấy" (một cửa duy nhất, `gate` trong `app.py`), và các trang gộp nhiều đợt cũng không đếm nó. `tests/test_access.py` duyệt mọi
  đường dẫn đang có của ứng dụng, nên đường dẫn thêm sau này cũng được thử.
- **Giữ tới khi nào:** mỗi đợt có hạn giữ, mặc định 1 năm từ ngày tải danh sách; bệnh nhân nhập tay thì tính từ lần ghi nhận cuối của chính
  người đó. Hết hạn thì trang Đợt khám nhắc, quản trị bấm xoá hoặc giữ thêm. Phần mềm không tự xoá, vì xoá nhầm thì không lấy lại được.
- **Cookie:** vào bằng HTTPS thì cookie cũng chỉ đi qua HTTPS (`Secure`). `STROKE_WEB_SECURE_COOKIES=1` để luôn đòi HTTPS.
- **Thư viện:** quét bằng `pip-audit` ngày 28/12/2026 còn hai lỗi đã biết, chưa có bản sửa, và cả hai không chạm tới cách phần mềm này dùng chúng. LightGBM 4.7.0
  (CVE-2026-92786) chỉ hỏng khi mở một tệp mô hình do kẻ xấu làm; phần mềm chỉ mở mô hình đi kèm (xem ngay dưới). Pillow 13.0.0 (CVE-2026-137940) hỏng ở phép chia của ImageMath trên ảnh
  TIFF; phần mềm không dùng phép đó và không nhận TIFF. Trước khi dùng thật thì quét lại.
- **Tệp mô hình:** trước khi mở, phần mềm so mã SHA-256 của tệp với mã đi kèm (`models/prediction_engine.joblib.sha256`). Tải thiếu, hỏng hay chép nhầm thì
  dừng và nói rõ, không mở. Nó không chặn được người đã có quyền sửa cả thư mục. Tự kiểm: `cd models` rồi `sha256sum -c prediction_engine.joblib.sha256`.
- **Còn để ngỏ:** tài liệu API (`/api/v1/openapi.json`) mở công khai để bên tích hợp đọc.

### Theo Luật Bảo vệ dữ liệu cá nhân

Hồ sơ ở đây là dữ liệu sức khỏe, loại dữ liệu nhạy cảm theo [Luật 91/2025/QH15](https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Luat-Bao-ve-du-lieu-ca-nhan-2025-so-91-2025-QH15-625628.aspx)
và [Nghị định 356/2025/NĐ-CP](https://vbpl.moj.gov.vn/TW/Lists/vbpq/Attachments/187276/ND.356.2025.doc), có hiệu lực từ 1/1/2026. Phần mềm lo được
một phần; phần còn lại là việc của nơi khám. Bảng này do người làm phần mềm đọc luật mà soạn (27/12/2026), không thay tư vấn pháp lý.

| Luật yêu cầu | Phần mềm làm gì | Nơi khám phải làm |
|---|---|---|
| Phải có sự đồng ý trước, chứng minh được ai đồng ý, lúc nào; không mặc định đồng ý; nói rõ đây là dữ liệu nhạy cảm (Luật, Điều 9 và 26; Nghị định, Điều 6) | Ô đồng ý không đánh dấu sẵn, thiếu thì không lưu; ghi ngày giờ và người ghi nhận; có phiếu in, mỗi mục đích một ô riêng | Hỏi thật, giữ phiếu đã ký |
| Họ được xem, sửa, xoá, rút lại đồng ý. Trả lời trong 2 ngày làm việc; sửa trong 10 ngày, xoá trong 20 ngày (Luật, Điều 4 và 10; Nghị định, Điều 5) | Hai nút trên trang của họ; trang Hỏi thăm nhắc từng yêu cầu kèm hai hạn; xoá được từng người, bản sao lưu cũng hết sau 14 ngày | Gọi trả lời, xoá cả trong tệp gốc |
| Phân quyền, quy trình, biện pháp bảo mật cho dữ liệu nhạy cảm (Nghị định, Điều 4) | Hai vai trò, giao từng đợt cho đúng người, mật khẩu băm, nhật ký ai xem gì, chặn đoán mật khẩu | Chạy sau HTTPS, cấp tài khoản cho từng người |
| Xong mục đích hoặc hết hạn thì xoá (Luật, Điều 14) | Mỗi đợt có hạn giữ, hết hạn thì nhắc; xoá cả đợt khám hoặc từng người | Chọn hạn giữ, bấm xoá khi được nhắc |
| Đánh giá tác động gửi cơ quan chuyên trách trong 60 ngày, có người phụ trách dữ liệu, báo vi phạm trong 72 giờ (Luật, Điều 21, 23, 33) | Nhật ký giúp tra lại chuyện đã xảy ra | Tự làm |

## 11. Giao diện

Mọi màn hình theo cùng một luật: dòng đầu nói ngay kết luận ("10 người được mời, 6 đã liên hệ, 2 đã khám"), tiếp theo là một
việc chính hoặc một hình, còn số liệu và cách tính gập lại trong những mục mà tiêu đề của chúng cũng là một kết luận. Màu cam
chỉ dành cho điều cần nhìn. Trên điện thoại, mỗi dòng của bảng từ bốn cột trở lên thành một thẻ và tên cột đi theo từng ô
(`web/tables.py`), nên không phải vuốt ngang. Đầu trang chỉ giữ ba mục dùng hằng ngày, phần còn lại sau nút "Mục khác"; tắt
JavaScript thì mọi mục vẫn hiện đủ. Năm bước nằm trên một hàng, chỉ bước đang làm hiện tên.

Không có dòng nào trong giao diện dùng tên thuật toán: người dùng thấy "phần mềm", "con số", "ngưỡng", "nhóm".
Phần của bác sĩ thêm "mức nền", "điểm phần trăm" và "trung vị", là những từ người làm lâm sàng vẫn dùng. Tên phương pháp chỉ
xuất hiện ở trang Tiêu chí và bằng chứng, nơi dành cho người cần kiểm tra lại.

![Trang Tiêu chí và bằng chứng: mục tiêu đạt tới đâu, kể cả tiêu chí chưa đạt](anh/05_tieu_chi.png)

## 12. Trang xem thử không cần máy chủ

![Trang xem thử: trong 100 người từng đột quỵ, mỗi cách xếp danh sách tìm ra bao nhiêu người](anh/11_trang_xem_thu.jpg)

`docs/index.html` dành cho người chỉ muốn hiểu dự án làm gì. Tải repo về rồi bấm đúp vào tệp là mở được, không cần mạng. Muốn trang có
địa chỉ web riêng thì bật GitHub Pages: Settings → Pages → Deploy from a branch → `main`, `/docs`. Cả mô hình nằm trong trang: trình
duyệt tự chấm điểm và tự tính lý do, hồ sơ nhập vào không gửi đi đâu.

Mỗi phần của trang chỉ nói một ý, bằng một câu chốt và một hình. Màu cam đánh dấu điều cần nhìn của phần đó:

| Phần | Câu chốt | Hình |
| --- | --- | --- |
| Đầu trang | Suất khám có hạn, nên mời ai trước? | Một trăm người từng đột quỵ, mỗi cách xếp tìm ra mấy người; kéo để đổi số suất |
| Cơ thể 3D | Bấm một người, xem bệnh đi tới não ra sao. | 50 người mẫu, 10 suất, và bệnh của người đang chọn trên cơ thể 3D |
| Hồ sơ | Nhập một hồ sơ, bệnh nhân có trang riêng. | Biểu mẫu, vị trí trong 1.000 người đi làm, và nút mở trang của bệnh nhân |
| Vì sao hơn | Xếp theo tuổi bỏ sót người dưới 60. | Mỗi chấm là một người từng đột quỵ được tìm ra, đặt đúng tuổi |
| Sửa được gì | Phần lớn nguy cơ sửa được. | Mười yếu tố nguy cơ, dài ngắn theo phần nguy cơ gắn với chúng |
| Kết quả | Đạt 4 trên 7. Chưa thử ở Việt Nam. | Bảy tiêu chí, mỗi tiêu chí một dấu và một con số |
| Cách dùng | Ba bước, có danh sách mời. | Ba hình nhỏ dựng từ chính ứng dụng |

Nút "Mở trang của bệnh nhân" đổi cả trang thành đúng trang mà bệnh nhân sẽ thấy, với bệnh của hồ sơ vừa nhập. Ở đây chỉ để xem
thử: hồ sơ nằm trong trình duyệt, không có đường dẫn để gửi. Ứng dụng mới lưu hồ sơ và tạo đường dẫn thật (mục 5).

### Phiếu duyệt cho bác sĩ

![Một phần của phiếu duyệt: bốn hình 3D đánh số từng bộ phận, câu bệnh nhân sẽ đọc, con số kèm nguồn, và hai ô Đúng, Cần sửa](anh/16_phieu_duyet.jpg)

Nút "Mở phiếu duyệt" (địa chỉ kết thúc bằng `#duyet`, có cả ở ứng dụng) gom mọi câu và hình mà bệnh nhân sẽ thấy: 178 câu, 123 hình, chia
28 phần. Mỗi hình đánh số từng chỗ, tên tiếng Việt đi kèm tên chuyên môn; mỗi con số có khoảng tin cậy và nguồn. Bác sĩ đánh dấu
"Đúng" hoặc "Cần sửa" cho từng câu, hay một lần cho cả phần, rồi ghi ý kiến chung ở cuối, và chọn có cho ghi tên mình trên trang của bệnh nhân hay không. Dấu tự lưu trên máy họ, không gửi đi đâu. Xong thì "Chép kết quả" để dán
vào Zalo hay email, hoặc "In phiếu" ra 25 trang A4 ngang rồi đánh dấu bằng bút.

**Bác sĩ chỉ có 10 phút** thì đọc trước 40 câu mà sai thì có thể hại người: dấu hiệu gọi 115, làm gì trong lúc chờ xe, thuốc đừng tự ngưng, ngưỡng huyết áp. Phiếu mở
ra ở đúng phần này, chỉ có chữ nên hiện ngay cả trên điện thoại, và in vừa 2 trang. Ở đây phải đánh dấu từng câu, không có nút duyệt cả phần.
Bấm "Cả phiếu" để xem đủ 178 câu và hình.

Phiếu (`review.js`) lấy chữ từ đúng dữ liệu của phần 3D và chụp hình từ đúng cảnh 3D, nên không thể lệch với trang của bệnh nhân. Câu
nào đã hỏi ở phần trước thì phần sau không hỏi lại. Dấu đi theo câu chữ: câu đã sửa thì dấu cũ không còn tính.
`tests/test_review.py` kiểm rằng không sót câu nào.

**Bác sĩ gửi kết quả lại thì dán vào ứng dụng:** trang Quản trị, mục Bác sĩ duyệt (`/quan-tri/duyet`). Câu nào bác sĩ muốn sửa thì hiện
ra cùng lời của họ. Quản trị viết câu mới, đánh dấu là bác sĩ đã đồng ý, và mọi trang dùng câu đó ngay. Mã nguồn vẫn giữ câu gốc
(`doctor.py` chỉ thay câu lúc gửi trang đi), nên bỏ lần duyệt là trở về như cũ. Câu có chỗ điền số, như huyết áp trung bình, thì phải sửa trong mã.

Tên bác sĩ chỉ hiện trên trang của bệnh nhân khi đủ bốn điều: họ cho ghi tên, đã xem hết 40 câu mà sai thì nguy hiểm, không còn câu nào
chờ sửa, và những câu đang dùng đúng là những câu họ đã đọc. Điều cuối kiểm bằng "Mã nội dung" trên phiếu: bản sau đổi một chữ là mã đổi,
và tên thôi hiện cho tới khi có người đọc lại. Mới đọc phiếu 10 phút thì trang ghi đúng như vậy: "Những câu quan trọng nhất trên trang này
đã được … đọc duyệt." Muốn tên hiện cả trên trang xem thử trong `docs/` thì ghi vào `mechanism.REVIEWS`.

### Cách trang được giữ gọn và đúng

Số liệu, cách tính và nguồn nằm trong các mục gập lại. `tests/test_demo_page.py` đặt trần số chữ cho từng phần, nên trang
không dài dần lên theo thời gian; `tests/test_goal.py` làm điều tương tự với README.

Trang do `scripts/08_demo_page.py` dựng từ đúng mô hình và bằng chứng trong repo, không con số nào gõ tay. Bộ kiểm thử
chạy phần JavaScript bằng Node rồi so từng hồ sơ với bản Python: con số trùng tới sai số dấu phẩy động, lý do được nêu
giống hệt. `stroke-advisor verify` dựng lại trang và báo lỗi nếu tệp trong repo đã cũ.
