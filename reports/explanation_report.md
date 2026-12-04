# Báo cáo Giai đoạn 2 - Giải thích mô hình

> File này được sinh tự động bởi `scripts/04_explain.py`. Đừng sửa tay; hãy chạy lại script.

## 1. Phương pháp

- Mô hình được giải thích: **LightGBM**.
- Phương pháp chính: **TreeSHAP (can thiệp, không gian xác suất)**, quần thể nền gồm 300 hồ sơ lấy ngẫu nhiên từ tập huấn luyện.
- Đơn vị: điểm phần trăm nguy cơ. Với mọi hồ sơ, `mức nền + tổng đóng góp = nguy cơ dự đoán`; sai lệch lớn nhất đo được trên 1022 hồ sơ kiểm thử là 0,0000 điểm %.
- Các cột one-hot được cộng gộp về đặc trưng gốc trước khi báo cáo.

## 2. Tầm quan trọng toàn cục

| Hạng | Yếu tố | Trung bình \|đóng góp\| (điểm %) | Tỉ trọng |
|---|---|---|---|
| 1 | Tuổi | 1,68 | 50% |
| 2 | Đường huyết trung bình | 0,61 | 18% |
| 3 | Chỉ số khối cơ thể (BMI) | 0,36 | 11% |
| 4 | Tình trạng hôn nhân *(biến gián tiếp)* | 0,28 | 8% |
| 5 | Tăng huyết áp | 0,26 | 8% |
| 6 | Hút thuốc | 0,09 | 3% |
| 7 | Loại công việc *(biến gián tiếp)* | 0,04 | 1% |
| 8 | Bệnh tim | 0,03 | 1% |
| 9 | Nơi cư trú *(biến gián tiếp)* | 0,01 | 0% |
| 10 | Giới tính | 0,00 | 0% |

![Tầm quan trọng SHAP](figures/13_shap_importance.png)

**Nhận xét.** Tuổi chiếm 50% tổng tác động - mô hình chủ yếu là một hàm của tuổi, phù hợp với EDA (tỉ lệ đột quỵ tăng dốc sau 50 tuổi). Các biến gián tiếp (hôn nhân, công việc, nơi cư trú) chiếm tổng cộng 10% và được gắn nhãn riêng trong ứng dụng.

## 3. Mô hình phản ứng thế nào theo giá trị

![Phụ thuộc SHAP](figures/14_shap_dependence.png)

Mỗi chấm là một hồ sơ kiểm thử. Chấm nằm trên đường 0 nghĩa là giá trị đó đẩy nguy cơ lên so với mức trung bình của nhóm tham chiếu.

## 4. Đối chiếu với khuyến cáo y khoa

Với mỗi hồ sơ kiểm thử, hướng đóng góp của từng yếu tố được so với hướng mà y văn kỳ vọng (định nghĩa trong `src/stroke_advisor/guidelines.py`).

| Yếu tố | Phù hợp | Trái khuyến cáo | Không có kỳ vọng rõ | Không đáng kể | Nguồn |
|---|---|---|---|---|---|
| Giới tính | 0% | 0% | 0% | 100% | CDC - Risk Factors for Stroke |
| Tuổi | 85% | 0% | 6% | 9% | CDC - Risk Factors for Stroke |
| Tăng huyết áp | 15% | 0% | 0% | 85% | AHA/ASA 2024 Primary Prevention of Stroke |
| Bệnh tim | 4% | 0% | 0% | 96% | CDC - Risk Factors for Stroke |
| Tình trạng hôn nhân | - | - | *biến gián tiếp* (57%) | 43% | Phân tích dữ liệu của dự án (EDA) |
| Loại công việc | - | - | *biến gián tiếp* (1%) | 99% | Phân tích dữ liệu của dự án (EDA) |
| Nơi cư trú | - | - | *biến gián tiếp* (0%) | 100% | Phân tích dữ liệu của dự án (EDA) |
| Đường huyết trung bình | 65% | 6% | 13% | 17% | CDC - Risk Factors for Stroke; ADA Standards of Care |
| Chỉ số khối cơ thể (BMI) | 24% | 18% | 27% | 31% | WHO - phân loại BMI; AHA/ASA 2024 |
| Hút thuốc | 6% | 0% | 8% | 86% | AHA/ASA 2024 Primary Prevention of Stroke |

