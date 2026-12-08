<div align="center">

# Stroke Risk Explainer 2.0

**Xếp thứ tự mời khám đột quỵ cho doanh nghiệp: học từ hồ sơ thật, tính cả không khí nơi làm việc, và giải thích được từng người**

[Bài viết kỹ thuật đầy đủ trên Notion](https://www.notion.so/42dadf769ce0816cb68bf00b5a2d2890) · [Hồ sơ tác giả](https://github.com/giakhanh22102004abcd-cmyk) · Vai trò: **Trưởng nhóm**

| **810.100** | **0,810** | **80%** | **×1,92** | **342** |
|:---:|:---:|:---:|:---:|:---:|
| hồ sơ sức khỏe thật<br>CDC BRFSS + EPA | ROC-AUC trên năm 2025<br>mô hình chưa từng thấy | số ca được đưa vào diện mời khám<br>khi mời 35% danh sách | số ca tìm được ở tuổi lao động<br>so với xếp theo tuổi | bài kiểm thử tự động<br>đều qua |

</div>

## Một danh sách nhân viên vào, một thứ tự mời khám ra

Doanh nghiệp tải lên tệp khám sức khỏe định kỳ. Vài giây sau, mỗi người có một điểm nguy cơ, một nhóm ưu tiên và lời giải thích vì sao. Đo trên toàn bộ 162.637 hồ sơ của năm 2025 - năm mô hình không được nhìn thấy trong bất kỳ bước nào:

- Mời **35%** danh sách (nhóm *Cao* và *Cần lưu ý*) là gặp **80%** số người từng đột quỵ.
- Riêng nhóm *Cao* chỉ chiếm **14%** danh sách nhưng chứa **51%** số ca.
- Hai ngưỡng chia nhóm được chốt trên dữ liệu 2019-2023 rồi giữ nguyên; sang 2025 độ nhạy vẫn đứng ở 80,1% so với mục tiêu 80%.

## Từ bản 1.x đến bản 2.0

| | Bản 1.x | Bản 2.0 |
|---|---|---|
| Dữ liệu | 5.109 hồ sơ, 249 ca (một tệp Kaggle không rõ nguồn) | **810.100 hồ sơ, 30.125 ca** - khảo sát CDC BRFSS 2019-2025 ghép số đo không khí EPA |
| Yếu tố đầu vào | 10 | **19**, có 5 yếu tố môi trường của nơi sống và làm việc |
| Cách kiểm định | tách ngẫu nhiên 20% của cùng một tệp | kiểm định chéo theo **145 vùng đô thị** + kiểm định ngoài trên **cả năm 2025** |
| Mô hình đem so | 7 mô hình học máy | **12 ứng viên**: boosting, học sâu (MLP, FT-Transformer), ghép mô hình |
| Giao diện | Streamlit một người dùng | **Web nhiều người dùng**: đợt khám, phân quyền, nhật ký, API |
| So với chỉ xếp theo tuổi (ROC-AUC) | 0,833 so với 0,835 - **không hơn** | 0,810 so với 0,718 - **hơn 0,092** |

> ROC-AUC của hai bản không so trực tiếp được: bản 1.x chấm trên cả trẻ em (tuổi tự nó đã tách gần hết), bản 2.0 chỉ chấm người trưởng thành ở một năm khác hẳn. Thước đo công bằng là dòng cuối của bảng: mô hình hơn cách xếp theo tuổi bao nhiêu.

## Kết quả trên năm 2025

| Thước đo | Giá trị | Nghĩa là |
|---|---|---|
| ROC-AUC | 0,810 (KTC 95%: 0,805–0,815) | Chọn ngẫu nhiên một người từng đột quỵ và một người chưa, mô hình xếp đúng thứ tự 81% số lần |
| AUC-PR | 0,165 (KTC 95%: 0,159–0,173) | Gấp 4,2 lần mức ngẫu nhiên (0,039) |
| Độ nhạy ở ngưỡng sàng lọc | 80,1% | 5.125/6.396 ca nằm trong diện được mời |
| Tỉ lệ danh sách phải mời | 34,9% | Bỏ qua được 65% danh sách mà chỉ sót 20% số ca |
| Nhóm Cao | 14,5% danh sách, 50,9% số ca | Cứ 100 người trong nhóm có khoảng 14 người từng đột quỵ |
| Hiệu chuẩn | quan sát/dự đoán 1,02, độ dốc 1,02 | Điểm số đọc được như một tỉ lệ, không chỉ là thứ hạng |

| Nhóm | Tỉ lệ danh sách | Tỉ lệ người từng đột quỵ trong nhóm | Chiếm bao nhiêu số ca |
|---|---|---|---|
| Cao | 14,5% | 13,8% | 50,9% |
| Cần lưu ý | 20,5% | 5,6% | 29,3% |
| Thấp | 65,1% | 1,2% | 19,9% |

![Đường tích lũy: mời bao nhiêu phần danh sách thì gặp bao nhiêu phần số ca](reports/figures/13_gains.png)

![Hiệu chuẩn xác suất trên năm kiểm định ngoài](reports/figures/10_calibration.png)

## Hơn hẳn cách xếp theo tuổi

Điểm yếu lớn nhất của bản 1.x: mô hình không hơn gì việc xếp danh sách theo tuổi. Bản 2.0 đặt chính phép thử đó làm thước đo. Mỗi cách xếp được mời đúng bằng số người mà mô hình đưa vào diện sàng lọc, rồi đếm số ca tìm được trên năm 2025:

| Nhóm người | Cách xếp | ROC-AUC | Số người được mời | Số ca tìm được |
|---|---|---|---|---|
| Tất cả người trưởng thành | Mô hình triển khai | 0,810 | 56.803 | 5.125/6.396 (80,1%) |
| Tất cả người trưởng thành | Đếm số yếu tố nguy cơ | 0,781 | 56.803 | 4.792/6.396 (74,9%) |
| Tất cả người trưởng thành | Chỉ xếp theo tuổi | 0,718 | 56.803 | 4.120/6.396 (64,4%) |
| Tuổi lao động (18-64) | Mô hình triển khai | 0,828 | 15.085 | 1.337/2.186 (61,2%) |
| Tuổi lao động (18-64) | Đếm số yếu tố nguy cơ | 0,797 | 15.085 | 1.198/2.186 (54,8%) |
| Tuổi lao động (18-64) | Chỉ xếp theo tuổi | 0,708 | 15.085 | 695/2.186 (31,8%) |

- **Tất cả người trưởng thành**: cùng mời 56.803 người, mô hình tìm thêm **1.005 ca** (5.125 so với 4.120); ROC-AUC hơn +0,092 (KTC 95%: +0,088 đến +0,098).
- **Tuổi lao động (18-64)**: cùng mời 15.085 người, mô hình tìm thêm **642 ca** (1.337 so với 695); ROC-AUC hơn +0,120 (KTC 95%: +0,112 đến +0,128).

Ở tuổi lao động - đúng nhóm một doanh nghiệp quan tâm - tuổi gần như không còn phân biệt được ai, và đó là nơi mô hình tạo ra khác biệt lớn nhất.

## 12 ứng viên, một luật chọn công bố trước

Mọi ứng viên được chấm bằng kiểm định chéo chia theo vùng đô thị: mỗi lượt chấm trên những vùng mô hình chưa từng thấy. Cột 2025 chỉ để đối chiếu: luật chọn không đọc nó.

| Mô hình | Họ | AUC-PR (kiểm định chéo) | ROC-AUC (kiểm định chéo) | AUC-PR (2025) | ROC-AUC (2025) |
|---|---|---|---|---|---|
| Trung bình logit: LightGBM ràng buộc đơn điệu (môi trường) + FT-Transformer (PyTorch) | ghép mô hình | 0,1594 ± 0,0073 | 0,8154 | 0,1669 | 0,8107 |
| Stacking 10 mô hình | ghép mô hình | 0,1592 ± 0,0071 | 0,8153 | 0,1667 | 0,8110 |
| **LightGBM ràng buộc đơn điệu (môi trường)** ✓ | cây (boosting) | 0,1585 ± 0,0075 | 0,8148 | 0,1654 | 0,8101 |
| CatBoost | cây (boosting) | 0,1582 ± 0,0076 | 0,8148 | 0,1649 | 0,8099 |
| LightGBM | cây (boosting) | 0,1582 ± 0,0073 | 0,8147 | 0,1654 | 0,8102 |
| FT-Transformer (PyTorch) | học sâu | 0,1580 ± 0,0075 | 0,8143 | 0,1666 | 0,8097 |
| XGBoost | cây (boosting) | 0,1578 ± 0,0066 | 0,8147 | 0,1655 | 0,8103 |
| LightGBM ràng buộc đơn điệu (tuổi + môi trường) | cây (boosting) | 0,1557 ± 0,0077 | 0,8144 | 0,1630 | 0,8095 |
| MLP + embedding (PyTorch) | học sâu | 0,1555 ± 0,0079 | 0,8106 | 0,1635 | 0,8080 |
| HistGradientBoosting | cây (boosting) | 0,1553 ± 0,0065 | 0,8125 | 0,1639 | 0,8096 |
| LightGBM ràng buộc đơn điệu | cây (boosting) | 0,1550 ± 0,0078 | 0,8140 | 0,1615 | 0,8089 |
| Logistic Regression | tuyến tính | 0,1487 ± 0,0067 | 0,8099 | 0,1538 | 0,8041 |

**Mô hình triển khai: LightGBM ràng buộc đơn điệu (môi trường)** - mô hình cây có AUC-PR kiểm định chéo cao nhất, đồng thời bị cấm học ngược y văn ở 3 yếu tố; mức chặt hơn (LightGBM ràng buộc đơn điệu) kém 0,0035, mức chặt hơn (LightGBM ràng buộc đơn điệu (tuổi + môi trường)) kém 0,0028 nên vượt dung sai.

Đối chứng mạnh nhất ngoài họ cây là Trung bình logit: LightGBM ràng buộc đơn điệu (môi trường) + FT-Transformer (PyTorch): chênh +0,0004 AUC-PR (KTC 95%: −0,0002 đến +0,0011) - chưa tới ngưỡng 0,005 đã ấn định, nên không đáng đánh đổi lời giải thích TreeSHAP chính xác của họ cây.

Sau khi chọn, mô hình còn được tinh chỉnh sâu thêm 24 phép thử Optuna: AUC-PR kiểm định chéo 0,1585 → 0,1584 (không cải thiện nên giữ bộ tham số cũ).

![So sánh các mô hình bằng kiểm định chéo theo vùng](reports/figures/07_model_comparison.png)

## Yếu tố môi trường: thêm vào, đo thật, nói thật

Mỗi hồ sơ được ghép với không khí của vùng đô thị nơi người đó sống: bụi mịn PM2.5, ozone, NO2, tỉ lệ ngày không khí xấu và nhiệt độ, lấy trung bình 3 năm trước năm khảo sát từ trạm đo của EPA. Ba câu hỏi, ba câu trả lời:

**1. Môi trường có làm mô hình xếp hạng tốt hơn không?** Chưa đo được. Thêm 5 biến môi trường làm AUC-PR năm 2025 đổi +0,0002 (KTC 95%: −0,0025 đến +0,0028), tốt hơn ở 1/5 lượt kiểm định chéo. Số đo ở cấp cả vùng đô thị quá thô để phân biệt hai người sống cùng thành phố.

**2. Môi trường có liên hệ với đột quỵ không?** Có, ở bụi mịn. Tỉ số chênh sau khi hiệu chỉnh tuổi, giới, bệnh nền, lối sống, học vấn và chủng tộc (sai số chuẩn theo cụm vùng đô thị):

| Yếu tố | Mức tăng xét | Tỉ số chênh 2019-2023 | Lặp lại trên 2025 | Kết luận |
|---|---|---|---|---|
| Bụi mịn PM2.5 | +1,3 µg/m³ | 1,042 (1,015–1,070) | 1,070 (1,024–1,117) | **tái lập được** |
| Ozone mặt đất | +4,5 ppb | 1,028 (0,998–1,059) | 0,999 (0,940–1,063) | khoảng tin cậy chứa 1 |
| Khí NO2 | +5,1 ppb | 0,956 (0,911–1,002) | 0,963 (0,901–1,031) | khoảng tin cậy chứa 1 |
| Ngày không khí xấu | +3,3 % số ngày | 0,999 (0,992–1,005) | 1,003 (0,979–1,028) | khoảng tin cậy chứa 1 |
| Nhiệt độ trung bình năm | +3,2 °C | 1,023 (1,001–1,045) | 1,024 (1,001–1,047) | **tái lập được** |

**3. Mô hình có học ngược về ô nhiễm không?** Không thể: 3 biến ô nhiễm bị ràng buộc đơn điệu, nên khi không khí bẩn hơn điểm nguy cơ không bao giờ giảm. Đưa cả cộng đồng từ mức sạch (phân vị 10) lên mức bẩn (phân vị 90):

| Yếu tố | Mức sạch → mức bẩn | Nguy cơ trung bình | Tỉ số |
|---|---|---|---|
| Bụi mịn PM2.5 | 6,2 → 9,0 µg/m³ | 3,73% → 4,05% | ×1,085 |
| Ozone mặt đất | 35,9 → 45,1 ppb | 3,92% → 3,91% | ×0,999 |
| Khí NO2 | 5,2 → 14,1 ppb | 3,92% → 3,97% | ×1,011 |
| Ngày không khí xấu | 0,3 → 7,2 % số ngày | 3,93% → 3,96% | ×1,008 |
| Nhiệt độ trung bình năm | 9,4 → 19,1 °C | 3,83% → 4,15% | ×1,082 |
| PM2.5 + NO2 + ngày không khí xấu cùng lúc | phân vị 10 → phân vị 90 | 3,70% → 4,09% | ×1,104 |

Vậy môi trường vào sản phẩm với đúng vai của nó: một yếu tố bối cảnh có bằng chứng dịch tễ, được hiển thị và mô phỏng cho từng nơi làm việc, chứ không được quảng cáo là thứ làm mô hình chính xác hơn.

![Tỉ số chênh đã hiệu chỉnh của từng yếu tố môi trường](reports/figures/17_environment_odds_ratios.png)

![Mô hình triển khai phản ứng thế nào khi từng yếu tố môi trường thay đổi](reports/figures/18_environment_response.png)

## Giải thích được từng người

Điểm số nào cũng đi kèm lý do. Mỗi hồ sơ có phân rã TreeSHAP chính xác (tổng các đóng góp đúng bằng điểm), được đối chiếu từng yếu tố với khuyến cáo AHA/ASA 2024 trước khi hiển thị, và có mô phỏng "nếu... thì" cho những yếu tố thay đổi được. Biến bối cảnh như ozone hay nhiệt độ không bao giờ bị gọi là nguyên nhân.

![Tầm quan trọng toàn cục của 19 yếu tố theo SHAP](reports/figures/19_shap_importance.png)

![Giải thích cục bộ cho ba hồ sơ mẫu](reports/figures/21_local_explanation.png)

## Web cho doanh nghiệp

Quy trình năm bước, mỗi bước có tiêu chí công khai: chuẩn bị tệp → tạo đợt khám kèm môi trường nơi làm việc → xếp ưu tiên theo hai ngưỡng đã chốt trước (một bộ cho người đang đi làm, một bộ cho mọi người trưởng thành, chọn theo từng đợt) → giải thích từng người → theo dõi mời khám và xuất danh sách. Một hình duy nhất đi xuyên mọi trang, **thước ngưỡng**: cả danh sách, từng người và từng phép thử "nếu... thì" đều nằm trên cùng một thanh có hai vạch ngưỡng. Có phân quyền, nhật ký truy vết, API, và toàn bộ dữ liệu sức khỏe ở lại trên máy chủ của doanh nghiệp.

Bác sĩ có chỗ làm việc riêng, **Phòng khám**: danh sách người chờ theo đúng thứ tự mời, mỗi người một phiếu khám gói trong một màn hình, chọn kết quả bằng phím 1, 2, 3 rồi bấm một nút để sang người kế tiếp.

Với một hồ sơ lẻ, bác sĩ **chụp ảnh bệnh án** là đủ. Phần mềm đọc ảnh thành hồ sơ, đặt từng mục cạnh đúng dòng chữ trong bệnh án để đối chiếu, rồi trả lời thẳng ba câu: **có nguy cơ không, vì đang có gì, hồ sơ còn thiếu gì**. Mục còn thiếu không chỉ được liệt kê: phần mềm thử từng mục một và nói mục nào đủ sức đổi nhóm của người này, kèm cách bổ sung. Những điều bệnh án ghi mà mô hình chưa dùng (số đo huyết áp, rung nhĩ, đường huyết...) được để riêng cho bác sĩ cân nhắc. Bên dưới là bốn biểu đồ: con số từ đâu ra (thác đóng góp cộng dồn đúng bằng con số), cao hay thấp so với người cùng giới cùng lứa tuổi, cùng hồ sơ ở các tuổi khác, và con số đổi thế nào nếu khác đi một yếu tố lối sống. Biểu đồ nào cũng kèm một câu nói rõ nó không nói điều gì.

**Trang giới thiệu**

![Trang giới thiệu](docs/anh/01_trang_gioi_thieu.png)

**Một đợt khám: cả danh sách nằm trên thước ngưỡng, xếp sẵn thứ tự mời**

![Một đợt khám: cả danh sách nằm trên thước ngưỡng, xếp sẵn thứ tự mời](docs/anh/02_dot_kham.png)

**Một hồ sơ: vì sao con số cao, đối chiếu khuyến cáo, mô phỏng "nếu... thì"**

![Một hồ sơ: vì sao con số cao, đối chiếu khuyến cáo, mô phỏng "nếu... thì"](docs/anh/03_ho_so.png)

**Phân tích đợt khám: đã mời đến đâu, việc nên làm tiếp**

![Phân tích đợt khám: đã mời đến đâu, việc nên làm tiếp](docs/anh/04_phan_tich.png)

**Tiêu chí và bằng chứng: năm bước, hai ngưỡng, toàn bộ kết quả kiểm định**

![Tiêu chí và bằng chứng: năm bước, hai ngưỡng, toàn bộ kết quả kiểm định](docs/anh/05_tieu_chi.png)

**Chụp ảnh bệnh án: có nguy cơ không, vì đang có gì, hồ sơ còn thiếu gì**

![Chụp ảnh bệnh án: có nguy cơ không, vì đang có gì, hồ sơ còn thiếu gì](docs/anh/06_phan_tich_ho_so.png)

**Cùng hồ sơ đó dưới dạng biểu đồ: con số từ đâu ra, so với người cùng lứa**

![Cùng hồ sơ đó dưới dạng biểu đồ: con số từ đâu ra, so với người cùng lứa](docs/anh/08_bieu_do_ho_so.png)

**Hồ sơ còn thiếu gì: thử từng mục một, mục nào đủ sức đổi nhóm thì bổ sung trước**

![Hồ sơ còn thiếu gì: thử từng mục một, mục nào đủ sức đổi nhóm thì bổ sung trước](docs/anh/09_muc_con_thieu.png)

**Phiếu khám của bác sĩ: vì sao được mời, biểu đồ, ghi kết quả rồi sang người kế tiếp**

![Phiếu khám của bác sĩ: vì sao được mời, biểu đồ, ghi kết quả rồi sang người kế tiếp](docs/anh/07_phieu_kham.png)

## Kiểm định khắt khe đến đâu

- **Năm 2025 bị khóa.** Không tham gia huấn luyện, tinh chỉnh, chọn mô hình hay chọn ngưỡng; chỉ mở ra để chấm mô hình đã chốt.
- **Chia theo vùng, không chia theo người.** Kiểm định chéo nhóm theo 145 vùng đô thị, vì biến môi trường giống nhau trong cả một vùng - chia ngẫu nhiên sẽ rò rỉ.
- **Luật chọn viết trước.** Mô hình triển khai phải thuộc họ cây; trong bậc thang ràng buộc đơn điệu, mức chặt nhất không kém quá 0,001 AUC-PR được chọn; học sâu và ghép mô hình chỉ làm đối chứng.
- **Khoảng tin cậy ở mọi con số.** Bootstrap cho từng thước đo, kèm khoảng tin cậy lấy mẫu lại theo vùng đô thị cho các thước đo chính của năm 2025; bootstrap theo cụm vùng cho các phép so sánh tập biến.
- **Phân tích độ nhạy.** Bỏ nhóm biến môi trường, thêm các nhóm biến đã loại (kinh tế - xã hội, thuốc đang dùng, hệ quả của đột quỵ) để biết mỗi quyết định thiết kế tốn bao nhiêu điểm.
- **Soi theo từng nhóm người.** Độ nhạy và hiệu chuẩn theo giới, nhóm tuổi, chủng tộc trên năm kiểm định ngoài; theo học vấn và tình trạng việc làm trong [tài liệu huấn luyện](docs/02_huan_luyen_va_kiem_dinh.md).

![Kết quả theo từng nhóm người trên năm kiểm định ngoài](reports/figures/15_subgroups.png)

## Giới hạn, nói thẳng

- Điểm số là **xác suất một người thuộc nhóm từng đột quỵ** (tỉ lệ hiện mắc), không phải dự báo đột quỵ trong 10 năm tới. Dùng để xếp thứ tự mời khám, không để chẩn đoán.
- Dữ liệu là người trưởng thành ở Hoa Kỳ tự khai qua điện thoại. Trước khi dùng cho người lao động Việt Nam cần một đợt kiểm định tại chỗ; số đo môi trường ngoài khoảng dữ liệu huấn luyện được phần mềm cảnh báo.
- Môi trường đo ở cấp vùng đô thị, không phải phơi nhiễm cá nhân.
- Khảo sát chỉ gặp được người còn sống sau đột quỵ: 30.125 ca ở đây là những người sống sót và trả lời được phỏng vấn.
- Ở hồ sơ có nhiều bệnh nền nặng, điểm số có thể không tăng theo tuổi: giữ nguyên hồ sơ và thêm 10 tuổi thì 1,1% hồ sơ năm 2025 có điểm giảm, nhưng chỉ 7 trên 123.349 hồ sơ đổi nhóm. Bản ép điểm số tăng theo tuổi đã được thử và bị luật chọn loại vì kém 0,0028 AUC-PR.
- Con số 80% là trên mọi người trưởng thành, phần lớn ca đột quỵ nằm ở người đã nghỉ hưu hoặc không thể làm việc. Với người đang đi làm, cùng ngưỡng chỉ đưa 55% số ca vào diện mời khám (mời 15% danh sách), và điểm số cao hơn tỉ lệ thật khoảng 1,4 lần. Thứ tự mời vẫn có giá trị: ở người đi làm 18-64 tuổi, cùng số người mời, mô hình tìm 369 ca so với 162 ca của cách xếp theo tuổi. Vì thế mỗi đợt khám chọn được bộ ngưỡng riêng cho người đang đi làm (mặc định cho đợt mới, mời từ 1,4%): trên người đang đi làm năm 2025 bộ này tìm 79% số ca, đổi lại phải mời 37% danh sách và cứ khoảng 32 người được mời mới có 1 người từng đột quỵ.
- Điểm số thấp hơn tỉ lệ thật ở một số nhóm chủng tộc (quan sát / kỳ vọng: người bản địa Mỹ hoặc Alaska (1,34), chủng tộc khác (1,29), da đen (1,28)): thứ tự xếp trong từng nhóm vẫn tốt, nhưng con số tuyệt đối của các nhóm này bị đánh giá thấp.

## Nguồn

- CDC - SMART: BRFSS City and County Data, 2019, 2021, 2023, 2025.
- US EPA - AirData (Air Quality System), 2016-2024.
- Bushnell và cs. (2024). *Guideline for the Primary Prevention of Stroke*. Stroke 55:e344–e424.
- Rajagopalan và cs. (2020). *Personal-Level Protective Actions Against Particulate Matter Air Pollution Exposure*. Circulation 142(23).
- Yuan và cs. (2019). *Long-term exposure to PM2.5 and stroke: a systematic review and meta-analysis of cohort studies*. Environmental Research.
- Ke và cs. (2017) LightGBM · Gorishniy và cs. (2021) FT-Transformer · Lundberg, Lee (2017) SHAP.

Báo cáo chi tiết từng giai đoạn nằm trong [`reports/`](reports): khám phá dữ liệu, xử lý mất cân bằng, [model card](reports/model_card.md), [phân tích độ nhạy](reports/sensitivity_report.md), giải thích mô hình. Tài liệu kỹ thuật nằm trong [`docs/`](docs): [dữ liệu và đặc trưng](docs/01_du_lieu_va_dac_trung.md), [huấn luyện và kiểm định](docs/02_huan_luyen_va_kiem_dinh.md), [web và quy trình](docs/03_web_va_quy_trinh.md), [tài liệu tham khảo](docs/04_tai_lieu_tham_khao.md).
