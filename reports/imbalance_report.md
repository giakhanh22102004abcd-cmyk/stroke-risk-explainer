# Báo cáo Giai đoạn 0 - Xử lý mất cân bằng lớp

*Tệp này do `scripts/03_imbalance.py` sinh ra; mọi con số lấy từ `reports/tables/imbalance_strategies.csv` và `reports/tables/imbalance_decision.json`.*

## 1. Câu hỏi

Trong mẫu so sánh, **3,60%** hồ sơ có nhãn dương (đã từng được bác sĩ cho biết bị đột quỵ), tức khoảng 1 trên 28 hồ sơ. Với mức mất cân bằng này accuracy không có ý nghĩa. Câu hỏi của bước này: nên huấn luyện trên phân bố gốc, đặt trọng số lớp, hay lấy mẫu lại?

## 2. Thiết kế so sánh

- **Dữ liệu:** mẫu con ngẫu nhiên cố định 200.000 hồ sơ (hạt giống 42) rút từ 647.463 hồ sơ phát triển (2019, 2021, 2023): 7.197 ca từng đột quỵ, 145 vùng đô thị. Dùng mẫu con vì phép so sánh phải huấn luyện lại 4 chiến lược × 5 fold và SMOTE phải tìm láng giềng gần nhất cho mọi ca dương tính; kết luận vì thế là kết luận *trên mẫu con này*, không phải trên toàn bộ dữ liệu. Khảo sát năm 2025 (kiểm định ngoài) không tham gia.
- **Bộ học tham chiếu:** LightGBM với tham số mặc định cố định, giống nhau cho mọi chiến lược (không tinh chỉnh riêng cho chiến lược nào).
- **Kiểm định chéo:** 5 fold phân tầng theo nhãn và *chia theo vùng đô thị* - mỗi vùng nằm trọn trong một fold, nên mỗi fold chấm điểm trên những vùng mô hình chưa thấy. Mọi chiến lược dùng đúng cùng các fold.
- **Không rò rỉ:** bước lấy mẫu lại nằm trong pipeline nên chỉ tác động lên phần huấn luyện của mỗi fold; phần kiểm định luôn giữ phân bố gốc. Trọng số lớp được thực hiện bằng trọng số mẫu "balanced".
- **Thước đo:** AUC-PR (thước đo chính), ROC-AUC và Brier tính trên từng fold rồi lấy trung bình ± độ lệch chuẩn giữa các fold. Hiệu chuẩn tính trên dự đoán ngoài mẫu gộp lại: tỉ số quan sát/kỳ vọng (O/E, 1 = đúng về tổng thể), hệ số góc hiệu chuẩn (1 = đúng) và sai lệch hiệu chuẩn kỳ vọng (ECE, 0 = đúng).

## 3. Luật quyết định (ấn định trước khi xem số)

1. Ứng viên là chiến lược có AUC-PR trung bình qua các fold cao nhất.
2. Nếu ứng viên không hơn "Giữ nguyên phân bố" quá **một độ lệch chuẩn giữa các fold** (của AUC-PR ứng viên) thì chọn "Giữ nguyên phân bố": chênh lệch cỡ đó không phân biệt được với dao động giữa các vùng, còn phân bố gốc giữ cho xác suất đúng thang đo. Mất cân bằng khi đó được xử lý bằng cách chọn ngưỡng.
3. Ngược lại chọn ứng viên, kèm điều kiện phải hiệu chuẩn lại xác suất trước khi hiển thị.

Luật này nằm trong mã (`imbalance.choose_strategy`), không được chỉnh sau khi có kết quả.

## 4. Kết quả

