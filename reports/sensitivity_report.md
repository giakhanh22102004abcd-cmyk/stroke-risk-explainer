# Phân tích độ nhạy: môi trường và các biến bị loại

*Tệp này do `scripts/05_sensitivity.py` sinh ra; mọi con số lấy từ `reports/tables/`.*

Phân tích này không tham gia chọn mô hình. Nó trả lời ba câu hỏi mà một người thẩm định sẽ hỏi: yếu tố môi trường thật sự đóng góp bao nhiêu, mối liên hệ ấy có đứng vững sau khi hiệu chỉnh không, và mô hình sẽ “đẹp” hơn bao nhiêu nếu dùng những biến chúng tôi đã cố ý không dùng.

## 1. Môi trường có giúp dự đoán tốt hơn không?

Cùng thuật toán (LightGBM tham số mặc định), cùng các fold theo vùng đô thị, cùng năm kiểm định 2025; chỉ khác là có hay không có 5 biến môi trường. Chênh lệch = (có môi trường) − (không có môi trường).

| Thước đo | Chênh lệch | Ghi chú |
|---|---|---|
| AUC-PR, kiểm định chéo theo vùng | −0,0012 | tốt hơn ở 1/5 fold |
| AUC-PR, năm 2025 | +0,0002 | KTC 95% −0,0025 đến +0,0028 (lấy mẫu lại theo vùng, 500 lần) |
| ROC-AUC, năm 2025 | −0,0000 | KTC 95% −0,0008 đến +0,0008 |

**Không phát hiện được thay đổi** về khả năng xếp hạng khi thêm biến môi trường: khoảng tin cậy của chênh lệch chứa 0.

Cách đọc: trong y văn, ô nhiễm không khí làm tăng nguy cơ đột quỵ ở mức *quần thể* (tỉ số nguy cơ khoảng 1,1 cho mỗi 5-10 µg/m³ PM2.5 - Yuan và cs. 2019; Alexeeff và cs. 2021), nhỏ hơn nhiều so với tuổi hay tăng huyết áp ở mức *cá nhân*. Số đo ở đây lại ở cấp vùng đô thị: mọi người cùng vùng nhận cùng một giá trị, nên biến môi trường không giúp phân biệt hai người sống cạnh nhau. Chúng được giữ trong mô hình để **mô tả bối cảnh và giải thích**, và phần đóng góp của chúng được báo cáo đúng như đo được ở bảng trên.

## 2. Mối liên hệ sau khi hiệu chỉnh

Hồi quy logistic, hiệu chỉnh tuổi (nhóm 5 năm), giới, BMI, mọi bệnh nền và lối sống trong mô hình, năm khảo sát, cùng học vấn, chủng tộc và sở hữu nhà; sai số chuẩn vững theo cụm vùng đô thị. OR tính cho mỗi khoảng tứ phân vị (IQR) của chỉ số.

- **Bụi mịn PM2.5** (mỗi 1,3 µg/m³): OR 1,042 (KTC 95% 1,015–1,070); năm 2025: 1,070 (1,024–1,117) - tái lập được trên dữ liệu 2025.
- **Ozone mặt đất** (mỗi 4,5 ppb): OR 1,028 (KTC 95% 0,998–1,059); năm 2025: 0,999 (0,940–1,063) - khoảng tin cậy chứa 1 - không kết luận được có liên hệ.
- **Khí NO2** (mỗi 5,1 ppb): OR 0,956 (KTC 95% 0,911–1,002); năm 2025: 0,963 (0,901–1,031) - khoảng tin cậy chứa 1 - không kết luận được có liên hệ.
- **Ngày không khí xấu** (mỗi 3,3 % số ngày): OR 0,999 (KTC 95% 0,992–1,005); năm 2025: 1,003 (0,979–1,028) - khoảng tin cậy chứa 1 - không kết luận được có liên hệ.
- **Nhiệt độ trung bình năm** (mỗi 3,2 °C): OR 1,023 (KTC 95% 1,001–1,045); năm 2025: 1,024 (1,001–1,047) - tái lập được trên dữ liệu 2025.

Đây là dữ liệu cắt ngang, phơi nhiễm đo ở cấp vùng: các OR mô tả **mối liên hệ**, không chứng minh quan hệ nhân quả. Bảng đầy đủ (kể cả mô hình chỉ hiệu chỉnh yếu tố cá nhân và mô hình nhiều chất ô nhiễm cùng lúc): `reports/tables/environment_odds_ratios.csv`.

![OR theo chỉ số môi trường](figures/17_environment_odds_ratios.png)

## 3. Mô hình triển khai phản ứng thế nào

Giữ nguyên mọi hồ sơ của mẫu kiểm định 2025, chỉ đổi chỉ số môi trường từ phân vị 10 lên phân vị 90 của dữ liệu phát triển:

| Chỉ số | Mức thấp | Mức cao | Nguy cơ trung bình (thấp → cao) | Tỉ lệ |
|---|---|---|---|---|
| Bụi mịn PM2.5 | 6,2 µg/m³ | 9,0 µg/m³ | 3,73% → 4,05% | ×1,085 |
| Ozone mặt đất | 35,9 ppb | 45,1 ppb | 3,92% → 3,91% | ×0,999 |
| Khí NO2 | 5,2 ppb | 14,1 ppb | 3,92% → 3,97% | ×1,011 |
| Ngày không khí xấu | 0,3 % số ngày | 7,2 % số ngày | 3,93% → 3,96% | ×1,008 |
| Nhiệt độ trung bình năm | 9,4 °C | 19,1 °C | 3,83% → 4,15% | ×1,082 |
| PM2.5 + NO2 + ngày không khí xấu cùng lúc | phân vị 10 | phân vị 90 | 3,70% → 4,09% | ×1,104 |

