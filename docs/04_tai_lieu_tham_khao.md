# Tài liệu tham khảo có chú giải

Danh mục này tập hợp các nguồn đã định hướng thiết kế giao diện web, nội dung y khoa và phương pháp của dự án. Mỗi mục ghi: nguồn nói gì, và dự án đã áp dụng vào đâu. Số thứ tự `[n]` được dùng để trích dẫn trong [03_thiet_ke_giao_dien.md](03_thiet_ke_giao_dien.md).

**Cách đọc cột "Kiểm tra".** *Đã mở* = trang đã được mở và đối chiếu nội dung trong đợt rà soát ngày 04/12/2026. *Thư mục* = trích dẫn theo thông tin thư mục chuẩn của công trình; toàn văn chưa được mở lại trong đợt này, nên hãy đọc bản gốc trước khi trích dẫn tiếp.

---

## A. Thiết kế web và giao diện y tế

| # | Nguồn | Nội dung chính | Áp dụng trong dự án | Kiểm tra |
|---|---|---|---|---|
| [1] | **NHS Digital Service Manual - Warning callout.** <https://service-manual.nhs.uk/design-system/components/warning-callout> | Dùng hộp cảnh báo cho thông tin có thể ảnh hưởng đáng kể tới sức khỏe hoặc sửa một hiểu lầm phổ biến. Tiêu đề ngắn, rõ nghĩa; nội dung ngắn gọn, tự đứng được; tối đa hai hộp mỗi trang. Thử nghiệm cho thấy người dùng nhận ra hộp vàng là cảnh báo, và tiêu đề rõ ràng hữu ích hơn biểu tượng chấm than. | Hộp "Lưu ý quan trọng" cố định ở đầu trang (`ui/components.disclaimer`) | Đã mở |
| [2] | **NHS Digital Service Manual - Care cards.** <https://service-manual.nhs.uk/design-system/components/care-cards> | Thẻ chăm sóc cho biết cần trợ giúp gì, liên hệ ai, nhanh đến mức nào; ba cấp (không khẩn, khẩn, cấp cứu). Tiêu đề là một lời kêu gọi hành động; không dựa vào màu vì một số người không nhận ra màu. | Cấu trúc thẻ hướng dẫn theo nhóm nguy cơ (`ui/components.care_card`); các điểm lệch có chủ ý được ghi ở mục 4.2 của đặc tả giao diện | Đã mở |
| [3] | **Microsoft HAX Toolkit - Guidelines for Human-AI Interaction.** <https://www.microsoft.com/en-us/haxtoolkit/ai-guidelines/> · Bài báo gốc: Amershi S. và cs. (2019), *Guidelines for Human-AI Interaction*, CHI '19. <https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/> | 18 hướng dẫn chia theo bốn thời điểm: lúc bắt đầu, trong khi tương tác, khi hệ thống sai, và theo thời gian. Các hướng dẫn dùng trong dự án: G1 nói rõ hệ thống làm được gì; G2 nói rõ làm tốt đến đâu; G10 thu hẹp phạm vi khi không chắc; G11 nói rõ vì sao hệ thống làm vậy. | Cảnh báo đầu trang, thẻ "Về mô hình và dữ liệu", nhãn "Trái với khuyến cáo", phương án dự phòng khi thiếu API | Đã mở trang tổng quan; nội dung từng hướng dẫn theo bài báo gốc (Thư mục) |
| [4] | **Google PAIR - People + AI Guidebook, chương "Explainability + Trust".** <https://pair.withgoogle.com/chapter/explainability-trust/> | Giúp người dùng tin đúng mức: nêu nguồn dữ liệu; gắn lời giải thích với hành động của người dùng; khi sai sót gây hậu quả lớn thì không đưa kết quả mà thiếu lý do. Dùng giải thích từng phần thay cho giải thích đầy đủ; cho phép thử nghiệm tương tác; cân nhắc cách hiển thị độ tin cậy vì phần trăm đòi hỏi hiểu biết về xác suất. | Bước 3 đặt ngay sau kết quả; phần kỹ thuật thu gọn; Bước 4 cho thử tương tác; hồ sơ mẫu để thử nhanh; kết hợp nhóm định tính với con số | Đã mở |
| [5] | **W3C - Understanding WCAG 2.2, SC 1.4.1 Use of Color (Level A).** <https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html> | Màu không được là phương tiện thị giác duy nhất để truyền đạt thông tin; cần thêm dấu hiệu khác như chữ, hình dạng hoặc hoa văn. | Mỗi nhóm nguy cơ có màu + hình dạng biểu tượng + nhãn chữ; mỗi biểu đồ có nhãn số và bảng | Đã mở |
| [6] | **W3C - Understanding WCAG 2.2, SC 1.4.3 Contrast (Minimum) (Level AA).** <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html> | Chữ thường cần tỉ lệ tương phản tối thiểu 4,5 : 1; chữ lớn (từ 18pt, hoặc 14pt đậm) cần 3 : 1. | Chữ chỉ dùng hai màu mực trung tính; không đặt chữ bằng màu chuỗi dữ liệu | Đã mở |
| [7] | **Galesic M., Garcia-Retamero R., Gigerenzer G. (2009).** *Using icon arrays to communicate medical risks: overcoming low numeracy.* Health Psychology, 28(2), 210-216. <https://doi.org/10.1037/a0014474> | Biểu đồ mảng biểu tượng (icon array) giúp cả người có kỹ năng số thấp hiểu chính xác hơn mức giảm nguy cơ so với chỉ trình bày bằng số. | Lưới 10 × 10 ở màn hình kết quả (`ui/components.icon_array`) | Thư mục |
| [8] | **Trevena L. J. và cs. (2013).** *Presenting quantitative information about decision outcomes: a risk communication primer for patient decision aid developers.* BMC Medical Informatics and Decision Making, 13(Suppl 2), S7. <https://doi.org/10.1186/1472-6947-13-S2-S7> | Tổng hợp bằng chứng về trình bày nguy cơ cho người bệnh: dùng mẫu số nhất quán, ưu tiên nguy cơ tuyệt đối, bổ sung hình thức trực quan, đặt con số trong bối cảnh so sánh. | Câu "trong 100 người..."; thay đổi tính bằng điểm phần trăm tuyệt đối; vạch trung bình trên thang; ba ô so sánh | Thư mục |
| [9] | **CDC - Health Literacy: Numeracy research summaries.** <https://www.cdc.gov/health-literacy/php/research-summaries/numeracy.html> | Tóm tắt nghiên cứu về kỹ năng số trong truyền thông sức khỏe: biểu đồ biểu tượng hiển thị cả số người bị và không bị cho mức hiểu cao nhất (Hamstra và cs. 2015); nên kết hợp lời mô tả với con số (Janz và cs. 2016); bảng và biểu đồ cột được hiểu tốt hơn biểu đồ tròn (Van Weert và cs. 2021). | Chú giải lưới ghi cả hai con số; mỗi con số đi kèm nhóm định tính bằng chữ; dùng thanh ngang và bảng, không dùng biểu đồ tròn | Đã mở |
| [10] | **ACC - CVD Risk Estimator Plus** (tên cũ: ASCVD Risk Estimator Plus) <https://tools.acc.org/CVD-Risk-Estimator-Plus> và **MDCalc - ASCVD Risk Calculator** <https://www.mdcalc.com/calc/3398/ascvd-atherosclerotic-cardiovascular-disease-2013-risk-calculator-aha-acc> | Hai công cụ tính nguy cơ tim mạch được dùng rộng rãi; là mẫu tham khảo về cách bố trí ô nhập, hiển thị kết quả và ghi chú giới hạn của một công cụ tính nguy cơ. | Bố cục nhập liệu bên cạnh kết quả; có thẻ riêng nêu nguồn gốc và giới hạn của mô hình | Thư mục |
| [11] | **Gambetti A., Han Q., Shen H., Soares C. (2025).** *A Survey on Human-Centered Evaluation of Explainable AI Methods in Clinical Decision Support Systems.* arXiv:2502.09849. <https://arxiv.org/abs/2502.09849> | Tổng quan hệ thống (PRISMA) 31 nghiên cứu đánh giá XAI với người dùng lâm sàng: hơn 80% dùng phương pháp hậu kiểm như SHAP; lời giải thích thường tăng niềm tin nhưng cũng tăng tải nhận thức và có thể lệch khỏi cách suy luận lâm sàng. | Câu tóm tắt bằng lời thường đặt trước biểu đồ; gắn mỗi yếu tố với tri thức y khoa; giấu chi tiết kỹ thuật theo mặc định | Đã mở (trang tóm tắt) |
| [12] | **WHO (2021).** *Ethics and governance of artificial intelligence for health.* <https://www.who.int/publications/i/item/9789240029200> | Sáu nguyên tắc cho AI trong y tế, gồm bảo vệ quyền tự quyết của con người và bảo đảm minh bạch, giải thích được, dễ hiểu. | Con người quyết định, công cụ chỉ hỗ trợ; nêu rõ dữ liệu nào được gửi tới dịch vụ AI; công khai thước đo và giới hạn | Thư mục |
| [13] | **Streamlit - Theming** <https://docs.streamlit.io/develop/concepts/configuration/theming> và **config.toml** <https://docs.streamlit.io/develop/api-reference/configuration/config.toml> | Chủ đề được khai báo trong bảng `[theme]` của `.streamlit/config.toml`: màu nhấn, màu nền, màu chữ, phông, bo góc, viền; có thể đặt riêng cho thanh bên và cho chế độ sáng/tối. | `.streamlit/config.toml` của dự án | Đã mở |
| [14] | **Streamlit - Chat elements** <https://docs.streamlit.io/develop/api-reference/chat> và **Build a basic LLM chat app** <https://docs.streamlit.io/develop/tutorials/chat-and-llm-apps/build-conversational-apps> | `st.chat_message`, `st.chat_input` và mẫu lưu lịch sử hội thoại trong `st.session_state`, hiển thị câu trả lời theo luồng. | `ui/sections.chat_section` | Thư mục |
| [15] | **SHAP - Waterfall plot.** <https://shap.readthedocs.io/en/latest/example_notebooks/api_examples/plots/waterfall.html> | Biểu đồ waterfall trình bày lời giải thích cho một dự đoán: bắt đầu từ giá trị kỳ vọng, mỗi đặc trưng đẩy kết quả lên hoặc xuống cho tới giá trị dự đoán. | Biểu đồ đóng góp ở Bước 3 mang cùng thông tin, trình bày bằng thanh phân kỳ sắp theo độ lớn | Thư mục |

