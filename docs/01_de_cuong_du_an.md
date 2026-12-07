# Stroke Risk Explainer - Đề cương dự án

| | |
|---|---|
| **Phiên bản** | 1.0 (viết lại từ bản đề cương gốc `AI Stroke Risk Advisor — Pipeline Project.pdf`); từ bản 1.2 dự án mang tên *Stroke Risk Explainer* |
| **Ngày cập nhật** | 04/12/2026 |
| **Dữ liệu** | Stroke Prediction Dataset (fedesoriano, Kaggle) |
| **Sản phẩm** | Pipeline học máy tái lập được + ứng dụng web Streamlit |

Tài liệu này trình bày dự án theo trình tự: vấn đề → mục tiêu → phương pháp chung → năm giai đoạn thực hiện → kết quả → giới hạn. Mỗi giai đoạn được mô tả theo cùng một khuôn: *mục tiêu, công việc, quyết định chính, sản phẩm, tiêu chí hoàn thành*.

---

## 1. Tóm tắt

Đột quỵ là bài toán sàng lọc y tế với hai đặc thù: **lớp dương tính rất hiếm** (khoảng 5% hồ sơ) và **chi phí sai lệch không đối xứng** - bỏ sót một ca nguy cơ cao nguy hiểm hơn nhiều so với một cảnh báo giả.

Dự án xây dựng một hệ thống hai lớp:

1. **Lớp mô hình.** Một mô hình họ cây ước tính xác suất đột quỵ, được đánh giá bằng AUC-PR và recall thay cho accuracy, kèm lời giải thích định lượng cho từng dự đoán (SHAP).
2. **Lớp tư vấn.** Một trợ lý AI dùng mô hình ngôn ngữ lớn chuyển lời giải thích đó thành tư vấn bằng tiếng Việt, và tự gọi lại mô hình để trả lời câu hỏi giả định ("Nếu tôi bỏ thuốc lá thì nguy cơ thay đổi thế nào?").

Kết quả: mô hình LightGBM đạt AUC-PR 0,229 trên tập kiểm thử (mức ngẫu nhiên 0,049), phát hiện 80% ca đột quỵ khi gắn cờ 27% dân số, và cho xác suất sát thực tế (dự đoán trung bình 4,8% so với 4,9%). Toàn bộ được đóng gói trong một ứng dụng web năm bước có tuyên bố miễn trừ y khoa hiển thị thường trực.

## 2. Bối cảnh và vấn đề

### 2.1. Vì sao bài toán này khó

| Đặc thù | Hệ quả với cách làm thông thường | Cách dự án xử lý |
|---|---|---|
| Chỉ 4,87% hồ sơ là dương tính | Mô hình luôn đoán "không đột quỵ" đã đạt accuracy 95% | Bỏ accuracy; dùng AUC-PR làm thước đo chính |
| Bỏ sót nguy hiểm hơn báo động giả | Ngưỡng mặc định 0,5 gần như không bắt được ca nào | Chọn ngưỡng theo recall mục tiêu 80% |
| Người dùng cuối không có chuyên môn | Một con số xác suất trần trụi dễ gây hiểu sai | Giải thích từng yếu tố + trợ lý ngôn ngữ tự nhiên |
| Lĩnh vực y tế | Sai lệch có thể gây hại | Đối chiếu khuyến cáo y khoa, nêu rõ giới hạn, miễn trừ rõ ràng |

### 2.2. Dữ liệu

- **Nguồn:** Stroke Prediction Dataset, 5.110 hồ sơ, 12 cột (mã định danh, 10 đặc trưng và nhãn `stroke`).
- **Sau làm sạch:** 5.109 hồ sơ, 10 đặc trưng, 249 ca đột quỵ (tỉ lệ 1 : 19,5).
- **Đặc trưng:** giới tính, tuổi, tăng huyết áp, bệnh tim, tình trạng hôn nhân, loại công việc, nơi cư trú, đường huyết trung bình, BMI, tình trạng hút thuốc.
- **Hạn chế đã biết của nguồn:** không công bố quần thể, thời điểm thu thập hay định nghĩa nhãn; dữ liệu cắt ngang nên không cho biết nguy cơ theo thời gian.

