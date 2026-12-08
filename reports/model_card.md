# Model card - Stroke Risk Explainer 2.0

*Sinh tự động ngày 2026-12-08 bởi `stroke_advisor.training`.*

## 1. Mô hình và dữ liệu

- Mô hình triển khai: **LightGBM ràng buộc đơn điệu (môi trường)** - mô hình cây có AUC-PR kiểm định chéo cao nhất, đồng thời bị cấm học ngược y văn ở 3 yếu tố; mức chặt hơn (LightGBM ràng buộc đơn điệu) kém 0,0035, mức chặt hơn (LightGBM ràng buộc đơn điệu (tuổi + môi trường)) kém 0,0028 nên vượt dung sai.
- Dữ liệu: CDC SMART BRFSS 2019-2025 (hồ sơ cá nhân) + EPA AQS 2016-2024 (môi trường).
- Phát triển: khảo sát 2019, 2021, 2023 - 647.463 người trưởng thành, 23.729 ca từng đột quỵ (3,7%), 145 vùng đô thị.
- Kiểm định ngoài: khảo sát 2025 - 162.637 người, 6.396 ca (3,9%), 97 vùng đô thị. Năm này không tham gia bất kỳ bước nào của việc huấn luyện, tinh chỉnh, chọn mô hình hay chọn ngưỡng.
- 19 đặc trưng: tuổi, giới tính, chỉ số khối cơ thể (bmi), tăng huyết áp, mỡ máu cao, đái tháo đường, từng nhồi máu cơ tim, bệnh mạch vành, bệnh thận mạn, bệnh phổi tắc nghẽn mạn tính, rối loạn trầm cảm, hút thuốc, uống rượu bia nhiều, vận động thể lực, bụi mịn pm2.5, ozone mặt đất, khí no2, ngày không khí xấu, nhiệt độ trung bình năm.

## 2. So sánh mô hình

Kiểm định chéo chia fold theo vùng đô thị (mỗi fold chấm trên các vùng mô hình chưa từng thấy). Cột 2025 chỉ để đối chiếu - việc chọn mô hình hoàn toàn dựa trên cột kiểm định chéo.

| Mô hình | Họ | AUC-PR (CV) | ROC-AUC (CV) | Brier (CV) | AUC-PR (2025) | ROC-AUC (2025) |
|---|---|---|---|---|---|---|
| Trung bình logit: LightGBM ràng buộc đơn điệu (môi trường) + FT-Transformer (PyTorch) | ensemble | 0,1594 ± 0,0073 | 0,8154 | 0,03291 | 0,1669 | 0,8107 |
| Stacking 10 mô hình | ensemble | 0,1592 ± 0,0071 | 0,8153 | 0,03292 | 0,1667 | 0,8110 |
| LightGBM ràng buộc đơn điệu (môi trường) **(được chọn)** | tree | 0,1585 ± 0,0075 | 0,8148 | 0,03292 | 0,1654 | 0,8101 |
| CatBoost | tree | 0,1582 ± 0,0076 | 0,8148 | 0,03292 | 0,1649 | 0,8099 |
| LightGBM | tree | 0,1582 ± 0,0073 | 0,8147 | 0,03292 | 0,1654 | 0,8102 |
| FT-Transformer (PyTorch) | deep | 0,1580 ± 0,0075 | 0,8143 | 0,03296 | 0,1666 | 0,8097 |
| XGBoost | tree | 0,1578 ± 0,0066 | 0,8147 | 0,03293 | 0,1655 | 0,8103 |
| LightGBM ràng buộc đơn điệu (tuổi + môi trường) | tree | 0,1557 ± 0,0077 | 0,8144 | 0,03296 | 0,1630 | 0,8095 |
| MLP + embedding (PyTorch) | deep | 0,1555 ± 0,0079 | 0,8106 | 0,03350 | 0,1635 | 0,8080 |
| HistGradientBoosting | tree | 0,1553 ± 0,0065 | 0,8125 | 0,03299 | 0,1639 | 0,8096 |
| LightGBM ràng buộc đơn điệu | tree | 0,1550 ± 0,0078 | 0,8140 | 0,03298 | 0,1615 | 0,8089 |
| Logistic Regression | linear | 0,1487 ± 0,0067 | 0,8099 | 0,03324 | 0,1538 | 0,8041 |

**Bậc thang ràng buộc đơn điệu.** Mô hình cây tốt nhất theo kiểm định chéo là LightGBM ràng buộc đơn điệu (môi trường). Mức ràng buộc chặt nhất còn nằm trong dung sai 0,001 AUC-PR được ưu tiên:

| Mức ràng buộc | Số yếu tố bị cấm học ngược | Kém mô hình cây tốt nhất (AUC-PR) | Trong dung sai |
|---|---|---|---|
| LightGBM ràng buộc đơn điệu | 10 | 0,0035 | Không |
| LightGBM ràng buộc đơn điệu (tuổi + môi trường) | 4 | 0,0028 | Không |
| LightGBM ràng buộc đơn điệu (môi trường) | 3 | 0,0000 | Có |