Mô hình triển khai có ràng buộc đơn điệu với PM2.5, NO2 và tỉ lệ ngày không khí xấu: nó không bao giờ cho điểm thấp hơn khi không khí xấu hơn. Ozone và nhiệt độ là biến bối cảnh, không bị ràng buộc và không được trình bày như nguyên nhân. Ngoài khoảng giá trị đã học (các vùng đô thị Hoa Kỳ), mô hình giữ nguyên mức ở biên và web ghi rõ điều đó.

![Phản ứng của mô hình](figures/18_environment_response.png)

## 4. Mô hình có hơn cách làm đơn giản không?

Một doanh nghiệp có thể tự xếp danh sách theo tuổi, hoặc đếm số yếu tố nguy cơ. Mỗi cách được mời đúng số người mà mô hình đưa vào diện sàng lọc, rồi đếm số ca tìm được trên dữ liệu 2025:

| Nhóm | Cách xếp hạng | ROC-AUC | AUC-PR | Số người mời | Số ca tìm được | Tỉ lệ tìm được |
|---|---|---|---|---|---|---|
| Tất cả người trưởng thành | Mô hình triển khai | 0,810 | 0,165 | 56.803 | 5.125/6.396 | 80,1% |
| Tất cả người trưởng thành | Đếm số yếu tố nguy cơ | 0,781 | 0,129 | 56.803 | 4.792/6.396 | 74,9% |
| Tất cả người trưởng thành | Chỉ xếp theo tuổi | 0,718 | 0,080 | 56.803 | 4.120/6.396 | 64,4% |
| Tuổi lao động (18-64) | Mô hình triển khai | 0,828 | 0,153 | 15.085 | 1.337/2.186 | 61,2% |
| Tuổi lao động (18-64) | Đếm số yếu tố nguy cơ | 0,797 | 0,108 | 15.085 | 1.198/2.186 | 54,8% |
| Tuổi lao động (18-64) | Chỉ xếp theo tuổi | 0,708 | 0,042 | 15.085 | 695/2.186 | 31,8% |

- **Tất cả người trưởng thành**: cùng mời 56.803 người, mô hình tìm thêm **1.005 ca** so với chỉ xếp theo tuổi (5.125 so với 4.120); ROC-AUC chênh +0,092 (KTC 95% +0,088 đến +0,098).
- **Tuổi lao động (18-64)**: cùng mời 15.085 người, mô hình tìm thêm **642 ca** so với chỉ xếp theo tuổi (1.337 so với 695); ROC-AUC chênh +0,120 (KTC 95% +0,112 đến +0,128).

## 5. Nếu dùng cả những biến đã loại?

Chênh lệch so với tập biến triển khai, trên cùng các hồ sơ 2025 (KTC 95% lấy mẫu lại theo vùng):

| Tập biến | AUC-PR (CV theo vùng) | AUC-PR 2025 | ROC-AUC 2025 | Δ AUC-PR 2025 | Quyết định | Lý do |
|---|---|---|---|---|---|---|
| Chỉ yếu tố cá nhân (14 biến) | 0,1570 ± 0,0070 | 0,1642 | 0,8101 | −0,0002 (−0,0028 đến +0,0025) | Đối chứng | Bỏ toàn bộ biến môi trường để đo phần đóng góp của chúng. |
| Cá nhân + môi trường (19 biến) | 0,1558 ± 0,0060 | 0,1645 | 0,8101 | - | Triển khai | Tập biến của mô hình triển khai. |
| + hen, viêm khớp, ung thư | 0,1575 ± 0,0069 | 0,1635 | 0,8112 | −0,0010 (−0,0031 đến +0,0011) | Không dùng | Không có cơ chế trực tiếp với đột quỵ; biểu mẫu dài hơn mà lợi ích không đáng kể. |
| + học vấn, chủng tộc, hôn nhân, nhà ở, việc làm | 0,1704 ± 0,0070 | 0,1771 | 0,8233 | +0,0126 (+0,0085 đến +0,0166) | Không dùng | Chấm điểm một người theo chủng tộc hay hoàn cảnh kinh tế là không công bằng; “không thể làm việc” còn là hậu quả của đột quỵ. |
| + đang dùng thuốc huyết áp, thuốc mỡ máu | 0,1573 ± 0,0074 | 0,1682 | 0,8166 | +0,0037 (+0,0020 đến +0,0051) | Không dùng | Sau đột quỵ gần như ai cũng được kê các thuốc này: biến mang thông tin của chính kết cục (rò rỉ nhãn). |
| + sức khỏe tự đánh giá, khó đi lại | 0,1713 ± 0,0077 | 0,1804 | 0,8271 | +0,0159 (+0,0123 đến +0,0193) | Không dùng | Là hậu quả của đột quỵ, không phải yếu tố có trước nó (rò rỉ nhãn). |

Nâng điểm số rõ rệt (khoảng tin cậy nằm trên 0): học vấn, chủng tộc, hôn nhân, nhà ở, việc làm; đang dùng thuốc huyết áp, thuốc mỡ máu; sức khỏe tự đánh giá, khó đi lại. Không đổi đáng kể: hen, viêm khớp, ung thư. Điểm số cao hơn ở đây không có nghĩa là mô hình tốt hơn: biến là hậu quả của đột quỵ thì vô dụng khi sàng lọc người *chưa* đột quỵ, còn biến kinh tế - xã hội thì biến điểm nguy cơ thành điểm hoàn cảnh. Mọi con số của mô hình triển khai trong dự án này đều được báo cáo **không** có các biến đó.

![AUC-PR theo tập biến](figures/16_feature_set_sensitivity.png)
