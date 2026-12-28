# Tài liệu tham khảo

Mục 1 đến 4 trùng với danh sách nguồn mà ứng dụng hiển thị ở trang Tiêu chí và bằng chứng (`content.SOURCES`) và với nguồn của từng khuyến cáo trong `guidelines.py`. Mục 5 là nguồn của hình 3D (`mechanism.SOURCES`).

## 1. Dữ liệu

| Nguồn | Dùng vào việc gì |
|---|---|
| [CDC - SMART: BRFSS City and County Data (2019, 2021, 2023, 2025)](https://www.cdc.gov/brfss/smart/Smart_data.htm) | Hồ sơ sức khỏe của hơn 810.000 người trưởng thành tại các vùng đô thị Hoa Kỳ; phần mềm học từ ba năm đầu và được thử lại trên toàn bộ năm 2025. |
| [US EPA - AirData (Air Quality System), 2016-2024](https://aqs.epa.gov/aqsweb/airdata/download_files.html) | Bụi mịn PM2.5, ozone, NO2, nhiệt độ và số ngày AQI xấu của từng vùng đô thị, trung bình 3 năm trước khảo sát. |

Tỉ lệ bệnh nền và thuốc lá ở Việt Nam, dùng cho phép giả lập, lấy từ sáu bài báo có bình duyệt, đều đọc bản đầy đủ: danh sách ở
[mục 8.4 của tài liệu huấn luyện](02_huan_luyen_va_kiem_dinh.md#84-giả-lập-bệnh-nền-và-thuốc-lá-như-người-việt).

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
| [Collins và cs. (2016) - cỡ mẫu khi kiểm chứng mô hình, Statistics in Medicine](https://doi.org/10.1002/sim.6787) | Cần ít nhất 100 ca, tốt nhất từ 200, mới kết luận khi thử ở nơi khác. Với 100 ca, hơn 80% số lần thử cho chỉ số C lệch không quá 5% so với số thật (đọc bản đầy đủ). |
| [Vergouwe và cs. (2005) - cỡ mẫu khi kiểm chứng mô hình, Journal of Clinical Epidemiology](https://doi.org/10.1016/j.jclinepi.2004.06.017) | Cùng mốc 100 ca (đọc phần tóm tắt). |
| [Agresti, Min (2005) - khoảng tin cậy cho hai tỉ lệ so cặp, Statistics in Medicine](https://doi.org/10.1002/sim.1781) | So hai cách xếp trên chính những người từng đột quỵ (đọc phần tóm tắt). |
| [Yamanashi và cs. (2016) - đột quỵ lần đầu ở Nha Trang, PLoS One](https://doi.org/10.1371/journal.pone.0160665) | Số ca mới theo tuổi ở Việt Nam, dùng để thử sửa bước tuổi của phần mềm; phép thử không qua (`02_huan_luyen_va_kiem_dinh.md`, mục 8.7) |
| [D'Agostino và cs. (2008) - thang Framingham cho tuyến ban đầu, Circulation](https://doi.org/10.1161/CIRCULATIONAHA.107.699579) | Thang có sẵn để so với phần mềm trên người chưa đột quỵ, được theo dõi tới 20 năm; hệ số đọc ở trang của Framingham Heart Study |
| [DeLong và cs. (1988) - so sánh AUC, Biometrics](https://doi.org/10.2307/2531595) | Khoảng tin cậy của AUC khi tự chấm trên danh sách. |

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
| [Thử nghiệm PROGRESS, Stroke 2004;35:116-121](https://doi.org/10.1161/01.STR.0000106480.76217.6F) | Hạ huyết áp ở người từng đột quỵ: chảy máu não giảm 50%, tắc mạch não giảm 24%. | Huyết áp cao làm vỡ mạch |
| [Cholesterol Treatment Trialists, Lancet 2010;376:1670-1681](https://doi.org/10.1016/S0140-6736(10)61350-5) | Mỡ xấu (LDL) hạ 1 mmol/L: đột quỵ giảm 16%. | Mỡ máu cao |
| [Emdin và cộng sự, JAMA 2015;313:603-615](https://doi.org/10.1001/jama.2014.18574) | Người đái tháo đường típ 2, huyết áp tâm thu hạ 10 mmHg: nguy cơ đột quỵ còn 0,73 lần. | Đái tháo đường |
| [Jeong và cộng sự, Eur Heart J 2021;42:4141-4153](https://doi.org/10.1093/eurheartj/ehab578) | Bỏ hẳn thuốc lá: nguy cơ đột quỵ còn 0,77 lần; chỉ hút bớt thì chưa thấy giảm. | Hút thuốc |
| [Neter và cộng sự, Hypertension 2003;42:878-884](https://doi.org/10.1161/01.HYP.0000094221.86888.AE) | Giảm 5,1 kg: huyết áp tâm thu hạ 4,4 mmHg. | Béo phì |
| [Thử nghiệm SHARP, Lancet 2011;377:2181-2192](https://doi.org/10.1016/S0140-6736(11)60739-3) | Người bệnh thận mạn uống thuốc hạ mỡ máu: đột quỵ không do chảy máu còn 0,75 lần. | Bệnh thận mạn |
| [Thử nghiệm SUMMIT, Heart 2017;103:1536-1542](https://doi.org/10.1136/heartjnl-2016-310897) | Thuốc hít cho người phổi tắc nghẽn mạn chưa làm giảm biến cố tim mạch, kể cả đột quỵ. | Phổi tắc nghẽn mạn |
| [Dagenais và cộng sự, Lancet 2006;368:581-588](https://doi.org/10.1016/S0140-6736(06)69201-5) | Thuốc ức chế men chuyển ở người bệnh mạch máu ổn định: đột quỵ 2,2% so với 2,8%. | Bệnh mạch vành |
| [Antithrombotic Trialists, Lancet 2009;373:1849-1860](https://doi.org/10.1016/S0140-6736(09)60503-1) | Aspirin ở người từng nhồi máu cơ tim hoặc đột quỵ: nguy cơ đột quỵ còn 0,81 lần. | Từng nhồi máu cơ tim |
| [Patrono, J Am Coll Cardiol 2015;66:74-85](https://doi.org/10.1016/j.jacc.2015.05.012) | Aspirin liều thấp khoá men COX-1 của tiểu cầu rất lâu, nên tiểu cầu ít hoạt hoá và ít kết dính. | Từng nhồi máu cơ tim |
| [Gilsanz và cộng sự, J Am Heart Assoc 2015;4:e001923](https://doi.org/10.1161/JAHA.115.001923) | Hết triệu chứng trầm cảm trong 2 năm, nguy cơ đột quỵ vẫn cao hơn. | Trầm cảm |
| [Roerecke và cộng sự, Lancet Public Health 2017;2:e108-e120](https://doi.org/10.1016/S2468-2667(17)30003-8) | Người uống từ 6 ly mỗi ngày bớt một nửa: huyết áp tâm thu hạ 5,5 mmHg. | Uống nhiều rượu bia |
| [Nghiên cứu INTERSTROKE, Lancet 2016;388:761-775](https://doi.org/10.1016/S0140-6736(16)30506-2) | Mười yếu tố thay đổi được gắn với 90,0% nguy cơ đột quỵ ở người trên 55 tuổi. | Tuổi từ 55 |
| [Walzer và cộng sự, Hypertension 2020;76:44-50](https://doi.org/10.1161/HYPERTENSIONAHA.119.14456) | Lọc không khí trong nhà: huyết áp tâm thu hạ khoảng 4 mmHg. | Không khí ô nhiễm |
| [Kaufman và cộng sự, Lancet 2016;388:696-704](https://doi.org/10.1016/S0140-6736(16)00378-0) | Theo dõi 10 năm: nơi nhiều bụi mịn hơn, vôi ở động mạch vành tăng nhanh hơn; thành động mạch cảnh thì chưa thấy dày lên nhanh hơn. | Không khí ô nhiễm |
| [Takano và cộng sự, Environ Res 2019;173:23-32](https://doi.org/10.1016/j.envres.2019.03.006) | Phổi người thành phố có đốm than, nhiều hơn khi mỗi ngày ở ngoài đường lâu hơn. | Không khí ô nhiễm |
| [Hội Xơ vữa động mạch châu Âu, Eur Heart J 2017;38:2459-2472](https://doi.org/10.1093/eurheartj/ehx144) | Mỡ xấu (LDL) gây ra xơ vữa động mạch. | Mỡ máu cao |
| [Hội Xơ vữa động mạch châu Âu, Eur Heart J 2020;41:2313-2330](https://doi.org/10.1093/eurheartj/ehz962) | Mảng xơ vữa bắt đầu: mỡ xấu chui qua lớp lót rồi mắc lại, bạch cầu ăn mỡ thành tế bào bọt. | Tăng huyết áp, Mỡ máu cao, Đái tháo đường, Hút thuốc, Không khí ô nhiễm |
| [Nielsen, Atherosclerosis 1996;123:1-15](https://doi.org/10.1016/0021-9150(96)05802-9) | Mỡ xấu vào thành mạch nhiều hay ít: do nồng độ trong máu và do lớp lót; huyết áp cao và khói thuốc có thể làm lớp lót dễ lọt hơn. | Tăng huyết áp, Hút thuốc |
| [Kornerup và cộng sự, Arterioscler Thromb Vasc Biol 2002;22:1168-1174](https://doi.org/10.1161/01.ATV.0000022849.26083.FA) | Người đái tháo đường típ 2: mỡ xấu lọt khỏi lòng mạch 5,4% mỗi giờ, người khoẻ 4,1%. | Đái tháo đường |
| [Ritt và cộng sự, J Hypertens 2008;26:1427-1434](https://doi.org/10.1097/HJH.0b013e3282ffdc66) | Mạch nhỏ ở đáy mắt người tăng huyết áp chưa uống thuốc: thành dày so với lòng mạch 0,36, người khoẻ 0,28. | Tăng huyết áp |
| [Park và Schiffrin, J Hypertens 2001;19:921-930](https://doi.org/10.1097/00004872-200105000-00013) | Mạch nhỏ hẹp lại là tổn thương hay gặp nhất ở người tăng huyết áp nhẹ. | Tăng huyết áp |
| [Barton và cộng sự, J Hypertens 2007;25:2117-2124](https://doi.org/10.1097/HJH.0b013e32829baae7) | Một phần người trầm cảm có thần kinh giao cảm hoạt động rất mạnh; chữa bằng thuốc thì giảm lại. | Trầm cảm |
| [Husain và cộng sự, World J Cardiol 2014;6:245-252](https://doi.org/10.4330/wjc.v6.i5.245) | Vì sao rượu bia làm huyết áp tăng: chưa rõ hết, một phần là do mạch kém giãn. | Uống nhiều rượu bia |
| [O'Rourke và Hashimoto, J Am Coll Cardiol 2007;50:1-13](https://doi.org/10.1016/j.jacc.2006.12.050) | Khoảng 30 triệu nhịp mỗi năm làm lá đàn hồi mỏi rồi đứt, động mạch cứng lại. | Tuổi từ 55 |
| [Fritze và cộng sự, J Vasc Res 2012;49:77-86](https://doi.org/10.1159/000331278) | 119 mẫu động mạch chủ của người 40-86 tuổi: càng lớn tuổi, lá đàn hồi càng đứt nhiều. | Tuổi từ 55 |
| [Goldstein và Brown, Cell 2015;161:161-172](https://doi.org/10.1016/j.cell.2015.01.036) | Mỡ xấu (LDL) rời khỏi máu phần lớn qua thụ thể ở gan; thụ thể tụ ở các hố nhỏ, bắt mỡ rồi chìm vào trong tế bào. | Mỡ máu cao |
| [Reihnér và cộng sự, N Engl J Med 1990;323:224-228](https://doi.org/10.1056/NEJM199007263230403) | Uống pravastatin 3 tuần: thụ thể bắt mỡ xấu ở gan tăng 180%, mỡ xấu trong máu giảm 39%. | Mỡ máu cao |
| [Mustad và cộng sự, J Lipid Res 1997;38:459-468](https://pubmed.ncbi.nlm.nih.gov/9101427/) | Ăn ít mỡ no (từ 15% xuống 6% năng lượng): thụ thể bắt mỡ xấu tăng 10,5%, mỡ xấu trong máu giảm 11,8%. | Mỡ máu cao |
| [Ochs và cộng sự, Am J Respir Crit Care Med 2004;169:120-124](https://doi.org/10.1164/rccm.200308-1107OC) | Phổi người có khoảng 480 triệu túi khí, mỗi túi rộng chừng 0,2 mm. | Hút thuốc, phổi tắc nghẽn mạn |
| [Knudsen và Ochs, Histochem Cell Biol 2018;150:661-676](https://doi.org/10.1007/s00418-018-1747-9) | Lớp ngăn không khí với máu ở phổi người dày khoảng 2 phần nghìn mm. | Hút thuốc, không khí ô nhiễm |
| [Miller và cộng sự, ACS Nano 2017;11:4542-4552](https://doi.org/10.1021/acsnano.6b08551) | Hạt cực nhỏ hít vào thì có mặt trong máu, và nằm cả trong mảng xơ vữa lấy ra từ động mạch cổ. | Không khí ô nhiễm |
| [Gan và cộng sự, Thorax 2004;59:574-580](https://doi.org/10.1136/thx.2003.019588) | Người bị phổi tắc nghẽn mạn có nhiều chất gây viêm trong máu hơn. | Phổi tắc nghẽn mạn |
| [Spalding và cộng sự, Nature 2008;453:783-787](https://doi.org/10.1038/nature06902) | Ở người lớn, số tế bào mỡ gần như không đổi dù béo lên hay gầy đi; béo lên là do tế bào to ra. | Béo phì |
| [Cinti và cộng sự, J Lipid Res 2005;46:2347-2355](https://doi.org/10.1194/jlr.M500294-JLR200) | Tế bào mỡ càng to càng dễ chết; hơn 90% bạch cầu trong mô mỡ nằm quanh tế bào đã chết. | Béo phì |
| [Denic và cộng sự, J Am Soc Nephrol 2017;28:313-320](https://doi.org/10.1681/ASN.2016020154) | Mỗi thận của người 18-29 tuổi có khoảng 990.000 cầu thận còn tốt, tới 70-75 tuổi còn khoảng 520.000. | Bệnh thận mạn |
| [Keller và cộng sự, N Engl J Med 2003;348:101-108](https://doi.org/10.1056/NEJMoa020549) | Người tăng huyết áp có số cầu thận chỉ bằng nửa người khoẻ cùng tuổi. | Bệnh thận mạn |
| [Cabrera và cộng sự, Proc Natl Acad Sci USA 2006;103:2334-2339](https://doi.org/10.1073/pnas.0510790103) | Đảo tụy của người: khoảng 55% là tế bào beta, nằm xen lẫn và phần lớn sát mao mạch. | Đái tháo đường |
| [Rahier và cộng sự, Diabetes Obes Metab 2008;10 (phụ bản 4):32-42](https://doi.org/10.1111/j.1463-1326.2008.00969.x) | Đái tháo đường típ 2, tế bào beta mất dần: ít hơn 24% ở người bệnh dưới 5 năm, ít hơn 54% ở người bệnh trên 15 năm. | Đái tháo đường |
| [Garvey và cộng sự, J Clin Invest 1998;101:2377-2386](https://doi.org/10.1172/JCI1557) | Insulin gọi cửa cho đường (GLUT4) ra màng sợi cơ: gấp 2,8 lần ở người khoẻ, chỉ 1,5 lần ở người đái tháo đường. | Đái tháo đường |
| [Beckman và cộng sự, JAMA 2002;287:2570-2581](https://doi.org/10.1001/jama.287.19.2570) | Đái tháo đường làm hỏng mạch máu và thúc đẩy xơ vữa. | Đái tháo đường |
| [Messner và Bernhard, Arterioscler Thromb Vasc Biol 2014;34:509-515](https://doi.org/10.1161/ATVBAHA.113.300156) | Thuốc lá làm hỏng lớp lót mạch, khiến máu dễ đông; bỏ thuốc hiệu quả nhất. | Hút thuốc |
| [Kennedy và cộng sự, Diabetes 1999;48:1192-1197](https://doi.org/10.2337/diabetes.48.5.1192) | Vận động làm cơ tự đưa thêm cửa cho đường ra màng, cả ở người đái tháo đường. | Ít vận động |
| [Lee và cộng sự, Stroke 2003;34:2475-2481](https://doi.org/10.1161/01.STR.0000091843.02517.9D) | Nguy cơ đột quỵ thấp hơn 20% ở người vận động vừa phải, 27% ở người vận động nhiều. | Ít vận động |
| [Phân tích gộp 97 nghiên cứu, Lancet 2014;383:970-983](https://doi.org/10.1016/S0140-6736(13)61836-X) | 76% phần nguy cơ đột quỵ do thừa cân đi qua huyết áp, mỡ máu và đường huyết. | Béo phì |
| [Toyoda và Ninomiya, Lancet Neurol 2014;13:823-833](https://doi.org/10.1016/S1474-4422(14)70026-2) | Bệnh thận mạn là yếu tố nguy cơ đã xác lập của đột quỵ, nặng hơn ở người châu Á. | Bệnh thận mạn |
| [Gansevoort và cộng sự, Lancet 2013;382:339-352](https://doi.org/10.1016/S0140-6736(13)60595-4) | Vì sao bệnh thận mạn làm hại tim mạch. | Bệnh thận mạn |
| [Pelisek và cộng sự, Eur J Vasc Endovasc Surg 2010;39:11-16](https://doi.org/10.1016/j.ejvs.2009.09.024) | Mảng xơ vữa ở cổ của người bệnh thận mạn nhiều vôi hơn và hay nứt hơn. | Bệnh thận mạn |
| [Austin và cộng sự, Clin Sci 2016;130:1039-1050](https://doi.org/10.1042/CS20160043) | Phổi tắc nghẽn mạn và đột quỵ: nghi do viêm toàn thân, cơ chế còn đang nghiên cứu. | Phổi tắc nghẽn mạn |
| [Uren và cộng sự, N Engl J Med 1994;330:1782-1788](https://doi.org/10.1056/NEJM199406233302503) | Người có một chỗ hẹp mạch vành: lúc nghỉ máu tới cơ tim vẫn như người khoẻ; khi cần nhiều máu thì từ mức hẹp 40% đã kém dần. | Bệnh mạch vành |
| [Jeremias và cộng sự, Atherosclerosis 2000;152:209-215](https://doi.org/10.1016/s0021-9150(99)00461-x) | Siêu âm trong lòng mạch vành: 63% mảng xơ vữa mọc lệch nằm về phía cơ tim. | Bệnh mạch vành |
| [Tanimoto và cộng sự, Stroke 2005;36:2094-2098](https://doi.org/10.1161/01.STR.0000185337.82019.9e) | 25,4% người bệnh mạch vành cũng hẹp động mạch cảnh. | Bệnh mạch vành |
| [Hội Tim Hoa Kỳ, Circulation 2022;146:e205-e223](https://doi.org/10.1161/CIR.0000000000001092) | Cục máu đông trong tâm thất trái sau nhồi máu cơ tim. | Từng nhồi máu cơ tim |
| [Mena và cộng sự, Acta Neuropathologica 2004;108:524-530](https://doi.org/10.1007/s00401-004-0918-z) | Ổ nhồi máu não cũ: mô chết được dọn dần, để lại hốc và sẹo; 137 ca, từ 1 ngày tới 53 năm. | Đã từng đột quỵ |
| [Hara, Journal of Nippon Medical School 2015;82:4-13](https://doi.org/10.1272/jnms.82.4) | Sau tổn thương, vùng não còn lành sắp xếp lại và làm thay được một phần; tập luyện giúp việc đó. | Đã từng đột quỵ |
| [Peng và cộng sự, Stroke 2022;53:2538-2548](https://doi.org/10.1161/STROKEAHA.121.038155) | 313.162 người đột quỵ lần đầu ở Úc và New Zealand: 11,0% bị lại sau 1 năm, 19,8% sau 5 năm, 26,8% sau 10 năm. | Đã từng đột quỵ |
| [Pham và cộng sự, Nutrients 2023;15:2305](https://doi.org/10.3390/nu15102305) | 951 người nằm viện vì đột quỵ ở 6 bệnh viện Việt Nam: 17,5% là bị lại; người tăng huyết áp hay bị lại hơn, OR 1,93. | Đã từng đột quỵ |
| [Lee và cộng sự, Journal of the American Heart Association 2017;6:e005658](https://doi.org/10.1161/JAHA.117.005658) | 45.151 người tắc mạch não ở Đài Loan: thôi thuốc statin thì hay bị lại hơn, aHR 1,42 (KTC 95%: 1,28-1,57). | Đã từng đột quỵ |
| [Thử nghiệm PROGRESS, Lancet 2001;358:1033-1041](https://doi.org/10.1016/S0140-6736(01)06178-5) | Hạ huyết áp ở 6.105 người từng đột quỵ hoặc thiếu máu não thoáng qua: đột quỵ lần nữa giảm 28%. | Đã từng đột quỵ |
| [Khuyến cáo ACC/AHA 2023, Circulation 2024;149:e1-e156](https://doi.org/10.1161/CIR.0000000000001193) | Rung nhĩ: cục máu đông hay hình thành nhất ở tiểu nhĩ trái; thuốc chống đông khi nguy cơ đột quỵ từ 2% một năm. | Rung nhĩ |
| [Phong và cộng sự, J Clin Med 2023;12:5516](https://doi.org/10.3390/jcm12175516) | Bệnh viện Bạch Mai: 369 trong 2.038 người đột quỵ thiếu máu não hoặc thiếu máu não thoáng qua có rung nhĩ (18,1%). | Rung nhĩ |
| [Wysokinski và cộng sự, J Thromb Haemost 2004;2:1637-1644](https://doi.org/10.1111/j.1538-7836.2004.00899.x) | Cục máu của 22 người rung nhĩ: phần sợi tơ (fibrin) nhiều hơn phần tiểu cầu. | Rung nhĩ |
| [Hart và cộng sự, Ann Intern Med 2007;146:857-867](https://doi.org/10.7326/0003-4819-146-12-200706190-00007) | Người rung nhĩ uống warfarin chỉnh liều: đột quỵ giảm 64%. | Rung nhĩ |
| [Penninx, Neurosci Biobehav Rev 2017;74:277-286](https://doi.org/10.1016/j.neubiorev.2016.07.003) | Trầm cảm và tim mạch: hormone căng thẳng, viêm và lối sống. | Trầm cảm |
| [Ulrich-Lai và Herman, Nat Rev Neurosci 2009;10:397-409](https://doi.org/10.1038/nrn2647) | Não báo tuyến thượng thận qua tuỷ sống khi căng thẳng. | Trầm cảm |
| [Pan và cộng sự, JAMA 2011;306:1241-1249](https://doi.org/10.1001/jama.2011.1282) | Người trầm cảm bị đột quỵ nhiều hơn 45%. | Trầm cảm |
| [Nghiên cứu INTERSTROKE, Neurology 2023;100:e142-e153](https://doi.org/10.1212/WNL.0000000000201388) | Uống nhiều rượu bia làm tăng cả tắc mạch lẫn vỡ mạch não. | Uống nhiều rượu bia |
| [Pantoni, Lancet Neurol 2010;9:689-701](https://doi.org/10.1016/S1474-4422(10)70104-6) | Bệnh mạch nhỏ trong não do tuổi và tăng huyết áp, có thể gây chảy máu. | Uống nhiều rượu bia, Huyết áp cao làm vỡ mạch |
| [Takebayashi và Kaneko, Stroke 1983;14:28-36](https://doi.org/10.1161/01.str.14.1.28) | 48 mạch nhỏ bị vỡ ở người huyết áp cao: 46 mạch có cơ trơn teo và đứt đoạn, nằm ở chỗ chia nhánh hoặc gần đó. | Uống nhiều rượu bia, Huyết áp cao làm vỡ mạch |
| [Wardlaw và cộng sự, Lancet Neurol 2013;12:483-497](https://doi.org/10.1016/S1474-4422(13)70060-7) | Tắc mạch nhỏ trong não: ổ chết dưới 20 mm, khoảng 1/4 số ca tắc mạch não. | Tắc mạch nhỏ vì huyết áp |
| [SPS3 Study Group, Lancet 2013;382:507-515](https://doi.org/10.1016/S0140-6736(13)60852-1) | Hạ huyết áp sau khi bị tắc mạch nhỏ. | Tắc mạch nhỏ vì huyết áp |
| [Banerjee và Chimowitz, Circ Res 2017;120:502-513](https://doi.org/10.1161/CIRCRESAHA.116.308441) | Mảng xơ vữa ở mạch lớn trong sọ: máu đông tại chỗ, và những đường khác làm tắc mạch não. | Hẹp mạch ngay trong sọ |
| [Nghiên cứu CICAS, Stroke 2014;45:663-669](https://doi.org/10.1161/STROKEAHA.113.003508) | 46,6% trong 2.864 người Trung Quốc vừa thiếu máu não có mạch trong sọ hẹp từ một nửa trở lên. | Hẹp mạch ngay trong sọ |
| [Sun và cộng sự, Eur J Neurol 2020;27:729-735](https://doi.org/10.1111/ene.14144) | Người Trung Quốc từ 40 tuổi chưa đột quỵ: 7,6% đã hẹp mạch trong sọ; tăng huyết áp và đái tháo đường đều gắn với chỗ hẹp đó. | Hẹp mạch ngay trong sọ |
| [Thử nghiệm SAMMPRIS, N Engl J Med 2011;365:993-1003](https://doi.org/10.1056/NEJMoa1105335) | Hẹp nặng mạch trong sọ: điều trị bằng thuốc tốt hơn thêm đặt stent. | Hẹp mạch ngay trong sọ |
| [Khuyến cáo AHA/ASA 2022](https://doi.org/10.1161/STR.0000000000000407) | Chảy máu trong não. | Huyết áp cao làm vỡ mạch |
| [Lakatta và Levy, Circulation 2003;107:139-146](https://doi.org/10.1161/01.cir.0000048892.83521.58) | Động mạch già đi mở đường cho bệnh mạch máu. | Tuổi từ 55 |
| [Hội Tim Hoa Kỳ, Circulation 2010;121:2331-2378](https://doi.org/10.1161/CIR.0b013e3181dbece1) | Bụi mịn PM2.5 và bệnh tim mạch. | Không khí ô nhiễm |
| [Emberson và cộng sự, Lancet 2014;384:1929-1935](https://doi.org/10.1016/S0140-6736(14)60584-5) | Thuốc tan cục máu đông: dùng càng sớm, càng nhiều người hồi phục. | Gọi 115 sớm cứu được gì |
| [Zhang và cộng sự, J Neurosci 2005;25:5333-5338](https://doi.org/10.1523/JNEUROSCI.1085-05.2005) | Chuột bị hết máu nuôi não: sợi nhánh của tế bào não biến dạng trong 10 phút; máu về trong 20-60 phút thì phần lớn lành lại. | Gọi 115 sớm cứu được gì |
| [Nhóm HERMES, Lancet 2016;387:1723-1731](https://doi.org/10.1016/S0140-6736(16)00163-X) | Kéo cục máu đông ra khỏi mạch lớn trong não: ít tàn tật hơn so với chỉ dùng thuốc. | Gọi 115 sớm cứu được gì |
| [Hội Đột quỵ Hoa Kỳ (American Stroke Association)](https://www.stroke.org/en/about-stroke/types-of-stroke/tia-transient-ischemic-attack) | Thiếu máu não thoáng qua: cục máu đông thường tự tan, dấu hiệu thường hết sau vài phút, vẫn phải đi khám ngay. | Méo miệng rồi tự hết? |
| [Shahjouei và cộng sự, JAMA Neurol 2021;78:77-87](https://doi.org/10.1001/jamaneurol.2020.3627) | Sau cơn thiếu máu não thoáng qua: 4,7% bị đột quỵ trong 90 ngày, 2,4% ngay trong 2 ngày đầu. | Méo miệng rồi tự hết? |
| [Rothwell và cộng sự, Lancet 2007;370:1432-1442](https://doi.org/10.1016/S0140-6736(07)61448-2) | Khám và chữa ngay trong ngày sau cơn thoáng qua hay đột quỵ nhẹ: đột quỵ trong 90 ngày là 2,1%, trước đó 10,3%. | Méo miệng rồi tự hết? |
| [Mackey và cộng sự, Neurology 2011;76:1662-1667](https://doi.org/10.1212/WNL.0b013e318219fb30) | Ngủ dậy mới thấy đột quỵ: 14,3% trong 1.854 ca nhồi máu não vào cấp cứu, ở một vùng 1,3 triệu dân của Mỹ. | Ngủ dậy mới thấy yếu tay? |
| [Søyland và cộng sự, European Stroke Journal 2022;7:143-150](https://doi.org/10.1177/23969873221089800) | Sổ bộ đột quỵ quốc gia Na Uy: 11.451 trong 60.320 ca ngủ dậy mới thấy (19%). | Ngủ dậy mới thấy yếu tay? |
| [Thomalla và cộng sự (WAKE-UP), New England Journal of Medicine 2018;379:611-622](https://doi.org/10.1056/NEJMoa1804355) | Không rõ giờ bắt đầu, chọn bằng cộng hưởng từ rồi dùng alteplase: gần như lành hẳn 53,3% so với 41,8%. | Ngủ dậy mới thấy yếu tay? |
| [Nogueira và cộng sự (DAWN), New England Journal of Medicine 2018;378:11-21](https://doi.org/10.1056/NEJMoa1706442) | Kéo cục máu sau 6 đến 24 giờ ở người còn vùng cứu được: tự lo được cho mình 49% so với 13%. | Ngủ dậy mới thấy yếu tay? |
| [Albers và cộng sự (DEFUSE 3), New England Journal of Medicine 2018;378:708-718](https://doi.org/10.1056/NEJMoa1713973) | Kéo cục máu sau 6 đến 16 giờ ở người còn vùng cứu được: tự lo được cho mình 45% so với 17%. | Ngủ dậy mới thấy yếu tay? |
| [Pham và cộng sự, Cerebrovascular Diseases Extra 2025;15:9-18](https://doi.org/10.1159/000542653) | Bệnh viện Nhân dân 115, TP.HCM: kéo cục máu sau 6 đến 24 giờ ở 122 người, 45,9% tự lo được cho mình sau 90 ngày. | Ngủ dậy mới thấy yếu tay? |
| [Biller và cộng sự, tuyên bố khoa học của Hội Tim mạch Hoa Kỳ, Stroke 2014;45:3155-3174](https://doi.org/10.1161/STR.0000000000000016) | Rách động mạch cổ là một trong những nguyên nhân đột quỵ hay gặp ở người trẻ và trung niên. Có liên quan tới nắn vặn cổ, chưa rõ nắn vặn có gây ra hay không. | Đột ngột mất thăng bằng? |
| [Kawchuk và cộng sự, J Neurol 2008;255:371-377](https://doi.org/10.1007/s00415-008-0667-3) | Động mạch đốt sống hay rách nhất ở đoạn V3, chỗ uốn vòng sát đốt sống cổ 1 và 2. | Đột ngột mất thăng bằng? |
| [Searls và cộng sự, Arch Neurol 2012;69:346-351](https://doi.org/10.1001/archneurol.2011.2083) | Thiếu máu phần sau của não, 407 người: chóng mặt 47%, yếu một bên 41%, nói khó 31%, đau đầu 28%, nôn 27%. | Đột ngột mất thăng bằng? |
| [Rathore và cộng sự (nghiên cứu ARIC), Stroke 2002;33:2718-2721](https://doi.org/10.1161/01.STR.0000035286.87503.31) | 474 ca đột quỵ lần đầu ở Mỹ: yếu liệt 81,6%, rối loạn cảm giác 44,5%, nói khó 24,0%, mất nửa tầm nhìn 14,6%. | Tắc ở đâu, mất gì? |
| [StatPearls, NCBI Bookshelf: Neuroanatomy, Precentral Gyrus](https://www.ncbi.nlm.nih.gov/books/NBK544218/) | Vùng cử động nằm ở hồi trước trung tâm, điều khiển nửa người bên đối diện. | Tắc ở đâu, mất gì? |
| [StatPearls, NCBI Bookshelf: Neuroanatomy, Cerebral Cortex](https://www.ncbi.nlm.nih.gov/books/NBK537247/) | Vùng cảm giác nằm ở hồi sau trung tâm của thuỳ đỉnh. | Tắc ở đâu, mất gì? |
| [StatPearls, NCBI Bookshelf: Neuroanatomy, Sylvian Fissure](https://www.ncbi.nlm.nih.gov/books/NBK574552/) | Vùng Broca ở phần nắp và phần tam giác của hồi trán dưới; vùng Wernicke ở một phần ba sau của hồi thái dương trên và hồi trên viền. | Tắc ở đâu, mất gì? |
| [Kim và cộng sự, JAMA Neurol 2019;76:72-80](https://doi.org/10.1001/jamaneurol.2018.2808) | 1.160 người Hàn Quốc tắc mạch não lớn: vùng của động mạch não giữa chiếm khoảng 54% đại não, não trước 13%, não sau 14%, còn lại là vùng giáp ranh. | Tắc ở đâu, mất gì? |
| [Liu và cộng sự, Sci Data 2023;10:74](https://doi.org/10.1038/s41597-022-01923-0) | 1.298 người đột quỵ chụp cộng hưởng từ: mỗi hồi não hay chết theo động mạch nào. | Tắc ở đâu, mất gì? |
| [Knecht và cộng sự, Brain 2000;123:2512-2518](https://doi.org/10.1093/brain/123.12.2512) | 326 người khoẻ: vùng nói nằm ở não phải ở 4% người thuận hẳn tay phải, 27% người thuận hẳn tay trái. | Tắc ở đâu, mất gì? |
| [Kumral và cộng sự, European Journal of Neurology 2004;11:237-246](https://doi.org/10.1046/j.1468-1331.2003.00750.x) | 137 ca nhồi máu vỏ não ở vùng của động mạch não sau: mất một phần tầm nhìn là triệu chứng chính. | Tắc ở đâu, mất gì? |
| [Aroor và cộng sự, Stroke 2017;48:479-481](https://doi.org/10.1161/STROKEAHA.116.015169) | Nhồi máu não: 14,1% ca không méo miệng, không yếu tay, không nói khó; tính thêm mất thăng bằng và mắt nhìn kém thì chỉ còn sót 4,4%. | Đột ngột mất thăng bằng? |
| [Markus và cộng sự, thử nghiệm CADISS, JAMA Neurol 2019;76:657-664](https://doi.org/10.1001/jamaneurol.2019.0072) | Rách động mạch cảnh hoặc đốt sống, dùng thuốc chặn cục máu đông: 2,4% trong 250 người đột quỵ lại trong một năm. | Đột ngột mất thăng bằng? |
| [Vlak và cộng sự, Lancet Neurol 2011;10:626-636](https://doi.org/10.1016/S1474-4422(11)70109-0) | Túi phình mạch não chưa vỡ: 3,2% người lớn, gộp 68 nghiên cứu ở 21 nước. | Đột ngột đau đầu dữ dội? |
| [Li và cộng sự, Ann Intern Med 2013;159:514-521](https://doi.org/10.7326/0003-4819-159-8-201310150-00004) | Túi phình mạch não ở người Thượng Hải 35 đến 75 tuổi: 7,0%; phần lớn nhỏ hơn 5 mm. | Đột ngột đau đầu dữ dội? |
| [Frösen và cộng sự, Acta Neuropathol 2012;123:773-786](https://doi.org/10.1007/s00401-011-0939-3) | Thành túi phình: có túi nằm yên lâu dài, có túi mất dần tế bào, chỉ còn sợi rồi vỡ. | Đột ngột đau đầu dữ dội? |
| [Feigin và cộng sự, Stroke 2005;36:2773-2780](https://doi.org/10.1161/01.STR.0000190838.02954.e8) | Chảy máu quanh não: hút thuốc gấp 2,2 lần, tăng huyết áp 2,5 lần, uống nhiều rượu 2,1 lần. | Đột ngột đau đầu dữ dội? |
| [Linn và cộng sự, Lancet 1994;344:590-593](https://doi.org/10.1016/S0140-6736(94)91970-4) | 148 người đau đầu dữ dội đột ngột đi khám: 25% đang chảy máu quanh não. | Đột ngột đau đầu dữ dội? |
| [Dubosh và cộng sự, Stroke 2016;47:750-755](https://doi.org/10.1161/STROKEAHA.115.011386) | Chụp cắt lớp trong 6 giờ đầu: sót khoảng 1 trong 100 ca chảy máu quanh não, gộp 5 nghiên cứu. | Đột ngột đau đầu dữ dội? |
| [Perry và cộng sự, BMJ 2011;343:d4277](https://doi.org/10.1136/bmj.d4277) | Chụp cắt lớp trong 6 giờ đầu: thấy đủ 121 ca chảy máu quanh não; sau 6 giờ sót 17 trong 119 ca. | Đột ngột đau đầu dữ dội? |
| [Luong và cộng sự, PLoS One 2021;16:e0256150](https://doi.org/10.1371/journal.pone.0256150) | Hà Nội, 168 người vỡ túi phình: 87,5% đau đầu dữ dội đột ngột; hơn một nửa tới bệnh viện trung ương sau 24 giờ. | Đột ngột đau đầu dữ dội? |
| [Bộ Y tế, Quyết định 3312/QĐ-BYT, 5/11/2024](https://trungtamthuoc.com/pdf/huong-dan-chan-doan-va-dieu-tri-dot-quy-nao-bo-y-te-05-11-2024-trungtamthuoc.pdf) | Chẩn đoán và điều trị đột quỵ não ở Việt Nam: chụp phim, thuốc tan cục máu, lấy cục máu qua động mạch đùi. | Gọi 115 sớm cứu được gì |
| [BSCKII Nguyễn Tiến Dũng, Trung tâm Đột quỵ Bệnh viện Bạch Mai, báo Văn Hóa 9/1/2026](https://baovanhoa.vn/doi-song/4-viec-can-lam-va-5-viec-can-tranh-khi-so-cuu-nguoi-dot-quy-tai-nha-196187.html) | Trong lúc chờ xe 115: ghi giờ bắt đầu, nằm nghiêng khi hôn mê hoặc nôn, không ăn uống, không thuốc, không chích máu, không đi xe máy. | Gọi 115 sớm cứu được gì |
| [Song và cộng sự, Lancet Glob Health 2020;8:e721-e729](https://doi.org/10.1016/S2214-109X(20)30117-0) | Hút thuốc, tăng huyết áp và đái tháo đường đều gắn với mảng xơ vữa ở động mạch cảnh. | Nhiều điều cùng lúc |
| [Parish và cộng sự, JAMA Netw Open 2019;2:e194873](https://doi.org/10.1001/jamanetworkopen.2019.4873) | Mỡ xấu, huyết áp và thuốc lá, mỗi thứ đều gắn với mảng xơ vữa ở cổ dày hơn; mảng càng dày, đột quỵ càng nhiều. | Nhiều điều cùng lúc |
| [Kulshreshtha và cộng sự, Stroke 2013;44:1909-1914](https://doi.org/10.1161/STROKEAHA.111.000352) | Sức khoẻ tim mạch tốt (Life's Simple 7 từ 10 điểm): nguy cơ đột quỵ bằng 0,52 lần. | Nhiều điều cùng lúc |

### Chặn được bao nhiêu: con số ở đoạn "Cách chặn"

Mỗi câu chuyện kết thúc bằng một con số, đọc từ đúng một nghiên cứu. Số chấm trên hình là 100 x (1 - nguy cơ tương đối), làm tròn.
"Tránh được" chỉ dùng cho thử nghiệm chia nhóm ngẫu nhiên; nghiên cứu quan sát thì viết "ít bị hơn" hoặc "gắn với". Nghiên cứu
không đo thẳng số ca đột quỵ thì không vẽ chấm, và chỗ chưa có bằng chứng thì hình nói thẳng là chưa có. Đây là mức trung bình
của nhóm người trong nghiên cứu, không phải lời hứa cho một người.

Tiêu đề, tóm tắt và DOI đã đối chiếu trên PubMed và Crossref ngày 26/12/2026, không bài nào bị rút. Phần phương pháp và kết quả trong
bản đầy đủ đã đọc với mười nguồn: CTT, ATT, SHARP, Roerecke, Walzer, Emdin, Lee, SUMMIT, Gilsanz và Kulshreshtha. Bảy nguồn mới đọc
tóm tắt: Ettehad, Jeong, Neter, Dagenais, INTERSTROKE, PROGRESS và Hart. Ngày 27/12/2026 đã tìm lại trên PubMed Central và OpenAlex, vẫn
chưa mở được bản đầy đủ miễn phí nào của bảy nguồn này. KTC là khoảng tin cậy.

| Câu chuyện | Câu trên hình | Con số gốc | Nguồn |
|---|---|---|---|
| Tăng huyết áp | Huyết áp hạ 10 mmHg: cứ 100 ca đột quỵ tránh được khoảng 27. | RR 0,73 (KTC 95%: 0,68-0,77) cho mỗi 10 mmHg tâm thu; gộp 123 thử nghiệm, 613.815 người | [Ettehad và cộng sự, Lancet 2016;387:957-967](https://doi.org/10.1016/S0140-6736(15)01225-8) |
| Mỡ máu cao | Mỡ xấu (LDL) hạ 1 mmol/L: cứ 100 ca đột quỵ tránh được khoảng 16. | Giảm 16% (KTC 95%: 11-21) cho mỗi 1 mmol/L LDL, riêng tắc mạch RR 0,79; gộp 26 thử nghiệm statin | [Cholesterol Treatment Trialists, Lancet 2010;376:1670-1681](https://doi.org/10.1016/S0140-6736(10)61350-5) |
| Đái tháo đường | Huyết áp hạ 10 mmHg: cứ 100 ca đột quỵ ở người đái tháo đường tránh được khoảng 27. | RR 0,73 (KTC 95%: 0,64-0,83) cho mỗi 10 mmHg tâm thu; 40 thử nghiệm, 100.354 người đái tháo đường típ 2 | [Emdin và cộng sự, JAMA 2015;313:603-615](https://doi.org/10.1001/jama.2014.18574) |
| Hút thuốc | Người bỏ hẳn ít bị đột quỵ hơn khoảng 23%. Hút bớt thì chưa thấy giảm. | aHR 0,77 (KTC 95%: 0,74-0,81) so với người vẫn hút; hút bớt từ nửa trở lên: 1,02 (0,97-1,08); 897.975 người Hàn Quốc | [Jeong và cộng sự, Eur Heart J 2021;42:4141-4153](https://doi.org/10.1093/eurheartj/ehab578) |
| Ít vận động | Người vận động vừa phải ít bị đột quỵ hơn khoảng 20%. | RR 0,80 (KTC 95%: 0,74-0,86) so với người ít vận động; gộp 19 nghiên cứu theo dõi và bệnh chứng | [Lee và cộng sự, Stroke 2003;34:2475-2481](https://doi.org/10.1161/01.STR.0000091843.02517.9D) |
| Béo phì | Giảm 5 kg: huyết áp hạ khoảng 4 mmHg. | -4,44 mmHg tâm thu (KTC 95%: -5,93 đến -2,95) khi giảm 5,1 kg; 25 thử nghiệm, 4.874 người | [Neter và cộng sự, Hypertension 2003;42:878-884](https://doi.org/10.1161/01.HYP.0000094221.86888.AE) |
| Bệnh thận mạn | Uống thuốc hạ mỡ máu theo đơn: cứ 100 ca tắc mạch não tránh được khoảng 25. | Đột quỵ không do chảy máu: RR 0,75 (KTC 95%: 0,60-0,94); thử nghiệm SHARP, 9.270 người bệnh thận mạn | [Thử nghiệm SHARP, Lancet 2011;377:2181-2192](https://doi.org/10.1016/S0140-6736(11)60739-3) |
| Phổi tắc nghẽn mạn | Thuốc hít giúp phổi, chưa thấy làm giảm đột quỵ; bỏ thuốc lá và hạ huyết áp thì có. | Biến cố tim mạch gộp: HR 0,93 (KTC 95%: 0,75-1,14); riêng đột quỵ 31 ca so với 33 ca giả dược; thử nghiệm SUMMIT, 16.485 người | [Thử nghiệm SUMMIT, Heart 2017;103:1536-1542](https://doi.org/10.1136/heartjnl-2016-310897) |
| Bệnh mạch vành | Uống đều thuốc ức chế men chuyển theo đơn: cứ 100 ca đột quỵ tránh được khoảng 21. | Đột quỵ 2,2% so với 2,8% (p = 0,0004); gộp HOPE, EUROPA và PEACE, 29.805 người bệnh mạch máu ổn định | [Dagenais và cộng sự, Lancet 2006;368:581-588](https://doi.org/10.1016/S0140-6736(06)69201-5) |
| Từng nhồi máu cơ tim | Aspirin liều thấp theo đơn: cứ 100 ca đột quỵ tránh được khoảng 19. | RR 0,81 (KTC 95%: 0,71-0,92); 16 thử nghiệm, 17.000 người từng nhồi máu cơ tim, đột quỵ hoặc thiếu máu não thoáng qua | [Antithrombotic Trialists, Lancet 2009;373:1849-1860](https://doi.org/10.1016/S0140-6736(09)60503-1) |
| Đã từng đột quỵ | Thuốc hạ huyết áp: cứ 100 ca đột quỵ lần nữa tránh được khoảng 28. | Giảm 28% (KTC 95%: 17-38), sau 4 năm 10% so với 14% đột quỵ lại; thử nghiệm PROGRESS, 6.105 người từng đột quỵ hoặc thiếu máu não thoáng qua ở châu Á, châu Úc và châu Âu | [Thử nghiệm PROGRESS, Lancet 2001;358:1033-1041](https://doi.org/10.1016/S0140-6736(01)06178-5) |
| Rung nhĩ | Uống thuốc chống đông theo đơn: cứ 100 ca đột quỵ tránh được khoảng 64. | Giảm 64% (KTC 95%: 49-74), warfarin chỉnh liều so với không dùng; gộp 6 thử nghiệm, 2.900 người rung nhĩ không do bệnh van tim | [Hart và cộng sự, Ann Intern Med 2007;146:857-867](https://doi.org/10.7326/0003-4819-146-12-200706190-00007) |
| Trầm cảm | Chữa trầm cảm giúp bạn khoẻ lên; có giảm đột quỵ hay không thì chưa rõ. | Hết triệu chứng trong 2 năm, nguy cơ vẫn cao: aHR 1,66 (KTC 95%: 1,22-2,26); nghiên cứu theo dõi HRS, 16.178 người | [Gilsanz và cộng sự, J Am Heart Assoc 2015;4:e001923](https://doi.org/10.1161/JAHA.115.001923) |
| Uống nhiều rượu bia | Người uống nhiều bớt đi một nửa: huyết áp hạ khoảng 5,5 mmHg. | -5,50 mmHg tâm thu (KTC 95%: -6,70 đến -4,30) ở người uống từ 6 ly mỗi ngày, mỗi ly 12 g cồn; gộp 36 thử nghiệm | [Roerecke và cộng sự, Lancet Public Health 2017;2:e108-e120](https://doi.org/10.1016/S2468-2667(17)30003-8) |
| Tuổi từ 55 | Khoảng 90 trong 100 ca đột quỵ gắn với những điều thay đổi được. | PAR 90,0% ở người trên 55 tuổi, 10 yếu tố (riêng Đông Nam Á, mọi tuổi: 97,4%); nghiên cứu bệnh chứng INTERSTROKE, 26.919 người ở 32 nước | [Nghiên cứu INTERSTROKE, Lancet 2016;388:761-775](https://doi.org/10.1016/S0140-6736(16)30506-2) |
| Không khí ô nhiễm | Dùng máy lọc không khí trong nhà: huyết áp hạ khoảng 4 mmHg. | -3,94 mmHg tâm thu (KTC 95%: -7,00 đến -0,89) sau trung vị 13,5 ngày; 10 thử nghiệm, 604 người không hút thuốc | [Walzer và cộng sự, Hypertension 2020;76:44-50](https://doi.org/10.1161/HYPERTENSIONAHA.119.14456) |
| Huyết áp cao làm vỡ mạch | Người từng đột quỵ uống thuốc huyết áp: cứ 100 ca chảy máu não tránh được khoảng 50. | Giảm 50% (KTC 95%: 26-67); thử nghiệm PROGRESS, 6.105 người từng đột quỵ hoặc thiếu máu não thoáng qua, 3,9 năm | [Thử nghiệm PROGRESS, Stroke 2004;35:116-121](https://doi.org/10.1161/01.STR.0000106480.76217.6F) |
| Tắc mạch nhỏ vì huyết áp | Nhóm giữ huyết áp dưới 130 ít đột quỵ lại hơn khoảng 19%, nhưng chưa chắc chắn. | HR 0,81 (KTC 95%: 0,64-1,03); riêng chảy máu não 0,37 (0,15-0,95); thử nghiệm SPS3, 3.020 người vừa bị tắc mạch nhỏ | [SPS3 Study Group, Lancet 2013;382:507-515](https://doi.org/10.1016/S0140-6736(13)60852-1) |
| Hẹp mạch ngay trong sọ | Thuốc tốt hơn stent: sau 30 ngày, 6 so với 15 trong 100 người đột quỵ hoặc chết. | 5,8% so với 14,7% (p = 0,002); thử nghiệm SAMMPRIS, 451 người vừa đột quỵ hoặc thiếu máu não thoáng qua, mạch trong sọ hẹp 70-99% | [Thử nghiệm SAMMPRIS, N Engl J Med 2011;365:993-1003](https://doi.org/10.1056/NEJMoa1105335) |
| Nhiều điều cùng lúc | Người giữ tốt huyết áp, mỡ máu, đường huyết và lối sống ít bị đột quỵ hơn khoảng 48%. | HR 0,52 (KTC 95%: 0,35-0,76), điểm Life's Simple 7 từ 10 trở lên so với 4 trở xuống; theo dõi 22.914 người Mỹ từ 45 tuổi | [Kulshreshtha và cộng sự, Stroke 2013;44:1909-1914](https://doi.org/10.1161/STROKEAHA.111.000352) |
| Gọi 115 sớm cứu được gì | Dùng thuốc trong 3 giờ: thêm 10 trong 100 người gần như lành hẳn. Tới 4,5 giờ: còn 5. | mRS 0-1 sau 3-6 tháng: trong 3 giờ 32,9% so với 23,1%, từ 3 đến 4,5 giờ 35,3% so với 30,1%; gộp 9 thử nghiệm alteplase, 6.756 người. Chảy máu não gây tử vong: 2,7% so với 0,4% | [Emberson và cộng sự, Lancet 2014;384:1929-1935](https://doi.org/10.1016/S0140-6736(14)60584-5) |
| Tắc ở đâu, mất gì? | Cứ 100 người đột quỵ, khoảng 82 người yếu liệt, 45 người bị tê. | Yếu liệt 81,6% (KTC 95%: 78,1-85,1), rối loạn cảm giác 44,5% (40,0-49,0); 474 ca đột quỵ lần đầu phải nằm viện, nghiên cứu ARIC ở Mỹ | [Rathore và cộng sự (nghiên cứu ARIC), Stroke 2002;33:2718-2721](https://doi.org/10.1161/01.STR.0000035286.87503.31) |
| Tắc ở đâu, mất gì? | Cứ 100 người đột quỵ, khoảng 24 người nói khó. | 24,0% (KTC 95%: 20,2-27,9) trong 474 ca đột quỵ lần đầu phải nằm viện, nghiên cứu ARIC ở Mỹ | [Rathore và cộng sự (nghiên cứu ARIC), Stroke 2002;33:2718-2721](https://doi.org/10.1161/01.STR.0000035286.87503.31) |
| Tắc ở đâu, mất gì? | Cứ 100 người đột quỵ, khoảng 15 người mất nửa tầm nhìn. | 14,6% (KTC 95%: 11,4-17,7) trong 474 ca đột quỵ lần đầu phải nằm viện, nghiên cứu ARIC ở Mỹ | [Rathore và cộng sự (nghiên cứu ARIC), Stroke 2002;33:2718-2721](https://doi.org/10.1161/01.STR.0000035286.87503.31) |
| Méo miệng rồi tự hết? | Cứ 100 người thì khoảng 5 người đột quỵ thật trong 90 ngày, một nửa ngay hai ngày đầu. | 4,7% (KTC 95%: 3,3-6,4) trong 90 ngày, 2,4% (1,8-3,2) trong 2 ngày; gộp từ 68 nghiên cứu, 206.455 người | [Shahjouei và cộng sự, JAMA Neurol 2021;78:77-87](https://doi.org/10.1001/jamaneurol.2020.3627) |
| Méo miệng rồi tự hết? | Nơi chữa ngay trong ngày: đột quỵ sau đó ít đi khoảng 80%. | Đột quỵ trong 90 ngày: 2,1% so với 10,3%, HR 0,20 (KTC 95%: 0,08-0,49); EXPRESS, so trước và sau khi đổi cách làm, 591 người ở Oxford, Anh | [Rothwell và cộng sự, Lancet 2007;370:1432-1442](https://doi.org/10.1016/S0140-6736(07)61448-2) |
| Ngủ dậy mới thấy yếu tay? | Cứ 100 ca đột quỵ, khoảng 14 đến 19 ca ngủ dậy mới thấy. | 14,3% trong 1.854 ca nhồi máu não vào cấp cứu ở vùng Cincinnati, Mỹ, năm 2005; 19,0% trong 60.320 ca đột quỵ ở Na Uy, 2012 đến 2019 (Søyland và cộng sự 2022) | [Mackey và cộng sự, Neurology 2011;76:1662-1667](https://doi.org/10.1212/WNL.0b013e318219fb30) |
| Ngủ dậy mới thấy yếu tay? | Ảnh chụp còn tốt, dùng thuốc: 53 trong 100 người gần như lành hẳn. Không dùng: 42. | mRS 0-1 sau 90 ngày: 53,3% so với 41,8%; thử nghiệm WAKE-UP, 503 người không rõ giờ bắt đầu, chọn bằng cộng hưởng từ. Chảy máu não có triệu chứng: 2,0% so với 0,4% | [Thomalla và cộng sự (WAKE-UP), New England Journal of Medicine 2018;379:611-622](https://doi.org/10.1056/NEJMoa1804355) |
| Ngủ dậy mới thấy yếu tay? | Còn kịp mà kéo cục máu: 45 trong 100 người tự lo được cho mình. Không kéo: 17. | mRS 0-2 sau 90 ngày: 45% so với 17%; DEFUSE 3, 182 người chữa sau 6 đến 16 giờ, một nửa là ngủ dậy mới thấy. Ở Bệnh viện Nhân dân 115, TP.HCM, kéo sau 6 đến 24 giờ: 45,9% trong 122 người (2022 đến 2024) | [Albers và cộng sự (DEFUSE 3), New England Journal of Medicine 2018;378:708-718](https://doi.org/10.1056/NEJMoa1713973) |
| Đột ngột mất thăng bằng? | Cứ 100 ca nhồi máu não, khoảng 14 ca không méo miệng, không yếu tay, không nói khó. | 14,1% trong 736 ca nhồi máu não ở một bệnh viện Mỹ, năm 2014; tính thêm mất thăng bằng, yếu chân và mắt nhìn kém thì chỉ còn sót 4,4% | [Aroor và cộng sự, Stroke 2017;48:479-481](https://doi.org/10.1161/STROKEAHA.116.015169) |
| Đột ngột mất thăng bằng? | Rách mạch cổ được chữa: cứ 100 người, khoảng 2 người đột quỵ lại trong một năm. | 6 trong 250 người (2,4%); thử nghiệm CADISS ở Anh và Úc, so hai loại thuốc chặn cục máu đông, không có nhóm để yên | [Markus và cộng sự, thử nghiệm CADISS, JAMA Neurol 2019;76:657-664](https://doi.org/10.1001/jamaneurol.2019.0072) |
| Đột ngột đau đầu dữ dội? | Cứ 100 người lớn, khoảng 3 đến 7 người có túi này mà không biết. | 3,2% (1,9 đến 5,2%), gộp 94.912 người ở 21 nước; ở Thượng Hải 7,0% (6,3 đến 7,7%) trong 4.813 người 35 đến 75 tuổi, 90,2% túi nhỏ hơn 5 mm (Li và cộng sự 2013) | [Vlak và cộng sự, Lancet Neurol 2011;10:626-636](https://doi.org/10.1016/S1474-4422(11)70109-0) |
| Đột ngột đau đầu dữ dội? | Hút thuốc: hay bị chảy máu kiểu này gấp khoảng 2 lần. Huyết áp cao: khoảng 2,5 lần. | Theo dõi dọc: đang hút thuốc 2,2 lần (1,3 đến 3,6), tăng huyết áp 2,5 lần (2,0 đến 3,1), uống nhiều rượu 2,1 lần (1,5 đến 2,8); gộp 14 nghiên cứu | [Feigin và cộng sự, Stroke 2005;36:2773-2780](https://doi.org/10.1161/01.STR.0000190838.02954.e8) |
| Đột ngột đau đầu dữ dội? | Cứ 100 người đau đầu kiểu này, khoảng 25 người đang chảy máu quanh não. | 25% (18 đến 32%) trong 148 người đau đầu dữ dội đột ngột tới khám bác sĩ gia đình ở Hà Lan; tính cả các bệnh nặng khác là 37% | [Linn và cộng sự, Lancet 1994;344:590-593](https://doi.org/10.1016/S0140-6736(94)91970-4) |
| Đột ngột đau đầu dữ dội? | Chụp não trong 6 giờ đầu: sót khoảng 1 trong 100 ca. Chụp muộn hơn: sót khoảng 14. | Chụp cắt lớp. Trong 6 giờ: độ nhạy 98,7% (97,1 đến 99,4%), gộp 5 nghiên cứu, khoảng 8.907 người. Sau 6 giờ: sót 17 trong 119 ca, độ nhạy 85,7% (78,3 đến 90,9%), 11 bệnh viện Canada (Perry và cộng sự 2011) | [Dubosh và cộng sự, Stroke 2016;47:750-755](https://doi.org/10.1161/STROKEAHA.115.011386) |

Đọc bản đầy đủ thì thấy thêm mấy giới hạn, cần nhớ khi giải thích cho người khác:

- **Vận động (Lee).** Nhóm "vừa phải" gộp 19 trong 23 nghiên cứu, và mỗi nghiên cứu định nghĩa "vừa phải" một kiểu, nên con số không
  nói được phải tập đúng bao nhiêu phút.
- **Đái tháo đường (Emdin).** Lợi ích với đột quỵ không phụ thuộc huyết áp ban đầu cao hay thấp; các thử nghiệm theo dõi khá ngắn.
- **Phổi tắc nghẽn mạn (SUMMIT).** Đột quỵ là biến cố đầu tiên ở 31 người dùng thuốc phối hợp và 33 người dùng giả dược, mỗi nhóm hơn 4.100 người.
- **Rung nhĩ (Hart, và khuyến cáo ACC/AHA 2023).** Con số 64% là của warfarin chỉnh liều, so với giả dược hoặc không dùng thuốc. Không phải
  ai rung nhĩ cũng cần uống: khuyến cáo xét nguy cơ của từng người và khuyên dùng khi nguy cơ từ 2% một năm; aspirin không thay được. Đã đọc
  phần chọn thuốc của khuyến cáo; ba thông báo đính chính của nó (số 1207, 1218 và 1263) thì chưa mở được.
- **Trầm cảm (Gilsanz).** Đo bằng bảng hỏi triệu chứng, không phải đo việc điều trị.
- **Nhiều điều cùng lúc (Kulshreshtha).** Điểm sức khoẻ chỉ đo một lần, nên nghiên cứu cho thấy người điểm cao ít bị đột quỵ hơn, chưa
  chứng minh được rằng nâng điểm lên thì nguy cơ giảm theo.
- **Các điều gặp nhau ở động mạch cổ (Parish, Song).** Huyết áp, mỡ xấu và thuốc lá, mỗi thứ đều gắn với mảng xơ vữa ở đó. Nhưng huyết áp
  còn gây đột quỵ theo đường khác, không chỉ qua mảng xơ vữa: đó là các câu chuyện "Huyết áp cao làm vỡ mạch", "Tắc mạch nhỏ vì huyết áp" và "Hẹp mạch ngay trong sọ".
- **Tắc mạch nhỏ (SPS3).** Khoảng tin cậy còn chạm 1 (p = 0,08), nên câu cho bệnh nhân nói rõ "chưa chắc chắn". Riêng chảy máu não thì giảm
  rõ. Đái tháo đường không được nối vào câu chuyện này: so hai nhóm tắc mạch nhỏ và tắc mạch lớn thì tỉ lệ đái tháo đường ngang nhau.

### Việc cho tuần này

Mỗi việc nên làm trên trang của bệnh nhân bắt đầu bằng một việc nhỏ, làm được ngay trong tuần (`guidelines.FIRST_STEPS`). Không việc nào nêu
liều thuốc hay bảo đổi thuốc. Các trang nguồn đọc ngày 26/12/2026; số điện thoại và giờ trực có thể đổi, nên kiểm lại trước khi dùng thật.

| Điều cần xử lý | Việc cho tuần này | Khi nào phải cẩn thận | Nguồn |
|---|---|---|---|
| Đã từng đột quỵ | Mang hết thuốc đang uống tới gặp bác sĩ, hỏi hai điều: lần trước tôi bị do đâu, và viên nào phải uống lâu dài. | Đừng tự ngưng viên nào. Lại méo miệng, yếu tay chân, nói khó: gọi 115 ngay. | [Hội Đột quỵ Hoa Kỳ](https://www.stroke.org/en/life-after-stroke/preventing-another-stroke/taking-steps-to-prevent-another-stroke) |
| Rung nhĩ | Hỏi bác sĩ: tôi có cần thuốc chống đông không? Đang uống rồi thì hẹn chuông, uống đúng giờ mỗi ngày. | Đừng tự ngưng. Chảy máu quá 10 phút không cầm, hoặc đi ngoài phân đen: đi khám ngay. | [Bệnh viện Vinmec](https://www.vinmec.com/vi/tin-tuc/thong-tin-suc-khoe/nhung-dieu-can-ghi-nho-voi-benh-nhan-su-dung-thuoc-chong-dong/) |
| Tăng huyết áp | Đo huyết áp 7 ngày liền: sáng 2 lần trước khi uống thuốc, tối 2 lần trước khi ngủ. Ghi lại, đưa bác sĩ xem. | Cao hơn 180/120 mà đau ngực, khó thở, nhìn mờ, nói khó hay yếu tay chân: gọi 115. | [Hiệp hội Tim mạch Hoa Kỳ, bảng theo dõi huyết áp tiếng Việt](https://www.goredforwomen.org/-/media/Files/Health-Topics/High-Blood-Pressure/My-BP-Log-Vietnamese.pdf?sc_lang=en) |
| Từng nhồi máu cơ tim, bệnh mạch vành | Đếm lại thuốc tim: còn đủ tới ngày tái khám không? Thiếu thì xin thêm trước khi hết. | Đừng tự ngưng viên nào, kể cả aspirin. | [Hiệp hội Tim mạch Hoa Kỳ](https://www.heart.org/en/around-the-aha/how-to-help-reduce-your-risk-of-another-heart-attack) |
| Đái tháo đường, tiền đái tháo đường | Hỏi bác sĩ hai số: HbA1c của bạn là bao nhiêu, và cần giữ dưới mức nào. | | [Cẩm nang đái tháo đường, Trung tâm Kiểm soát bệnh tật TP.HCM](https://hcdc.vn/public/img/02bf8460bf0d6384849ca010eda38cf8e9dbc4c7/images/mod1/images/cam-nang-huong-dan-kiem-soat-tot-benh-dai-thao-duong-tai-nha/files/Cam%20nang%20dai%20thao%20duong%2014-11.pdf) |
| Mỡ máu cao | Hỏi bác sĩ hai số: mỡ xấu (LDL) của bạn là bao nhiêu, và cần hạ xuống mức nào. | | [Hiệp hội Tim mạch Hoa Kỳ](https://www.heart.org/LDL) |
| Bệnh thận mạn | Nấu bớt muối, chấm nhẹ tay, giảm đồ mặn. Cả ngày dưới 5 g muối, khoảng một thìa cà phê. | Đừng dùng muối ít natri có kali khi chưa hỏi bác sĩ thận. | [Tổ chức Y tế Thế giới, 2025](https://www.ncbi.nlm.nih.gov/books/NBK612035/) |
| Phổi tắc nghẽn mạn | Mang ống hít tới phòng khám hoặc nhà thuốc, nhờ xem bạn hít đúng cách chưa. | | [Viện NICE, Anh](https://www.nice.org.uk/guidance/qs10/chapter/quality-statement-2-inhaler-technique) |
| Trầm cảm | Hẹn gặp bác sĩ trong tuần này. Cần người lắng nghe: gọi Ngày Mai 096 306 1414, từ 13 giờ tới 20 giờ 30, thứ Tư tới Chủ nhật. | Có ý nghĩ làm hại bản thân: gọi 115 hoặc tới bệnh viện ngay. | [Befrienders Worldwide](https://befrienders.org/find-support-now/hotlinen-gaymai/?country=nz) |
| Hút thuốc | Gọi 1800 6606, tổng đài cai thuốc miễn phí của Bệnh viện Bạch Mai, rồi chọn một ngày bỏ hẳn. | | [Báo Đại biểu Nhân dân, 3/9/2025](https://daibieunhandan.vn/tu-tong-dai-tu-van-den-hanh-trinh-ho-tro-nguoi-nghien-thuoc-la-10385560.html) |
| Uống nhiều rượu bia | Ghi lại từng ly trong tuần này, và chọn trước hai ngày không uống. | Không uống mà run tay, vã mồ hôi: đừng tự ngưng, hãy đi khám trước. | [Dịch vụ Y tế Quốc gia Anh (NHS)](https://www.nhs.uk/conditions/alcohol-misuse/) |
| Ít vận động | Đi bộ nhanh 10 phút sau mỗi bữa ăn. Đủ ba bữa là 30 phút một ngày. | Đang có bệnh tim thì hỏi bác sĩ trước. Đi mà đau ngực, khó thở: dừng lại, đi khám ngay. | [Tổ chức Y tế Thế giới, 2020](https://www.ncbi.nlm.nih.gov/books/NBK566048/) |
| Thừa cân, béo phì | Cân mỗi tuần một lần, cùng giờ, ghi lại. Giảm khoảng 0,5 tới 1 kg một tuần là vừa sức. | | [CDC Hoa Kỳ](https://www.cdc.gov/healthy-weight-growth/losing-weight) |
| Bụi mịn vượt chuẩn | Mỗi sáng xem chỉ số không khí (AQI). Trên 100 thì bớt ra ngoài; phải ra thì đeo khẩu trang lọc bụi mịn. | | [Khuyến cáo của Bộ Y tế](https://daibieunhandan.vn/ha-noi-o-nhiem-khong-khi-nghiem-trong-bo-y-te-dua-ra-khuyen-cao-10398175.html) |

**Vì sao bảy ngày sau có người hỏi lại.** [Tucker và cs. (2017), PLoS Medicine](https://doi.org/10.1371/journal.pmed.1002389) gộp dữ liệu từng người của
25 thử nghiệm tự đo huyết áp (đọc bản đầy đủ). Sau 12 tháng, tự đo mà không kèm hỗ trợ gì: huyết áp tâm thu −1,0 mmHg (khoảng tin cậy 95% từ −3,3
đến 1,2); có người theo sát suốt thử nghiệm: −6,1 mmHg (−9,0 đến −3,2). Khi tính tới việc đổi thuốc thì phần chênh nhỏ lại, nên một phần tác dụng đến
từ bác sĩ chỉnh thuốc theo số đo. Con số này hiện ở trang Hỏi thăm của ứng dụng (`web/follow.py`).

#### Sổ huyết áp

Ai chọn đo huyết áp 7 ngày thì lưu số ngay trên trang của mình (`home_pressure.py`). Các mốc, và nguồn của từng mốc (đọc ngày 27/12/2026):

| Phần mềm làm gì | Nguồn |
|---|---|
| Đo ít nhất 3 ngày, tốt nhất 7 ngày; sáng và tối, mỗi buổi hai lượt cách nhau một phút; không tính ngày đầu. Đủ 3 ngày và 12 lần (ba ngày, mỗi ngày bốn lần) mới nói trung bình. | [Khuyến cáo 2022 của Phân hội Tăng huyết áp Việt Nam](https://doi.org/10.1111/jch.14580) |
| Trung bình từ 135/85 là cao; đang điều trị cũng nên giữ dưới mức này. Không bảo người bệnh tự đổi thuốc theo số tự đo. | Khuyến cáo trên; mốc 135/85 cho số tự đo có cả trong [Quyết định 3192/QĐ-BYT](https://kcb.vn/upload/2005611/20210723//huong_dan_chan_doan_dieu_tri_tha.pdf) của Bộ Y tế |
| Một lần từ 180/120: đợi ít nhất một phút rồi đo lại. Vẫn cao: gặp bác sĩ sớm. Kèm đau ngực, đau lưng, khó thở, nhìn mờ, nói khó, tê hay yếu tay chân: gọi cấp cứu, không đợi huyết áp tự xuống. | [Hiệp hội Tim mạch Hoa Kỳ](https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure); khuyến cáo Việt Nam cũng lấy 180/120 làm mốc cơn tăng huyết áp |
| Trung bình dưới 90/60 là thấp: hỏi bác sĩ, nhất là khi hay chóng mặt. | [Dịch vụ Y tế Quốc gia Anh (NHS)](https://www.nhs.uk/conditions/low-blood-pressure-hypotension/) |

### Nguồn chung

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Zarins và cộng sự, Circ Res 1983;53:502-514](https://doi.org/10.1161/01.res.53.4.502) | Mảng xơ vữa dày nhất ở thành ngoài xoang cảnh, đối diện chỗ chia đôi. |
| [Krejza và cộng sự, Stroke 2006;37:1103-1105](https://doi.org/10.1161/01.STR.0000206440.48756.f7) | Đường kính động mạch cảnh. |
| [StatPearls, giải phẫu niệu quản](https://www.statpearls.com/point-of-care/30808) | Niệu quản rộng 3 đến 4 mm, bắt đầu ở bể thận, phía sau tĩnh mạch và động mạch thận, rồi đi xuống trước cơ thắt lưng. |
| [Beland và cộng sự, AJR 2010;195:W146-149](https://doi.org/10.2214/AJR.09.4104) | Siêu âm 25 người bệnh thận mạn chưa lọc máu: vỏ thận dày trung bình 5,9 mm (3,2 đến 11 mm), càng mỏng thì thận lọc càng kém. Mới đọc phần tóm tắt, tra qua PubMed. |
| [Takahashi và cộng sự, Int J COPD 2008;3:193-204](https://doi.org/10.2147/copd.s2639) | Phổi mổ ra của người bị khí phế thũng: tiểu thuỳ rộng 1 đến 3 cm, động mạch phổi đi kèm phế quản, tĩnh mạch chạy trong vách. Phế nang vỡ và than đọng từ giữa tiểu thuỳ, cách vách và màng phổi khoảng 2,5 mm, nặng nhất ở thuỳ trên và phần trên thuỳ dưới. Đọc bản đầy đủ. |
| [Hogg và cộng sự, N Engl J Med 2004;350:2645-2653](https://doi.org/10.1056/NEJMoa032158) | Phổi của 159 người: bệnh phổi tắc nghẽn càng nặng thì thành đường thở nhỏ càng dày, lòng ống càng đọng đờm viêm. Mới đọc phần tóm tắt, tra qua PubMed. |
| [Redheuil và cộng sự, Hypertension 2010;55:319-326](https://doi.org/10.1161/HYPERTENSIONAHA.109.141275) | Động mạch chủ người già giãn theo nhịp tim ít hơn hẳn người trẻ. 111 người chưa có triệu chứng bệnh tim mạch, chụp cộng hưởng từ: mỗi nhịp tim, tiết diện động mạch chủ lên giãn 33% ở tuổi 20 đến 29, còn 9% ở tuổi 60 đến 69. Cảnh "Tuổi từ 55" đi từ số đầu tới số sau. Đọc bản đầy đủ trên PubMed Central. |
| [van der Zwan và cộng sự, J Neurosurg 1992;77:927-940](https://doi.org/10.3171/jns.1992.77.6.0927) | Vùng não của từng động mạch, và nó khác nhau ở mỗi người. |
| [Chernysh và cộng sự, Sci Rep 2020;10:5112](https://doi.org/10.1038/s41598-020-59526-x) | Cục máu trong động mạch người gồm 43% sợi tơ (fibrin), 31% tiểu cầu, 17% hồng cầu, phần lớn bị ép méo. |
| [Fatkin và cộng sự, Circulation 1997;96:889-896](https://doi.org/10.1161/01.cir.96.3.889) | Máu người chảy thật chậm thì hồng cầu dính thành chồng; aspirin, heparin hay warfarin không đổi được điều đó. |
| [Gauer và cộng sự, Res Pract Thromb Haemost 2020;4:1269-1281](https://doi.org/10.1002/rth2.12443) | Thuốc chống đông làm sợi tơ (fibrin) bắt đầu dệt chậm hơn, lưới thưa hơn. |
| [Saver, Stroke 2006;37:263-266](https://doi.org/10.1161/01.STR.0000196957.55928.ab) | 1,9 triệu tế bào thần kinh mỗi phút. |
| [Khuyến cáo AHA/ASA 2026](https://doi.org/10.1161/STR.0000000000000513) | Mốc 4,5 giờ của thuốc tan cục máu đông. |
| [Khuyến cáo AHA/ASA 2024](https://www.ahajournals.org/doi/10.1161/STR.0000000000000475) | Dự phòng đột quỵ lần đầu. |
| [Thứ trưởng Bộ Y tế, hội nghị đột quỵ quốc tế, 5/11/2022](https://daibieunhandan.vn/moi-nam-viet-nam-khoang-200-000-ca-dot-quy-10296621.html) | Khoảng 200.000 ca mỗi năm ở Việt Nam. |
| [Truong và cộng sự, Cureus 2024;16:e73361](https://doi.org/10.7759/cureus.73361) | Thanh Hóa: 55,4% trong 328 người đột quỵ tới viện sau 4,5 giờ, 2,4% đi xe cấp cứu, 91,4% chưa từng nghe về ba dấu hiệu. |
| [Herttua và cộng sự, Eur Heart J 2013;34:2933-2939](https://doi.org/10.1093/eurheartj/eht219) | Người tăng huyết áp uống thuốc không đều: tử vong vì đột quỵ cao gấp 3,8 lần sau 2 năm, 3,0 lần sau 10 năm. |
| [Talevski và cộng sự, PLoS One 2020;15:e0231350](https://doi.org/10.1371/journal.pone.0231350) | Nhờ người bệnh nói lại điều vừa nghe: 19 trong 20 nghiên cứu thấy có ích; người hỏi là nhân viên y tế. |
| [Tran và cộng sự, Global Epidemiology 2025;9:100199](https://doi.org/10.1016/j.gloepi.2025.100199) | 222 ca mới trên 100.000 người Việt trong năm 2019. |

### Mặt cắt của mảng xơ vữa

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Redgrave và cộng sự, Stroke 2008;39:1722-1729](https://doi.org/10.1161/STROKEAHA.107.507988) | 526 mảng xơ vữa lấy ra từ động mạch cảnh, đo được vỏ xơ ở 428 mảng: dày trung vị 0,5 mm ở mảng chưa nứt, 0,3 mm ở mảng đã nứt. Hình vẽ theo hai con số này. |
| [Bentzon và cộng sự, Circ Res 2014;114:1852-1866](https://doi.org/10.1161/CIRCRESAHA.114.302721) | Vỏ xơ nứt làm lộ lõi mỡ hoại tử, chất rất dễ làm máu đông lại. |
| [Pelisek và cộng sự, Eur J Vasc Endovasc Surg 2010;39:11-16](https://doi.org/10.1016/j.ejvs.2009.09.024) | 41 người bệnh thận mạn so với 56 người thận khoẻ: vôi chiếm 17% mảng xơ vữa ở động mạch cảnh, so với 7%; mảng đã nứt 59% so với 36%. Vôi trên hình chiếm đúng hai tỉ lệ này (`tests/test_plaque.py`). Nghiên cứu nhỏ, nhìn lại hồ sơ, nên lời kể chỉ viết "có thể dễ nứt hơn". |
| [Lanzer và cộng sự, Eur Heart J 2014;35:1515-1525](https://doi.org/10.1093/eurheartj/ehu163) | Vôi trong áo giữa đọng dọc màng đàn hồi trong, ở người bệnh thận mạn, đái tháo đường và người cao tuổi, nhiều nhất ở mạch tay chân. Bài không nói tới động mạch cảnh ở cổ, nên ở đó hình chỉ vẽ vài phiến mỏng sát màng này. |

**Lát cắt ngang** (từ bản 2.55) nằm cạnh mặt cắt dọc, ở ba cảnh: mảng xơ vữa lớn dần, mảng nứt, và khung hình chia đôi "để yên" với "sửa dần". Nó cắt đúng chỗ mảng sẽ nứt, cũng là chỗ hẹp nhất, và dùng cùng số đo với mặt cắt dọc: cùng lòng mạch, cùng bề dày thành,
cùng vỏ xơ (`tests/test_slice.py`). Lúc mảng lớn nhất, đường kính lòng mạch còn 30%, nên diện tích chỉ còn khoảng 9%: hình vẽ một ca nặng cho dễ thấy. Mạch của từng người hẹp bao nhiêu thì phải siêu âm mới biết.

Bài của Lanzer đã đọc bản đầy đủ trên PubMed Central; ba bài còn lại mới đọc phần tóm tắt, tra qua PubMed.

### Quả tim

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Rabkin, Obes Rev 2007;8:253-261](https://doi.org/10.1111/j.1467-789X.2006.00293.x) | Mỡ trên mặt tim nằm dọc theo mạch vành, ở mặt trước và bờ phải của thất phải, và ở mỏm. Bên thất phải nhiều gấp 3 đến 4 lần bên thất trái, và người béo phì có nhiều hơn. Mỡ thật phủ khoảng 80% mặt tim; hình chỉ phủ khoảng 20% hai tâm thất để còn thấy thớ cơ. |
| [Corradi và cộng sự, Cardiovasc Pathol 2004;13:313-316](https://doi.org/10.1016/j.carpath.2004.08.005) | 117 quả tim người: tỉ lệ mỡ ở thất phải luôn cao hơn thất trái, dù tim bình thường, thiếu máu hay phì đại. |
| [Sengupta và cộng sự, J Am Coll Cardiol 2006;48:1988-2001](https://doi.org/10.1016/j.jacc.2006.08.030) | Thớ cơ thất trái đổi hướng dần theo chiều sâu: lớp trong xoắn phải, lớp ngoài xoắn trái. Vân cơ trên hình chạy theo lớp ngoài. |
| [Shah và cộng sự, JAMA 2013;309:909-918](https://doi.org/10.1001/jama.2013.1381) | 1.055 người bệnh mạch vành: 201 người (19%) có vùng thành thất trái mỏng từ 5,5 mm trở xuống. Ở 164 người mà sẹo chiếm hơn nửa vùng đó, thành dày trung bình 4,1 mm (độ lệch chuẩn 0,9) và không dày thêm khi tim bóp. Trên hình bổ dọc, vết sẹo cũng dày trung bình 4,1 mm và đứng yên; phần cơ lành dày khoảng 1 cm, lấy thẳng từ lưới giải phẫu. Chiều ngược lại thì không đúng: 18% số vùng mỏng có rất ít sẹo, và dày lại được sau khi thông mạch. |
| [Jugdutt, Sivaram, J Am Coll Cardiol 1989;13:554-564](https://doi.org/10.1016/0735-1097%2889%2990592-5) | 115 người có cục máu đông trong thất trái sau nhồi máu: 83 đến 86% nằm ở mỏm. Trên hình, cục máu bám vào vết sẹo ở mỏm. |
| [Johannessen và cộng sự, Br Heart J 1984;51:553-556](https://doi.org/10.1136/hrt.51.5.553) | 90 người nhồi máu cấp: ai có cục máu đông trong thất trái cũng có mỏm tim không co bóp; 4 trong 5 người đột quỵ đã thấy cục máu đông trước đó. |
| [Sakai và cộng sự, J Thorac Cardiovasc Surg 1999;118:636-641](https://doi.org/10.1016/S0022-5223%2899%2970008-5) | 57 quả tim lành: đầu cơ nhú cách vòng van hai lá 23,5 mm (độ lệch chuẩn 3,7 ở cơ trước ngoài, 4,0 ở cơ sau trong); dây chằng chính dài 17,2 và 17,9 mm. Trên hình bổ dọc, hai khoảng cách đầu là 26 và 21 mm. |
| [Veinot và cộng sự, Circulation 1997;96:3112-3115](https://doi.org/10.1161/01.cir.96.9.3112) | 500 quả tim lành: phần lớn gờ cơ lược trong tiểu nhĩ trái rộng từ 1 mm trở lên. Tiểu nhĩ thường có vài thuỳ nằm ở nhiều mặt phẳng, nên một mặt cắt không cho thấy hết. Hình vẽ một thuỳ. |

Bài của Shah đã đọc bản đầy đủ trên PubMed Central; bảy bài còn lại mới đọc phần tóm tắt, tra qua PubMed.

### Mạch vành phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Uren và cộng sự, N Engl J Med 1994;330:1782-1788](https://doi.org/10.1056/NEJM199406233302503) | 35 người có một mạch vành bị hẹp, 21 người khoẻ cùng tuổi, đo máu tới cơ tim bằng PET. Lúc nghỉ: 1,14 so với 1,13 ml mỗi phút cho mỗi gam cơ, dù hẹp 17% hay 87%. Khi giãn mạch tối đa: 2,10 so với 3,37. Sức tăng máu bắt đầu kém từ mức hẹp 40%, và gần như không còn từ mức 80%. |
| [Duncker và Bache, Physiol Rev 2008;88:1009-1086](https://doi.org/10.1152/physrev.00045.2006) | Gắng sức nặng: tim cần oxy gấp khoảng 6 lần, máu mạch vành tăng khoảng 5 lần. Cơ co ép mạch trong thành tim, mạnh nhất ở lớp trong cùng. |
| [Jeremias và cộng sự, Atherosclerosis 2000;152:209-215](https://doi.org/10.1016/s0021-9150(99)00461-x) | Siêu âm trong lòng mạch ở 30 người: trong 292 mặt cắt có mảng xơ vữa mọc lệch, 184 (63%) lệch về phía cơ tim, 54 về phía ngoài. |
| [Ward và cộng sự, Atherosclerosis 2001;154:179-183](https://doi.org/10.1016/s0021-9150(00)00459-7) | Mảng nằm phía cơ tim thì mạch ít phình ra bù lại hơn, vì phía đó có cơ chặn. Nên trên hình, thành mạch dưới mảng không phình. |
| [Dodge và cộng sự, Circulation 1992;86:232-246](https://doi.org/10.1161/01.cir.86.1.232) | Lòng mạch vành bình thường: đoạn đầu nhánh gian thất trước rộng 3,7 mm (độ lệch chuẩn 0,4). |

Trên hình, lòng mạch rộng 3,7 mm, chỗ hẹp nhất còn chừng 0,9 mm (hẹp khoảng 75%), thành tim dày 9 mm, thớ cơ lớp ngoài và lớp trong nghiêng ngược chiều nhau. Vùng tím lan từ lớp trong ra và
dừng ở giữa thành tim: đau thắt ngực ổn định thì lớp trong thiếu máu trước. Máu trong mạch vành chảy thành đợt, mạnh lúc tim giãn. Những chỗ vẽ khác thật: hồng cầu vẽ to gấp khoảng 40 lần; các
nhánh đi sâu vẽ đều và thẳng hơn; việc xảy ra trong vài phút rút lại còn vài giây. Cả năm bài mới đọc phần tóm tắt, tra qua PubMed.

### Mạch nhỏ nuôi sâu trong não

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Marinković và cộng sự, J Neurosurg 1985;63:266-271](https://doi.org/10.3171/jns.1985.63.2.0266) | 50 bán cầu não: động mạch não giữa cho 3 đến 18 nhánh xuyên, trung bình 9, chia nhóm trong, giữa và ngoài. Nhóm trong rời thân M1 gần chỗ chia đôi của động mạch cảnh. Hình vẽ 9 nhánh. |
| [Marinković và cộng sự, Stroke 1985;16:1022-1029](https://doi.org/10.1161/01.str.16.6.1022) | 14 bộ não: đoạn nằm trong não của các nhánh này có đường kính 0,08 đến 0,84 mm, tận cùng ở nhân nền và bao trong. Đường kính trên hình nằm trong khoảng đó. |

Hai bài này mới đọc phần tóm tắt, tra qua PubMed.

### Mạch nhỏ trong não, phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Takebayashi và Kaneko, Stroke 1983;14:28-36](https://doi.org/10.1161/01.str.14.1.28) | Soi 48 mạch xuyên bị vỡ bằng kính hiển vi điện tử: 46 mạch xơ nặng, cơ trơn teo và đứt đoạn "như bị mối ăn", nằm ở chỗ chia nhánh hoặc gần đó, ở đoạn giữa và đoạn xa. Chỉ 2 mạch vỡ từ một túi phình. |
| [Pantoni, Lancet Neurol 2010;9:689-701](https://doi.org/10.1016/S1474-4422(10)70104-6) | Cùng một bệnh mạch nhỏ, khi thì gây nhồi máu ổ khuyết, khi thì gây chảy máu. |

Mạch vẽ rộng 84 µm, thành dày 17 µm với hai lớp cơ trơn, hồng cầu 7,6 µm, thân tế bào thần kinh 16 đến 22 µm. Theo Takebayashi, hình không vẽ túi phình mà vẽ cơ trơn mất dần rồi thành rách ra gần chỗ chia nhánh. Những chỗ vẽ khác thật:
khe quanh mạch vẽ rộng hơn; máu trong mạch vẽ thưa để thấy lớp lót; chỗ tắc nằm gọn trong khung hình; việc mất nhiều năm rút lại còn vài giây, vũng máu thật lớn hơn khung hình này hàng trăm lần. Hai bài này mới đọc phần tóm tắt, tra qua PubMed.

### Não bổ đôi

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Kleine và cộng sự, J Neurointerv Surg 2017;9:234-239](https://doi.org/10.1136/neurintsurg-2015-012243) | 279 người tắc động mạch não giữa: nhân sâm chết hay còn là do chỗ tắc chặn những nhánh đậu vân nào; các nhánh này không có đường vòng. Nhánh bị chặn thì vùng của nó chết ở 91% số lần, nhánh không bị chặn thì vùng của nó còn ở 81%. Trên hình, cục máu kẹt sau cả chín nhánh nên nhân bèo còn sống. |
| [Hemphill và cộng sự, Stroke 2001;32:891-897](https://doi.org/10.1161/01.str.32.4.891) | Thang điểm chảy máu não: khối máu từ 30 ml trở lên là một điểm nặng. Khối máu trên hình khoảng 27 ml. |
| [Wardlaw và cộng sự, Lancet Neurol 2013;12:483-497](https://doi.org/10.1016/S1474-4422(13)70060-7) | Tắc một mạch nhỏ đi sâu vào não: ổ chết hình ống dọc theo mạch đó, dưới 20 mm, thường ở nhân nền và bao trong. Có triệu chứng hay không là do ổ chết nằm ở đâu, không phải do lớn hay nhỏ. Ổ chết trên hình rộng khoảng 7 mm, vắt qua bao trong. |

Hai bài đầu mới đọc phần tóm tắt, bài thứ ba đọc bản đầy đủ, đều tra qua PubMed.

### Thành động mạch cảnh phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Hội Xơ vữa động mạch châu Âu, Eur Heart J 2020;41:2313-2330](https://doi.org/10.1093/eurheartj/ehz962) | Các bước, đúng thứ tự: mỡ xấu chui xuyên qua tế bào lót rồi mắc lại ở áo trong; mỡ mắc lại làm lớp lót viêm và mọc móc giữ bạch cầu; bạch cầu lách vào, ăn mỡ, thành tế bào bọt. |
| [Nielsen, Atherosclerosis 1996;123:1-15](https://doi.org/10.1016/0021-9150(96)05802-9) | Mỡ vào nhiều hay ít là do hai thứ: nồng độ trong máu và độ kín của lớp lót. Nên ở người mỡ máu cao, hình có nhiều mỡ trong máu hơn và mỡ vào trước; ở người tăng huyết áp hay hút thuốc, lớp lót bị hại trước. |
| [Kornerup và cộng sự, Arterioscler Thromb Vasc Biol 2002;22:1168-1174](https://doi.org/10.1161/01.ATV.0000022849.26083.FA) | 16 người đái tháo đường típ 2 so với 29 người khoẻ: mỡ xấu lọt khỏi lòng mạch 5,4% so với 4,1% mỗi giờ. Đo cho cả cơ thể, không riêng động mạch cổ. |
| [Nakashima và cộng sự, Arterioscler Thromb Vasc Biol 2007;27:1159-1165](https://doi.org/10.1161/ATVBAHA.106.134080) | Mạch vành của người ở giai đoạn sớm: mỡ lắng ở lớp sâu của áo trong trước, bạch cầu ăn mỡ tới sau. |
| [Penn và cộng sự, Am J Physiol 1997;272:H1560-H1570](https://doi.org/10.1152/ajpheart.1997.272.4.H1560) | Chuột tăng huyết áp lâu ngày: lớp lót lọt hơn, còn lá đàn hồi trong vẫn chặn lại, nên chất từ máu ứ ở áo trong. Trên hình, không hạt mỡ nào sang tới áo giữa. |
| [Kaufman và cộng sự, Lancet 2016;388:696-704](https://doi.org/10.1016/S0140-6736(16)00378-0) | Theo dõi 10 năm ở sáu vùng đô thị Mỹ: bụi mịn cao hơn 5 µg/m³ thì vôi ở mạch vành tăng nhanh hơn 4,1 đơn vị Agatston mỗi năm (1,4-6,8). Thành động mạch cảnh thì không thấy dày lên nhanh hơn (-0,9 µm mỗi năm, từ -3,0 đến 1,3), nên trang chỉ nói "có thể". |
| [Krüger-Genge và cộng sự, Int J Mol Sci 2019;20:4411](https://doi.org/10.3390/ijms20184411) | Tế bào lót dài 30-50 µm, rộng 10-30 µm, ở động mạch chủ dày khoảng 1 µm. Trên hình 34 x 12 µm. |
| [Downey và cộng sự, J Appl Physiol 1990;69:1767-1778](https://doi.org/10.1152/jappl.1990.69.5.1767) | Bạch cầu đang trôi trong máu rộng 6-8 µm, bạch cầu đơn nhân thuộc loại lớn nhất. Trên hình 8,8 µm, ăn no mỡ thì khoảng 20 µm. |
| [O'Connell và cộng sự, Matrix Biol 2008;27:171-181](https://doi.org/10.1016/j.matbio.2007.10.008) | Cơ trơn và sợi collagen trong áo giữa nằm vòng quanh lòng mạch, nên cắt dọc mạch thì thấy tế bào cơ bị cắt ngang. Nhân tế bào cơ nghiêng chừng 19 độ, mỗi lớp dày 14 µm. Đo ở động mạch chủ bụng của chuột cống. |

Những chỗ vẽ khác thật: hạt mỡ xấu thật nhỏ hơn 0,07 µm, trên hình to hơn khoảng 100 lần để mắt thấy được; áo trong lúc đầu vẽ mỏng, khoảng 10 µm, để lớp lót, áo trong và áo giữa cùng nằm trong một
khung; việc kéo dài hàng chục năm rút lại còn hơn mười giây. Chưa tìm được bài đo cỡ tế bào bọt ở động mạch cảnh người. Bài của Hội Xơ vữa động mạch châu Âu, của Krüger-Genge và của O'Connell đã đọc phần liên quan trong bản
đầy đủ trên PubMed Central; các bài còn lại mới đọc phần tóm tắt, tra qua PubMed.

### Động mạch nhỏ phóng to, và thành động mạch khi có tuổi

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Ritt và cộng sự, J Hypertens 2008;26:1427-1434](https://doi.org/10.1097/HJH.0b013e3282ffdc66) | Mạch nhỏ ở đáy mắt, đo trên người sống: bề dày thành so với lòng mạch là 0,36 ở 21 người tăng huyết áp chưa uống thuốc, 0,28 ở 29 người khoẻ. Lượng thành mạch không khác nhau có ý nghĩa. Hình vẽ đúng hai tỉ lệ này. |
| [Korsgaard và cộng sự, Hypertension 1993;22:523-526](https://doi.org/10.1161/01.hyp.22.4.523) | Mạch nhỏ dưới da của 16 người tăng huyết áp chưa uống thuốc: lòng mạch hẹp hơn, lượng thành mạch như người khoẻ. Tức là thành mạch xếp lại quanh một lòng mạch nhỏ hơn. |
| [Schiffrin và cộng sự, Hypertension 1994;23:83-91](https://doi.org/10.1161/01.hyp.23.1.83) | Cũng mạch nhỏ dưới da: bề dày lớp cơ so với lòng mạch 7,5-8,0% ở người tăng huyết áp, 5,2% ở người khoẻ. |
| [Park và Schiffrin, J Hypertens 2001;19:921-930](https://doi.org/10.1097/00004872-200105000-00013) | 38 người tăng huyết áp nhẹ: 97% có mạch nhỏ dày thành bất thường (63% nếu lấy ngưỡng chặt hơn), nhiều hơn hẳn số người đã dày cơ tim (34%). |
| [Barton và cộng sự, J Hypertens 2007;25:2117-2124](https://doi.org/10.1097/HJH.0b013e32829baae7) | 39 người trầm cảm nặng: chỉ một phần có thần kinh giao cảm hoạt động rất mạnh, và chữa bằng thuốc 12 tuần thì giảm lại. Nên trang nói "có thể". |
| [Husain và cộng sự, World J Cardiol 2014;6:245-252](https://doi.org/10.4330/wjc.v6.i5.245) | Rượu bia làm huyết áp tăng thì chắc, còn vì sao thì chưa rõ hết: mạch kém giãn, thần kinh giao cảm hoạt động mạnh hơn và vài cách giải thích khác. Nên trang nói "có lẽ". |
| [O'Rourke và Hashimoto, J Am Coll Cardiol 2007;50:1-13](https://doi.org/10.1016/j.jacc.2006.12.050) | Khoảng 30 triệu nhịp mỗi năm làm lá đàn hồi của các động mạch lớn mỏi rồi đứt; động mạch cứng lại. |
| [Fritze và cộng sự, J Vasc Res 2012;49:77-86](https://doi.org/10.1159/000331278) | 119 mẫu động mạch chủ của người 40-86 tuổi: càng lớn tuổi, lá đàn hồi càng đứt và khoảng trống giữa các lá càng rộng. |

Hai con số trên nhãn là số suy ra, không phải số đo. Thành mạch từ 0,28 lên 0,36 mà lượng thành không đổi thì lòng mạch hẹp đi 13%; theo định luật Poiseuille, sức cản tỉ lệ nghịch với luỹ thừa bốn của bán kính, nên
tăng 1,8 lần. Lấy số của Schiffrin thì hẹp đi 18% và tăng 2,2 lần; nếu thành mạch của người tăng huyết áp còn dày thêm 18% như Ritt ước tính thì chỉ hẹp đi 6% và tăng 1,3 lần. Vì vậy nhãn chỉ ghi "hơn 1/10" và "gần gấp đôi".
Tất cả các bài này mới đọc phần tóm tắt, tra qua PubMed.

### Tế bào gan phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Goldstein và Brown, Cell 2015;161:161-172](https://doi.org/10.1016/j.cell.2015.01.036) | Phần lớn mỡ xấu (LDL) rời khỏi máu qua thụ thể ở gan. Thụ thể tụ ở các hố có áo; cả hố lõm xuống, đóng lại thành túi, thụ thể quay lên mặt tế bào. Tác giả nói rõ: phần gan người suy từ thí nghiệm trên thú. |
| [Anderson và cộng sự, Cell 1977;10:351-364](https://doi.org/10.1016/0092-8674(77)90022-8) | Nhìn bằng kính hiển vi điện tử ở tế bào người: 60-70% mỡ xấu bám vào các hố chỉ chiếm 2% mặt tế bào; trong 10 phút gần hết đã vào túi, khoảng phút thứ 6 túi nhập vào túi tiêu. |
| [van Antwerpen và Gilkey, J Lipid Res 1994;35:2223-2231](https://pubmed.ncbi.nlm.nih.gov/7897320/) | Hạt mỡ xấu của người là đĩa dẹt, rộng 21,4 nm, dày 12,1 nm, có dải đạm quấn quanh mép. Hình vẽ 22 × 12 nm. |
| [Reihnér và cộng sự, N Engl J Med 1990;323:224-228](https://doi.org/10.1056/NEJM199007263230403) | Mẫu gan lấy lúc mổ sỏi mật: 10 người uống pravastatin 40 mg mỗi ngày trong 3 tuần, 20 người không uống. Thụ thể bắt mỡ xấu tăng 180%, mỡ xấu trong máu giảm 39%. |
| [Mustad và cộng sự, J Lipid Res 1997;38:459-468](https://pubmed.ncbi.nlm.nih.gov/9101427/) | 25 người khoẻ, mỗi người ăn lần lượt ba chế độ: bớt mỡ no từ 15% xuống 6% năng lượng thì thụ thể (đo ở bạch cầu) tăng 10,5%, mỡ xấu giảm 11,8%. |
| [Wisse và cộng sự, Gene Ther 2008;15:1193-1199](https://doi.org/10.1038/gt.2008.60) | Lớp lót mạch trong gan người có lỗ rộng 107 nm, nên hạt mỡ xấu lọt qua dễ dàng để tới tế bào gan. |

Ở cảnh chia đôi, bên không chữa có 5 hố còn tay bắt, bên có thuốc 14 hố: gấp 2,8 lần, đúng mức tăng 180%. Mỡ xấu trôi trong máu bên có thuốc ít hơn 39% (`tests/test_liver_cell.py`). Cảnh nguyên nhân chưa có số đo riêng
ở người mỡ máu cao nên nhãn không ghi số. Những chỗ vẽ khác thật: không vẽ lớp lót có lỗ nằm giữa dòng máu và tế bào gan; các hố ở gần nhau hơn; một lượt bắt mỡ mất vài phút, trên hình còn 6 giây.
Bài của Goldstein và Brown đã đọc bản đầy đủ trên PubMed Central; các bài còn lại mới đọc phần tóm tắt, tra qua PubMed.

### Túi phổi phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Ochs và cộng sự, Am J Respir Crit Care Med 2004;169:120-124](https://doi.org/10.1164/rccm.200308-1107OC) | Đếm trên 6 lá phổi người lớn: trung bình 480 triệu túi khí, mỗi túi 4,2 triệu µm³. Tính ra một túi tròn rộng 200 µm, đúng cỡ trên hình. |
| [Knudsen và Ochs, Histochem Cell Biol 2018;150:661-676](https://doi.org/10.1007/s00418-018-1747-9) | Mao mạch nằm trong vách chung giữa hai túi. Lớp ngăn không khí với máu ở người dày khoảng 2 µm, chỗ mỏng chưa tới 1 µm; diện tích khoảng 140 m². Hình vẽ 2,3 µm. |
| [Miller và cộng sự, ACS Nano 2017;11:4542-4552](https://doi.org/10.1021/acsnano.6b08551) | 14 người khoẻ hít hạt vàng rộng khoảng 4 nm trong 2 giờ: một ngày sau, 12 người có vàng trong máu. Hạt rộng 34 nm vào máu ít hơn. Ở người vừa đột quỵ được mổ lấy mảng xơ vữa động mạch cổ, có vàng nằm trong mảng. |
| [Gan và cộng sự, Thorax 2004;59:574-580](https://doi.org/10.1136/thx.2003.019588) | Gộp 14 nghiên cứu: người bị phổi tắc nghẽn mạn có CRP, fibrinogen, bạch cầu và TNF-alpha trong máu cao hơn người khoẻ. |

Hạt vàng là hạt dùng để thử, không phải bụi ngoài đường; bài của Miller cho thấy hạt cỡ đó đi được từ phổi vào máu người, còn bụi mịn làm đúng như vậy tới mức nào thì chưa đo được hết. Những chỗ vẽ khác thật:
hạt khói và bụi vẽ to hơn hàng chục lần để mắt thấy được; mặt cắt chỉ có một mao mạch chạy dọc, các mao mạch khác bị cắt ngang; vách vỡ trong vài giây, thật ra mất nhiều năm (`tests/test_lung_sacs.py`).
Bài của Knudsen và bài của Miller đã đọc phần liên quan trong bản đầy đủ trên PubMed Central; hai bài kia mới đọc phần tóm tắt, tra qua PubMed.

### Mô mỡ và cầu thận phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Spalding và cộng sự, Nature 2008;453:783-787](https://doi.org/10.1038/nature06902) | Ở người lớn, số tế bào mỡ giữ nguyên dù gầy hay béo, kể cả sau khi giảm cân nhiều; mỗi năm khoảng 10% được thay mới. Nên trên hình không thêm tế bào nào, chỉ to ra. |
| [Cinti và cộng sự, J Lipid Res 2005;46:2347-2355](https://doi.org/10.1194/jlr.M500294-JLR200) | Ở chuột béo và người béo, hơn 90% bạch cầu trong mô mỡ nằm quanh tế bào mỡ đã chết. Tế bào càng to càng dễ chết. |
| [Weisberg và cộng sự, J Clin Invest 2003;112:1796-1808](https://doi.org/10.1172/JCI19246) | Bạch cầu trong mô mỡ nhiều lên theo cỡ tế bào mỡ và cân nặng, ở chuột và cả ở mỡ dưới da của người; chúng là nguồn chính của TNF-alpha (đo ở chuột), còn IL-6 thì nhiều loại tế bào trong mô mỡ cùng tiết. |
| [Stenkula và Erlanson-Albertsson, Am J Physiol 2018;315:R284-R295](https://doi.org/10.1152/ajpregu.00257.2017) | Tế bào mỡ phình to hoạt động kém và kém nghe lời insulin; ăn bớt, vận động làm nó nhỏ lại. |
| [Denic và cộng sự, J Am Soc Nephrol 2017;28:313-320](https://doi.org/10.1681/ASN.2016020154) | 1.638 người hiến thận: 18-29 tuổi có trung bình 990.661 cầu thận còn tốt mỗi bên, 70-75 tuổi còn 520.410; số đã xơ thì từ 16.614 lên 141.714. Ước tính từ thể tích vỏ thận và một mẩu sinh thiết. |
| [Keller và cộng sự, N Engl J Med 2003;348:101-108](https://doi.org/10.1056/NEJMoa020549) | 10 người tăng huyết áp và 10 người khoẻ, đều mất vì tai nạn: số cầu thận mỗi bên là 702.379 so với 1.429.200. Cầu thận người khoẻ 2,79 phần nghìn mm³, tính ra rộng 175 µm, đúng cỡ trên hình. |

Tế bào mỡ vẽ rộng 90 µm lúc gầy và 124 µm lúc béo: đây là cỡ chọn để vẽ, chưa tìm được bài đo đọc được trọn vẹn. Những chỗ vẽ khác thật: việc mất nhiều năm rút lại còn vài giây; hạt chất gây viêm, mỡ, nước và muối vẽ to
hơn hàng nghìn lần; búi mạch thật có nhiều quai hơn; bệnh thận mạn còn có nhiều kiểu hỏng khác, hình chỉ vẽ kiểu xơ từng quai mạch (`tests/test_fat_kidney.py`). Bài của Weisberg và bài của Denic đã đọc phần liên quan trong bản đầy đủ trên PubMed Central; các bài kia mới đọc phần tóm tắt, tra qua PubMed.

### Cục máu đông phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Chernysh và cộng sự, Sci Rep 2020;10:5112](https://doi.org/10.1038/s41598-020-59526-x) | Soi bằng kính hiển vi điện tử cục máu lấy từ động mạch vành: sợi tơ (fibrin) chiếm 43% thể tích, quá nửa chập thành bó; tiểu cầu 31%; hồng cầu 17%, gần hết bị ép méo, chỉ 2% còn hình đĩa; bạch cầu dưới 2%. |
| [Staessens và cộng sự, Haematologica 2020;105:498-507](https://doi.org/10.3324/haematol.2019.219881) | 188 cục máu lấy từ người đột quỵ, soi được 177 cục: chỗ nhiều hồng cầu thì hồng cầu mắc trong lưới sợi mảnh, chỗ nhiều tiểu cầu thì sợi tơ dày đặc. |
| [Patrono, J Am Coll Cardiol 2015;66:74-85](https://doi.org/10.1016/j.jacc.2015.05.012) | Aspirin liều thấp khoá men COX-1 của tiểu cầu rất lâu, nên bớt thromboxan A2 và bớt kết dính tiểu cầu. |

Hồng cầu vẽ rộng 7,5 µm, tiểu cầu 2,5 µm. Những chỗ vẽ khác thật: vỏ xơ ở chỗ nứt vẽ dày khoảng 20 µm để thấy được cả lòng mạch lẫn lõi mỡ trong một khung, còn vỏ xơ của mảng đã nứt ở động mạch cảnh dày trung vị 0,3 mm (Redgrave 2008);
sợi tơ và gai tiểu cầu vẽ dày hơn thật để mắt thấy được, và vẽ thưa hơn nhiều; cục máu thật đặc kín, ở đây để hở cho thấy bên trong; việc kéo dài nhiều phút rút lại còn vài giây. Cảnh aspirin cho thấy thuốc làm gì, không phải tỉ lệ: con số là 19 trong 100 ca
đột quỵ tránh được. Bài của Chernysh và bài của Staessens đã đọc phần liên quan trong bản đầy đủ trên PubMed Central; bài kia mới đọc phần tóm tắt, tra qua PubMed.

### Máu đứng yên trong tiểu nhĩ, phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Watson, Shantsila và Lip, Lancet 2009;373:155-166](https://doi.org/10.1016/S0140-6736(09)60040-4) | Ba thứ gộp lại làm máu đông trong tâm nhĩ rung: máu ứ, lớp lót tim hỏng, máu dễ đông hơn. |
| [Fatkin và cộng sự, Circulation 1997;96:889-896](https://doi.org/10.1161/01.cir.96.3.889) | Máu người trong ống nghiệm: chảy chậm thì hồng cầu dính nhau, càng nhiều fibrinogen càng dính. Khử tiểu cầu hay cho aspirin, heparin, warfarin đều không làm mất. Đây là làn "khói" bác sĩ thấy trên siêu âm tim. |
| [Wysokinski và cộng sự, J Thromb Haemost 2004;2:1637-1644](https://doi.org/10.1111/j.1538-7836.2004.00899.x) | 22 cục máu lấy khi mổ thay van hoặc lấy cục tắc: phần giàu sợi tơ nhiều hơn phần giàu tiểu cầu, hợp với việc warfarin chặn được nhiều đột quỵ. |
| [Gauer và cộng sự, Res Pract Thromb Haemost 2020;4:1269-1281](https://doi.org/10.1002/rth2.12443) | Huyết tương có warfarin, rivaroxaban hay apixaban, kích đông bằng yếu tố mô: bắt đầu đông muộn hơn; lưới thưa hơn, rõ nhất với rivaroxaban. Lí do là sinh ra ít thrombin hơn. |

Hồng cầu rộng 7,5 µm, trong chồng cách nhau 2,5 µm; vân cơ tim cách nhau 1,9 µm. Những chỗ vẽ khác thật: hồng cầu vẽ thưa hơn nhiều; lớp mô dưới lớp lót tim vẽ mỏng hơn để thấy được cả cơ tim; sợi tơ vẽ dày hơn và thưa hơn;
thành tâm nhĩ ở đây không rung; việc kéo dài nhiều giờ rút lại còn vài giây. Trong cảnh chia đôi, hồng cầu ở cả hai bên đều dính thành chồng: thuốc chống đông chỉ làm sợi tơ khó dệt. Bài của Gauer đã đọc phần liên quan trong bản đầy đủ trên
PubMed Central; ba bài kia mới đọc phần tóm tắt, tra qua PubMed.

### Tế bào não phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Saver, Stroke 2006;37:263-266](https://doi.org/10.1161/01.STR.0000196957.55928.ab) | Tắc mạch lớn: trung bình mỗi phút mất 1,9 triệu tế bào thần kinh, 14 tỉ chỗ nối và 12 km sợi thần kinh, tính từ một ổ chết 54 ml hình thành trong 10 giờ. |
| [Desai và cộng sự, Stroke 2019;50:34-37](https://doi.org/10.1161/STROKEAHA.118.023499) | Đo ở 415 người tắc mạch lớn: trung bình 2 triệu tế bào mỗi phút, nhưng mỗi người một khác, từ dưới 35.000 tới trên 27 triệu; nửa số người mất dưới 0,9 triệu. |
| [Zhang và cộng sự, J Neurosci 2005;25:5333-5338](https://doi.org/10.1523/JNEUROSCI.1085-05.2005) | Soi thẳng vào não chuột sống: gai của tế bào não cách mao mạch trung bình 13 µm. Máu còn dưới một phần mười thì sợi nhánh biến dạng, gai mất trong 10 phút; cục máu tự tan, máu về trong 20 đến 60 phút thì sợi và gai trở lại ở 3 trong 5 con (thêm một con không đo dòng máu), nhiều gai lệch chỗ cũ; 7 trong 13 con máu không về thì không hồi. Máu còn một nửa thì 5 giờ sau gai vẫn nguyên. |
| [Murphy và cộng sự, J Neurosci 2008;28:1756-1772](https://doi.org/10.1523/JNEUROSCI.5128-07.2008) | Ở chuột, ngừng máu 2 đến 3 phút là tế bào mất điện, sợi nhánh bắt đầu hỏng; máu về thì hình dạng sợi hồi lại trong 10 đến 60 phút, còn chức năng cảm giác phải 45 phút đến 2 giờ. |
| [Deitcher và cộng sự, Cereb Cortex 2017;27:5398-5414](https://doi.org/10.1093/cercor/bhx226) | Dựng 3D 60 tế bào tháp của vỏ não người: 5,6 chùm sợi nhánh quanh gốc, sợi dày trung bình 0,76 µm, mỗi tế bào có 25.000 đến 30.000 gai. |
| [Smith và cộng sự, Front Physiol 2019;10:233](https://doi.org/10.3389/fphys.2019.00233) | Mao mạch vỏ não người rộng 6,23 ± 1,3 µm (số đo của Cassot 2006). |

Trên trang viết "khoảng 2 triệu tế bào mỗi phút" vì hai nghiên cứu trên người cho số trung bình gần nhau; đó là con số của tắc mạch lớn, tắc mạch nhỏ thì ít hơn nhiều. Chuyện sợi nhánh hỏng rồi lành lại mới thấy ở chuột.
Những chỗ vẽ khác thật: ánh vàng là cách vẽ tín hiệu điện, mắt thường không thấy; mô não thật đặc kín, ở đây bỏ bớt sợi để nhìn xuyên qua; gai vẽ ít hơn hàng trăm lần; trong khung chỉ thấy phần gốc của sợi nhánh nên sợi dày hơn số trung bình;
thân tế bào rộng 20 µm là cỡ chọn để vẽ; hạt oxy vẽ to hơn hàng nghìn lần; việc kéo dài từ vài phút tới vài giờ rút lại còn vài giây. Màu tím và đen cùng nghĩa với hình cả bộ não. Bài của Zhang, Murphy, Deitcher và Smith đã đọc phần liên quan trong
bản đầy đủ trên PubMed Central; hai bài của Saver và Desai mới đọc phần tóm tắt, tra qua PubMed.

### Đảo tụy phóng to

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Cabrera và cộng sự, Proc Natl Acad Sci USA 2006;103:2334-2339](https://doi.org/10.1073/pnas.0510790103) | Đảo tụy của 5 người hiến tạng: khoảng 55% là tế bào beta, 38% là tế bào alpha, còn lại phần lớn là delta. Các loại nằm xen lẫn, không loại nào gom riêng một chỗ; phần lớn nằm sát mao mạch. Trên hình: 55%, 37% và 8%. |
| [Rahier và cộng sự, Diabetes Obes Metab 2008;10 (phụ bản 4):32-42](https://doi.org/10.1111/j.1463-1326.2008.00969.x) | Khám nghiệm tụy của 57 người châu Âu đái tháo đường típ 2 và 52 người không bệnh: khối tế bào beta ít hơn trung bình 39%; bệnh dưới 5 năm ít hơn 24%, trên 15 năm ít hơn 54%. Trên hình mất 54%. |
| [Butler và cộng sự, Diabetes 2003;52:102-110](https://doi.org/10.2337/diabetes.52.1.102) | Khám nghiệm tụy của 124 người: người đái tháo đường típ 2 có ít tế bào beta hơn 63% nếu béo, 41% nếu gầy, so với người không bệnh cùng vóc dáng. |
| [Yoon và cộng sự, J Clin Endocrinol Metab 2003;88:2300-2308](https://doi.org/10.1210/jc.2002-020735) | Ở Hàn Quốc: tế bào beta chiếm 1,4% tuyến tụy ở 25 người đái tháo đường, 1,9% đến 2,1% ở người không bệnh, tức ít hơn chừng 3 phần 10. |
| [Sakuraba và cộng sự, Diabetologia 2002;45:85-96](https://doi.org/10.1007/s125-002-8248-z) | Ở Nhật, 14 người đái tháo đường típ 2 và 15 người không bệnh: khối tế bào beta ít hơn 30%; khoảng 15% số đảo tụy có lắng chất amyloid. |
| [Ionescu-Tirgoviste và cộng sự, Sci Rep 2015;5:14634](https://doi.org/10.1038/srep14634) | Tụy của một người 35 tuổi: đảo tụy rộng trung bình 109 µm. Trên hình rộng trung bình 107 µm. |

Con số "sau 15 năm còn khoảng một nửa" lấy từ người châu Âu. Ở người Nhật và Hàn Quốc, số đo trung bình ít hơn chừng 3 phần 10 (không tách theo số năm bệnh); chưa tìm được số đo trên người Việt. Tế bào còn lại cũng làm việc kém đi, hình không vẽ điều này.
Những chỗ vẽ khác thật: màu xanh, cam, tím là màu chọn để phân biệt, mắt thường không thấy; tế bào beta rộng 12 µm là cỡ chọn để vẽ; hạt insulin và đường vẽ to hơn hàng nghìn lần; việc mất hàng chục năm rút lại còn vài giây (`tests/test_islet.py`).
Bài của Cabrera và bài của Ionescu-Tirgoviste đã đọc phần liên quan trong bản đầy đủ; bốn bài kia mới đọc phần tóm tắt, tra qua PubMed.

### Sợi cơ và mao mạch

| Nguồn | Nội dung lấy từ nguồn |
|---|---|
| [Garvey và cộng sự, J Clin Invest 1998;101:2377-2386](https://doi.org/10.1172/JCI1557) | Sinh thiết cơ trước và sau khi truyền insulin: số cửa GLUT4 ở phần màng tăng 2,8 lần ở người nhạy insulin, 1,5 lần ở người kháng insulin và người đái tháo đường típ 2. Tổng số cửa trong cơ thì không ít đi. Trên hình: 8 thành 22 cửa, và 8 thành 12 cửa. |
| [Kennedy và cộng sự, Diabetes 1999;48:1192-1197](https://doi.org/10.2337/diabetes.48.5.1192) | Đạp xe 45 đến 60 phút: số cửa ở màng tăng 74% ở 5 người đái tháo đường típ 2, 71% ở 5 người khoẻ. Trên hình: 8 thành 14 cửa. |
| [DeFronzo, Tripathy, Diabetes Care 2009;32 (phụ bản 2):S157-S163](https://doi.org/10.2337/dc09-S302) | Khi truyền insulin, khoảng 80% lượng đường được cơ xương nhận lấy; cơ kém nghe lời insulin là chỗ hỏng sớm nhất của đái tháo đường típ 2. |
| [Llewellyn và cộng sự, Nature 2008;454:784-788](https://doi.org/10.1038/nature07104) | Đốt cơ của người sống, đo bằng ống soi ở cẳng tay: khoảng 3 µm. Trên hình 2,9 µm. |

Bài của DeFronzo và Llewellyn đã đọc bản đầy đủ trên PubMed Central; hai bài còn lại mới đọc phần tóm tắt, tra qua PubMed.

### Đã từng đột quỵ

Người đã từng đột quỵ được mời trước mọi người khác, nên từ bản 2.58 trang của họ kể điều này đầu tiên. Mô hình không dùng thông tin này làm đầu vào: đó chính là điều nó học cách nhận ra.

- **Vết cũ trông thế nào.** Mena và cộng sự soi 137 ổ nhồi máu não, từ 1 ngày tới 53 năm: mô chết được dọn dần, để lại hốc và sẹo. Trên hình, chỗ đó lõm chừng 1 cm, trơn, màu vàng nâu, mạch máu vẫn bắc ngang ở trên. Chỗ vẽ (vùng của động mạch não giữa trái) chỉ là ví dụ; phim nói rõ vết của mỗi người một khác.
- **Vùng quanh đó làm thay được một phần.** Não còn lành sắp xếp lại, và tập luyện giúp việc đó (Hara, bài tổng quan). Màu xanh ngọc trên hình là cách tô để thấy vùng này, không phải màu thật. Không phải ai cũng hồi phục hết.
- **Bị lại nhiều không.** Theo dõi 313.162 người đột quỵ lần đầu ở Úc và New Zealand: 11,0% bị lại sau 1 năm, 19,8% sau 5 năm (Peng). Gộp 13 nghiên cứu trước đó cho số gần như vậy ở năm đầu, 11,1%, và cao hơn sau 5 năm, 26,4% ([Mohan và cộng sự, Stroke 2011;42:1489-1494](https://doi.org/10.1161/STROKEAHA.110.602615)).
- **Ở Việt Nam.** Trong 951 người nằm viện vì đột quỵ ở 6 bệnh viện, 17,5% là bị lại (Pham). Đây là tỉ lệ trong những người đang nằm viện và còn trả lời được, không phải khả năng bị lại. Chưa có nghiên cứu theo dõi nào ở Việt Nam mà dự án tìm được.
- **Chặn được bao nhiêu.** PROGRESS bốc thăm 6.105 người: sau 4 năm, 307 trong 3.051 người uống thuốc hạ huyết áp bị đột quỵ lại, so với 420 trong 3.054 người không uống. Người không tăng huyết áp cũng có lợi.
- **Thôi thuốc thì sao.** Ở Đài Loan, trong 45.151 người tắc mạch não đang uống thuốc mỡ máu, ai thôi uống sau ba tới sáu tháng thì bị lại nhiều hơn 42% trong một năm sau đó (Lee). Đây là theo dõi, không bốc thăm, và bài không biết vì sao họ thôi thuốc; nên phim chỉ dặn đừng tự ngưng, không nêu con số này.
- **Việc của bác sĩ:** tìm nguyên nhân lần trước rồi chọn thuốc theo nguyên nhân đó ([khuyến cáo AHA/ASA 2021, Stroke 2021;52:e364-e467](https://doi.org/10.1161/STR.0000000000000375)). Người từng chảy máu não thì thuốc khác hẳn người từng tắc mạch, nên phim không nêu tên thuốc nào để uống.

Pham và Lee đọc bản đầy đủ trên PubMed Central; Mena, Hara, Peng, Mohan và PROGRESS mới đọc phần tóm tắt trên PubMed. Cách vẽ được kiểm ở `tests/test_prior_stroke.py`.

### Hẹp mạch trong sọ

Mảng xơ vữa không chỉ mọc ở mạch cổ. Trong 2.864 người Trung Quốc vừa bị thiếu máu não, 46,6% có mạch lớn trong sọ hẹp từ một nửa trở lên; trong 1.335
người đó, 261 người hẹp cả động mạch cảnh ở cổ (CICAS). Người từ 40 tuổi chưa đột quỵ thì 7,6% đã hẹp sẵn, và tỉ số chênh là 2,40 với tăng huyết áp,
1,68 với đái tháo đường (Sun). Vì vậy câu chuyện này hiện cho người có một trong hai bệnh đó.

Trên hình, chỗ hẹp nằm ở đoạn đầu của động mạch não giữa, nơi hay hẹp nhất trong sọ, và cục máu đông tại chỗ. Đó chỉ là một trong vài đường: ở 657 người Hàn
Quốc đột quỵ vì hẹp mạch trong sọ, chụp phim đoán 19,0% tắc ngay tại chỗ hẹp, 46,3% do cục máu rời đi tắc phía trên, 21,0% do bít miệng các mạch nhỏ (theo
bài tổng quan của Banerjee). Bốn nguồn nằm ở bảng trên; ba nghiên cứu mới đọc phần tóm tắt, bài của Banerjee đọc bản đầy đủ, đều tra qua PubMed. Chưa tìm
được số liệu của người Việt.

### Gọi 115 sớm

Con số ở đoạn cuối là chênh lệch giữa nhóm dùng thuốc tan cục máu đông và nhóm không dùng, tính trên 100 người: 32,9% so với 23,1% khi dùng trong 3
giờ, 35,3% so với 30,1% khi dùng từ 3 đến 4,5 giờ (Emberson, đọc bản đầy đủ trên PubMed Central). "Gần như lành hẳn" là mRS 0 hoặc 1 sau 3 đến 6
tháng: không còn tàn tật đáng kể. Thuốc cũng gây hại: chảy máu não gây tử vong trong 7 ngày tăng từ 0,4% lên 2,7%, nên phải chụp phim trước. Dùng
sau 4,5 giờ thì lợi ích chưa rõ; vài người được chọn bằng phim tưới máu vẫn có thể dùng muộn hơn. Kéo cục máu ra bằng dụng cụ thì làm được tới 24 giờ
ở người đủ điều kiện (Bộ Y tế 2024, mục can thiệp nội mạch). Bài của nhóm HERMES mới đọc phần tóm tắt.

Dụng cụ trên hình là lưới lấy huyết khối dài 20 mm, nở bằng lòng mạch, đi trong ống thông nhỏ đường kính ngoài 0,8 mm từ động mạch đùi lên; hướng dẫn
của Bộ Y tế ghi lưới rộng 4 đến 6 mm, dài 20 đến 40 mm. Thời gian trong phim được rút ngắn, và vùng não "sống lại" là hình minh hoạ: không phải ai tới
sớm cũng khỏi, không phải ai tới muộn cũng hết cách.

Ba dòng cho lúc chờ xe theo lời khuyên của Trung tâm Đột quỵ, Bệnh viện Bạch Mai trên báo Văn Hóa 9/1/2026 và
[VnExpress 22/12/2026](https://vnexpress.net/bac-si-bach-mai-chi-7-nguyen-tac-phong-dot-quy-trong-mua-lanh-5158656.html) (bài sau nói thêm về cạo gió);
nằm nghiêng khi rối loạn ý thức còn có trong hướng dẫn của Bộ Y tế. Chúng nhắm đúng việc người nhà hay làm. Truong và cộng sự (đọc bản đầy đủ) hỏi 328
người đột quỵ hoặc người nhà ở Bệnh viện Đa khoa tỉnh Thanh Hóa năm 2022: 8 người đi xe cấp cứu, 183 đi taxi, 90 đi ô tô riêng, 34 đi xe máy; 62 lần cho uống
thuốc, 29 lần cho ăn hoặc uống; có người xoa bóp, chích máu đầu ngón tay. Trung vị là 324 phút mới tới viện. Đây là một bệnh viện, chưa phải cả nước.

### Méo miệng rồi tự hết

Phim cho mọi người, vì dấu hiệu tự hết là lúc người ta hay bỏ qua nhất. Tên y khoa là thiếu máu não thoáng qua (TIA).

- **Vì sao tự hết.** Cục máu đông thường tự tan hoặc trôi đi, dấu hiệu thường kéo dài chưa tới năm phút (Hội Đột quỵ Hoa Kỳ). Trên hình, việc đó rút lại còn mười giây.
- **Nguy hiểm tới đâu.** Gộp từ 68 nghiên cứu: 4,7% bị đột quỵ trong 90 ngày, 2,4% ngay trong 2 ngày đầu (Shahjouei, đọc bản đầy đủ trên PubMed Central). Câu "một nửa ngay hai ngày đầu" là 2,4 chia 4,7;
  bản tuyên bố của Hội Tim mạch Hoa Kỳ cũng viết gần một nửa ([Amin và cộng sự, Stroke 2023;54:e109-e121](https://doi.org/10.1161/STR.0000000000000418), mới đọc phần tóm tắt). Các nghiên cứu sau năm 1999 cho số thấp hơn: 3,9% trong 90 ngày.
- **Chữa ngay thì khác bao nhiêu.** Ở Oxford, khi phòng khám đổi từ chờ hẹn sang khám và cho thuốc ngay trong ngày, tỉ lệ đột quỵ trong 90 ngày từ 10,3% (32 trong 310 người) còn 2,1% (6 trong 281 người)
  (Rothwell, mới đọc phần tóm tắt). Đây là so trước và sau, không bốc thăm, và gồm cả người đột quỵ nhẹ; nên trang viết "ít đi khoảng 80%", không viết "tránh được".
- **Đã hết chưa chắc là không sao.** Chụp cộng hưởng từ thì khoảng một phần ba số người có vết tổn thương mới trong não ([Brazzelli và cộng sự, Ann Neurol 2014;75:67-76](https://doi.org/10.1002/ana.24026), đọc bản đầy đủ).
- **Những chỗ vẽ khác thật:** hình vẽ cả vùng của động mạch não giữa thiếu máu; thật thì thường chỉ một nhánh nhỏ. Cục máu cũng có khi từ tim, khi đó thuốc là thuốc chống đông, không phải aspirin. Các bài đều tra qua PubMed.

### Ngủ dậy mới thấy

Phim cho mọi người. Ngủ dậy mới thấy méo miệng, yếu tay thì không ai biết đột quỵ từ mấy giờ, nên nhiều nhà tự cho là đã muộn. Ảnh chụp não trả lời thay cho đồng hồ.

- **Có hay gặp không.** 14,3% trong 1.854 ca nhồi máu não vào cấp cứu quanh Cincinnati, Mỹ (Mackey); 19% trong 60.320 ca đột quỵ ở Na Uy (Søyland). Mackey đếm được 273 ca, chia thẳng ra là 14,7%; trang dùng số mà bài báo ghi.
- **Vì sao vẫn đáng đi.** Ở Cincinnati, nếu bỏ điều kiện về giờ thì 35,9% ca ngủ dậy mới thấy đủ điều kiện dùng thuốc tan cục máu. Vậy mà ở Na Uy chỉ 7,6% được dùng, so với 26,4% ở người biết rõ giờ.
- **Chụp rồi dùng thuốc.** WAKE-UP chọn người bằng cộng hưởng từ: gần như lành hẳn 53,3% so với 41,8%, chảy máu não có triệu chứng 2,0% so với 0,4%, tử vong 4,1% so với 1,2%. Thử nghiệm dừng sớm vì hết kinh phí, mới có 503 trong 800 người dự định.
- **Chụp rồi kéo cục máu.** DAWN, 206 người, sau 6 đến 24 giờ: 49% so với 13% tự lo được cho mình. DEFUSE 3, 182 người, sau 6 đến 16 giờ: 45% so với 17%. Cả hai chỉ nhận người tắc mạch lớn mà ảnh chụp còn vùng cứu được, và dừng sớm khi kết quả đã rõ, nên con số có thể cao hơn thật một chút.
- **Ở Việt Nam.** Bệnh viện Nhân dân 115, TP.HCM, 8/2022 đến 3/2024: 122 người được kéo cục máu sau 6 đến 24 giờ, 45,9% tự lo được cho mình sau 90 ngày, 10,7% tử vong, 6,6% chảy máu não có triệu chứng (Pham). Một bệnh viện, không có nhóm so sánh.
- **Hai điều phim phải nói cùng lúc:** vẫn đáng đi, và không phải ai cũng còn kịp. Bác sĩ tính giờ từ lúc cuối còn bình thường, nên phim nhắc người nhà nói giờ đó.
- **Những chỗ vẽ khác thật:** tia X không nhìn thấy được, vạch sáng chỉ để biết máy quét tới đâu. Ảnh chụp thật là các lát cắt màu xám; màu tím và đen trên não là cách tô của phim. Bàn trượt qua vòng máy, nhưng máy quay trong phim đứng yên so với bàn nên thấy vòng máy trượt. WAKE-UP dùng máy cộng hưởng từ, hình vẽ là máy cắt lớp. Giường, chăn gối và máy chụp là vẽ thêm, không lấy từ lưới giải phẫu (`tests/test_waking.py`).

Mackey, Søyland, DEFUSE 3 và Pham đọc bản đầy đủ trên PubMed Central; WAKE-UP và DAWN mới đọc phần tóm tắt trên PubMed.

### Tắc ở đâu, mất gì ở đó

Phim cho mọi người, trả lời câu hay bị hỏi nhất: vì sao người này liệt tay mà người kia chỉ nói khó. Mỗi vùng não lo một việc, nên dấu hiệu tuỳ vào chỗ bị tắc.

- **Ai nuôi vùng nào.** Cảnh đầu tô ba cặp động mạch và phần vỏ não của mỗi cặp, rồi nhấc nửa não trái lên để thấy mặt trong. Mỗi hồi não tô theo động mạch mà nó hay chết theo khi mạch tắc: lấy từ bảng 3 của Liu và cộng sự (1.298 người đột quỵ chụp cộng hưởng từ), đối chiếu với Kim và cộng sự (1.160 người Hàn Quốc tắc mạch lớn).
  Từ đây viết gọn: não trước, não giữa, não sau là ba cặp động mạch cùng tên. Não trước: mặt trong phía trước và hồi trán trên. Não giữa: gần hết mặt ngoài. Não sau: mặt trong phía sau và mặt dưới. Trên hình, ba phần chiếm 17,7%, 61,7% và 20,6% bề mặt vỏ não; Kim đo theo thể tích đại não thì được 13%, 54% và 14%, còn 20% là vùng giáp ranh.
  So với hình hay gặp trong sách, phần của não sau nhỏ hơn: hồi thái dương dưới và hồi chẩm ngoài phần lớn chết theo não giữa. Ba chỗ còn tranh cãi: hồi chẩm trên chia đôi, hồi chẩm dưới thì hai nghiên cứu nói ngược nhau, nên cả hai tô lẫn màu; hồi trán trên thì Kim thấy chủ yếu là não trước, Liu thấy lẫn não giữa (mới có 29 ca tắc động mạch não trước), hình theo Kim.
  Vùng não đói máu và chết dần trong các phim được vẽ từ trước, theo khoảng cách tới động mạch não giữa bên trái. Đặt lên bản đồ này thì khớp: sau 8 giờ, 98% vùng chết nằm trong phần của não giữa; vùng đói máu rộng nhất thì 93%, còn lại lấn sang dải giáp ranh; không chỗ nào sang não phải.
  Bấm vào não ở hai cảnh này thì trang đọc tên hồi não kèm động mạch nuôi nó, hoặc "giáp ranh" khi hai bên gần ngang nhau.
  Ranh giới thật khác nhau ở mỗi người: bơm màu vào 50 bán cầu não, [van der Zwan](https://doi.org/10.3171/jns.1992.77.6.0927) đếm được 26 kiểu vùng của não trước, 17 kiểu của não giữa và 22 kiểu của não sau. Vì vậy hình tô mờ dần chứ không kẻ vạch, và dải ở đỉnh đầu rộng 2,4 cm là chỗ chúng tôi chọn để vẽ, không phải số đo.
  Tiểu não và thân não do cặp động mạch đốt sống nuôi, không tính trong ba cặp này. Ở mặt trong, thể chai, vách mỏng giữa hai não thất và vòm não là vẽ thêm vì lưới gốc để trống; mép trên của thể chai đi ngay dưới động mạch quanh thể chai của lưới, đồi thị là của lưới.
- **Vùng nào ở đâu.** Màu tô thẳng lên các hồi não của lưới giải phẫu, theo tên hồi: vùng cử động ở hồi trước trung tâm, vùng cảm giác ở hồi sau trung tâm; vùng Broca ở phần nắp và phần tam giác của hồi trán dưới trái, vùng Wernicke ở phần sau của hồi thái dương trên trái;
  vùng nhìn ở quanh rãnh cựa (hồi chêm, hồi lưỡi, cực chẩm). Ranh giới vùng Wernicke mỗi sách vẽ một khác: có sách tính cả hồi trên viền và hồi góc. Hình lấy phần ít bị tranh luận nhất. Vị trí và độ rộng từng vùng còn khác nhau ở mỗi người.
- **Vì sao mặt và tay yếu nhiều hơn chân.** Trên hồi trước trung tâm, phần lo mặt và tay nằm ở mặt ngoài, do não giữa nuôi; phần lo chân nằm ở đỉnh đầu và mặt trong, do não trước nuôi (StatPearls, Precentral Gyrus). Nên trong phim, tắc động mạch não giữa thì đỉnh đầu còn màu, không chết theo.
  Câu trên phim viết "thường": tắc ngay gốc động mạch não giữa thì bó dây thần kinh ở sâu cũng chết, chân yếu nặng như tay. Tắc động mạch não trước ít gặp hơn nhiều (71 trong 1.160 ca của Kim, 29 trong 1.298 ca của Liu) và hay bị bỏ sót vì dấu hiệu khó thấy ([StatPearls, Anterior Cerebral Artery Stroke](https://www.ncbi.nlm.nih.gov/books/NBK537333/)).
- **Bên trái, bên phải.** Não trái điều khiển nửa người bên phải và ngược lại; tiểu não thì cùng bên. Vùng nói nằm bên trái ở phần lớn mọi người: đo ở 326 người khoẻ, chỉ 4% người thuận hẳn tay phải có vùng nói ở não phải, người thuận hẳn tay trái là 27% (Knecht).
- **Dấu hiệu nào hay gặp.** 474 ca đột quỵ lần đầu phải nằm viện ở Mỹ: yếu liệt 81,6%, rối loạn cảm giác 44,5%, nói khó 24,0%, mất nửa tầm nhìn 14,6%, đi không vững 10,8% (Rathore). Một người có thể có nhiều dấu hiệu, nên cộng lại quá 100.
  Số này lấy từ hồ sơ bệnh viện: dấu hiệu không ai ghi thì không đếm được, nên tê và nhìn mờ có thể còn nhiều hơn.
- **Mất nửa tầm nhìn.** Nhồi máu vỏ não ở vùng của động mạch não sau thì triệu chứng chính là mất một phần tầm nhìn (137 ca, Kumral). Hỏng bên trái thì mất nửa bên phải ở **cả hai mắt**, không phải mù một mắt: vì vậy khung hình tối đi một nửa, để người xem thấy như người bệnh thấy.
- **Những chỗ vẽ khác thật:** ổ nhồi máu thật đi theo vùng của động mạch, thường rộng hơn và lẫn nhiều vùng; ở đây tô đúng một vùng cho dễ hiểu. Yếu tay chân còn hay do tắc mạch nằm sâu, vỏ não không việc gì (phim "Tắc mạch nhỏ vì huyết áp"). Màu là để phân biệt, não thật không có màu như vậy.
  Bấm vào não thì trang đọc tên hồi não kèm việc chính của nó, không phải việc duy nhất: cử động, cảm giác, nói, hiểu lời, nhìn, nghe, suy tính và tính nết, ghi nhớ; tiểu não giữ thăng bằng; thân não lo thở, nuốt, tỉnh táo (`tests/test_brain_map.py`).

**Đối chiếu từng hồi não.** Ba cột số là chỉ số chắc chắn trung bình (%), dòng "All" trong bảng 3 của Liu và cộng sự; ô trống là bài gốc để trống. Cột cuối là màu tô trên hình.

| Hồi não | Não trước | Não giữa | Não sau | Trên hình |
|---|---:|---:|---:|---|
| Hồi trán giữa | 2,4 | 77,0 |  | não giữa |
| Hồi trán dưới |  | 80,0 |  | não giữa |
| Hồi thái dương trên |  | 80,9 |  | não giữa |
| Hồi thái dương giữa |  | 82,1 | 0,2 | não giữa |
| Hồi thái dương dưới |  | 64,9 | 18,6 | não giữa |
| Tiểu thùy đỉnh trên | 6,1 | 81,5 | 2,5 | não giữa |
| Hồi trên viền |  | 96,0 |  | não giữa |
| Hồi góc |  | 96,0 |  | não giữa |
| Hồi chẩm ngoài |  | 88,2 | 10,0 | não giữa |
| Hồi chẩm thái dương ngoài |  | 18,8 | 74,7 | não sau |
| Hồi lưỡi |  | 0,2 | 94,2 | não sau |
| Rãnh cựa |  | 3,1 | 93,5 | não sau |
| Hồi chêm |  | 7,6 | 91,2 | não sau |
| Hồi chẩm trên |  | 53,9 | 42,5 | giáp ranh, tô lẫn |
| Hồi chẩm dưới |  | 18,4 | 81,1 | giáp ranh, tô lẫn (Kim: chủ yếu não giữa) |
| Hồi trán trên, mặt ngoài | 29,5 | 50,9 |  | não trước (Kim: chủ yếu não trước) |
| Hồi trước chêm | 32,4 | 21,3 | 32,4 | trên não trước, dưới não sau |

Liu đọc bản đầy đủ trên PubMed Central; Kim đọc trên PubMed Central qua một bản tóm lược tự động. Rathore, Knecht, Kumral và van der Zwan mới đọc phần tóm tắt trên PubMed; bốn bài StatPearls mới đọc đoạn trích.

### Đột ngột mất thăng bằng

Phim cho mọi người, vì đột quỵ ở phần sau của não hay bị tưởng là rối loạn tiền đình: miệng có khi không méo, tay có khi không yếu. Từ bản 2.53, "mất thăng bằng" là dấu hiệu thứ tư ở mọi chỗ nhắc gọi 115.

- **Vì sao thêm dấu hiệu thứ tư.** Trong 736 ca nhồi máu não ở một bệnh viện Mỹ, 14,1% không có dấu hiệu nào ở mặt, tay hay lời nói; tính thêm mất thăng bằng, yếu chân và mắt nhìn kém thì chỉ còn sót 4,4% (Aroor). Tổ chức Đột quỵ Thế giới vẫn dùng ba dấu hiệu
  trong [chiến dịch năm 2026](https://baovanhoa.vn/doi-song/fast-4-yeu-to-phong-chong-dot-quy-can-ghi-nho-280233.html); ở Việt Nam có bệnh viện đã dạy năm dấu hiệu, [BE FAST](https://tamanhhospital.vn/be-fast/). Chóng mặt thì đa số là lành tính, nên trang luôn viết "đột ngột" và nói rõ "đi không vững", không viết "chóng mặt thì gọi 115".
- **Dấu hiệu nào hay gặp.** 407 người thiếu máu phần sau của não: chóng mặt 47%, yếu một bên 41%, nói khó 31%, đau đầu 28%, nôn 27%; khám thấy đi loạng choạng ở 31% (Searls). Nghĩa là nhiều người vẫn yếu tay hay nói khó: hình chỉ vẽ trường hợp dễ bỏ sót nhất.
- **Rách thành mạch.** Là một trong những nguyên nhân đột quỵ hay gặp ở người trẻ và trung niên; hay ở đoạn cổ trên; đột quỵ chủ yếu do cục máu từ chỗ rách trôi lên não (Biller). Động mạch đốt sống hay rách nhất ở đoạn V3, chỗ uốn vòng sát đốt sống cổ 1 và 2 (Kawchuk).
  Phần sau của não còn bị đột quỵ vì xơ vữa và rung nhĩ, như phần trước; phim chọn vẽ chỗ rách vì các phim khác chưa nói.
- **Vặn, bẻ cổ thì sao.** Phần lớn nghiên cứu thấy có liên quan giữa nắn vặn cổ và rách động mạch đốt sống ở người trẻ, nhưng **chưa chứng minh được nắn vặn gây ra rách**: có người vốn đã rách, đau cổ nên mới đi nắn (Biller).
  Nguy cơ chung được cho là thấp. Một nghiên cứu lớn trên người Mỹ có bảo hiểm không thấy người vừa đi nắn dễ bị hơn người vừa đi khám ([Whedon và cộng sự, Eur Spine J 2023;32:3497-3504](https://doi.org/10.1007/s00586-023-07844-9)).
  Trang viết "có khi sau chấn thương cổ" và khuyên đừng để ai bẻ cổ mạnh: đây là lời dặn phòng xa, không phải con số.
- **Chữa rồi thì sao.** Thử nghiệm CADISS so hai loại thuốc với nhau, không có nhóm để yên, nên trang chỉ viết bao nhiêu người đột quỵ lại, không viết "tránh được". Sau 3 tháng, khoảng 60% người vẫn còn chỗ hẹp trên phim chụp; nửa bên phải của hình vẽ người lành tốt.
- **Những chỗ vẽ khác thật:** hồng cầu vẽ to hơn khoảng bốn mươi lần; lòng mạch rộng 3,6 mm là cỡ chọn để vẽ; chỗ rách dài gấp mấy lần thế này cũng có; vùng não chết vẽ theo vùng của động mạch tiểu não sau dưới; người thật ngã nhanh hơn. Mạch, xương cổ và tiểu não lấy từ lưới giải phẫu, không vẽ thêm (`tests/test_balance.py`).

Kết quả của thử nghiệm CADISS đã đối chiếu với bản đầy đủ trên PubMed Central; các bài còn lại mới đọc phần tóm tắt, tra qua PubMed.

### Đột ngột đau đầu dữ dội

Phim cho mọi người, vì đây là dạng đột quỵ thứ ba mà bốn dấu hiệu ở trên không bắt được: túi phình ở đáy não vỡ, máu tràn quanh não (chảy máu dưới nhện), có khi chỉ đau đầu. Từ bản 2.54, dưới bốn dấu hiệu có thêm một dòng: "Đau đầu dữ dội, đột ngột, chưa từng có: cũng gọi 115."

- **Có túi phình thì sao.** Gộp 94.912 người ở 21 nước: 3,2% có túi mà không biết (Vlak). Chụp cộng hưởng từ 4.813 người Thượng Hải 35 đến 75 tuổi: 7,0%, trong đó 90,2% túi nhỏ hơn 5 mm (Li). Trang ghi cả hai số, và nói ngay là nhiều túi nằm yên: ở Nhật, theo dõi 6.697 túi, mỗi năm 0,95% vỡ
  ([UCAS Japan, N Engl J Med 2012;366:2474-2482](https://doi.org/10.1056/NEJMoa1113260)). Túi to, túi có múi nhỏ và túi ở động mạch thông trước hay vỡ hơn; hình vẽ đúng loại đó. Không ai nên đi chụp tìm túi phình chỉ vì xem phim này.
- **Thành túi.** Túi hay vỡ là túi mất dần tế bào, chỉ còn sợi (Frösen). Hút thuốc, tăng huyết áp và uống nhiều rượu đi cùng nguy cơ chảy máu gấp khoảng hai lần (Feigin): đây là nghiên cứu quan sát, nên trang viết "dễ vỡ hơn", không viết "tránh được".
- **Đau đầu kiểu này có phải lúc nào cũng nguy hiểm.** Không. Trong 148 người đau đầu dữ dội đột ngột tới khám bác sĩ gia đình ở Hà Lan, 25% chảy máu quanh não, thêm 12% bệnh nặng khác, còn lại không tìm ra gì (Linn). Ở phòng cấp cứu Canada là 7,7%: ở đó tính cả cơn đau tăng dần trong một giờ, và chỉ tính người khám thần kinh còn bình thường (Perry).
- **Đi sớm được gì.** Chụp cắt lớp trong 6 giờ đầu: nghiên cứu đầu thấy đủ 121 trong 121 ca (Perry 2011, đọc bản đầy đủ), nhưng gộp 5 nghiên cứu thì sót khoảng 1 trong 100 ca (độ nhạy 98,7%, Dubosh), và khi đem ra dùng ở 6 bệnh viện thì sót 5 ca (độ nhạy 95,5%, 89,8 đến 98,5%;
  [Perry và cộng sự, Stroke 2020;51:424-430](https://doi.org/10.1161/STROKEAHA.119.026969)). Vì vậy từ bản 2.69 trang không còn viết "không sót ca nào": chụp sớm vẫn có thể sót, bác sĩ còn nghi thì làm thêm. Chụp muộn hơn thì sót 17 trong 119 ca (Perry 2011). Sau lần vỡ đầu, 4 đến 14% vỡ lại trong 24 giờ (số do Luong và cộng sự dẫn lại).
- **Ở Việt Nam.** 168 người vỡ túi phình ở ba bệnh viện trung ương tại Hà Nội, 2019 đến 2020: 87,5% đau đầu dữ dội đột ngột; 57,1% tới nơi sau 24 giờ, 80,4% được chuyển từ tuyến dưới; sau 90 ngày, 33,9% chết hoặc tàn phế nặng (Luong, đọc bản đầy đủ).
- **Lấp túi hay mổ kẹp.** Thử nghiệm ISAT, 2.143 người: sau một năm, 23,5% chết hoặc phải nhờ người khác nếu lấp bằng cuộn kim loại, 30,9% nếu mổ ([Molyneux và cộng sự, Lancet 2005;366:809-817](https://doi.org/10.1016/S0140-6736(05)67214-5)). Chọn cách nào là việc của bác sĩ; hình vẽ cách thứ nhất vì dễ thấy.
- **Những chỗ vẽ khác thật:** hồng cầu vẽ to hơn khoảng bốn mươi lần; túi rộng 5,6 mm, cổ túi 3 mm và mạch rộng 2,6 mm là cỡ chọn để vẽ; cuộn kim loại thật mảnh hơn và gồm nhiều cuộn; túi lớn lên trong nhiều năm, không phải vài giây. Vị trí túi và các mạch quanh nó lấy từ lưới giải phẫu (`tests/test_headache.py`).

Vlak, Li, Frösen, Feigin, Linn, Dubosh, Perry 2020, UCAS Japan và ISAT mới đọc phần tóm tắt trên PubMed.

### Hỏi lại sau phim

Hết phim, trang hỏi lại hai hoặc ba câu. Cách này gọi là "teach-back": không phải kiểm tra người bệnh, mà kiểm tra xem mình nói đã rõ chưa. Talevski và cộng sự
(đọc bản đầy đủ) gom 20 nghiên cứu, 19 nghiên cứu thấy có ích, từ nhớ lâu hơn tới ít phải nhập viện lại. Trong 20 nghiên cứu đó người hỏi là điều dưỡng, bác sĩ hay
nhân viên nghiên cứu; **một trang web tự hỏi thì chưa ai đo** ([nơi khám tự đo được](03_web_va_quy_trinh.md#6-theo-dõi)). Vì vậy phần này chỉ giúp nhân viên biết nên nói lại điều gì, không thay việc nói chuyện với người bệnh.

- **Khi nào gọi 115.** Hai lựa chọn sai, "cho nằm nghỉ" và "chích máu đầu ngón tay", là việc người nhà đã làm trong nghiên cứu ở Thanh Hóa (Truong và cộng sự).
- **Thuốc.** Herttua và cộng sự theo dõi 73.527 người tăng huyết áp ở Phần Lan: uống thuốc càng không đều thì càng hay nhập viện và tử vong vì đột quỵ. Đây là nghiên
  cứu theo dõi, nên một phần khác biệt có thể do người uống đều vốn sống lành mạnh hơn; mới đọc phần tóm tắt, tra qua PubMed.
- **Hút bớt.** Lấy từ nghiên cứu của Jeong và cộng sự, đã dẫn ở phần "Chặn được bao nhiêu".

### Xem phim ở phòng chờ

Màn hình phòng chờ dựa trên hai thử nghiệm bốc thăm của cùng một nhóm, ở phòng cấp cứu của một bệnh viện thành phố tại Mỹ, cùng một phim 12 phút và cùng 13 câu hỏi:

| Bài | Đo được gì |
| --- | --- |
| [Chan và cộng sự, J Emerg Med 2008;34:215-220](https://doi.org/10.1016/j.jemermed.2007.04.003) (chỉ đọc bản tóm tắt) | Xem phim xong, điểm từ 6,7 lên 9,5 trên 13; một tháng sau vẫn cao hơn nhóm không xem. |
| [Chan và cộng sự, Health Promot Perspect 2015;5:34-41](https://doi.org/10.15171/hpp.2015.005) (đọc bản đầy đủ) | 231 người, năm nhóm. Chỉ xem phim: 6,9 lên 9,7 ngay lúc đó, một tháng sau về 6,7. Phim, nói chuyện riêng và tờ giấy cùng lúc: 6,7 lên 10,1, một tháng sau còn 9,4. |

Nên phim ở phòng chờ chỉ là bước đầu: phần mềm còn có trang riêng, tờ mang về và lượt hỏi thăm sau bảy ngày. Hai thử nghiệm đều nhỏ; ở bài 2015, một tháng
sau chỉ gọi lại được 90 trong 231 người. Cả hai chỉ đo hiểu biết, chưa đo việc gọi cấp cứu sớm hơn hay ít bị đột quỵ hơn, và không dùng phim của phần mềm này.

### Công ty làm được gì

Trang gửi công ty (`src/stroke_advisor/web/company.py`) nêu vài việc làm được ngay ở nơi làm việc, và một kết quả đã đo:

| Việc | Dựa vào đâu |
| --- | --- |
| Đặt máy đo huyết áp kèm cách tự đo; căng tin có món ít dầu mỡ, nhiều rau; đi khám trong giờ làm; dán cách nhận ra đột quỵ | [CDC Hoa Kỳ, bảng tự chấm sức khoẻ nơi làm việc, 2019](https://stacks.cdc.gov/view/cdc/80300): các mục Huyết áp 5, Dinh dưỡng 2, Chính sách 21, Đau tim và đột quỵ 2 |
| Căng tin nấu bớt mặn; giữa ca nghỉ vài phút để vận động | Có trong chương trình của nghiên cứu ngay dưới |
| Trong nhà không ai hút thuốc | [Luật Phòng, chống tác hại của thuốc lá](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/02/11-vbhn-vpqh.pdf), Điều 11 khoản 2: nơi làm việc là nơi cấm hút thuốc hoàn toàn trong nhà |
| Đã có nơi làm: 66 so với 44 trong 100 người tăng huyết áp giữ được dưới 140/90 | [Wang và cộng sự, JAMA Cardiology 2020;5:567-575](https://doi.org/10.1001/jamacardio.2019.6161): bốc thăm 60 nơi làm việc ở Trung Quốc, 4.166 người, 24 tháng; 66,2% so với 44,0%, OR 1,77 (KTC 95%: 1,58-2,00) |

Ở nghiên cứu ấy, nơi có chương trình vừa được bác sĩ khám hằng tháng, vừa có căng tin bớt mặn, nghỉ giữa giờ vận động và cấm hút thuốc, nên không tách được phần nào có tác dụng nhất;
chính tác giả nói có thể là nhờ khám hằng tháng. Người tham gia biết mình ở nhóm nào, phần lớn là nam, và nghiên cứu không đủ lớn để đếm số ca đột quỵ. Bài này đọc qua bản tóm lược tự
động của bản đầy đủ trên PubMed Central. Các mục của CDC là việc nên làm, không phải bằng chứng rằng làm riêng từng việc thì bớt đột quỵ.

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
