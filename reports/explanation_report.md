# Báo cáo Giai đoạn 2 - Giải thích mô hình

*Tệp này do `scripts/06_explain.py` sinh ra; mọi con số được tính lại từ mô hình đã lưu (`models/prediction_engine.joblib`) trên một mẫu của tập kiểm định ngoài.*

Cách đọc toàn bộ báo cáo: SHAP cho biết mô hình **dựa vào** yếu tố nào khi tính điểm, không cho biết yếu tố nào **gây ra** đột quỵ. Nhãn huấn luyện là câu trả lời tự khai *đã từng được bác sĩ cho biết bị đột quỵ* (tỉ lệ hiện mắc trong một khảo sát cắt ngang), và mô hình học từ người trưởng thành ở các vùng đô thị Hoa Kỳ.

## 1. Phương pháp

- Mô hình được giải thích: **LightGBM ràng buộc đơn điệu (môi trường)**, huấn luyện trên 647.463 hồ sơ.
- Phương pháp chính: **TreeSHAP (can thiệp, không gian xác suất)**, quần thể nền gồm 300 hồ sơ lấy ngẫu nhiên từ dữ liệu phát triển. Đóng góp được tính trong không gian xác suất và các cột one-hot được cộng gộp về đặc trưng gốc.
- Dữ liệu được giải thích: mẫu ngẫu nhiên cố định **5.000 hồ sơ** (hạt giống 42) trong 162.637 hồ sơ của khảo sát 2025 - năm mô hình chưa từng thấy; trong mẫu có 198 ca từng đột quỵ (3,96%).
- Kiểm tra cộng tính: với mọi hồ sơ, `mức nền + tổng 19 đóng góp = nguy cơ dự đoán`. Mức nền là 4,19%; sai lệch lớn nhất đo được trên 5.000 hồ sơ là dưới 0,0001 điểm phần trăm.
- Giá trị bỏ trống (BMI, chỉ số môi trường ở vùng không có trạm quan trắc) được pipeline điền trung vị; đóng góp của một ô trống vì thế là đóng góp của giá trị được điền.

## 2. Tầm quan trọng toàn cục

| Hạng | Yếu tố | Nhóm | Trung bình \|đóng góp\| (điểm %) | Tỉ trọng |
|---|---|---|---|---|
| 1 | Tuổi | Cá nhân | 1,352 | 19,1% |
| 2 | Tăng huyết áp | Cá nhân | 1,031 | 14,6% |
| 3 | Từng nhồi máu cơ tim | Cá nhân | 0,803 | 11,4% |
| 4 | Bệnh mạch vành | Cá nhân | 0,577 | 8,2% |
| 5 | Rối loạn trầm cảm | Cá nhân | 0,497 | 7,0% |
| 6 | Đái tháo đường | Cá nhân | 0,495 | 7,0% |
| 7 | Vận động thể lực | Cá nhân | 0,442 | 6,3% |
| 8 | Bệnh phổi tắc nghẽn mạn tính | Cá nhân | 0,397 | 5,6% |
| 9 | Bệnh thận mạn | Cá nhân | 0,380 | 5,4% |
| 10 | Mỡ máu cao | Cá nhân | 0,300 | 4,2% |
| 11 | Hút thuốc | Cá nhân | 0,293 | 4,1% |
| 12 | Chỉ số khối cơ thể (BMI) | Cá nhân | 0,182 | 2,6% |
| 13 | Nhiệt độ trung bình năm *(biến bối cảnh)* | Môi trường | 0,100 | 1,4% |
| 14 | Bụi mịn PM2.5 | Môi trường | 0,060 | 0,8% |
| 15 | Ozone mặt đất *(biến bối cảnh)* | Môi trường | 0,057 | 0,8% |
| 16 | Uống rượu bia nhiều | Cá nhân | 0,052 | 0,7% |
| 17 | Giới tính | Cá nhân | 0,034 | 0,5% |
| 18 | Ngày không khí xấu | Môi trường | 0,008 | 0,1% |
| 19 | Khí NO2 | Môi trường | 0,008 | 0,1% |

