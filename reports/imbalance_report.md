# Báo cáo Giai đoạn 0 - Xử lý mất cân bằng lớp

> File này được sinh tự động bởi `scripts/02_imbalance.py`. Đừng sửa tay; hãy chạy lại script.

## 1. Bối cảnh

Tỉ lệ đột quỵ trong tập huấn luyện là **4,87%**. Với mức mất cân bằng này, accuracy không có ý nghĩa; các chiến lược được so sánh bằng AUC-PR (chất lượng xếp hạng trên lớp hiếm) và Brier score (độ chính xác của xác suất).

## 2. Thiết kế so sánh

- Bộ học tham chiếu: **LightGBM** với tham số cố định, đã điều chuẩn.
- Kiểm định chéo phân tầng 5 fold, lặp lại 3 lần (tổng 15 fold), chỉ trên tập huấn luyện.
- Bước lấy mẫu lại nằm trong pipeline nên chỉ áp dụng cho phần huấn luyện của mỗi fold.

## 3. Kết quả

| Chiến lược | AUC-PR | ROC-AUC | Brier | Nguy cơ dự đoán TB | Recall @0,5 | Precision @0,5 | Precision @Recall 80% |
|---|---|---|---|---|---|---|---|
| **Giữ nguyên phân bố** | 0,190 ± 0,023 | 0,836 | 0,0436 | 4,7% | 1,0% | 22,2% | 13,1% |
| Trọng số lớp (cân bằng) | 0,194 ± 0,037 | 0,830 | 0,1198 | 22,3% | 64,3% | 15,7% | 13,0% |
| SMOTE | 0,155 ± 0,024 | 0,807 | 0,0689 | 13,9% | 21,6% | 17,4% | 11,7% |
| ADASYN | 0,156 ± 0,027 | 0,806 | 0,0692 | 14,1% | 21,6% | 18,1% | 11,6% |
| Giảm mẫu lớp đa số | 0,182 ± 0,033 | 0,826 | 0,1887 | 32,2% | 83,4% | 12,4% | 13,4% |

![So sánh chiến lược](figures/06_imbalance_strategies.png)

## 4. Quyết định

- Chiến lược có AUC-PR cao nhất: Trọng số lớp (cân bằng).
- Các chiến lược nằm trong 1 sai số chuẩn (AUC-PR ≥ 0,184): Giữ nguyên phân bố, Trọng số lớp (cân bằng).
- Trong nhóm đó, Brier thấp nhất thuộc về **Giữ nguyên phân bố** (0,0436).

**Chiến lược được chọn cho Giai đoạn 1: Giữ nguyên phân bố.**

## 5. Diễn giải

- **Xếp hạng:** AUC-PR của các chiến lược nằm trong khoảng 0,155-0,194. Khoảng cách giữa chiến lược tốt nhất và "Giữ nguyên phân bố" nhỏ hơn 1 sai số chuẩn, tức là lấy mẫu lại hay đặt trọng số **không giúp mô hình phân biệt tốt hơn** một cách đáng tin.
- **Xác suất:** nguy cơ dự đoán trung bình của "Giữ nguyên phân bố" là 4,7% (tỉ lệ thật 4,9%), trong khi các chiến lược còn lại đẩy con số này lên 13,9%-32,2%. Mô hình khi đó vẫn xếp hạng được, nhưng con số phần trăm hiển thị cho người dùng sẽ bị **thổi phồng nhiều lần**.
- Recall thấp tại ngưỡng 0,5 của chiến lược giữ nguyên phân bố không phải là điểm yếu của mô hình mà là hệ quả của việc dùng sai ngưỡng. Dự án xử lý nhu cầu "bắt nhiều ca" bằng cách **chọn ngưỡng theo recall mục tiêu 80%** trên dự đoán ngoài mẫu (Giai đoạn 1), thay vì bóp méo dữ liệu huấn luyện.
- Hạn chế của phép so sánh: SMOTE/ADASYN nội suy trên các cột one-hot nên tạo ra giá trị phân loại "lai"; SMOTENC có thể công bằng hơn với biến phân loại. Sai số chuẩn tính trên các fold lặp lại (không độc lập hoàn toàn) nên chỉ là ước lượng gần đúng.
