# Huấn luyện và kiểm định

Tài liệu này ghi lại cách mô hình của bản 2.0 được huấn luyện, chọn và kiểm định: giao thức, luật chọn (kể cả hai
lần luật được sửa và vì sao), kết quả, và những điều kết quả không cho phép kết luận. Mã nằm trong
`src/stroke_advisor/training.py`, `modeling.py`, `deep.py`, `evaluation.py` và `sensitivity.py`. Mọi con số dưới
đây lấy từ `reports/model_card.md` và `reports/sensitivity_report.md`, là hai tệp do mã sinh ra.

## 1. Bài toán và thước đo

Đầu vào là 19 đặc trưng của một người (xem `01_du_lieu_va_dac_trung.md`), đầu ra là xác suất ước tính rằng một
người có hồ sơ như vậy đã từng được chẩn đoán đột quỵ. Tỉ lệ dương là 3,7%, nên:

- **AUC-PR** là thước đo chính: nó đo chất lượng xếp hạng trên lớp hiếm. Đoán ngẫu nhiên cho AUC-PR bằng tỉ lệ
  dương, khoảng 0,039 trên dữ liệu năm 2025.
- **ROC-AUC** đo khả năng phân biệt nói chung; **Brier** đo độ chính xác của bản thân xác suất.
- **Accuracy không được dùng ở đâu cả.** Một mô hình luôn đoán "không" đạt 96% accuracy mà không tìm ra ai.
- Recall, precision và phần trăm người phải mời được báo cáo **tại ngưỡng đã chọn**, không phải tại 0,5.

## 2. Giao thức

Thứ tự dưới đây được ấn định trước khi huấn luyện mô hình đầu tiên.

| Bước | Việc làm | Vì sao |
|---|---|---|
| 1. Chia dữ liệu | Phát triển: khảo sát 2019, 2021, 2023 (647.463 hồ sơ). Kiểm định ngoài: khảo sát 2025 (162.637 hồ sơ) | Kiểm định ngoài theo thời gian: mô hình được chấm trên một năm nó chưa từng thấy |
| 2. Kiểm định chéo | 5 fold, phân tầng theo nhãn và **chia theo vùng đô thị**: mỗi vùng nằm trọn trong một fold | Biến môi trường là hằng số trong một vùng. Chia ngẫu nhiên sẽ để mô hình "nhớ" vùng và báo kết quả quá đẹp |
| 3. Tinh chỉnh | Optuna, 12 phép thử cho mỗi mô hình boosting, mỗi phép thử chấm trên 3 fold theo vùng | Cùng ngân sách cho mọi mô hình; không mô hình nào được ưu ái |
| 4. Chọn mô hình | Theo luật ở mục 4, chỉ dùng kết quả kiểm định chéo | Dữ liệu năm 2025 không tham gia quyết định nào |
| 5. Chọn ngưỡng | Trên dự đoán ngoài mẫu của kiểm định chéo: ngưỡng sàng lọc tại recall 80%, ngưỡng nhóm Cao tại recall 50% | Ngưỡng cũng là một quyết định; chọn trên dữ liệu kiểm định là rò rỉ |
| 6. Kiểm định ngoài | Mở dữ liệu năm 2025 **một lần** cho mô hình và hai ngưỡng đã chốt | Kết quả báo cáo là kết quả lần mở đó |
| 7. Khoảng tin cậy | Lấy mẫu lại 1.000 lần | Mọi con số chính đều kèm khoảng tin cậy 95% |

Mất cân bằng lớp được xử lý trước, trong một thí nghiệm riêng với luật quyết định viết sẵn
(`reports/imbalance_report.md`). Bốn cách được so sánh trên cùng các fold theo vùng: giữ nguyên phân bố, trọng số
lớp, SMOTE, giảm mẫu lớp đa số. Giữ nguyên phân bố được chọn: AUC-PR 0,1453 ± 0,0088, ngang trọng số lớp (0,1452)
và hơn hẳn SMOTE (0,0644); ba cách còn lại đẩy xác suất trung bình lên 23% đến 36% trong khi tỉ lệ thật là 3,6%.