![Tầm quan trọng SHAP](figures/19_shap_importance.png)

- **Tuổi** đứng đầu với 19,1% tổng |đóng góp|; ba yếu tố đứng đầu (Tuổi, Tăng huyết áp, Từng nhồi máu cơ tim) chiếm 45,1%.
- Theo nhóm: 14 yếu tố **cá nhân** chiếm 96,7%, 5 chỉ số **môi trường** chiếm 3,3% (cao nhất là Nhiệt độ trung bình năm, hạng 13/19).
- Các biến bối cảnh (Ozone mặt đất, Nhiệt độ trung bình năm) chiếm 2,2%; ứng dụng không nêu chúng thành "lý do" cho người dùng.

Tỉ trọng của nhóm môi trường cho biết mô hình *dùng* các chỉ số này bao nhiêu khi tính điểm, không cho biết ô nhiễm gây ra bao nhiêu ca đột quỵ. Chỉ số môi trường là giá trị cấp vùng đô thị, nên còn mang theo những khác biệt khác giữa các vùng (khí hậu, cơ cấu dân số, kinh tế); phân tích có hiệu chỉnh nằm trong `reports/sensitivity_report.md`.

## 3. Mô hình phản ứng thế nào theo giá trị

![Phụ thuộc SHAP](figures/20_shap_dependence.png)

Mỗi chấm là một hồ sơ trong mẫu; chấm nằm trên đường 0 nghĩa là giá trị đó đẩy nguy cơ dự đoán lên so với mức nền. Hồ sơ để trống biến đang xét không được vẽ. PM2.5 và NO2 là giá trị cấp vùng nên các chấm xếp thành cột dọc (mọi người trong một vùng × năm mang cùng một giá trị).

| Yếu tố | Hồ sơ có giá trị | Nhóm 20% thấp nhất | Trung vị đóng góp | Nhóm 20% cao nhất | Trung vị đóng góp | Khoảng đóng góp | Tương quan hạng |
|---|---|---|---|---|---|---|---|
| Tuổi (tuổi) | 5.000 | ≤ 36 | −1,51 | ≥ 74 | +2,88 | −6,05 đến +5,28 | 0,98 |
| Chỉ số khối cơ thể (BMI) (kg/m²) | 4.518 | ≤ 23,2 | +0,15 | ≥ 32,4 | −0,19 | −1,06 đến +2,99 | -0,79 |
| Bụi mịn PM2.5 (µg/m³) | 4.796 | ≤ 6,5 | −0,08 | ≥ 8,7 | +0,06 | −0,76 đến +0,57 | 0,91 |
| Khí NO2 (ppb) | 4.103 | ≤ 7,0 | −0,01 | ≥ 11,6 | +0,01 | −0,18 đến +0,34 | 0,91 |

Đơn vị của các cột đóng góp là điểm phần trăm nguy cơ; "tương quan hạng" là hệ số Spearman giữa giá trị của yếu tố và đóng góp SHAP của chính nó trong mẫu. Bảng này mô tả hình dạng hàm mà mô hình đã học, không phải quan hệ liều lượng - đáp ứng trong cơ thể người.

## 4. Đối chiếu với khuyến cáo y khoa

Với mỗi hồ sơ, hướng đóng góp của từng yếu tố được so với hướng mà y văn kỳ vọng cho giá trị đó (định nghĩa trong `src/stroke_advisor/guidelines.py`; ví dụ tăng huyết áp phải đẩy nguy cơ lên, PM2.5 từ 9 µg/m³ phải đẩy lên và dưới 5 µg/m³ phải kéo xuống). Đóng góp nhỏ hơn 0,2 điểm phần trăm được xếp vào "không đáng kể"; giá trị ở vùng trung gian hoặc bỏ trống không có kỳ vọng nên không được đánh giá.