## 3. Mục tiêu và phạm vi

### 3.1. Mục tiêu

| # | Mục tiêu | Thước đo hoàn thành |
|---|---|---|
| M1 | Chọn chiến lược xử lý mất cân bằng có căn cứ | Báo cáo so sánh ít nhất 4 chiến lược bằng kiểm định chéo |
| M2 | Xây dựng và so sánh các mô hình họ cây | Bảng so sánh 6 mô hình cây + 1 mô hình tham chiếu, có độ lệch chuẩn |
| M3 | Đóng gói mô hình sau một giao diện ổn định | Lớp `PredictionEngine` với `predict`, `predict_proba`, `explain` |
| M4 | Giải thích được từng dự đoán | Đóng góp SHAP cộng lại đúng bằng xác suất hiển thị |
| M5 | Tư vấn bằng ngôn ngữ tự nhiên, có mô phỏng giả định | Trợ lý tự gọi công cụ mô phỏng, không tự bịa con số |
| M6 | Ứng dụng web dùng được cho người không chuyên | Giao diện 5 bước, miễn trừ y khoa luôn hiển thị |

### 3.2. Ngoài phạm vi

- Thẩm định lâm sàng, kiểm định trên dữ liệu ngoài, đánh giá công bằng giữa các nhóm dân số.
- Triển khai sản xuất (xác thực người dùng, lưu trữ hồ sơ, giám sát).
- Chẩn đoán hoặc khuyến nghị điều trị.

## 4. Phương pháp chung

Các nguyên tắc sau áp dụng xuyên suốt, nhằm bảo đảm kết quả đáng tin và tái lập được.

**4.1. Tách tập kiểm thử ngay từ đầu.** 20% dữ liệu (1.022 hồ sơ, 50 ca đột quỵ) được tách phân tầng với seed cố định và chỉ dùng **một lần** để báo cáo kết quả cuối. Mọi quyết định - chiến lược mất cân bằng, siêu tham số, chọn mô hình, chọn ngưỡng - chỉ dựa trên 80% còn lại.

**4.2. Tiền xử lý nằm trong pipeline.** Điền khuyết, chuẩn hoá, mã hoá one-hot và (nếu có) lấy mẫu lại đều là các bước của một pipeline duy nhất, nên trong kiểm định chéo chúng chỉ học từ phần huấn luyện của mỗi fold. Không có rò rỉ dữ liệu từ phần kiểm định.

**4.3. Thước đo.**

| Thước đo | Vai trò | Lý do |
|---|---|---|
| **AUC-PR** | Chính - chọn chiến lược và mô hình | Nhạy với chất lượng trên lớp hiếm; không bị số lượng lớn ca âm tính làm đẹp |
| Recall, precision, F1 tại ngưỡng | Vận hành | Cho biết bắt được bao nhiêu ca và trả giá bằng bao nhiêu báo động giả |
| ROC-AUC | Tham khảo | Dễ so sánh với y văn |
| Brier score | Chất lượng xác suất | Ứng dụng hiển thị xác suất tuyệt đối nên con số phải sát thực tế |
| ~~Accuracy~~ | Không dùng | Vô nghĩa khi 95% là âm tính |

**4.4. Kiểm định chéo lặp lại.** Phân tầng 5 fold, lặp 3 lần (15 lần đánh giá) để giảm nhiễu do tập dương tính nhỏ. Kết quả luôn báo cáo dạng *trung bình ± độ lệch chuẩn*; kết quả trên tập kiểm thử kèm khoảng tin cậy bootstrap 95%.

**4.5. Quy tắc quyết định nêu trước.** Tiêu chí chọn chiến lược và chọn mô hình được viết trong mã trước khi xem kết quả, tránh chọn theo cảm tính sau khi nhìn số.

