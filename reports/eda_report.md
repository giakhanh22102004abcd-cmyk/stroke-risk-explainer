# Báo cáo Giai đoạn 0 - Khám phá dữ liệu (EDA)

*Tệp này do `scripts/02_eda.py` sinh ra; mọi con số lấy từ `reports/tables/eda_*.csv`.*

Nguồn: khảo sát CDC SMART BRFSS (hồ sơ cá nhân, tự khai qua điện thoại) ghép theo vùng đô thị (CBSA) với số đo chất lượng không khí của EPA AQS (trung bình 3 năm liền trước năm khảo sát). Nhãn là câu trả lời *đã từng được bác sĩ cho biết bị đột quỵ*: đây là **tỉ lệ hiện mắc** trong một khảo sát cắt ngang, không phải nguy cơ mắc mới. EDA chỉ mô tả các năm phát triển (2019, 2021, 2023); năm 2025 là tập kiểm định ngoài, chỉ xuất hiện ở mục 1 và 2 để đối chiếu quy mô và không tham gia bất kỳ quyết định mô hình nào.

## 1. Luồng chọn hồ sơ

| Năm | Vai trò | Người trả lời | Có trả lời câu hỏi đột quỵ | Đủ trường bắt buộc (giữ lại) | Trong đó có số đo PM2.5 | Ca từng đột quỵ | Vùng (MMSA) |
|---|---|---|---|---|---|---|---|
| 2019 | Phát triển | 210.771 | 210.097 | 204.449 (97,0%) | 197.285 (96,5%) | 8.068 | 136 |
| 2021 | Phát triển | 227.792 | 227.061 | 220.800 (96,9%) | 209.181 (94,7%) | 7.515 | 126 |
| 2023 | Phát triển | 229.226 | 228.511 | 222.214 (96,9%) | 213.677 (96,2%) | 8.146 | 128 |
| 2025 | Kiểm định ngoài | 169.221 | 168.671 | 162.637 (96,1%) | 156.361 (96,1%) | 6.396 | 103 |

Bảng trên đếm trên **toàn bộ** bộ dữ liệu (đọc từ `reports/tables/dataset_flow.json`). Hồ sơ chỉ bị loại khi thiếu nhãn hoặc thiếu một trường bắt buộc (tuổi, giới, các bệnh nền); hồ sơ ở vùng không có trạm quan trắc vẫn được giữ, chỉ số môi trường để trống.

## 2. Nhãn: tỉ lệ từng đột quỵ theo năm khảo sát

| Năm | Vai trò | Hồ sơ | Ca từng đột quỵ | Tỉ lệ | Tỉ lệ có trọng số khảo sát | Vùng đô thị (CBSA) | Tuổi trung bình | Tuổi trung bình có trọng số |
|---|---|---|---|---|---|---|---|---|
| 2019 | Phát triển | 204.449 | 8.068 | 3,95% | 2,98% | 129 | 54,1 | 47,1 |
| 2021 | Phát triển | 220.800 | 7.515 | 3,40% | 2,79% | 116 | 53,3 | 47,3 |
| 2023 | Phát triển | 222.214 | 8.146 | 3,67% | 2,95% | 120 | 53,8 | 47,6 |
| 2025 | Kiểm định ngoài | 162.637 | 6.396 | 3,93% | 3,21% | 97 | 54,1 | 47,9 |

![Tỉ lệ theo năm](figures/01_prevalence_by_year.png)

Dữ liệu phát triển gộp các năm 2019, 2021, 2023: **647.463 hồ sơ, 23.729 ca từng đột quỵ (3,66%)**, tức khoảng 1 ca trên 27 hồ sơ, thuộc 145 vùng đô thị. Với mức mất cân bằng này accuracy không có ý nghĩa; cách xử lý được so sánh trong `reports/imbalance_report.md`. Ở mọi năm phát triển, tỉ lệ có trọng số khảo sát thấp hơn tỉ lệ không trọng số và tuổi trung bình có trọng số cũng thấp hơn: người trả lời lớn tuổi hơn dân số mà khảo sát đại diện. Mô hình học trên hồ sơ không trọng số, nên "tỉ lệ nền" của nó là cột không trọng số.

## 3. Chất lượng dữ liệu

Trong 19 đặc trưng của mô hình, các biến có giá trị để trống (pipeline tự điền trung vị của phần huấn luyện):

- Chỉ số khối cơ thể (BMI): 65.162 hồ sơ (10,06%)
- Bụi mịn PM2.5: 27.320 hồ sơ (4,22%)
- Ozone mặt đất: 28.322 hồ sơ (4,37%)
- Khí NO2: 121.640 hồ sơ (18,79%)
- Ngày không khí xấu: 19.776 hồ sơ (3,05%)
- Nhiệt độ trung bình năm: 94.673 hồ sơ (14,62%)

Mức "Không rõ" (từ chối trả lời hoặc chưa từng xét nghiệm) được giữ như một danh mục thật: mỡ máu cao 10,7%; hút thuốc 5,4%; uống rượu bia nhiều 7,7%; vận động thể lực 1,9%.