| Yếu tố | Nhóm | Phù hợp | Trái khuyến cáo | Không có kỳ vọng rõ | Không đáng kể | Phù hợp / đánh giá được | Nguồn |
|---|---|---|---|---|---|---|---|
| Tuổi | Cá nhân | 74% | 5% | 14% | 7% | 94% (3.950 hồ sơ) | CDC - Risk Factors for Stroke |
| Giới tính | Cá nhân | 0% | 0% | 2% | 98% | - | CDC - Risk Factors for Stroke |
| Chỉ số khối cơ thể (BMI) | Cá nhân | 0% | 19% | 11% | 70% | 0% (938 hồ sơ) | WHO - phân loại BMI; AHA/ASA 2024 Primary Prevention of Stroke |
| Tăng huyết áp | Cá nhân | 100% | 0% | 0% | 0% | 100% (5.000 hồ sơ) | AHA/ASA 2024 Primary Prevention of Stroke |
| Mỡ máu cao | Cá nhân | 64% | 0% | 1% | 35% | 100% (3.206 hồ sơ) | AHA/ASA 2024 Primary Prevention of Stroke |
| Đái tháo đường | Cá nhân | 94% | 0% | 3% | 3% | 100% (4.686 hồ sơ) | AHA/ASA 2024 Primary Prevention of Stroke |
| Từng nhồi máu cơ tim | Cá nhân | 100% | 0% | 0% | 0% | 100% (5.000 hồ sơ) | CDC - Risk Factors for Stroke |
| Bệnh mạch vành | Cá nhân | 100% | 0% | 0% | 0% | 100% (5.000 hồ sơ) | CDC - Risk Factors for Stroke |
| Bệnh thận mạn | Cá nhân | 92% | 0% | 0% | 8% | 100% (4.608 hồ sơ) | Lee M. và cs., BMJ 2010;341:c4249 |
| Bệnh phổi tắc nghẽn mạn tính | Cá nhân | 100% | 0% | 0% | 0% | 100% (5.000 hồ sơ) | Feary J.R. và cs., Thorax 2010;65:956-962 |
| Rối loạn trầm cảm | Cá nhân | 89% | 0% | 0% | 11% | 100% (4.430 hồ sơ) | Pan A. và cs., JAMA 2011;306:1241-1249 |
| Hút thuốc | Cá nhân | 55% | 0% | 2% | 43% | 100% (2.760 hồ sơ) | AHA/ASA 2024 Primary Prevention of Stroke |
| Uống rượu bia nhiều | Cá nhân | 0% | 4% | 0% | 96% | 0% (186 hồ sơ) | AHA/ASA 2024 Primary Prevention of Stroke |
| Vận động thể lực | Cá nhân | 82% | 0% | 0% | 18% | 100% (4.099 hồ sơ) | AHA/ASA 2024 Primary Prevention of Stroke |
| Bụi mịn PM2.5 | Môi trường | 1% | 0% | 4% | 95% | 100% (66 hồ sơ) | WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020 |
| Ozone mặt đất | Môi trường | - | - | *biến bối cảnh* (2%) | 98% | - | WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020 |
| Khí NO2 | Môi trường | 0% | 0% | 0% | 100% | 100% (4 hồ sơ) | WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020 |
| Ngày không khí xấu | Môi trường | 0% | 0% | 0% | 100% | - | WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020 |
| Nhiệt độ trung bình năm | Môi trường | - | - | *biến bối cảnh* (14%) | 86% | - | Phân tích dữ liệu của dự án |