**4.6. Tái lập.** Mọi tham số nằm trong `config.py`; một lệnh `python scripts/run_pipeline.py` sinh lại toàn bộ mô hình, bảng, hình và báo cáo.

## 5. Các giai đoạn thực hiện

```text
Giai đoạn 0          Giai đoạn 1            Giai đoạn 2           Giai đoạn 3         Giai đoạn 4
Dữ liệu &      →     Lõi mô hình      →     Giải thích      →     Trợ lý LLM    →     Ứng dụng web
mất cân bằng         PredictionEngine       ExplanationEngine     agent.py            app.py
```

### Giai đoạn 0 - Dữ liệu và phân tích mất cân bằng

**Mục tiêu.** Hiểu dữ liệu, làm sạch có căn cứ và chọn chiến lược xử lý mất cân bằng.

**Công việc.**

1. Nạp dữ liệu, kiểm tra lược đồ và giá trị thiếu.
2. Khám phá: phân bố từng đặc trưng theo nhãn; tỉ lệ đột quỵ theo nhóm và theo tuổi; tương quan.
3. Định lượng mức mất cân bằng, chốt bộ thước đo (mục 4.3).
4. So sánh năm chiến lược bằng cùng một bộ học và cùng các fold: giữ nguyên phân bố, trọng số lớp, SMOTE, ADASYN, giảm mẫu lớp đa số. Điều chỉnh ngưỡng được xem là một chiến lược bổ trợ áp dụng cho mọi phương án.

**Phát hiện chính.**

- Chỉ `bmi` có giá trị thiếu (201 hồ sơ). Nhóm thiếu BMI có tỉ lệ đột quỵ 19,9%, so với 4,3% ở nhóm còn lại - dấu hiệu của cách thu thập dữ liệu chứ không phải quan hệ y khoa, nên mô hình **không** dùng "BMI bị thiếu" làm đặc trưng.
- Tuổi là yếu tố chi phối; tỉ lệ đột quỵ tăng dốc sau 50 tuổi.
- `ever_married` và `work_type` liên quan tới đột quỵ chủ yếu vì chúng phản ánh tuổi. Dự án gọi đây là **biến gián tiếp** và gắn nhãn riêng ở mọi nơi hiển thị.

**Quyết định về mất cân bằng.**

| Chiến lược | AUC-PR (CV) | Brier | Nguy cơ dự đoán trung bình |
|---|---|---|---|
| **Giữ nguyên phân bố** | 0,190 ± 0,023 | 0,0436 | 4,7% |
| Trọng số lớp | 0,194 ± 0,037 | 0,1198 | 22,3% |
| SMOTE | 0,155 ± 0,024 | 0,0689 | 13,9% |
| ADASYN | 0,156 ± 0,027 | 0,0692 | 14,1% |
| Giảm mẫu lớp đa số | 0,182 ± 0,033 | 0,1887 | 32,2% |

Quy tắc: giữ các chiến lược có AUC-PR trong vòng một sai số chuẩn so với chiến lược tốt nhất, rồi chọn Brier thấp nhất. Kết quả: **giữ nguyên phân bố lớp**. Lấy mẫu lại và trọng số lớp không cải thiện khả năng xếp hạng một cách đáng tin, nhưng đẩy xác suất dự đoán trung bình lên gấp khoảng 3 đến 7 lần tỉ lệ thật 4,9% - không chấp nhận được với một ứng dụng hiển thị xác suất cho người dùng. Yêu cầu "bắt nhiều ca" được đáp ứng bằng điều chỉnh ngưỡng ở Giai đoạn 1.

**Sản phẩm.** `notebooks/00_eda_imbalance.ipynb`, `reports/imbalance_report.md`, hình 01-06, các bảng `reports/tables/eda_*.csv`.

**Tiêu chí hoàn thành.** Có báo cáo nêu rõ chiến lược được chọn, số liệu so sánh và lý do.