**Đọc thêm về truyền đạt nguy cơ tim mạch.** Gidlow C. J. và cs. (2021), *Cardiovascular disease risk communication in NHS Health Checks using QRISK®2 and JBS3 risk calculators: the RICO qualitative and quantitative study*, Health Technology Assessment 25(50). Bài liên quan: <https://pmc.ncbi.nlm.nih.gov/articles/PMC8596312/>. Nghiên cứu về cách nhân viên y tế truyền đạt nguy cơ tim mạch bằng các công cụ tính nguy cơ trong chương trình NHS Health Check. *(Thư mục - hữu ích nếu mở rộng dự án sang thử nghiệm với người dùng.)*

## B. Nội dung y khoa

| # | Nguồn | Nội dung chính | Áp dụng trong dự án | Kiểm tra |
|---|---|---|---|---|
| [16] | **CDC - Risk Factors for Stroke.** <https://www.cdc.gov/stroke/risk-factors/index.html> | Các yếu tố nguy cơ: tăng huyết áp (nguyên nhân hàng đầu), bệnh tim, đái tháo đường, béo phì, hút thuốc; nguy cơ tăng khoảng gấp đôi sau mỗi 10 năm kể từ 55 tuổi. | Hướng kỳ vọng và câu tóm tắt cho tuổi, bệnh tim, đường huyết trong `guidelines.py` | Đã mở |
| [17] | **Bushnell C. và cs. (2024).** *2024 Guideline for the Primary Prevention of Stroke: A Guideline From the American Heart Association/American Stroke Association.* Stroke, 55(12), e344-e424. <https://www.ahajournals.org/doi/10.1161/STR.0000000000000475> | Khuyến cáo dự phòng đột quỵ lần đầu: sàng lọc và kiểm soát yếu tố nguy cơ (huyết áp, đường huyết, cân nặng), bỏ thuốc lá, lối sống lành mạnh. | Hướng kỳ vọng và lời khuyên cho tăng huyết áp, hút thuốc, BMI | Thư mục |
| [18] | **Collins G. S. và cs. (2024).** *TRIPOD+AI statement: updated guidance for reporting clinical prediction models that use regression or machine learning methods.* BMJ, 385, e078378. <https://www.bmj.com/content/385/bmj-2023-078378> | Danh mục 27 mục cần báo cáo cho mô hình dự đoán lâm sàng: dữ liệu, cỡ mẫu, xử lý thiếu, thước đo phân biệt và hiệu chuẩn, giới hạn. | Cấu trúc `reports/model_card.md` và thẻ "Về mô hình và dữ liệu" | Thư mục |
| [19] | **WHO - Obesity and overweight (fact sheet).** <https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight> | Phân loại BMI ở người trưởng thành: thừa cân từ 25, béo phì từ 30. | Ngưỡng BMI trong `guidelines.expected_direction` | Thư mục |
| [20] | **American Diabetes Association - Standards of Care in Diabetes** (mục chẩn đoán và phân loại). <https://professional.diabetes.org/standards-of-care> | Đường huyết lúc đói dưới 100 mg/dL là bình thường; từ 126 mg/dL đạt tiêu chuẩn chẩn đoán đái tháo đường. | Ngưỡng đường huyết trong `guidelines.py`. Lưu ý: cột `avg_glucose_level` của bộ dữ liệu không ghi rõ là đường huyết lúc đói, nên các ngưỡng chỉ mang tính tham khảo | Thư mục |