- Gộp mọi yếu tố: trong 48.933 cặp (hồ sơ, yếu tố) đánh giá được, **97,2%** có hướng đóng góp phù hợp khuyến cáo.
- Yếu tố có đóng góp trái khuyến cáo ở từ 5% số hồ sơ trở lên: Chỉ số khối cơ thể (BMI) (19%); Tuổi (5%).
- Yếu tố mà dưới 50% số hồ sơ đánh giá được đi đúng hướng khuyến cáo (xét khi có từ 20 hồ sơ đánh giá được): Uống rượu bia nhiều (0% trên 186 hồ sơ); Chỉ số khối cơ thể (BMI) (0% trên 938 hồ sơ).
- Mô hình này bị **ràng buộc đơn điệu** ở 3 yếu tố (Bụi mịn PM2.5, Khí NO2, Ngày không khí xấu): hướng của các yếu tố đó khớp khuyến cáo một phần là do thiết kế, không hoàn toàn do mô hình tự học được.

Cách đọc: "phù hợp" chỉ nói hướng của mô hình trùng với hiểu biết lâm sàng, không chứng minh quan hệ nhân quả. "Trái khuyến cáo" là dấu hiệu mô hình học từ đặc thù của dữ liệu hoặc từ tương tác với yếu tố khác; với nhãn *đã từng* đột quỵ, một cách giải thích có thể là người bệnh đã thay đổi lối sống *sau* biến cố (bỏ thuốc, bớt rượu bia), nhưng dữ liệu cắt ngang không cho phép kiểm chứng điều đó. Ứng dụng gắn nhãn đối chiếu này cho từng dự đoán và không nêu đóng góp trái khuyến cáo thành "lý do".

## 5. Ví dụ cục bộ: ba hồ sơ mẫu

### Nữ 35 tuổi, không bệnh nền, không khí sạch

Nguy cơ ước tính **0,4%** (mức nền 4,2%), nhóm **Thấp**, cao hơn 8% hồ sơ tham chiếu; dưới ngưỡng sàng lọc.

- Đẩy nguy cơ lên nhiều nhất: không có.
- Kéo nguy cơ xuống nhiều nhất: Tuổi = 35 tuổi (−1,13); Tăng huyết áp = Không (−0,59); Bệnh mạch vành = Không (−0,37).
- Cộng tính: mức nền + tổng 19 đóng góp lệch nguy cơ dự đoán dưới 0,0001 điểm phần trăm.

### Nam 58 tuổi, tăng huyết áp, đang hút thuốc

Nguy cơ ước tính **5,4%** (mức nền 4,2%), nhóm **Cần lưu ý**, cao hơn 76% hồ sơ tham chiếu; từ ngưỡng sàng lọc trở lên.

- Đẩy nguy cơ lên nhiều nhất: Tăng huyết áp = Có (+1,39); Hút thuốc = Đang hút (+1,15); Vận động thể lực = Không (+0,76).
- Kéo nguy cơ xuống nhiều nhất: Uống rượu bia nhiều = Có (−0,81); Từng nhồi máu cơ tim = Không (−0,50); Rối loạn trầm cảm = Không (−0,45).
- Cộng tính: mức nền + tổng 19 đóng góp lệch nguy cơ dự đoán dưới 0,0001 điểm phần trăm.

### Nam 76 tuổi, từng nhồi máu cơ tim, đái tháo đường, vùng ô nhiễm

Nguy cơ ước tính **26,8%** (mức nền 4,2%), nhóm **Cao**, cao hơn 99% hồ sơ tham chiếu; từ ngưỡng sàng lọc trở lên.

- Đẩy nguy cơ lên nhiều nhất: Từng nhồi máu cơ tim = Có (+9,04); Bệnh mạch vành = Có (+3,67); Bệnh thận mạn = Có (+3,13).
- Kéo nguy cơ xuống nhiều nhất: Rối loạn trầm cảm = Không (−0,72); Chỉ số khối cơ thể (BMI) = 31,0 kg/m² (−0,59); Bệnh phổi tắc nghẽn mạn tính = Không (−0,42).
- Cộng tính: mức nền + tổng 19 đóng góp lệch nguy cơ dự đoán dưới 0,0001 điểm phần trăm.

