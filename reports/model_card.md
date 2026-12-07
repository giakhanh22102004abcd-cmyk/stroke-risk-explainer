# Thẻ mô hình (Model Card) - Stroke Risk Explainer

> File này được sinh tự động bởi `scripts/03_train.py` từ kết quả huấn luyện thật. Đừng sửa tay; hãy chạy lại script.

## 1. Tổng quan

- **Mô hình:** LightGBM (siêu tham số tinh chỉnh bằng Optuna)
- **Ngày huấn luyện:** 2026-12-04 · phiên bản mã nguồn 1.0.0 · scikit-learn 1.5.0
- **Xử lý mất cân bằng:** Giữ nguyên phân bố (xem `reports/imbalance_report.md`)
- **Đầu vào:** 10 đặc trưng - `gender`, `age`, `hypertension`, `heart_disease`, `ever_married`, `work_type`, `Residence_type`, `avg_glucose_level`, `bmi`, `smoking_status`
- **Đầu ra:** xác suất đột quỵ (0-1), nhóm nguy cơ và đóng góp của từng yếu tố.

## 2. Mục đích sử dụng

- **Dùng cho:** minh hoạ học thuật về học máy có giải thích; hỗ trợ trao đổi về các yếu tố nguy cơ.
- **Không dùng cho:** chẩn đoán, quyết định điều trị, hay thay thế đánh giá của nhân viên y tế. Mô hình chưa được thẩm định lâm sàng trên bất kỳ quần thể nào.

## 3. Dữ liệu

- Nguồn: Stroke Prediction Dataset (Kaggle, fedesoriano) - dữ liệu cắt ngang, không rõ nơi thu thập, thời điểm và định nghĩa chính xác của nhãn.
- Tập huấn luyện: 4.087 hồ sơ (199 ca đột quỵ, 4,87%); tập kiểm thử: 1.022 hồ sơ (50 ca). Chia phân tầng 80/20, seed 42.
- Làm sạch: bỏ cột `id`, bỏ 1 hồ sơ `gender = Other`; BMI thiếu được điền trung vị bên trong pipeline.

## 4. So sánh mô hình

Kiểm định chéo phân tầng 5 fold × 3 lần trên tập huấn luyện. Thước đo chính là AUC-PR; mô hình cuối là mô hình họ cây có AUC-PR kiểm định chéo cao nhất.

| Mô hình | AUC-PR (CV) | ROC-AUC (CV) | Brier (CV) | AUC-PR (test) | ROC-AUC (test) | Recall (test) | Precision (test) |
|---|---|---|---|---|---|---|---|
| **LightGBM** | 0,211 ± 0,045 | 0,846 | 0,0433 | 0,229 | 0,833 | 80% | 14% |
| XGBoost | 0,211 ± 0,032 | 0,847 | 0,0423 | 0,218 | 0,825 | 80% | 14% |
| Gradient Boosting | 0,199 ± 0,030 | 0,839 | 0,0431 | 0,189 | 0,816 | 82% | 14% |
| AdaBoost | 0,191 ± 0,041 | 0,838 | 0,1119 | 0,225 | 0,835 | 84% | 12% |
| Logistic Regression *(tham chiếu)* | 0,187 ± 0,040 | 0,838 | 0,0431 | 0,274 | 0,839 | 82% | 13% |
| Random Forest | 0,185 ± 0,036 | 0,840 | 0,0425 | 0,239 | 0,833 | 82% | 14% |
| Decision Tree | 0,146 ± 0,032 | 0,783 | 0,0454 | 0,166 | 0,789 | 66% | 9% |

Recall và precision trên tập kiểm thử được tính tại ngưỡng riêng của từng mô hình, chọn sao cho recall ngoài mẫu trên tập huấn luyện đạt 80%.

![So sánh mô hình](figures/07_model_comparison.png)

**Lưu ý trung thực.** Trên tập kiểm thử, Random Forest, Logistic Regression đạt AUC-PR cao hơn mô hình được chọn. Chênh lệch này nằm gọn trong khoảng tin cậy (xem mục 5) vì tập kiểm thử chỉ có 50 ca dương tính. Mô hình cuối vẫn được chọn theo kiểm định chéo như đã định trước: chọn lại theo tập kiểm thử sẽ biến nó thành dữ liệu huấn luyện và làm mất giá trị đánh giá khách quan. Kết luận thực tế: với bộ dữ liệu này các mô hình mạnh gần như tương đương nhau.