Thiếu có ngẫu nhiên không? Tỉ lệ đột quỵ thô ở nhóm thiếu so với nhóm có giá trị:

| Biến | Nhóm thiếu / không rõ | Tỉ lệ đột quỵ ở nhóm đó | Tỉ lệ ở nhóm còn lại |
|---|---|---|---|
| Chỉ số khối cơ thể (BMI) | Thiếu: 65.162 (10,1%) | 2,87% | 3,75% |
| Mỡ máu cao | Không rõ: 69.495 (10,7%) | 2,07% | 3,86% |
| Hút thuốc | Không rõ: 35.240 (5,4%) | 3,33% | 3,68% |
| Uống rượu bia nhiều | Không rõ: 49.950 (7,7%) | 3,34% | 3,69% |
| Vận động thể lực | Không rõ: 12.045 (1,9%) | 3,69% | 3,66% |
| Bụi mịn PM2.5 | Thiếu: 27.320 (4,2%) | 3,92% | 3,65% |
| Ozone mặt đất | Thiếu: 28.322 (4,4%) | 3,81% | 3,66% |
| Khí NO2 | Thiếu: 121.640 (18,8%) | 4,07% | 3,57% |
| Ngày không khí xấu | Thiếu: 19.776 (3,0%) | 3,84% | 3,66% |
| Nhiệt độ trung bình năm | Thiếu: 94.673 (14,6%) | 4,03% | 3,60% |

Đây là so sánh thô (nhóm thiếu còn khác về tuổi và vùng sống). Mô hình không dùng cột "có bị thiếu hay không" làm đặc trưng: việc thiếu phản ánh cách thu thập dữ liệu, và người dùng ứng dụng luôn có thể tự nhập chỉ số đó. Bảng đầy đủ cho mọi cột (kể cả các cột phụ `x_*` không bao giờ là đầu vào của mô hình): `reports/tables/eda_data_quality.csv`.

## 4. Yếu tố cá nhân

- Tuổi: trung bình 66,5 tuổi ở người từng đột quỵ so với 53,2 ở người chưa từng (trung vị 69,0 so với 55,0).
- Chỉ số khối cơ thể (BMI): trung bình 28,9 kg/m² ở người từng đột quỵ so với 28,2 ở người chưa từng (trung vị 27,8 so với 27,2).
- Theo nhóm tuổi (cả hai giới): từ 0,42% ở nhóm 18-29 đến 9,54% ở nhóm 80+.

![Tỉ lệ theo tuổi và giới](figures/03_stroke_rate_by_age_sex.png)

Tỉ lệ từng đột quỵ theo từng mức của mọi biến phân loại (bảng: `eda_categorical_stroke_rates.csv`):

| Biến | Mức có tỉ lệ cao nhất | Mức có tỉ lệ thấp nhất | Tỉ số thô |
|---|---|---|---|
| Giới tính | Nữ: 3,70% | Nam: 3,62% | 1,0× |
| Tăng huyết áp | Có: 6,95% | Không: 1,67% | 4,2× |
| Mỡ máu cao | Có: 6,04% | Không: 2,49% | 2,4× |
| Đái tháo đường | Có: 9,17% | Không: 2,82% | 3,3× |
| Từng nhồi máu cơ tim | Có: 19,10% | Không: 2,93% | 6,5× |
| Bệnh mạch vành | Có: 15,74% | Không: 3,05% | 5,2× |
| Bệnh thận mạn | Có: 12,41% | Không: 3,31% | 3,7× |
| Bệnh phổi tắc nghẽn mạn tính | Có: 10,52% | Không: 3,17% | 3,3× |
| Rối loạn trầm cảm | Có: 5,47% | Không: 3,23% | 1,7× |
| Hút thuốc | Đang hút: 5,51% | Chưa bao giờ hút: 2,75% | 2,0× |
| Uống rượu bia nhiều | Không: 3,77% | Có: 2,43% | 1,6× |
| Vận động thể lực | Không: 6,23% | Có: 2,89% | 2,2× |

![Tỉ lệ theo nhóm](figures/02_stroke_rate_by_category.png)

Các tỉ số trên là **thô**: bệnh nền, lối sống và tuổi đi cùng nhau (người có bệnh mạch vành thường lớn tuổi hơn), và nhãn là *đã từng* đột quỵ nên một số yếu tố có thể đã thay đổi *sau* biến cố (ví dụ bỏ thuốc lá, ít vận động hơn). Chúng mô tả dữ liệu, không đo tác động của từng yếu tố.

## 5. Môi trường (cấp vùng đô thị)

Mỗi vùng đô thị × năm khảo sát mang một giá trị cho mỗi chỉ số; bảng dưới mô tả 365 vùng × năm của dữ liệu phát triển (mỗi vùng × năm tính một lần, không nhân theo số người trả lời).