![Ví dụ giải thích cục bộ](figures/21_local_explanation.png)

Mỗi ô vẽ 8 yếu tố mạnh nhất của một hồ sơ và gộp phần còn lại; thang ngang của mỗi ô khác nhau. Đơn vị trong ngoặc ở trên là điểm phần trăm nguy cơ.

## 6. Đối chứng SHAP - LIME - Anchor trên một hồ sơ

Hồ sơ: *Nam 58 tuổi, tăng huyết áp, đang hút thuốc* (nguy cơ ước tính 5,4%).

- **SHAP (6 yếu tố mạnh nhất):** Tăng huyết áp = Có (+1,39); Hút thuốc = Đang hút (+1,15); Uống rượu bia nhiều = Có (−0,81); Vận động thể lực = Không (+0,76); Mỡ máu cao = Có (+0,53); Từng nhồi máu cơ tim = Không (−0,50).
- **LIME (6 điều kiện mạnh nhất, trọng số của mô hình tuyến tính xấp xỉ quanh hồ sơ):** Từng nhồi máu cơ tim=Không (-0,0786); Bệnh mạch vành=Không (-0,0464); Tăng huyết áp=Có (0,0214); Bệnh phổi tắc nghẽn mạn tính=Không (-0,0179); Rối loạn trầm cảm=Không (-0,0128); Vận động thể lực=Không (0,0118).
- **SHAP so với LIME:** 3/6 yếu tố LIME chọn cũng nằm trong 6 yếu tố SHAP mạnh nhất (Từng nhồi máu cơ tim, Tăng huyết áp, Vận động thể lực); 6/6 yếu tố LIME chọn có cùng dấu với đóng góp SHAP của chính yếu tố đó.
- **Anchor:** NẾU Tuổi > 55.00 VÀ Tăng huyết áp = Có VÀ Vận động thể lực = Không THÌ mô hình xếp "Từ ngưỡng sàng lọc trở lên" (độ chính xác 100%, độ phủ 10% trên hồ sơ nền).

Ba phương pháp trả lời ba câu hỏi khác nhau nên không kỳ vọng trùng khít: SHAP chia chênh lệch so với mức nền cho từng yếu tố (và cộng lại đúng bằng nguy cơ), LIME xấp xỉ mô hình bằng một đường thẳng quanh hồ sơ, Anchor tìm điều kiện đủ để quyết định sàng lọc không đổi. LIME và Anchor chỉ dùng để đối chứng; ứng dụng hiển thị SHAP.

## 7. Giới hạn của lời giải thích

- SHAP giải thích **mô hình**, không giải thích **cơ thể người**: đóng góp lớn không có nghĩa là nguyên nhân gây bệnh, và thay đổi một yếu tố ngoài đời không bảo đảm nguy cơ thay đổi đúng bằng đóng góp của nó.
- Nhãn là tự khai và mang tính hiện mắc (đã từng đột quỵ, còn sống và trả lời khảo sát); mô hình học từ người trưởng thành ở các vùng đô thị Hoa Kỳ nên lời giải thích chưa chắc đúng cho quần thể khác.
- SHAP can thiệp giả định các yếu tố độc lập khi thay giá trị. Các yếu tố tương quan (tuổi và bệnh nền; các chỉ số môi trường với nhau) chia sẻ đóng góp theo cách phụ thuộc vào mô hình, nên thứ hạng giữa những yếu tố gần nhau không nên đọc quá chi tiết.
- Chỉ số môi trường là giá trị trung bình của cả vùng đô thị, không phải phơi nhiễm của từng người.
- Kết quả tính trên một mẫu 5.000 hồ sơ; LIME và Anchor còn phụ thuộc lấy mẫu ngẫu nhiên nên dao động nhẹ giữa các lần chạy.