### Giai đoạn 1 - Lõi mô hình

**Mục tiêu.** Huấn luyện và so sánh các mô hình họ cây, chọn mô hình cuối, đóng gói thành `PredictionEngine`.

**Công việc.**

1. **Mô hình mốc:** Decision Tree.
2. **Ensemble:** Random Forest, AdaBoost.
3. **Boosting nâng cao:** Gradient Boosting, XGBoost, LightGBM - tinh chỉnh siêu tham số bằng Optuna (thuật toán TPE, 30 phép thử mỗi mô hình, tối đa hoá AUC-PR trung bình 5 fold, phép thử đầu tiên là cấu hình mặc định để bảo đảm không tệ hơn mặc định).
4. **Mô hình tham chiếu ngoài họ cây:** Logistic Regression, để biết họ cây có thật sự đem lại lợi ích.
5. Kiểm định chéo lặp lại với seed **khác** seed dùng khi tinh chỉnh, tránh đánh giá lạc quan.
6. Chọn mô hình cuối: mô hình họ cây có AUC-PR kiểm định chéo cao nhất.
7. Chọn ngưỡng trên dự đoán ngoài mẫu: ngưỡng sàng lọc (recall 80%) và ngưỡng nhóm cao (recall 50%).
8. Đánh giá một lần trên tập kiểm thử; đóng gói.

**Kết quả so sánh.**

| Mô hình | AUC-PR (CV) | AUC-PR (kiểm thử) | ROC-AUC (kiểm thử) |
|---|---|---|---|
| **LightGBM** *(được chọn)* | 0,211 ± 0,045 | 0,229 | 0,833 |
| XGBoost | 0,211 ± 0,032 | 0,218 | 0,825 |
| Gradient Boosting | 0,199 ± 0,030 | 0,189 | 0,816 |
| AdaBoost | 0,191 ± 0,041 | 0,225 | 0,835 |
| Logistic Regression *(tham chiếu)* | 0,187 ± 0,040 | 0,274 | 0,839 |
| Random Forest | 0,185 ± 0,036 | 0,239 | 0,833 |
| Decision Tree *(mốc)* | 0,146 ± 0,032 | 0,166 | 0,789 |

**Nhận định trung thực.** Các mô hình boosting dẫn đầu trong kiểm định chéo và vượt rõ mô hình mốc, nhưng khoảng cách giữa các mô hình mạnh nhỏ hơn độ lệch chuẩn giữa các fold. Trên tập kiểm thử, Logistic Regression và Random Forest còn nhỉnh hơn mô hình được chọn - chênh lệch nằm trong khoảng tin cậy vì chỉ có 50 ca dương tính. Mô hình cuối vẫn giữ theo quy tắc đã định (kiểm định chéo), vì chọn lại theo tập kiểm thử sẽ làm mất giá trị đánh giá khách quan. Kết luận thực tế: **với bộ dữ liệu này, các mô hình mạnh gần như tương đương**; giá trị của dự án nằm ở quy trình và khả năng giải thích hơn là ở việc mô hình nào thắng.

**Giao diện `PredictionEngine`.**

| Phương thức | Trả về |
|---|---|
| `.predict(instance)` | 0/1 theo ngưỡng sàng lọc |
| `.predict_proba(instance)` | Xác suất đột quỵ |
| `.explain(instance)` | Đóng góp của từng yếu tố (uỷ quyền cho `ExplanationEngine`) |
| `.assess(instance)` | Xác suất + nhóm nguy cơ + so sánh với quần thể + cảnh báo ngoài phạm vi |
| `.what_if(instance, changes)` | Kết quả trước/sau khi thay đổi một số yếu tố |

**Sản phẩm.** `src/stroke_advisor/prediction_engine.py`, `models/prediction_engine.joblib`, `reports/model_card.md`, `reports/tables/model_comparison.csv`, hình 07-12, `notebooks/01_model_training.ipynb`.