## 5. Chất lượng của mô hình cuối trên tập kiểm thử

| Thước đo | Giá trị (khoảng tin cậy 95% bootstrap) |
|---|---|
| AUC-PR | 0,229 (0,167-0,344) - mức đoán ngẫu nhiên là 0,049 |
| ROC-AUC | 0,833 (0,769-0,885) |
| Brier score | 0,0431 (0,0422-0,0442) |
| Nguy cơ dự đoán trung bình | 4,8% (tỉ lệ thật trên tập kiểm thử 4,9%) |

Tại **ngưỡng sàng lọc 5,6%**: phát hiện 40/50 ca đột quỵ (recall 80%), precision 14%, specificity 75%; 27% số người bị gắn cờ. Nói cách khác, cứ mỗi ca phát hiện đúng có khoảng 6 báo động giả - chấp nhận được cho sàng lọc ban đầu, không chấp nhận được cho chẩn đoán.

Theo tuổi, cùng ngưỡng: dưới 60 tuổi phát hiện 2/12 ca (gắn cờ 10% số người); từ 60 tuổi phát hiện 38/38 ca (gắn cờ 76%). Mô hình bỏ sót phần lớn ca ở người dưới 60 tuổi, nên nhóm Thấp ở tuổi này không có nghĩa là an toàn.

![Đường Precision-Recall](figures/08_pr_curves.png)

## 6. Nhóm nguy cơ hiển thị trong ứng dụng

Hai ngưỡng được chọn trên dự đoán ngoài mẫu của tập huấn luyện: 5,6% (recall 80%) và 8,8% (recall 50%). Tần suất thật trong từng nhóm trên tập kiểm thử:

| Nhóm | Khoảng nguy cơ dự đoán | Tỉ lệ người | Số ca đột quỵ | Tần suất đột quỵ thật | Tỉ lệ ca đột quỵ rơi vào nhóm |
|---|---|---|---|---|---|
| Thấp | < 5,6% | 73% | 10/741 | 1,3% | 20% |
| Cần lưu ý | 5,6% - 8,8% | 14% | 11/140 | 7,9% | 22% |
| Cao | ≥ 8,8% | 14% | 29/141 | 20,6% | 58% |

## 7. Giải thích

- Phương pháp chính: TreeSHAP can thiệp trong không gian xác suất; tổng đóng góp cộng mức nền bằng đúng nguy cơ hiển thị.
- Đối chứng: LIME và Anchor (tính theo yêu cầu trong ứng dụng).
- Chi tiết: `reports/explanation_report.md`.

## 8. Hạn chế và lưu ý đạo đức

- **Ít ca dương tính.** Tập kiểm thử chỉ có 50 ca đột quỵ nên khoảng tin cậy rộng; khác biệt nhỏ giữa các mô hình không có ý nghĩa thống kê.
- **AUC-PR thấp về tuyệt đối.** Mười đặc trưng nhân khẩu học và lối sống không đủ để dự đoán chính xác đột quỵ ở từng cá nhân; mô hình chủ yếu xếp hạng theo tuổi và bệnh nền.
- **Biến gián tiếp.** `ever_married` và `work_type` chủ yếu mã hoá độ tuổi; ứng dụng gắn nhãn "biến gián tiếp" cho các yếu tố này thay vì trình bày như yếu tố y khoa.
- **BMI thiếu không ngẫu nhiên.** Trong dữ liệu gốc, hồ sơ thiếu BMI có tỉ lệ đột quỵ cao hơn hẳn; mô hình cố ý không dùng tín hiệu này vì nó phản ánh cách thu thập dữ liệu.
- **Tương quan, không phải nhân quả.** Mô phỏng "what-if" cho biết mô hình dự đoán gì cho một hồ sơ khác, không chứng minh thay đổi lối sống sẽ giảm nguy cơ đúng bấy nhiêu.
- **Không rõ khả năng khái quát.** Chưa có kiểm định ngoài (external validation); nguy cơ tuyệt đối có thể sai lệch ở quần thể khác (ví dụ người Việt Nam). Chưa đánh giá công bằng giữa các nhóm.
- **Phạm vi dữ liệu.** Tuổi trong dữ liệu chỉ đến 82; ứng dụng cảnh báo khi giá trị nhập nằm ngoài khoảng đã huấn luyện.

Báo cáo theo tinh thần TRIPOD+AI (BMJ 2024) cho mô hình dự đoán lâm sàng dùng học máy.
