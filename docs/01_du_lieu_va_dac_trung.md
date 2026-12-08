# Dữ liệu và đặc trưng

Tài liệu này mô tả bộ dữ liệu của bản 2.0: lấy từ đâu, ghép thế nào, giữ biến nào, bỏ biến nào và vì sao.
Mọi quyết định mã hoá nằm trong `src/stroke_advisor/sources.py` (bảng `CODEBOOK`); không có bước làm sạch bằng tay.

## 1. Vì sao phải đổi dữ liệu

Bản 1.x học từ một bộ dữ liệu công khai khoảng 5.000 hồ sơ, không có thông tin về nơi sống. Ba giới hạn của bộ đó
không sửa được bằng mô hình:

- Chỉ khoảng 250 ca đột quỵ, nên khoảng tin cậy của mọi thước đo đều rất rộng.
- Không có mã địa lý, nên không ghép được với số đo môi trường.
- Một lần thu thập, không có năm sau để kiểm định ngoài theo thời gian.

Bản 2.0 dựng lại dữ liệu từ hai nguồn gốc của cơ quan nhà nước Hoa Kỳ.

## 2. Hai nguồn

| Nguồn | Nội dung | Dùng làm gì |
|---|---|---|
| CDC SMART BRFSS 2019, 2021, 2023, 2025 | Khảo sát sức khỏe người trưởng thành qua điện thoại, có mã vùng đô thị (MMSA) của từng người trả lời | Hồ sơ cá nhân: tuổi, giới, BMI, bệnh nền, lối sống và nhãn "từng được bác sĩ cho biết bị đột quỵ" |
| EPA AQS AirData 2016–2024 | Số đo của mạng trạm quan trắc liên bang theo trạm và chỉ số AQI theo vùng đô thị (CBSA) | Năm số đo môi trường của nơi sống |

Chỉ các năm lẻ của BRFSS có đủ câu hỏi huyết áp và cholesterol, nên dùng 2019, 2021, 2023 để phát triển và 2025
để kiểm định ngoài.

## 3. Quy tắc ghép môi trường

- Phơi nhiễm của một người khảo sát năm `y` là **trung bình ba năm liền trước** (`y-3` đến `y-1`) của vùng đô thị
  nơi họ sống. Phơi nhiễm dài hạn mới là yếu tố nguy cơ tim mạch, và chỉ dùng các năm trước khảo sát để không lấy
  số đo của tương lai.
- BRFSS báo cáo một số vùng lớn theo phân khu đô thị, EPA báo cáo theo CBSA. Phân khu được quy về CBSA mẹ theo
  bảng phân định của OMB (tháng 3/2020), ví dụ ba phân khu của Boston quy về CBSA 14460.
- Số đo của một CBSA là trung bình các trạm trong vùng; một năm chỉ được tính khi có số đo AQI ít nhất 180 ngày.

| Đặc trưng | Mã thông số EPA | Cách tính | Đơn vị | Khoảng phần mềm đã học |
|---|---|---|---|---|
| Bụi mịn PM2.5 | 88101, chuẩn PM25 Annual 2012 | Trung bình năm | µg/m³ | 4,6 đến 11,1 |
| Ozone mặt đất | 44201, chuẩn 8 giờ 2015 | Trung bình năm của giá trị 8 giờ lớn nhất mỗi ngày | ppb | 11 đến 51 |
| Khí NO2 | 42602, chuẩn năm 1971 | Trung bình năm | ppb | 1,7 đến 18,9 |
| Ngày không khí xấu | AQI theo CBSA | Phần trăm số ngày có AQI trên 100 | % số ngày | 0 đến 52,6 |
| Nhiệt độ trung bình năm | 62101 | Trung bình năm, đổi sang độ C | °C | 3,5 đến 27,4 |

Số đo ngoài khoảng đã học vẫn được chấm, và giao diện cảnh báo là kết quả kém tin cậy hơn. Nồng độ bụi mịn ở
nhiều thành phố châu Á nằm ngoài khoảng này.

## 4. Quy mô

| Phần | Năm khảo sát | Hồ sơ | Từng đột quỵ | Tỉ lệ | Vùng đô thị |
|---|---|---|---|---|---|
| Phát triển | 2019, 2021, 2023 | 647.463 | 23.729 | 3,7% | 145 |
| Kiểm định ngoài | 2025 | 162.637 | 6.396 | 3,9% | 97 |

Năm 2025 không tham gia bất kỳ bước nào của việc huấn luyện, tinh chỉnh, chọn mô hình hay chọn ngưỡng.

## 5. Nhãn

Nhãn là câu trả lời `CVDSTRK3 = 1`: người trả lời **đã từng** được bác sĩ cho biết bị đột quỵ. Đây là tỉ lệ hiện
mắc do tự khai, không phải biến cố xảy ra trong một khoảng thời gian theo dõi. Hệ quả:

- Con số của mô hình là xác suất ước tính rằng một người có hồ sơ như vậy đã từng được chẩn đoán đột quỵ. Nó
  dùng để xếp thứ tự mời khám, không phải nguy cơ 10 năm và không phải chẩn đoán.
- Người đã mất vì đột quỵ không có trong khảo sát; người sống ở cơ sở chăm sóc cũng không.