Cách đọc: tỉ lệ "trái khuyến cáo" cao ở một yếu tố là dấu hiệu mô hình học từ đặc thù của bộ dữ liệu (hoặc từ tương tác với yếu tố khác) chứ không phải từ quan hệ y khoa trực tiếp; ứng dụng hiển thị nhãn này cho từng dự đoán để người dùng không hiểu nhầm.

## 5. Ví dụ cục bộ và đối chứng SHAP - LIME - Anchor

### Nữ 35 tuổi, không bệnh nền

Nguy cơ ước tính **2,6%** (mức nền 4,6%).

- **SHAP (3 yếu tố mạnh nhất):** Tuổi = 35 tuổi (−1,3 điểm %); Đường huyết trung bình = 85,0 mg/dL (−0,3 điểm %); Chỉ số khối cơ thể (BMI) = 22,5 kg/m² (−0,3 điểm %).
- **LIME (3 điều kiện mạnh nhất):** 22.75 < Tuổi <= 43.00 (-0.018); Tăng huyết áp=Không (-0.014); Tình trạng hôn nhân=Đã từng kết hôn (+0.006).
- **Anchor:** NẾU Tuổi <= 43.00 THÌ mô hình xếp "Dưới ngưỡng sàng lọc" (độ chính xác 100%, độ phủ 51%).

### Nam 58 tuổi, tăng huyết áp, đang hút thuốc

Nguy cơ ước tính **7,3%** (mức nền 4,6%).

- **SHAP (3 yếu tố mạnh nhất):** Tuổi = 58 tuổi (+1,8 điểm %); Tăng huyết áp = Có (+1,1 điểm %); Đường huyết trung bình = 140,0 mg/dL (−0,3 điểm %).
- **LIME (3 điều kiện mạnh nhất):** Tăng huyết áp=Có (+0.017); Đường huyết trung bình > 112.38 (+0.011); Bệnh tim=Không (-0.006).
- **Anchor:** NẾU Tuổi > 43.00 VÀ Tăng huyết áp = Có VÀ Loại công việc = Tự kinh doanh VÀ Đường huyết trung bình > 112.38 VÀ Chỉ số khối cơ thể (BMI) > 28.00 VÀ Giới tính = Nam THÌ mô hình xếp "Từ ngưỡng sàng lọc trở lên" (độ chính xác 95%, độ phủ 0%).

### Nam 76 tuổi, bệnh tim, đường huyết cao

Nguy cơ ước tính **15,3%** (mức nền 4,6%).

- **SHAP (3 yếu tố mạnh nhất):** Tuổi = 76 tuổi (+6,2 điểm %); Đường huyết trung bình = 228,0 mg/dL (+2,2 điểm %); Tăng huyết áp = Có (+1,1 điểm %).
- **LIME (3 điều kiện mạnh nhất):** Tuổi > 59.00 (+0.036); Tăng huyết áp=Có (+0.018); Đường huyết trung bình > 112.38 (+0.012).
- **Anchor:** NẾU Tuổi > 59.00 VÀ Tăng huyết áp = Có THÌ mô hình xếp "Từ ngưỡng sàng lọc trở lên" (độ chính xác 92%, độ phủ 4%).

![Ví dụ giải thích cục bộ](figures/15_local_explanation.png)

## 6. Giới hạn của lời giải thích

- SHAP giải thích **mô hình**, không giải thích **cơ thể người**: đóng góp lớn không có nghĩa là nguyên nhân gây bệnh.
- SHAP can thiệp giả định các yếu tố độc lập khi thay thế giá trị; với các biến tương quan mạnh (tuổi - hôn nhân - công việc) tác động có thể được chia sẻ giữa chúng.
- LIME và Anchor phụ thuộc vào lấy mẫu ngẫu nhiên; kết quả dao động nhẹ giữa các lần chạy và chỉ dùng để đối chứng.
