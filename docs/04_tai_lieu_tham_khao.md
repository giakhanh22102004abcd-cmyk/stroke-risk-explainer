# Tài liệu tham khảo

Mục 1 đến 4 trùng với danh sách nguồn mà ứng dụng hiển thị ở trang Tiêu chí và bằng chứng (`content.SOURCES`) và với nguồn của từng khuyến cáo trong `guidelines.py`. Mục 5 là nguồn của hình 3D (`mechanism.SOURCES`).

## 1. Dữ liệu

| Nguồn | Dùng vào việc gì |
|---|---|
| [CDC - SMART: BRFSS City and County Data (2019, 2021, 2023, 2025)](https://www.cdc.gov/brfss/smart/Smart_data.htm) | Hồ sơ sức khỏe của hơn 810.000 người trưởng thành tại các vùng đô thị Hoa Kỳ; phần mềm học từ ba năm đầu và được thử lại trên toàn bộ năm 2025. |
| [US EPA - AirData (Air Quality System), 2016-2024](https://aqs.epa.gov/aqsweb/airdata/download_files.html) | Bụi mịn PM2.5, ozone, NO2, nhiệt độ và số ngày AQI xấu của từng vùng đô thị, trung bình 3 năm trước khảo sát. |

## 2. Khuyến cáo y khoa dùng để đối chiếu

| Nguồn | Dùng vào việc gì |
|---|---|
| [AHA/ASA 2024 - Guideline for the Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) | Tăng huyết áp, mỡ máu, đái tháo đường, hút thuốc, rượu bia, vận động, BMI. |
| [CDC - Risk Factors for Stroke](https://www.cdc.gov/stroke/risk-factors/index.html) | Tuổi, giới tính, bệnh tim mạch. |
| [WHO - Global Air Quality Guidelines 2021](https://www.who.int/publications/i/item/9789240034228) | Mốc an toàn của PM2.5 và NO2. |
| [AHA 2020 - Personal-Level Protective Actions Against Particulate Matter Air Pollution Exposure](https://www.ahajournals.org/doi/10.1161/CIR.0000000000000931) | Việc cá nhân và nơi làm việc có thể làm để giảm phơi nhiễm bụi mịn. |
| [Yuan và cs. (2019) - Long-term exposure to PM2.5 and stroke: a systematic review and meta-analysis of cohort studies, Environmental Research](https://pubmed.ncbi.nlm.nih.gov/31326714/) | Tổng hợp các nghiên cứu thuần tập: nguy cơ đột quỵ tăng khoảng 11% cho mỗi 5 µg/m³ bụi mịn PM2.5 dài hạn. |
| [Alexeeff và cs. (2021) - Long-Term PM2.5 Exposure and Risks of Ischemic Heart Disease and Stroke Events: Review and Meta-Analysis, JAHA](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7955467/) | Phân tích gộp độc lập, cùng kết luận về chiều và cỡ tác động của bụi mịn lên đột quỵ. |
| [WHO - Obesity and overweight](https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight) | Phân loại BMI. |

## 3. Phương pháp

| Nguồn | Dùng vào việc gì |
|---|---|
| [Ke và cs. (2017) - LightGBM, NeurIPS](https://papers.nips.cc/paper/6907-lightgbm-a-highly-efficient-gradient-boosting-decision-tree) | Mô hình ước tính nguy cơ. |
| [Gorishniy và cs. (2021) - Revisiting Deep Learning Models for Tabular Data, NeurIPS](https://arxiv.org/abs/2106.11959) | FT-Transformer: mô hình học sâu đối chứng. |
| [Lundberg, Lee (2017) - SHAP, NeurIPS](https://papers.nips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions) | Giải thích từng yếu tố đóng góp bao nhiêu vào con số. |
| [Vickers, Elkin (2006) - Decision Curve Analysis, Medical Decision Making](https://doi.org/10.1177/0272989X06295361) | Đánh giá lợi ích ròng của việc dùng mô hình để ra quyết định. |
| [Ribeiro và cs. (2016) - LIME, KDD](https://doi.org/10.1145/2939672.2939778) | Phương pháp độc lập thứ nhất để kiểm tra chéo lời giải thích. |
| [Ribeiro và cs. (2018) - Anchors, AAAI](https://doi.org/10.1609/aaai.v32i1.11491) | Phương pháp độc lập thứ hai: luật NẾU-THÌ giữ nguyên quyết định sàng lọc. |
| [Collins và cs. (2024) - TRIPOD+AI, BMJ](https://www.bmj.com/content/385/bmj-2023-078378) | Chuẩn báo cáo mô hình dự đoán lâm sàng; thẻ mô hình viết theo chuẩn này. |

## 4. Nguồn đối chiếu của từng yếu tố

Mỗi yếu tố đầu vào được đối chiếu với một nguồn; yếu tố nào không có khuyến cáo định hướng thì ứng dụng không viết nó thành lý do.

| Yếu tố | Nguồn |
|---|---|
| Tuổi | [CDC - Risk Factors for Stroke](https://www.cdc.gov/stroke/risk-factors/index.html) |
| Giới tính | [CDC - Risk Factors for Stroke](https://www.cdc.gov/stroke/risk-factors/index.html) |
| Chỉ số khối cơ thể (BMI) | [WHO - phân loại BMI; AHA/ASA 2024 Primary Prevention of Stroke](https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight) |
| Tăng huyết áp | [AHA/ASA 2024 Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) |
| Mỡ máu cao | [AHA/ASA 2024 Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) |
| Đái tháo đường | [AHA/ASA 2024 Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) |
| Từng nhồi máu cơ tim | [CDC - Risk Factors for Stroke](https://www.cdc.gov/stroke/risk-factors/index.html) |
| Bệnh mạch vành | [CDC - Risk Factors for Stroke](https://www.cdc.gov/stroke/risk-factors/index.html) |
| Bệnh thận mạn | [Lee M. và cs., BMJ 2010;341:c4249](https://doi.org/10.1136/bmj.c4249) |
| Bệnh phổi tắc nghẽn mạn tính | [Feary J.R. và cs., Thorax 2010;65:956-962](https://doi.org/10.1136/thx.2009.128082) |
| Rối loạn trầm cảm | [Pan A. và cs., JAMA 2011;306:1241-1249](https://doi.org/10.1001/jama.2011.1282) |
| Hút thuốc | [AHA/ASA 2024 Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) |
| Uống rượu bia nhiều | [AHA/ASA 2024 Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) |
| Vận động thể lực | [AHA/ASA 2024 Primary Prevention of Stroke](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) |
| Bụi mịn PM2.5 | [WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020](https://www.who.int/publications/i/item/9789240034228) |
| Ozone mặt đất | [WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020](https://www.who.int/publications/i/item/9789240034228) (chỉ dùng làm bối cảnh) |
| Khí NO2 | [WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020](https://www.who.int/publications/i/item/9789240034228) |
| Ngày không khí xấu | [WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020](https://www.who.int/publications/i/item/9789240034228) |
| Nhiệt độ trung bình năm | Phân tích dữ liệu của dự án (chỉ dùng làm bối cảnh) |

## 5. Hình 3D: bệnh này dẫn tới đột quỵ thế nào

Hình minh hoạ kiến thức y khoa chung, không phải điều mô hình học được. Mỗi câu chuyện trong hình hiện nguồn của riêng nó; danh
sách dưới đây trùng với `mechanism.SOURCES`, `mechanism.COMMON_SOURCES` và `content.STROKE_FACTS`.

### Nguồn của từng câu chuyện

| Nguồn | Nội dung lấy từ nguồn | Câu chuyện |
|---|---|---|
| [Cipolla và cộng sự, J Cereb Blood Flow Metab 2018;38:2129-2149](https://doi.org/10.1177/0271678X18800589) | Tăng huyết áp làm tổn thương lớp lót, làm cứng động mạch lớn và hại mạch nhỏ trong não. | Tăng huyết áp |
| [Ettehad và cộng sự, Lancet 2016;387:957-967](https://doi.org/10.1016/S0140-6736(15)01225-8) | Hạ huyết áp tâm thu 10 mmHg: nguy cơ đột quỵ còn 0,73 lần. | Tăng huyết áp |
| [Hội Xơ vữa động mạch châu Âu, Eur Heart J 2017;38:2459-2472](https://doi.org/10.1093/eurheartj/ehx144) | Mỡ xấu (LDL) gây ra xơ vữa động mạch. | Mỡ máu cao |
| [Beckman và cộng sự, JAMA 2002;287:2570-2581](https://doi.org/10.1001/jama.287.19.2570) | Đái tháo đường làm hỏng mạch máu và thúc đẩy xơ vữa. | Đái tháo đường |
| [Messner và Bernhard, Arterioscler Thromb Vasc Biol 2014;34:509-515](https://doi.org/10.1161/ATVBAHA.113.300156) | Thuốc lá làm hỏng lớp lót mạch, khiến máu dễ đông; bỏ thuốc hiệu quả nhất. | Hút thuốc |
| [Lee và cộng sự, Stroke 2003;34:2475-2481](https://doi.org/10.1161/01.STR.0000091843.02517.9D) | Nguy cơ đột quỵ thấp hơn 20% ở người vận động vừa phải, 27% ở người vận động nhiều. | Ít vận động |
| [Phân tích gộp 97 nghiên cứu, Lancet 2014;383:970-983](https://doi.org/10.1016/S0140-6736(13)61836-X) | 76% phần nguy cơ đột quỵ do thừa cân đi qua huyết áp, mỡ máu và đường huyết. | Béo phì |
| [Toyoda và Ninomiya, Lancet Neurol 2014;13:823-833](https://doi.org/10.1016/S1474-4422(14)70026-2) | Bệnh thận mạn là yếu tố nguy cơ đã xác lập của đột quỵ, nặng hơn ở người châu Á. | Bệnh thận mạn |
| [Gansevoort và cộng sự, Lancet 2013;382:339-352](https://doi.org/10.1016/S0140-6736(13)60595-4) | Vì sao bệnh thận mạn làm hại tim mạch. | Bệnh thận mạn |
| [Austin và cộng sự, Clin Sci 2016;130:1039-1050](https://doi.org/10.1042/CS20160043) | Phổi tắc nghẽn mạn và đột quỵ: nghi do viêm toàn thân, cơ chế còn đang nghiên cứu. | Phổi tắc nghẽn mạn |
| [Tanimoto và cộng sự, Stroke 2005;36:2094-2098](https://doi.org/10.1161/01.STR.0000185337.82019.9e) | 25,4% người bệnh mạch vành cũng hẹp động mạch cảnh. | Bệnh mạch vành |
| [Hội Tim Hoa Kỳ, Circulation 2022;146:e205-e223](https://doi.org/10.1161/CIR.0000000000001092) | Cục máu đông trong tâm thất trái sau nhồi máu cơ tim. | Từng nhồi máu cơ tim |
| [Penninx, Neurosci Biobehav Rev 2017;74:277-286](https://doi.org/10.1016/j.neubiorev.2016.07.003) | Trầm cảm và tim mạch: hormone căng thẳng, viêm và lối sống. | Trầm cảm |
| [Pan và cộng sự, JAMA 2011;306:1241-1249](https://doi.org/10.1001/jama.2011.1282) | Người trầm cảm bị đột quỵ nhiều hơn 45%. | Trầm cảm |
| [Nghiên cứu INTERSTROKE, Neurology 2023;100:e142-e153](https://doi.org/10.1212/WNL.0000000000201388) | Uống nhiều rượu bia làm tăng cả tắc mạch lẫn vỡ mạch não. | Uống nhiều rượu bia |
| [Pantoni, Lancet Neurol 2010;9:689-701](https://doi.org/10.1016/S1474-4422(10)70104-6) | Bệnh mạch nhỏ trong não do tuổi và tăng huyết áp, có thể gây chảy máu. | Uống nhiều rượu bia, Huyết áp cao làm vỡ mạch |
| [Khuyến cáo AHA/ASA 2022](https://doi.org/10.1161/STR.0000000000000407) | Chảy máu trong não. | Huyết áp cao làm vỡ mạch |
| [Lakatta và Levy, Circulation 2003;107:139-146](https://doi.org/10.1161/01.cir.0000048892.83521.58) | Động mạch già đi mở đường cho bệnh mạch máu. | Tuổi từ 55 |
| [Hội Tim Hoa Kỳ, Circulation 2010;121:2331-2378](https://doi.org/10.1161/CIR.0b013e3181dbece1) | Bụi mịn PM2.5 và bệnh tim mạch. | Không khí ô nhiễm |

### Nguồn chung

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Zarins và cộng sự, Circ Res 1983;53:502-514](https://doi.org/10.1161/01.res.53.4.502) | Mảng xơ vữa dày nhất ở thành ngoài xoang cảnh, đối diện chỗ chia đôi. |
| [Krejza và cộng sự, Stroke 2006;37:1103-1105](https://doi.org/10.1161/01.STR.0000206440.48756.f7) | Đường kính động mạch cảnh. |
| [van der Zwan và cộng sự, J Neurosurg 1992;77:927-940](https://doi.org/10.3171/jns.1992.77.6.0927) | Vùng não của từng động mạch, và nó khác nhau ở mỗi người. |
| [Saver, Stroke 2006;37:263-266](https://doi.org/10.1161/01.STR.0000196957.55928.ab) | 1,9 triệu tế bào thần kinh mỗi phút. |
| [Khuyến cáo AHA/ASA 2026](https://doi.org/10.1161/STR.0000000000000513) | Mốc 4,5 giờ của thuốc tan cục máu đông. |
| [Khuyến cáo AHA/ASA 2024](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) | Dự phòng đột quỵ lần đầu. |
| [Thứ trưởng Bộ Y tế, hội nghị đột quỵ quốc tế, 5/11/2022](https://daibieunhandan.vn/moi-nam-viet-nam-khoang-200-000-ca-dot-quy-10296621.html) | Khoảng 200.000 ca mỗi năm ở Việt Nam. |
| [Tran và cộng sự, Global Epidemiology 2025;9:100199](https://doi.org/10.1016/j.gloepi.2025.100199) | 222 ca mới trên 100.000 người Việt trong năm 2019. |

### Phần "Phần lớn nguy cơ sửa được" của trang giới thiệu

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [INTERSTROKE, Lancet 2016;388:761-775](https://doi.org/10.1016/S0140-6736(16)30506-2) | Mười yếu tố gắn với 90,7% nguy cơ đột quỵ của cả dân số, riêng Đông Nam Á là 97,4%. Nghiên cứu so 26.919 người ở 32 nước; phần của các yếu tố chồng lên nhau, nên cộng lại quá 100%. |
| [Ettehad và cộng sự, Lancet 2016;387:957-967](https://doi.org/10.1016/S0140-6736(15)01225-8) | Hạ huyết áp tâm thu 10 mmHg thì nguy cơ đột quỵ còn 0,73 lần (khoảng tin cậy 95%: 0,68 đến 0,77), gộp từ các thử nghiệm điều trị. Mức hạ và cách điều trị ở từng người do bác sĩ quyết định. |

### Hình và phần mềm vẽ

| Nguồn | Dùng vào việc gì |
|---|---|
| [Z-Anatomy](https://www.z-anatomy.com/), dựng từ [BodyParts3D](https://lifesciencedb.jp/bp3d/) của The Database Center for Life Science | Lưới giải phẫu của não, sọ, tim, phổi, gan, tụy, thận, mạch máu và da (CC BY-SA 4.0). |
| [Atlas giải phẫu đầu cổ của Netter, bản đăng trên xray.vn](https://xray.vn/atlas-dau-co-netter-v6/) | Đối chiếu tên và đường đi của các động mạch (hình 34, 138, 140 và 142 trên trang đó). Atlas có bản quyền nên không hình nào được dùng lại. |
| [three.js](https://github.com/mrdoob/three.js) | Thư viện vẽ 3D trong trình duyệt (MIT). |