**Tiêu chí hoàn thành.** Bảng so sánh đủ 7 mô hình; mô hình cuối nạp lại được và cho đúng kết quả; có thẻ mô hình.

### Giai đoạn 2 - Giải thích mô hình (Explainable AI)

**Mục tiêu.** Trả lời "vì sao mô hình cho con số này?" ở cả mức toàn cục và từng hồ sơ, và kiểm tra lời giải thích có hợp lý về y khoa.

**Công việc.**

1. **SHAP TreeExplainer** trong không gian xác suất: tầm quan trọng toàn cục, biểu đồ phụ thuộc, và đóng góp cục bộ cho từng hồ sơ (cùng thông tin với biểu đồ waterfall). Các cột one-hot được cộng gộp về 10 đặc trưng gốc.
2. **LIME:** giải thích một dự đoán đơn lẻ, đối chứng với SHAP.
3. **Anchor:** luật dạng NẾU-THÌ kèm độ chính xác và độ phủ.
4. **Đối chiếu khuyến cáo y khoa** (CDC; AHA/ASA 2024; WHO; ADA): với mỗi yếu tố, hướng đóng góp của mô hình được xếp vào *phù hợp*, *trái khuyến cáo*, *biến gián tiếp*, *không có khuyến cáo định hướng* hoặc *không đáng kể*.
5. **Chuẩn hoá đầu ra** thành JSON có cấu trúc `{feature, contribution, direction, ...}` cho Giai đoạn 3.

**Tính chất được kiểm chứng.** Với mọi hồ sơ: *mức nền + tổng đóng góp = xác suất dự đoán*. Sai lệch lớn nhất đo trên 1.022 hồ sơ kiểm thử là 1,2 × 10⁻⁸. Nhờ đó lời giải thích luôn khớp với con số người dùng nhìn thấy.

**Phát hiện chính.**

- Tuổi chiếm 50% tổng tác động; đường huyết 18%; BMI 11%; tăng huyết áp 8%.
- Tăng huyết áp, bệnh tim, hút thuốc: mô hình **không bao giờ** đi ngược khuyến cáo trên tập kiểm thử.
- BMI: 18% hồ sơ có hướng đóng góp trái khuyến cáo - điểm yếu rõ nhất, được hiển thị minh bạch trong ứng dụng.
- SHAP, LIME và Anchor nhất trí về các yếu tố chính ở cả ba hồ sơ mẫu.

**Sản phẩm.** `src/stroke_advisor/explanation_engine.py`, `guidelines.py`, `reports/explanation_report.md`, hình 13-15, `notebooks/02_shap_analysis.ipynb`.

**Tiêu chí hoàn thành.** Tính cộng được kiểm thử tự động; có bảng đối chiếu khuyến cáo; đầu ra JSON ổn định.

### Giai đoạn 3 - Lớp trợ lý LLM

**Mục tiêu.** Biến số liệu thành lời tư vấn dễ hiểu, và cho phép người dùng hỏi câu giả định.

**Thiết kế.**

- **Đầu vào của trợ lý:** hồ sơ + nguy cơ + nhóm nguy cơ + JSON đóng góp SHAP + thông tin mô hình, đặt trong lượt đầu tiên của hội thoại.
- **Công cụ `simulate_risk(changes)`:** khi người dùng hỏi "nếu... thì sao?", trợ lý tự quyết định gọi công cụ; ứng dụng kiểm tra tính hợp lệ của tham số, chạy `PredictionEngine.what_if` **trên máy cục bộ** rồi trả kết quả cho trợ lý. Trợ lý có thể gọi nhiều lần để so sánh kịch bản.
- **Nền tảng:** Anthropic API (mô hình Claude), trả lời theo luồng (streaming).

**Nguyên tắc hành vi (viết trong lời nhắc hệ thống).**