## 3. Mười mô hình, ba họ

| Họ | Mô hình | Ghi chú |
|---|---|---|
| Tuyến tính | Logistic Regression | Mốc tham chiếu |
| Cây | HistGradientBoosting, XGBoost, LightGBM, CatBoost | Tinh chỉnh bằng Optuna |
| Cây có ràng buộc | LightGBM đơn điệu 10 yếu tố; tuổi + 3 biến ô nhiễm; chỉ 3 biến ô nhiễm | Xem mục 4 |
| Học sâu | MLP có embedding, FT-Transformer (PyTorch) | Dừng sớm trên phần kiểm định của từng fold |
| Kết hợp | Trung bình logit của mô hình cây được chọn và mô hình sâu tốt nhất; stacking 10 mô hình | Chỉ làm đối chứng |

## 4. Luật chọn mô hình

Luật có bốn bước, viết trong `training.select`:

1. **Chỉ xét họ cây cho vị trí triển khai.** Lời giải thích cho từng người dùng TreeSHAP, là phép phân rã chính
   xác trên mô hình cây. Mô hình sâu và mô hình kết hợp không có phép phân rã chính xác tương đương.
2. **Bậc thang ràng buộc đơn điệu.** Trong các mô hình cây, mức ràng buộc chặt nhất mà AUC-PR kiểm định chéo kém
   mô hình cây tốt nhất không quá **0,001** được ưu tiên. Ràng buộc đơn điệu nghĩa là mô hình bị cấm cho con số
   thấp hơn khi một yếu tố xấu đi.
3. **Tinh chỉnh sâu.** Mô hình được chọn nhận thêm 24 phép thử Optuna; bộ tham số mới chỉ được nhận nếu AUC-PR
   kiểm định chéo cao hơn.
4. **Đối chứng ngoài họ cây.** Nếu mô hình sâu hoặc mô hình kết hợp tốt nhất hơn mô hình được chọn từ **0,005**
   AUC-PR trở lên thì phải cân nhắc đổi. Dưới mức đó, độ phức tạp thêm vào không đáng đổi lấy lời giải thích.

### Hai lần luật được sửa

Bậc thang ở bước 2 ban đầu chỉ có một nấc. Nó được sửa hai lần, cả hai lần đều ghi nguyên văn vào model card, và
cả hai lần dung sai 0,001 giữ nguyên, quyết định chỉ dựa trên kiểm định chéo.

| Lần | Điều quan sát được | Thay đổi |
|---|---|---|
| Ban đầu | | Một nấc: đơn điệu ở 10 yếu tố (tuổi, bệnh nền, ô nhiễm) |
| Sửa 1 | Nấc 10 yếu tố kém mô hình cây tốt nhất 0,0035, vượt dung sai. Bản không ràng buộc thì có thể học ngược y văn đúng ở nhóm biến ô nhiễm, nơi tín hiệu yếu và chỉ đo ở cấp vùng | Thêm nấc "chỉ 3 biến ô nhiễm" |
| Sửa 2 | Soi trên hồ sơ mẫu: bản 3 biến ô nhiễm cho con số giảm khi tuổi tăng ở hồ sơ có rất nhiều bệnh nền | Thêm nấc giữa "tuổi + 3 biến ô nhiễm" |

Kết quả của bậc thang:

| Mức ràng buộc | Số yếu tố bị cấm học ngược | Kém mô hình cây tốt nhất | Trong dung sai |
|---|---|---|---|
| Đơn điệu 10 yếu tố | 10 | 0,0035 | Không |
| Tuổi + 3 biến ô nhiễm | 4 | 0,0028 | Không |
| 3 biến ô nhiễm | 3 | 0,0000 | Có |