*Ghi chú về luật chọn:* Luật ban đầu chỉ có một mức ràng buộc (10 yếu tố). Sau khi kiểm định chéo cho thấy mức đó vượt dung sai, mức 'chỉ ràng buộc 3 biến ô nhiễm' được bổ sung - vì bản không ràng buộc có thể học ngược y văn đúng ở nhóm biến môi trường (tín hiệu yếu, đo ở cấp vùng). Khi soi kết quả trên hồ sơ mẫu, bản 3 biến đó cho con số giảm khi tuổi tăng ở hồ sơ có rất nhiều bệnh nền (dữ liệu khảo sát có những người trẻ trả lời 'có' cho mọi câu hỏi), nên mức 'tuổi + 3 biến ô nhiễm' được bổ sung vào giữa. Dung sai 0,001 giữ nguyên qua cả hai lần sửa; quyết định chỉ dựa trên kết quả kiểm định chéo của dữ liệu phát triển, kết quả năm 2025 không tham gia.

**Tinh chỉnh sâu.** Sau khi chọn, riêng LightGBM ràng buộc đơn điệu (môi trường) được tinh chỉnh thêm 24 phép thử Optuna (khởi động từ bộ tham số tốt nhất vòng đầu, cùng các fold theo vùng). AUC-PR kiểm định chéo 0,1585 -> 0,1584: không cải thiện nên giữ bộ tham số vòng đầu.

**Soi hướng tuổi.** Lấy 123.349 hồ sơ năm 2025 (những hồ sơ mà thêm 10 tuổi vẫn không quá 80), giữ nguyên mọi mục khác và thêm 10 tuổi: **1.416 hồ sơ (1,1%)** có con số giảm, trong đó 1.350 hồ sơ thuộc nhóm Cao; **7 hồ sơ (0,006%)** tụt xuống nhóm thấp hơn. Mức giảm trung vị 0,55 điểm phần trăm, lớn nhất 10,8 điểm phần trăm.

Con số giảm khi tuổi tăng xuất hiện ở hồ sơ có nhiều bệnh nền nặng: trong dữ liệu khảo sát, người trẻ khai rất nhiều bệnh nền có tỉ lệ từng đột quỵ cao hơn người lớn tuổi khai như vậy. Mức ràng buộc theo tuổi đã được thử trong bậc thang ở trên. Hệ quả thực tế: thứ tự giữa những người cùng ở nhóm Cao có thể không theo tuổi; việc ai thuộc nhóm nào gần như không đổi.

Đối chứng mạnh nhất ngoài họ cây là **Trung bình logit: LightGBM ràng buộc đơn điệu (môi trường) + FT-Transformer (PyTorch)**: chênh AUC-PR so với mô hình được chọn 0,0004 (khoảng tin cậy 95%: -0,0002 đến 0,0011). Chưa đạt ngưỡng 0,005 đã ấn định trước, nên độ phức tạp thêm vào không đáng đổi lấy việc mất lời giải thích TreeSHAP chính xác.

## 3. Kết quả kiểm định ngoài (năm 2025)

| Thước đo | Giá trị (khoảng tin cậy 95%) |
|---|---|
| AUC-PR | 0,165 (0,159–0,173) - gấp 4,2 lần đoán ngẫu nhiên |
| ROC-AUC | 0,810 (0,805–0,815) |
| Brier | 0,0351 (0,0350–0,0353) |

Tại ngưỡng sàng lọc **3,5%** (chọn trên dữ liệu phát triển để bắt 80% số ca): bắt được **80,1%** số ca (5.125/6.396), cần mời 34,9% số người, precision 9,0%, specificity 66,9%.
Tại ngưỡng nhóm cao **7,8%**: 14,5% số người chứa 50,9% số ca, precision 13,8%.

| Nhóm nguy cơ | Tỉ lệ người | Tỉ lệ đột quỵ quan sát | Phần số ca rơi vào nhóm |
|---|---|---|---|
| Thấp | 65,1% | 1,2% | 19,9% |
| Cần lưu ý | 20,5% | 5,6% | 29,3% |
| Cao | 14,5% | 13,8% | 50,9% |

Ưu tiên theo mô hình: 10% người nguy cơ cao nhất chứa 40,9% số ca (lift 4,1×); 20% chứa 61,5%; 30% chứa 75,3%.

## 4. Hiệu chuẩn xác suất

| | Dự đoán trung bình | Tỉ lệ quan sát | Quan sát/Kỳ vọng | Hệ số góc | ECE |
|---|---|---|---|---|---|
| Kiểm định chéo 2019-2023 | 3,71% | 3,66% | 0,989 | 1,038 | 0,0012 |
| Kiểm định ngoài 2025 | 3,86% | 3,93% | 1,020 | 1,016 | 0,0012 |

Mô hình học trên phân bố thật (không lấy mẫu lại, không trọng số lớp) nên xác suất không cần hiệu chuẩn thêm.

## 5. Giới hạn cần biết

- Nhãn là *đã từng được chẩn đoán đột quỵ* (tự khai), không phải *sẽ đột quỵ trong N năm tới*: mô hình xếp hạng mức độ giống với người đã từng đột quỵ, dùng để ưu tiên khám tầm soát, không dùng để chẩn đoán.
- Dữ liệu là người trưởng thành sống ở các vùng đô thị Hoa Kỳ. Dùng cho quần thể khác (ví dụ Việt Nam) cần kiểm định lại; nồng độ bụi mịn ở nhiều thành phố châu Á nằm ngoài khoảng mô hình đã thấy và ứng dụng sẽ cảnh báo.
- Yếu tố môi trường đo ở cấp vùng đô thị (trung bình 3 năm trước khảo sát), không phải phơi nhiễm cá nhân.
- Mô hình không dùng thu nhập, học vấn, chủng tộc, thuốc đang dùng hay các biến là *hậu quả* của đột quỵ (sức khỏe tự đánh giá, khó đi lại, tình trạng việc làm) - xem phân tích độ nhạy trong `reports/sensitivity_report.md`.