1. Mọi con số phải đến từ dữ liệu được cung cấp hoặc từ kết quả công cụ - không tự ước lượng.
2. Diễn đạt kết quả mô phỏng đúng mức: mô hình dự đoán gì cho *một hồ sơ khác đi*, không phải cam kết về người dùng.
3. Phân biệt yếu tố thay đổi được và không thay đổi được; không khuyên thay đổi biến gián tiếp.
4. Khi mô hình đi ngược khuyến cáo y khoa, nói thẳng và khuyên tin khuyến cáo.
5. Không chẩn đoán, không kê thuốc; hướng quyết định y khoa về bác sĩ.
6. Khi người dùng mô tả dấu hiệu đột quỵ đang xảy ra: bảo gọi cấp cứu 115 trước mọi giải thích khác.

**Khi không có kết nối hoặc chưa cấu hình API.** Ứng dụng không hỏng: hiển thị bản tóm tắt soạn từ dữ liệu và các gợi ý dựa trên khuyến cáo y khoa.

**Sản phẩm.** `src/stroke_advisor/agent.py`.

**Tiêu chí hoàn thành.** Vòng lặp gọi công cụ được kiểm thử tự động (client giả lập và thư viện `anthropic` thật nối với máy chủ giả lập): truyền đúng ngữ cảnh, chạy đúng mô hình, từ chối tham số sai, lịch sử hội thoại không hỏng sau lỗi, từ chối hay lượt bị bỏ dở. **Chưa đạt:** một lần chạy với API thật (`stroke-advisor chat --smoke`) - việc này cần khoá API của chủ dự án và có tính phí.

### Giai đoạn 4 - Ứng dụng web

**Mục tiêu.** Đưa toàn bộ hệ thống tới người dùng không chuyên qua một giao diện rõ ràng, trung thực.

**Luồng năm bước.**

| Bước | Màn hình | Nội dung |
|---|---|---|
| 1 | Hồ sơ sức khỏe | Biểu mẫu 10 trường chia bốn nhóm ở vùng chính; có hồ sơ mẫu để thử nhanh |
| 2 | Kết quả | Con số nguy cơ, nhóm nguy cơ, thang ba mức, lưới 100 chấm (mỗi chấm là một người), so sánh với quần thể, việc nên làm |
| 3 | Vì sao? | Biểu đồ đóng góp của từng yếu tố, nhãn đối chiếu khuyến cáo, bảng số liệu, đối chứng LIME/Anchor |
| 4 | Thử thay đổi | Thanh trượt cho các yếu tố thay đổi được, so sánh trước/sau |
| 5 | Hỏi trợ lý AI | Hội thoại với trợ lý, hiển thị mỗi lần trợ lý chạy mô phỏng |
| - | Về mô hình và dữ liệu | Thước đo, giới hạn, nguồn dữ liệu |

**Miễn trừ y khoa** hiển thị thường trực ở đầu trang, không thể tắt.

**Tiện ích bổ sung (bản 1.1).** Ngoài luồng năm bước, ứng dụng có chế độ *Nhiều hồ sơ* (tải một tệp CSV/Excel, nhận bảng kết quả cho cả loạt) và nút tải báo cáo HTML cho hồ sơ đang xem. Cùng các chức năng này có ở dòng lệnh qua công cụ `stroke-advisor`. Cả ba chỉ gọi lại `PredictionEngine`, không thêm logic dự đoán.

Nguyên tắc và căn cứ thiết kế giao diện được trình bày riêng trong [03_thiet_ke_giao_dien.md](03_thiet_ke_giao_dien.md).

**Sản phẩm.** `app.py`, `src/stroke_advisor/ui/`; tiện ích: `batch.py`, `report.py`, `cli.py`, `run.cmd`.

**Tiêu chí hoàn thành.** Ứng dụng chạy đầu-cuối trong kiểm thử tự động; cả năm bước hoạt động khi không có API.

## 6. Công nghệ sử dụng