Mô hình được chọn là **LightGBM ràng buộc đơn điệu ở 3 biến ô nhiễm** (PM2.5, NO2, ngày không khí xấu). Nấc có
ràng buộc theo tuổi không được chọn vì nó mất 0,0028 AUC-PR, gần gấp ba dung sai; cái giá đó được đo ở mục 7.

Tinh chỉnh sâu đưa AUC-PR từ 0,1585 xuống 0,1584 nên bị từ chối; bộ tham số vòng đầu được giữ: 300 cây, tốc độ
học 0,022, 19 lá, tối thiểu 195 hồ sơ mỗi lá, lấy mẫu dòng 0,89, lấy mẫu cột 0,52, phạt L2 2,44.

## 5. So sánh mô hình

Cột 2025 chỉ để đối chiếu; việc chọn dựa hoàn toàn trên cột kiểm định chéo.

| Mô hình | Họ | AUC-PR (CV) | ROC-AUC (CV) | AUC-PR (2025) | ROC-AUC (2025) |
|---|---|---|---|---|---|
| Trung bình logit: LightGBM 3 biến ô nhiễm + FT-Transformer | kết hợp | 0,1594 ± 0,0073 | 0,8154 | 0,1669 | 0,8107 |
| Stacking 10 mô hình | kết hợp | 0,1592 ± 0,0071 | 0,8153 | 0,1667 | 0,8110 |
| **LightGBM đơn điệu 3 biến ô nhiễm (được chọn)** | cây | 0,1585 ± 0,0075 | 0,8148 | 0,1654 | 0,8101 |
| CatBoost | cây | 0,1582 ± 0,0076 | 0,8148 | 0,1649 | 0,8099 |
| LightGBM | cây | 0,1582 ± 0,0073 | 0,8147 | 0,1654 | 0,8102 |
| FT-Transformer | sâu | 0,1580 ± 0,0075 | 0,8143 | 0,1666 | 0,8097 |
| XGBoost | cây | 0,1578 ± 0,0066 | 0,8147 | 0,1655 | 0,8103 |
| LightGBM đơn điệu tuổi + 3 biến ô nhiễm | cây | 0,1557 ± 0,0077 | 0,8144 | 0,1630 | 0,8095 |
| MLP có embedding | sâu | 0,1555 ± 0,0079 | 0,8106 | 0,1635 | 0,8080 |
| HistGradientBoosting | cây | 0,1553 ± 0,0065 | 0,8125 | 0,1639 | 0,8096 |
| LightGBM đơn điệu 10 yếu tố | cây | 0,1550 ± 0,0078 | 0,8140 | 0,1615 | 0,8089 |
| Logistic Regression | tuyến tính | 0,1487 ± 0,0067 | 0,8099 | 0,1538 | 0,8041 |

Ba điều đọc được từ bảng:

- **Các mô hình mạnh nằm sát nhau.** Bảy mô hình đầu cách nhau chưa tới 0,002 AUC-PR, nhỏ hơn nhiều so với độ
  lệch giữa các fold (khoảng 0,007). Với 19 đặc trưng dạng bảng, kiến trúc không còn là chỗ để lấy thêm điểm.
- **Học sâu không hơn cây.** FT-Transformer ngang LightGBM; MLP kém hơn.
- **Kết hợp có hơn, nhưng không đủ.** Đối chứng mạnh nhất hơn mô hình được chọn 0,0004 AUC-PR trên dữ liệu 2025
  (khoảng tin cậy 95% từ −0,0002 đến 0,0011), dưới ngưỡng 0,005 đã ấn định. Mô hình cây được giữ.

## 6. Kết quả kiểm định ngoài (năm 2025)

| Thước đo | Giá trị (khoảng tin cậy 95%) |
|---|---|
| AUC-PR | 0,165 (0,159 đến 0,173), gấp 4,2 lần đoán ngẫu nhiên |
| ROC-AUC | 0,810 (0,805 đến 0,815) |
| Brier | 0,0351 (0,0350 đến 0,0353) |