## C. Dữ liệu

| # | Nguồn | Ghi chú |
|---|---|---|
| [21] | **fedesoriano - Stroke Prediction Dataset (Kaggle).** <https://www.kaggle.com/datasets/fedesoriano/stroke-prediction-dataset> | 5.110 hồ sơ, 10 đặc trưng và nhãn `stroke`. Trang dữ liệu không công bố quần thể nguồn, thời điểm thu thập hay định nghĩa nhãn - xem mục Giới hạn trong đề cương. |

## D. Phương pháp học máy và giải thích mô hình

| # | Nguồn | Vai trò trong dự án |
|---|---|---|
| [22] | Saito T., Rehmsmeier M. (2015). *The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets.* PLOS ONE, 10(3), e0118432. <https://doi.org/10.1371/journal.pone.0118432> | Căn cứ chọn AUC-PR làm thước đo chính |
| [23] | Chawla N. V. và cs. (2002). *SMOTE: Synthetic Minority Over-sampling Technique.* JAIR, 16, 321-357. <https://doi.org/10.1613/jair.953> | Chiến lược SMOTE trong Giai đoạn 0 |
| [24] | He H. và cs. (2008). *ADASYN: Adaptive synthetic sampling approach for imbalanced learning.* IEEE IJCNN. <https://doi.org/10.1109/IJCNN.2008.4633969> | Chiến lược ADASYN trong Giai đoạn 0 |
| [25] | van den Goorbergh R. và cs. (2022). *The harm of class imbalance corrections for risk prediction models: illustration and simulation using logistic regression.* JAMIA, 29(9), 1525-1534. <https://doi.org/10.1093/jamia/ocac093> | Cho thấy các kỹ thuật cân bằng lớp làm sai lệch xác suất dự đoán mà không cải thiện khả năng phân biệt - cùng hướng với kết quả Giai đoạn 0 của dự án |
| [26] | Chen T., Guestrin C. (2016). *XGBoost: A Scalable Tree Boosting System.* KDD '16. <https://doi.org/10.1145/2939672.2939785> | Mô hình ứng viên |
| [27] | Ke G. và cs. (2017). *LightGBM: A Highly Efficient Gradient Boosting Decision Tree.* NeurIPS 30. <https://papers.nips.cc/paper/6907-lightgbm-a-highly-efficient-gradient-boosting-decision-tree> | Mô hình cuối |
| [28] | Akiba T. và cs. (2019). *Optuna: A Next-generation Hyperparameter Optimization Framework.* KDD '19. <https://doi.org/10.1145/3292500.3330701> | Tinh chỉnh siêu tham số |
| [29] | Lundberg S. M., Lee S.-I. (2017). *A Unified Approach to Interpreting Model Predictions.* NeurIPS 30. <https://papers.nips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions> | Cơ sở lý thuyết của SHAP |
| [30] | Lundberg S. M. và cs. (2020). *From local explanations to global understanding with explainable AI for trees.* Nature Machine Intelligence, 2, 56-67. <https://doi.org/10.1038/s42256-019-0138-9> | TreeSHAP, gồm biến thể can thiệp dùng trong `explanation_engine.py` |
| [31] | Ribeiro M. T., Singh S., Guestrin C. (2016). *"Why Should I Trust You?": Explaining the Predictions of Any Classifier.* KDD '16. <https://doi.org/10.1145/2939672.2939778> | LIME - đối chứng |
| [32] | Ribeiro M. T., Singh S., Guestrin C. (2018). *Anchors: High-Precision Model-Agnostic Explanations.* AAAI-18. <https://doi.org/10.1609/aaai.v32i1.11491> | Anchor - luật NẾU-THÌ |
| [33] | Mitchell M. và cs. (2019). *Model Cards for Model Reporting.* FAT* '19. <https://doi.org/10.1145/3287560.3287596> | Khuôn mẫu của `reports/model_card.md` |