| Thành phần | Công cụ |
|---|---|
| Dữ liệu | pandas, NumPy, imbalanced-learn (SMOTE, ADASYN, giảm mẫu) |
| Mô hình | scikit-learn, XGBoost, LightGBM, Optuna |
| Giải thích | SHAP, LIME, Anchor |
| Trợ lý LLM | Anthropic API (Claude) |
| Giao diện | Streamlit, Plotly |
| Báo cáo | Matplotlib, Markdown sinh tự động |
| Chất lượng | pytest, Streamlit AppTest |
| Tiện ích làm việc | argparse (lệnh `stroke-advisor`), openpyxl (đọc/ghi Excel) |

## 7. Sản phẩm bàn giao

| Sản phẩm theo đề cương gốc | Vị trí trong dự án |
|---|---|
| Notebook EDA + báo cáo chiến lược mất cân bằng | `notebooks/00_eda_imbalance.ipynb`, `reports/imbalance_report.md` |
| `prediction_engine.py` + bảng so sánh mô hình | `src/stroke_advisor/prediction_engine.py`, `reports/model_card.md` |
| `explanation_engine.py` | `src/stroke_advisor/explanation_engine.py` |
| `agent.py` | `src/stroke_advisor/agent.py` |
| `app.py` (Streamlit) | `app.py` |
| Notebook huấn luyện và SHAP | `notebooks/01_model_training.ipynb`, `notebooks/02_shap_analysis.ipynb` |
| `README.md` | `README.md` |

Bổ sung so với đề cương gốc: bộ kiểm thử tự động, thẻ mô hình, báo cáo giải thích, tài liệu kiến trúc và thiết kế giao diện, danh mục tài liệu tham khảo; từ bản 1.1 thêm chấm điểm hàng loạt từ CSV/Excel, báo cáo một hồ sơ (HTML/Markdown) và công cụ dòng lệnh `stroke-advisor` (xem mục *Làm việc hằng ngày* trong [README](../README.md)).

## 8. Giới hạn và hướng phát triển

**Giới hạn.**

1. **Cỡ mẫu dương tính nhỏ** (199 ca huấn luyện, 50 ca kiểm thử): khoảng tin cậy rộng, khác biệt nhỏ giữa các mô hình không có ý nghĩa thống kê.
2. **Chất lượng dự đoán tuyệt đối còn khiêm tốn:** ở ngưỡng sàng lọc, khoảng 6 báo động giả cho mỗi ca phát hiện đúng.
3. **Thiếu yếu tố nguy cơ quan trọng:** trị số huyết áp, cholesterol, rung nhĩ, tiền sử gia đình, tiền sử đột quỵ.
4. **Chưa kiểm định ngoài**; chưa rõ khả năng áp dụng cho quần thể khác, kể cả người Việt Nam.
5. **Tương quan, không phải nhân quả:** mô phỏng giả định không phải bằng chứng về hiệu quả can thiệp.
6. **Trợ lý LLM** có thể diễn đạt sai dù đã ràng buộc; chưa có đánh giá chất lượng hội thoại có hệ thống.

**Hướng phát triển.**

- Kiểm định trên bộ dữ liệu độc lập; hiệu chuẩn lại xác suất theo quần thể đích.
- So sánh SMOTENC (xử lý đúng biến phân loại) trong Giai đoạn 0.
- Đánh giá công bằng theo giới và nhóm tuổi.
- Xây dựng bộ câu hỏi đánh giá cho trợ lý (độ chính xác số liệu, tuân thủ nguyên tắc an toàn).
- Thử nghiệm với người dùng thật để kiểm tra giao diện có được hiểu đúng không.

## 9. Tuyên bố miễn trừ

Hệ thống là sản phẩm học thuật, chưa qua thẩm định lâm sàng. Kết quả chỉ có giá trị tham khảo, **không phải chẩn đoán và không thay thế tư vấn của nhân viên y tế**. Khi có dấu hiệu nghi đột quỵ (méo miệng, yếu liệt một bên, nói khó), hãy gọi cấp cứu 115 ngay.