| Chiến lược | AUC-PR (TB ± ĐLC fold) | ROC-AUC | Brier | Nguy cơ dự đoán TB | O/E | Hệ số góc | ECE | Precision tại recall 80% |
|---|---|---|---|---|---|---|---|---|
| **Giữ nguyên phân bố** | 0,1453 ± 0,0088 | 0,8089 ± 0,0040 | 0,0328 ± 0,0017 | 3,6% | 1,01 | 0,93 | 0,0028 | 8,4% |
| Trọng số lớp (cân bằng) | 0,1452 ± 0,0090 | 0,8066 ± 0,0037 | 0,1576 ± 0,0104 | 31,4% | 0,11 | 0,87 | 0,2779 | 8,2% |
| SMOTE | 0,0644 ± 0,0077 | 0,6787 ± 0,0206 | 0,1169 ± 0,0148 | 23,4% | 0,15 | 0,35 | 0,1977 | 5,2% |
| Giảm mẫu lớp đa số | 0,1341 ± 0,0122 | 0,8019 ± 0,0042 | 0,1907 ± 0,0117 | 36,1% | 0,10 | 0,83 | 0,3255 | 8,0% |

Tỉ lệ thật trong mẫu: 3,60%. In đậm: chiến lược được luật chọn.

![So sánh chiến lược](figures/06_imbalance_strategies.png)

## 5. Quyết định

- Ứng viên (AUC-PR trung bình cao nhất): **Giữ nguyên phân bố**, 0,1453.
- Ứng viên chính là "Giữ nguyên phân bố": không chiến lược nào xếp hạng tốt hơn phân bố gốc trên các fold này, nên không cần xét đến dung sai.

**Chiến lược được chọn theo luật: Giữ nguyên phân bố.**

Giai đoạn 1 (`training.py`) huấn luyện mọi mô hình với "Giữ nguyên phân bố". Kết quả trên **khớp** với lựa chọn đó.

## 6. Diễn giải

- **Xếp hạng:** AUC-PR trung bình của bốn chiến lược nằm trong khoảng 0,0644-0,1453 (chênh nhau 0,0809), trong khi độ lệch chuẩn giữa các fold của từng chiến lược là 0,0077-0,0122. Lấy mẫu lại hay đặt trọng số không giúp mô hình phân biệt tốt hơn một cách đáng tin trên các fold này.
- **Xác suất:** với "Giữ nguyên phân bố", nguy cơ dự đoán trung bình là 3,57% so với tỉ lệ thật 3,60% (O/E 1,01, hệ số góc 0,93). Ba chiến lược còn lại cho nguy cơ dự đoán trung bình 23,4%-36,1% (O/E 0,10-0,15): chúng thay đổi tỉ lệ lớp mà mô hình nhìn thấy, nên con số phần trăm không còn là ước lượng của tỉ lệ thật và không thể hiển thị cho người dùng nếu chưa hiệu chuẩn lại.
- **Ngưỡng:** tại ngưỡng mặc định 0,5, "Giữ nguyên phân bố" chỉ bắt được 0,1% số ca (đánh dấu 0,01% số hồ sơ). Đó là hệ quả của việc dùng sai ngưỡng, không phải điểm yếu của mô hình: khi cùng yêu cầu recall 80%, precision của bốn chiến lược là 8,4% (Giữ nguyên phân bố), 8,2% (Trọng số lớp (cân bằng)), 5,2% (SMOTE), 8,0% (Giảm mẫu lớp đa số). Dự án vì vậy chọn ngưỡng theo recall mục tiêu 80% trên dự đoán ngoài mẫu (Giai đoạn 1) thay vì thay đổi dữ liệu huấn luyện.

## 7. Giới hạn

- Kết quả tính trên một mẫu con và một hạt giống; chỉ một bộ học (LightGBM mặc định) được dùng làm tham chiếu - mô hình tuyến tính hay mạng nơ-ron có thể phản ứng khác với trọng số lớp.
- Độ lệch chuẩn tính trên 5 fold là ước lượng thô của độ bất định; luật quyết định vì thế cố ý thận trọng (mặc định giữ phân bố gốc).
- SMOTE nội suy trên các cột đã mã hoá nên tạo ra giá trị "lai" ở biến nhị phân và one-hot (ví dụ 0,4 "tăng huyết áp"); một biến thể dành cho biến phân loại (SMOTENC) có thể cho kết quả khác.
- Nhãn là câu trả lời tự khai *đã từng* bị đột quỵ trong một khảo sát cắt ngang của người trưởng thành Hoa Kỳ: phép so sánh này chỉ nói về khả năng nhận diện nhãn đó, không nói về nguy cơ mắc mới hay quan hệ nhân quả.