*Các mục ở phần C và D được trích theo thông tin thư mục chuẩn (Thư mục).*

## E. Tài liệu công cụ

| Công cụ | Tài liệu |
|---|---|
| scikit-learn | <https://scikit-learn.org/stable/> |
| imbalanced-learn | <https://imbalanced-learn.org/stable/> |
| SHAP | <https://shap.readthedocs.io/> |
| Streamlit (gồm kiểm thử ứng dụng `AppTest`) | <https://docs.streamlit.io/> |
| Plotly | <https://plotly.com/python/> |
| Anthropic API (Claude) | <https://platform.claude.com/docs> |

---

## Bản đồ áp dụng nhanh

| Thành phần giao diện | Nguồn chính |
|---|---|
| Hộp cảnh báo đầu trang | [1] [3] |
| Con số chính + câu "trong 100 người" + lưới 100 chấm | [7] [8] [9] |
| Thang ba nhóm với biểu tượng và nhãn | [5] [8] |
| Thẻ hướng dẫn theo nhóm | [2] |
| Biểu đồ đóng góp + bảng số liệu | [4] [5] [15] |
| Nhãn đối chiếu khuyến cáo y khoa | [4] [11] [16] [17] |
| Mô phỏng "thử thay đổi" | [4] |
| Hội thoại với trợ lý, hiển thị lượt chạy công cụ | [3] [12] [14] |
| Thẻ "Về mô hình và dữ liệu" | [3] [12] [18] [33] |
| Màu, tương phản, chủ đề | [5] [6] [13] |