## 6. 19 đặc trưng

| Nhóm | Đặc trưng | Biến BRFSS và cách mã hoá |
|---|---|---|
| Thông tin cơ bản | Tuổi | `_AGE80`: tuổi theo năm, CDC gộp mọi tuổi từ 80 thành 80 |
| | Giới tính | `_SEX` |
| Chỉ số sức khỏe | BMI | `_BMI5 / 100`; trống thì giữ trống, mô hình cây tự xử lý |
| Bệnh nền | Tăng huyết áp | `BPHIGH*`: có; "chỉ khi mang thai" và "ranh giới" tính là không |
| | Mỡ máu cao | `TOLDHI*`: có, không; chưa từng xét nghiệm là "Không rõ" |
| | Đái tháo đường | `DIABETE4`: có, tiền đái tháo đường, không |
| | Từng nhồi máu cơ tim | `CVDINFR4` |
| | Bệnh mạch vành | `CVDCRHD4`: bệnh mạch vành hoặc đau thắt ngực |
| | Bệnh thận mạn | `CHCKDNY2` |
| | Bệnh phổi tắc nghẽn mạn tính | `CHCCOPD*` |
| | Rối loạn trầm cảm | `ADDEPEV3` |
| Lối sống | Hút thuốc | `_SMOKER3`: đang hút, đã bỏ, chưa bao giờ, không rõ |
| | Uống rượu bia nhiều | `_RFDRHV*`: nam trên 14, nữ trên 7 ly mỗi tuần |
| | Vận động thể lực | `EXERANY2`: có vận động ngoài công việc trong 30 ngày |
| Môi trường sống | PM2.5, ozone, NO2, ngày không khí xấu, nhiệt độ | Xem mục 3 |

Hồ sơ thiếu nhãn, tuổi, giới hoặc một trong bảy bệnh nền bắt buộc thì bị loại khi dựng dữ liệu. BMI, mỡ máu, hút
thuốc, rượu bia và vận động được phép "không rõ".

Khi chấm cho doanh nghiệp, chỉ tuổi và giới tính là bắt buộc; mục nào không khai được ghi rõ là phần mềm đã giả
định gì.

## 7. Biến cố ý không dùng

| Nhóm biến | Vì sao không dùng | Kiểm chứng |
|---|---|---|
| Sức khỏe tự đánh giá, khó đi lại, tình trạng việc làm | Là *hậu quả* của đột quỵ, không phải yếu tố có trước: đưa vào thì thước đo đẹp lên nhưng mô hình chỉ nhận ra người đã bị | Phân tích độ nhạy, `reports/sensitivity_report.md` |
| Học vấn, chủng tộc, hôn nhân, nhà ở | Doanh nghiệp không nên xếp thứ tự mời khám theo các biến này | Phân tích độ nhạy |
| Thuốc huyết áp, thuốc mỡ máu | Phản ánh việc đã được điều trị, dễ học ngược | Phân tích độ nhạy |
| Hen, viêm khớp, ung thư | Không có khuyến cáo dự phòng đột quỵ tương ứng | Phân tích độ nhạy |

Các tập biến này vẫn được huấn luyện thử để biết mô hình bỏ lại bao nhiêu độ chính xác khi không dùng chúng.

## 8. Hai điều dữ liệu khảo sát buộc phải xử lý

**Người từng nhồi máu cơ tim nhưng trả lời "không" cho bệnh mạch vành.** Trong dữ liệu phát triển và kiểm định có
36.886 người từng nhồi máu cơ tim; 19.231 người trong số đó (52,1%) trả lời không có bệnh mạch vành, và tỉ lệ
từng đột quỵ của nhóm này là 17,8% so với 3,7% chung. Bản trước coi tổ hợp này là mâu thuẫn và từ chối chấm. Bản
2.0 chấm đúng như đã khai và chỉ kèm lời nhắc kiểm tra lại, vì từ chối là bỏ đúng những người cần mời khám nhất.

**Người trẻ trả lời "có" cho mọi câu hỏi.** Trong nhóm 18 đến 29 tuổi từng nhồi máu cơ tim, có 9 người khai thêm
cả bệnh thận mạn và bệnh phổi tắc nghẽn, và cả 9 người đều khai từng đột quỵ. Một mô hình để tự do sẽ học rằng
"trẻ và nhiều bệnh nền" nguy hiểm hơn "già và nhiều bệnh nền", tức cho con số giảm khi tuổi tăng. Một nấc
ràng buộc đơn điệu theo tuổi đã được đưa vào luật chọn mô hình để thử; nó bị loại vì tốn quá nhiều độ chính xác,
và hệ quả được đo trên từng hồ sơ năm 2025 (xem mục 4 và mục 7 của `02_huan_luyen_va_kiem_dinh.md`).

## 9. Mất cân bằng lớp

Tỉ lệ dương 3,7%. Bốn cách xử lý được so sánh bằng kiểm định chéo theo vùng: giữ nguyên phân bố, trọng số lớp,
SMOTE, giảm mẫu lớp đa số. Mô hình triển khai học trên phân bố thật, vì các cách lấy mẫu lại làm xác suất lệch
khỏi tỉ lệ thật mà không cải thiện thứ tự xếp hạng. Số liệu ở `reports/imbalance_report.md`.