| Chỉ số | Vùng × năm có số đo | Thiếu | Nhỏ nhất | Phân vị 25 | Trung vị | Phân vị 75 | Lớn nhất |
|---|---|---|---|---|---|---|---|
| Bụi mịn PM2.5 (µg/m³) | 327 | 38 | 2,7 | 6,9 | 7,7 | 8,4 | 11,4 |
| Ozone mặt đất (ppb) | 327 | 38 | 11,0 | 37,8 | 40,5 | 42,4 | 52,8 |
| Khí NO2 (ppb) | 231 | 134 | 0,6 | 5,9 | 8,1 | 10,4 | 18,9 |
| Ngày không khí xấu (% số ngày) | 338 | 27 | 0,0 | 0,4 | 1,0 | 2,8 | 52,6 |
| Nhiệt độ trung bình năm (°C) | 269 | 96 | -3,1 | 10,6 | 12,8 | 17,1 | 27,4 |

- Bụi mịn PM2.5: 97,9% số vùng × năm từ mức khuyến nghị của WHO (5,0 µg/m³) trở lên, 13,5% từ mức chuẩn năm của EPA (9,0 µg/m³) trở lên.
- Khí NO2: 79,7% số vùng × năm từ mức khuyến nghị của WHO (5,3 ppb) trở lên, 22,5% từ mức mục tiêu tạm thời 3 của WHO (10,6 ppb) trở lên.

![Phân bố chỉ số môi trường](figures/04_environment_distributions.png)

Khoảng giá trị hẹp là một giới hạn cần nhớ: đây là các vùng đô thị Hoa Kỳ, sạch hơn nhiều thành phố châu Á, nên mô hình không học được gì về mức ô nhiễm nằm ngoài khoảng này.

### Tỉ lệ thô theo mức PM2.5 và yếu tố gây nhiễu

| Nhóm | PM2.5 (µg/m³) | Hồ sơ | Vùng | Tuổi trung bình | Từ 65 tuổi | Tỉ lệ thô | Chuẩn hoá theo tuổi |
|---|---|---|---|---|---|---|---|
| Q1 | 2,7–6,8 | 124.551 | 35 | 54,9 | 36,1% | 3,50% | 3,33% |
| Q2 | 6,8–7,4 | 123.946 | 37 | 53,2 | 32,6% | 3,40% | 3,46% |
| Q3 | 7,4–7,8 | 124.232 | 39 | 53,1 | 32,0% | 3,54% | 3,64% |
| Q4 | 7,8–8,5 | 124.877 | 50 | 53,5 | 33,2% | 3,82% | 3,84% |
| Q5 | 8,5–11,4 | 122.537 | 33 | 53,3 | 33,1% | 4,01% | 4,04% |

![PM2.5, tuổi và tương quan](figures/05_environment_confounding.png)

Tỉ lệ thô là 3,50% ở nhóm PM2.5 thấp nhất và 4,01% ở nhóm cao nhất; tuổi trung bình của hai nhóm là 54,9 và 53,3. Sau khi chuẩn hoá theo tuổi, hai con số là 3,33% và 4,04%. Các nhóm PM2.5 khác nhau về cơ cấu tuổi - và về thu nhập, học vấn, khí hậu, mức đô thị hoá mà bảng này không hiệu chỉnh - nên **không thể đọc chênh lệch thô (theo chiều nào cũng vậy) như tác động của bụi mịn**. Câu hỏi có hiệu chỉnh được trả lời riêng trong `reports/sensitivity_report.md`.

Tương quan hạng Spearman ở cấp vùng × năm: cặp chỉ số môi trường gắn với nhau chặt nhất là khí NO2 và ngày không khí xấu (0,62); với tuổi trung bình của người trả lời trong vùng: bụi mịn PM2.5 -0,20, ozone mặt đất -0,12, khí NO2 -0,20, ngày không khí xấu -0,40, nhiệt độ trung bình năm -0,07. Các chỉ số môi trường tương quan với nhau nên đóng góp riêng của từng chỉ số khó tách bạch; bảng đầy đủ: `eda_environment_correlations.csv`.

## 6. Hệ quả cho các bước sau

- **Mất cân bằng lớp:** thước đo chính là AUC-PR; ngưỡng quyết định được chọn theo độ nhạy mục tiêu thay vì 0,5.
- **Biến cấp vùng:** kiểm định chéo phải chia fold theo vùng đô thị, nếu không mô hình có thể "nhớ mặt" từng thành phố qua giá trị môi trường của nó.
- **Giá trị thiếu:** BMI và chỉ số môi trường được điền trung vị bên trong pipeline (chỉ học từ phần huấn luyện của mỗi fold); "Không rõ" là một danh mục.
- **Năm 2025:** được cất riêng làm kiểm định ngoài theo thời gian và không xuất hiện trong bất kỳ phân tích nào ở mục 3-5.
- **Diễn giải:** dữ liệu cắt ngang, tự khai, của người trưởng thành ở các vùng đô thị Hoa Kỳ - mọi mối liên hệ ở đây là liên hệ thống kê với việc *đã từng* đột quỵ, không phải quan hệ nhân quả và chưa chắc đúng cho quần thể khác.