**Hai ngưỡng.** Ngưỡng sàng lọc là 3,5%, ngưỡng nhóm Cao là 7,8%; cả hai chọn trên dữ liệu phát triển.

| Tại ngưỡng | Tìm được | Phải mời | Precision |
|---|---|---|---|
| Sàng lọc 3,5% | 80,1% số ca (5.125 trên 6.396) | 34,9% số người | 9,0% |
| Nhóm Cao 7,8% | 50,9% số ca | 14,5% số người | 13,8% |

Mục tiêu đặt ra trên dữ liệu phát triển là 80% và 50%; trên năm 2025 đạt 80,1% và 50,9%. Ngưỡng chuyển được
sang một năm chưa thấy mà không cần chỉnh.

**Ba nhóm.**

| Nhóm | Tỉ lệ người | Tỉ lệ từng đột quỵ quan sát được | Phần số ca rơi vào nhóm |
|---|---|---|---|
| Thấp | 65,1% | 1,2% | 19,9% |
| Cần lưu ý | 20,5% | 5,6% | 29,3% |
| Cao | 14,5% | 13,8% | 50,9% |

**Hiệu chuẩn.** Mô hình học trên phân bố thật nên xác suất không cần hiệu chuẩn thêm.

| | Dự đoán trung bình | Tỉ lệ quan sát | Quan sát / kỳ vọng | Hệ số góc | ECE |
|---|---|---|---|---|---|
| Kiểm định chéo 2019 đến 2023 | 3,71% | 3,66% | 0,989 | 1,038 | 0,0012 |
| Kiểm định ngoài 2025 | 3,86% | 3,93% | 1,020 | 1,016 | 0,0012 |

**Theo tuổi.** Dưới 60 tuổi: mời 10,2% số người, tìm được 812 trên 1.523 ca. Từ 60 tuổi: mời 65,5% số người, tìm
được 4.313 trên 4.873 ca. Ở nhóm lớn tuổi mô hình gần như mời đa số; giá trị của nó rõ nhất ở tuổi lao động.

## 7. Soi hướng tuổi

Mô hình được chọn không bị ràng buộc theo tuổi, nên phải đo xem điều đó tốn gì.
`evaluation.age_direction_audit` lấy 123.349 hồ sơ năm 2025 (những hồ sơ mà thêm 10 tuổi vẫn không quá 80), giữ
nguyên mọi mục khác, thêm 10 tuổi và chấm lại:

| Nhóm trước khi thêm tuổi | Số hồ sơ | Con số giảm | Tụt nhóm |
|---|---|---|---|
| Thấp | 98.284 | 23 | 0 |
| Cần lưu ý | 16.325 | 43 | 2 |
| Cao | 8.740 | 1.350 | 5 |
| **Tất cả** | **123.349** | **1.416 (1,1%)** | **7 (0,006%)** |

Mức giảm trung vị là 0,55 điểm phần trăm, lớn nhất 10,8. Nguyên nhân nằm ở dữ liệu: trong khảo sát, người trẻ
khai rất nhiều bệnh nền có tỉ lệ từng đột quỵ cao hơn người lớn tuổi khai như vậy (xem mục 8 của
`01_du_lieu_va_dac_trung.md`).

Hệ quả thực tế: **thứ tự giữa những người cùng ở nhóm Cao có thể không theo tuổi; việc ai thuộc nhóm nào gần như
không đổi** (7 trên 123.349 hồ sơ). Nấc có ràng buộc theo tuổi đưa số hồ sơ giảm về 0 nhưng mất 0,0028 AUC-PR
trên toàn bộ danh sách, nên theo luật nó không được chọn. Giới hạn này được ghi ở model card, ở trang Tiêu chí
và bằng chứng của ứng dụng, và hiện ngay trên biểu đồ "cùng hồ sơ ở các tuổi khác" khi đường có đoạn đi xuống.

## 8. Mô hình có hơn cách làm đơn giản không

Mỗi cách xếp hạng được mời đúng số người mà mô hình đưa vào diện sàng lọc, rồi đếm số ca tìm được trên năm 2025.

| Nhóm | Cách xếp hạng | ROC-AUC | Số người mời | Số ca tìm được |
|---|---|---|---|---|
| Tất cả người trưởng thành | Mô hình | 0,810 | 56.803 | 5.125 trên 6.396 (80,1%) |
| | Đếm số yếu tố nguy cơ | 0,781 | 56.803 | 4.792 (74,9%) |
| | Chỉ xếp theo tuổi | 0,718 | 56.803 | 4.120 (64,4%) |
| Tuổi lao động (18 đến 64) | Mô hình | 0,828 | 15.085 | 1.337 trên 2.186 (61,2%) |
| | Đếm số yếu tố nguy cơ | 0,797 | 15.085 | 1.198 (54,8%) |
| | Chỉ xếp theo tuổi | 0,708 | 15.085 | 695 (31,8%) |

Cùng số người được mời, mô hình tìm thêm 1.005 ca so với xếp theo tuổi trên toàn bộ người trưởng thành, và thêm
642 ca ở tuổi lao động, gần gấp đôi (1.337 so với 695). Đây là phép so sánh quan trọng nhất với một doanh
nghiệp, vì danh sách của họ phần lớn là người trong tuổi lao động.

## 9. Yếu tố môi trường đóng góp bao nhiêu

Ba câu hỏi, ba câu trả lời đo được:

1. **Thêm biến môi trường có xếp hạng tốt hơn không? Không phát hiện được.** Cùng thuật toán, cùng fold, chỉ
   khác có hay không có 5 biến môi trường: chênh AUC-PR trên năm 2025 là +0,0002 (khoảng tin cậy 95% từ −0,0025
   đến +0,0028). Lý do: mọi người trong một vùng nhận cùng một giá trị, nên biến môi trường không phân biệt được
   hai người sống cạnh nhau.
2. **Mối liên hệ có đứng vững sau khi hiệu chỉnh không? Có, với PM2.5.** Hồi quy logistic hiệu chỉnh tuổi, giới,
   BMI, mọi bệnh nền, lối sống, năm khảo sát, học vấn, chủng tộc và nhà ở, sai số chuẩn theo cụm vùng: mỗi
   khoảng tứ phân vị PM2.5 (1,3 µg/m³) ứng với OR 1,042 (1,015 đến 1,070), và tái lập trên năm 2025 với OR 1,070
   (1,024 đến 1,117). Ozone, NO2 và ngày không khí xấu có khoảng tin cậy chứa 1.
3. **Mô hình triển khai phản ứng thế nào?** Đổi PM2.5 từ phân vị 10 (6,2 µg/m³) lên phân vị 90 (9,0 µg/m³) trên
   mọi hồ sơ năm 2025 làm con số trung bình đi từ 3,73% lên 4,05% (nhân 1,085). Đổi cả ba biến ô nhiễm cùng lúc:
   3,70% lên 4,09% (nhân 1,104).

Kết luận được phép rút ra: biến môi trường được giữ để **mô tả bối cảnh và giải thích**, không phải vì chúng
nâng điểm xếp hạng. Dữ liệu là cắt ngang và phơi nhiễm đo ở cấp vùng, nên các OR mô tả mối liên hệ, không chứng
minh nhân quả.

## 10. Những biến cố ý không dùng

Mỗi tập biến bị loại vẫn được huấn luyện thử để biết mô hình bỏ lại bao nhiêu điểm.

| Thêm vào tập triển khai | Chênh AUC-PR năm 2025 (khoảng tin cậy 95%) | Vì sao không dùng |
|---|---|---|
| Hen, viêm khớp, ung thư | −0,0010 (−0,0031 đến +0,0011) | Không có cơ chế trực tiếp; biểu mẫu dài hơn mà không được gì |
| Thuốc huyết áp, thuốc mỡ máu | +0,0037 (+0,0020 đến +0,0051) | Sau đột quỵ gần như ai cũng được kê: biến mang thông tin của chính kết cục |
| Học vấn, chủng tộc, hôn nhân, nhà ở, việc làm | +0,0126 (+0,0085 đến +0,0166) | Chấm một người theo chủng tộc hay hoàn cảnh kinh tế là không công bằng |
| Sức khỏe tự đánh giá, khó đi lại | +0,0159 (+0,0123 đến +0,0193) | Là hậu quả của đột quỵ, không phải yếu tố có trước |

Hai tập cuối nâng điểm rõ rệt. Chúng vẫn bị loại: biến là hậu quả của đột quỵ thì vô dụng khi sàng lọc người
chưa đột quỵ, còn biến kinh tế xã hội biến điểm nguy cơ thành điểm hoàn cảnh. Mọi con số của mô hình triển khai
trong dự án đều được báo cáo không có các biến đó.

## 11. Giải thích

- Đóng góp của từng yếu tố tính bằng TreeSHAP can thiệp trong **không gian xác suất**, nên mức nền cộng tổng các
  đóng góp bằng đúng con số hiển thị. Kiểm thử giữ đẳng thức này.
- Các cột mã hoá one-hot được cộng gộp về đặc trưng gốc: người dùng thấy "Hút thuốc", không thấy tên cột.
- Mỗi đóng góp được đối chiếu với khuyến cáo y khoa (`guidelines.py`, nguồn ở `04_tai_lieu_tham_khao.md`) trước
  khi hiển thị. Yếu tố có hướng ngược khuyến cáo không được nêu là lý do.
- LIME và Anchor chạy làm đối chứng trong `reports/explanation_report.md`.

## 12. Giới hạn

- Nhãn là "đã từng được chẩn đoán đột quỵ" do tự khai, không phải "sẽ đột quỵ trong N năm tới". Mô hình xếp hạng
  mức độ giống với người đã từng đột quỵ; nó dùng để ưu tiên khám tầm soát, không dùng để chẩn đoán.
- Dữ liệu là người trưởng thành ở các vùng đô thị Hoa Kỳ. Dùng cho quần thể khác, chẳng hạn Việt Nam, cần kiểm
  định lại. Nồng độ bụi mịn ở nhiều thành phố châu Á nằm ngoài khoảng mô hình đã học; ứng dụng cảnh báo khi đó.
- Môi trường đo ở cấp vùng đô thị, trung bình ba năm trước khảo sát, không phải phơi nhiễm của từng người.
- Con số có thể không tăng theo tuổi ở hồ sơ nhiều bệnh nền nặng (mục 7).
- Precision tại ngưỡng sàng lọc là 9,0%: trong 100 người được mời, khoảng 9 người thật sự từng đột quỵ. Đây là
  công cụ thu hẹp danh sách, không phải công cụ khẳng định.

## 13. Chạy lại

| Lệnh | Kết quả |
|---|---|
| `python scripts/00_download_data.py` | Tải BRFSS và EPA AQS về `data/raw/` |
| `python scripts/01_build_dataset.py` | Ghép thành `data/processed/dataset.parquet` |
| `python scripts/02_eda.py` | `reports/eda_report.md` |
| `python scripts/03_imbalance.py` | `reports/imbalance_report.md` |
| `python scripts/04_train.py` | Mô hình, ngưỡng, `reports/model_card.md` |
| `python scripts/05_sensitivity.py` | `reports/sensitivity_report.md` |
| `python scripts/06_explain.py` | `reports/explanation_report.md` |
| `pytest tests -q` | 305 bài kiểm thử |

Kết quả từng mô hình được lưu đệm trong `models/cache/`, nên chạy lại `04_train.py` chỉ huấn luyện phần còn thiếu.
