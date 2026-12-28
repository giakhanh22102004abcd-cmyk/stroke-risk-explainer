# Huấn luyện và kiểm định

Tài liệu này ghi lại cách mô hình của bản 2.0 được huấn luyện, chọn và kiểm định: giao thức, luật chọn (kể cả hai
lần luật được sửa và vì sao), kết quả, và những điều kết quả không cho phép kết luận. Mã nằm trong
`src/stroke_advisor/training.py`, `modeling.py`, `deep.py`, `evaluation.py` và `sensitivity.py`. Phần lớn con số dưới
đây lấy từ `reports/model_card.md` và `reports/sensitivity_report.md`, là hai tệp do mã sinh ra. Các con số theo
nhóm việc làm, chủng tộc, học vấn, có trọng số khảo sát và khoảng tin cậy theo vùng đô thị (mục 6) được tính sau,
từ dự đoán đã lưu đệm trong `models/cache/` (không huấn luyện lại), và nằm trong các bảng
`reports/tables/test_2025_*.csv`; bước này chưa nằm trong `scripts/`.

Mọi thước đo trong tài liệu này tính **trên mẫu khảo sát**, mỗi người trả lời được tính như nhau, trừ khi ghi rõ là
có trọng số khảo sát.

**Thước đo của mục tiêu.** Câu hỏi của dự án là "khi số suất khám có hạn, nên mời ai trước", nên thước đo trả lời trực
tiếp là *đường sức khám*: mời X% danh sách thì gặp bao nhiêu phần số người từng đột quỵ, so với hai cách xếp đơn giản.
Nó có mục riêng (mục 8.1) và báo cáo riêng (`reports/goal_report.md`). Các thước đo khác trong tài liệu dùng để chọn và
soi mô hình.

## 1. Bài toán và thước đo

Đầu vào là 19 đặc trưng của một người (xem `01_du_lieu_va_dac_trung.md`), đầu ra là xác suất ước tính rằng một
người có hồ sơ như vậy đã từng được chẩn đoán đột quỵ. Tỉ lệ dương là 3,7%, nên:

- **AUC-PR** là thước đo chính: nó đo chất lượng xếp hạng trên lớp hiếm. Đoán ngẫu nhiên cho AUC-PR bằng tỉ lệ
  dương, khoảng 0,039 trên dữ liệu năm 2025.
- **ROC-AUC** đo khả năng phân biệt nói chung; **Brier** đo độ chính xác của bản thân xác suất.
- **Accuracy không được dùng ở đâu cả.** Một mô hình luôn đoán "không" đạt 96% accuracy mà không tìm ra ai.
- Recall, precision và phần trăm người phải mời được báo cáo **tại ngưỡng đã chọn**, không phải tại 0,5.

## 2. Giao thức

Thứ tự dưới đây được ấn định trước khi huấn luyện mô hình đầu tiên; cột cuối ghi những chỗ việc làm thực tế khác
với ý định ban đầu.

| Bước | Việc làm | Vì sao |
|---|---|---|
| 1. Chia dữ liệu | Phát triển: khảo sát 2019, 2021, 2023 (647.463 hồ sơ). Kiểm định ngoài: khảo sát 2025 (162.637 hồ sơ) | Kiểm định ngoài theo thời gian: mô hình không học từ năm 2025 |
| 2. Kiểm định chéo | 5 fold, phân tầng theo nhãn và **chia theo vùng đô thị**: mỗi vùng nằm trọn trong một fold | Biến môi trường là hằng số trong một vùng. Chia ngẫu nhiên sẽ để mô hình "nhớ" vùng và báo kết quả quá đẹp |
| 3. Tinh chỉnh | Optuna, mỗi phép thử chấm trên 3 fold theo vùng; phép thử đầu luôn là tham số mặc định | Ngân sách **không** bằng nhau giữa các mô hình; xem bảng ngay dưới |
| 4. Chọn mô hình | Theo luật ở mục 4, chỉ đọc kết quả kiểm định chéo | Luật không đọc số liệu năm 2025; nhưng lần sửa luật thứ hai được làm sau khi kết quả năm 2025 đã được in ra (mục 4) |
| 5. Chọn ngưỡng | Trên dự đoán ngoài mẫu của kiểm định chéo: ngưỡng sàng lọc tại recall 80%, ngưỡng nhóm Cao tại recall 50% | Ngưỡng cũng là một quyết định; chọn trên dữ liệu kiểm định là rò rỉ |
| 6. Kiểm định ngoài | Chấm năm 2025 bằng mô hình và hai ngưỡng đã chốt | Năm 2025 thực tế đã được chấm cho mọi ứng viên và đã được xem trước khi luật chọn chốt lần cuối; xem "Năm 2025 đã được dùng ở đâu" |
| 7. Khoảng tin cậy | Thước đo năm 2025: lấy mẫu lại từng hồ sơ 1.000 lần, phân tầng theo nhãn. So sánh tập biến (mục 9, 10): lấy mẫu lại theo vùng đô thị 500 lần. So với mô hình đối chứng (mục 5) và với cách xếp hạng đơn giản (mục 8): lấy mẫu lại từng hồ sơ 300 lần | Lấy mẫu lại từng hồ sơ bỏ qua việc người cùng vùng giống nhau, nên khoảng tin cậy hẹp hơn thực tế; mục 5 và mục 6 đặt khoảng tin cậy theo vùng (tính sau, từ dự đoán đã lưu đệm) cạnh các con số chính |

**Ngân sách tinh chỉnh thực tế** (`modeling.MODEL_SPECS`, `training._warm_start`, `training._refine`):

| Mô hình | Số phép thử Optuna | Ghi chú |
|---|---|---|
| Logistic Regression, HistGradientBoosting | 0 | Tham số cố định, không tinh chỉnh |
| MLP có embedding, FT-Transformer | 0 | Kiến trúc và tham số cố định (`deep._ARCH_DEFAULTS`) |
| LightGBM, XGBoost | 12 | |
| CatBoost | 6 | Mỗi lần huấn luyện lâu hơn |
| LightGBM đơn điệu 10 yếu tố | 6 | Phép thử thứ hai là bộ tham số tốt nhất của LightGBM |
| LightGBM đơn điệu tuổi + 3 biến ô nhiễm; LightGBM đơn điệu 3 biến ô nhiễm | 12 | Phép thử thứ hai là bộ tham số tốt nhất của LightGBM |
| Mô hình được chọn | thêm 24 | Vòng tinh chỉnh sâu (mục 4), không cải thiện nên bị từ chối |

Cả ba bản ràng buộc đơn điệu cuối cùng đều giữ đúng bộ tham số tốt nhất của LightGBM (phép thử khởi động từ
LightGBM thắng trong cả ba lần tinh chỉnh). Optuna còn dừng sớm những phép thử kém (MedianPruner), nên số phép thử
chạy đủ 3 fold có thể ít hơn con số trên.

### Năm 2025 đã được dùng ở đâu

Huấn luyện, tinh chỉnh, luật chọn mô hình và hai ngưỡng chỉ dùng dữ liệu phát triển. Năm 2025 thì có được dùng,
và người đọc cần biết những chỗ này:

- **Chấm mọi mô hình ứng viên.** `training._candidate` chấm năm 2025 ngay khi huấn luyện xong từng mô hình, và cột
  2025 của bảng ở mục 5 có cho cả 12 ứng viên. Đây không phải "mở một lần cho mô hình đã chốt".
- **Một lần chạy đầy đủ đã in kết quả 2025 trước khi luật chốt.** Lần ghép lúc 13:18 đến 13:23 ngày 08/12/2026 in
  AUC-PR 0,1654, ROC-AUC 0,8101, recall 0,801 của mô hình đang được chọn (theo nhật ký huấn luyện của phiên làm
  việc, không nằm trong kho mã); sau đó bậc
  thang ràng buộc mới được sửa lần thứ hai (mục 4) và chạy ghép lại lúc 13:40. Nấc mới không được chọn nên mô hình
  triển khai và ngưỡng không đổi, nhưng không thể nói kết quả năm 2025 chưa được nhìn thấy khi sửa luật.
- **Mốc hiển thị trong ứng dụng.** Phân vị và nguy cơ trung bình (`reference_proba`), tỉ lệ đột quỵ quan sát của
  từng nhóm (`band_rates`) và bảng người cùng giới cùng lứa tuổi (`peers`, `training.attach_peers`) đều tính trên
  năm 2025. Những mốc này không đổi mô hình hay ngưỡng, nhưng chúng là số liệu của năm kiểm định được đem ra hiển
  thị.
- **Các phân tích sau khi chốt.** Soi hướng tuổi (mục 7), so với cách xếp hạng đơn giản (mục 8), phân tích độ nhạy
  (mục 9, 10) và các bảng theo nhóm ở mục 6 đều chấm trên năm 2025.

Mất cân bằng lớp được xử lý trước, trong một thí nghiệm riêng với luật quyết định viết sẵn
(`reports/imbalance_report.md`). Bốn cách được so sánh trên cùng các fold theo vùng, trên một **mẫu con 200.000
hồ sơ** của dữ liệu phát triển (`imbalance.SAMPLE_ROWS`) với LightGBM tham số mặc định: giữ nguyên phân bố, trọng
số lớp, SMOTE, giảm mẫu lớp đa số. Giữ nguyên phân bố được chọn: AUC-PR 0,1453 ± 0,0088, ngang trọng số lớp
(0,1452) và hơn hẳn SMOTE (0,0644); ba cách còn lại đẩy xác suất trung bình lên 23% đến 36% trong khi tỉ lệ thật
của mẫu con là 3,6%.

## 3. Mười mô hình, ba họ

| Họ | Mô hình | Ghi chú |
|---|---|---|
| Tuyến tính | Logistic Regression | Mốc tham chiếu, không tinh chỉnh |
| Cây | HistGradientBoosting, XGBoost, LightGBM, CatBoost | XGBoost, LightGBM, CatBoost tinh chỉnh bằng Optuna; HistGradientBoosting dùng tham số cố định |
| Cây có ràng buộc | LightGBM đơn điệu 10 yếu tố; tuổi + 3 biến ô nhiễm; chỉ 3 biến ô nhiễm | Xem mục 4 |
| Học sâu | MLP có embedding, FT-Transformer (PyTorch) | Không tinh chỉnh. Dừng sớm theo AUC-PR trên 10% hồ sơ tách **ngẫu nhiên, không theo vùng** từ phần huấn luyện của mỗi fold (`deep.TabularNetClassifier.fit`); phần kiểm định của fold không được dùng để dừng sớm |
| Kết hợp | Trung bình logit của mô hình cây được chọn và mô hình sâu tốt nhất; stacking 10 mô hình | Chỉ làm đối chứng |

## 4. Luật chọn mô hình

Luật có bốn bước, viết trong `training.select`:

1. **Chỉ xét họ cây cho vị trí triển khai.** Lời giải thích cho từng người dùng TreeSHAP, là phép phân rã chính
   xác trên mô hình cây. Mô hình sâu và mô hình kết hợp không có phép phân rã chính xác tương đương.
2. **Bậc thang ràng buộc đơn điệu.** Trong các mô hình cây, mức ràng buộc chặt nhất mà AUC-PR kiểm định chéo kém
   mô hình cây tốt nhất không quá **0,001** được ưu tiên. Ràng buộc đơn điệu nghĩa là mô hình bị cấm cho con số
   thấp hơn khi một yếu tố xấu đi.
3. **Tinh chỉnh sâu.** Mô hình được chọn nhận thêm 24 phép thử Optuna; bộ tham số mới chỉ được nhận nếu AUC-PR
   kiểm định chéo cao hơn.
4. **Đối chứng ngoài họ cây.** Nếu mô hình sâu hoặc mô hình kết hợp tốt nhất hơn mô hình được chọn từ **0,005**
   AUC-PR trở lên thì phải cân nhắc đổi. Dưới mức đó, độ phức tạp thêm vào không đáng đổi lấy lời giải thích.

### Hai lần luật được sửa

Bậc thang ở bước 2 ban đầu chỉ có một nấc. Nó được sửa hai lần, cả hai lần đều ghi vào model card, và cả hai lần
dung sai 0,001 giữ nguyên; luật chỉ đọc kết quả kiểm định chéo. Cột cuối ghi điều đã được nhìn thấy trước mỗi lần
sửa.

| Lần | Điều quan sát được | Thay đổi | Năm 2025 đã được xem trước đó chưa |
|---|---|---|---|
| Ban đầu | | Một nấc: đơn điệu ở 10 yếu tố (tuổi, bệnh nền, ô nhiễm) | |
| Sửa 1 | Nấc 10 yếu tố kém mô hình cây tốt nhất 0,0035, vượt dung sai. Bản không ràng buộc thì có thể học ngược y văn đúng ở nhóm biến ô nhiễm, nơi tín hiệu yếu và chỉ đo ở cấp vùng | Thêm nấc "chỉ 3 biến ô nhiễm" | Nhật ký huấn luyện không cho thấy kết quả 2025 nào được in trước lần sửa này (lần chạy đầy đủ đầu tiên dừng ở CatBoost vì hết bộ nhớ, trước bước in kết quả 2025; dự đoán năm 2025 của từng mô hình đã được tính và lưu đệm nhưng không in). Không kiểm chứng được tuyệt đối |
| Sửa 2 | Soi trên hồ sơ mẫu: bản 3 biến ô nhiễm cho con số giảm khi tuổi tăng ở hồ sơ có rất nhiều bệnh nền | Thêm nấc giữa "tuổi + 3 biến ô nhiễm" | **Có.** Lần ghép đầy đủ trước đó đã in AUC-PR, ROC-AUC và recall năm 2025 của mô hình đang được chọn. Nấc mới vượt dung sai nên mô hình triển khai không đổi |

Ghi chú trong `training.LADDER_AMENDMENT` (in nguyên văn vào model card) kết thúc bằng câu "kết quả năm 2025 không
tham gia". Câu đó đúng với luật chọn, nhưng không đúng nếu hiểu là năm 2025 chưa được nhìn thấy khi sửa luật lần
hai; model card nay có thêm đoạn đính chính ngay sau ghi chú.

Kết quả của bậc thang:

| Mức ràng buộc | Số yếu tố bị cấm học ngược | Kém mô hình cây tốt nhất | Trong dung sai |
|---|---|---|---|
| Đơn điệu 10 yếu tố | 10 | 0,0035 | Không |
| Tuổi + 3 biến ô nhiễm | 4 | 0,0028 | Không |
| 3 biến ô nhiễm | 3 | 0,0000 | Có |

Mô hình được chọn là **LightGBM ràng buộc đơn điệu ở 3 biến ô nhiễm** (PM2.5, NO2, ngày không khí xấu). Nấc có
ràng buộc theo tuổi không được chọn vì nó mất 0,0028 AUC-PR, gần gấp ba dung sai; cái giá đó được đo ở mục 7.

Tinh chỉnh sâu đưa AUC-PR từ 0,1585 xuống 0,1584 nên bị từ chối; bộ tham số vòng đầu được giữ: 300 cây, tốc độ
học 0,022, 19 lá, tối thiểu 195 hồ sơ mỗi lá, lấy mẫu dòng 0,89, lấy mẫu cột 0,52, phạt L2 2,44.

## 5. So sánh mô hình

Cột 2025 chỉ để đối chiếu; luật chọn chỉ đọc cột kiểm định chéo. Cột 2025 được tính cho mọi ứng viên ngay khi
huấn luyện, nên nó đã có trong bảng trước khi luật được sửa lần hai.

| Mô hình | Họ | AUC-PR (CV) | ROC-AUC (CV) | AUC-PR (2025) | ROC-AUC (2025) |
|---|---|---|---|---|---|
| Trung bình logit: LightGBM 3 biến ô nhiễm + FT-Transformer | kết hợp | 0,1594 ± 0,0073 | 0,8154 | 0,1669 | 0,8107 |
| Stacking 10 mô hình | kết hợp | 0,1592 ± 0,0071 | 0,8153 | 0,1667 | 0,8110 |
| **LightGBM đơn điệu 3 biến ô nhiễm (được chọn)** | cây | 0,1585 ± 0,0075 | 0,8148 | 0,1654 | 0,8101 |
| CatBoost | cây | 0,1582 ± 0,0076 | 0,8148 | 0,1649 | 0,8099 |
| LightGBM | cây | 0,1582 ± 0,0073 | 0,8147 | 0,1654 | 0,8102 |
| FT-Transformer | sâu | 0,1580 ± 0,0075 | 0,8143 | 0,1666 | 0,8097 |
| XGBoost | cây | 0,1578 ± 0,0066 | 0,8147 | 0,1655 | 0,8103 |
| LightGBM đơn điệu tuổi + 3 biến ô nhiễm | cây | 0,1557 ± 0,0077 | 0,8144 | 0,1630 | 0,8095 |
| MLP có embedding | sâu | 0,1555 ± 0,0079 | 0,8106 | 0,1635 | 0,8080 |
| HistGradientBoosting | cây | 0,1553 ± 0,0065 | 0,8125 | 0,1639 | 0,8096 |
| LightGBM đơn điệu 10 yếu tố | cây | 0,1550 ± 0,0078 | 0,8140 | 0,1615 | 0,8089 |
| Logistic Regression | tuyến tính | 0,1487 ± 0,0067 | 0,8099 | 0,1538 | 0,8041 |

Ba điều đọc được từ bảng:

- **Các mô hình mạnh nằm sát nhau.** Bảy mô hình đầu cách nhau chưa tới 0,002 AUC-PR, nhỏ hơn nhiều so với độ
  lệch giữa các fold (khoảng 0,007). Với 19 đặc trưng dạng bảng, kiến trúc không còn là chỗ để lấy thêm điểm.
- **Học sâu không hơn cây.** FT-Transformer ngang LightGBM; MLP kém hơn.
- **Kết hợp có hơn, nhưng không đủ.** Bước 4 của luật so trên dự đoán ngoài mẫu gộp của kiểm định chéo 2019 đến
  2023: đối chứng mạnh nhất (trung bình logit) hơn mô hình được chọn 0,0004 AUC-PR, khoảng tin cậy 95% từ −0,0002
  đến 0,0011 khi lấy mẫu lại từng hồ sơ 300 lần như `training.select` làm (từ −0,0001 đến 0,0009 nếu lấy mẫu lại
  theo vùng đô thị). Mức đó dưới ngưỡng 0,005 đã ấn định, nên mô hình cây được giữ. Trên năm 2025, chỉ để đối
  chiếu, chênh lệch là 0,0015, khoảng tin cậy 95% lấy mẫu lại theo vùng từ 0,0005 đến 0,0027: trên năm này khoảng
  tin cậy không chứa 0, nhưng chênh lệch vẫn chưa tới một phần ba ngưỡng (`reports/tables/challenger_delta_check.csv`).

## 6. Kết quả kiểm định ngoài (năm 2025)

| Thước đo | Giá trị (KTC 95% lấy mẫu lại từng hồ sơ) | KTC 95% lấy mẫu lại theo vùng đô thị |
|---|---|---|
| AUC-PR | 0,165 (0,159 đến 0,173), gấp 4,2 lần đoán ngẫu nhiên | 0,157 đến 0,175 |
| ROC-AUC | 0,810 (0,805 đến 0,815) | 0,804 đến 0,816 |
| Brier | 0,0351 (0,0350 đến 0,0353) | 0,0334 đến 0,0372 |
| Recall tại ngưỡng sàng lọc | 80,1% (79,1% đến 81,1%) | 78,7% đến 81,6% |
| Phần số người phải mời | 34,9% (34,7% đến 35,2%) | 33,4% đến 36,7% |
| Quan sát / kỳ vọng | 1,020 | 0,988 đến 1,051 |

Cột giữa lấy mẫu lại từng hồ sơ 1.000 lần, phân tầng theo nhãn: AUC-PR, ROC-AUC và Brier do
`evaluation.bootstrap_ci` tính khi huấn luyện, recall và phần phải mời được tính lại theo cùng cách. Cách này coi
mọi người là độc lập. Người cùng vùng đô thị có chung số đo môi trường và giống nhau ở nhiều mặt, nên cột phải lấy
mẫu lại cả vùng: mỗi lần rút có hoàn lại 97 vùng của năm 2025, 1.000 lần
(`reports/tables/test_2025_ci_clustered.csv`). Khoảng theo vùng rộng hơn, rõ nhất ở Brier (rộng gấp khoảng 13 lần,
vì tỉ lệ đột quỵ khác nhau giữa các vùng), và là khoảng nên dùng khi hỏi mô hình sẽ thế nào ở vùng khác.

**Hai ngưỡng.** Ngưỡng sàng lọc là 3,5%, ngưỡng nhóm Cao là 7,8%; cả hai chọn trên dữ liệu phát triển.

| Tại ngưỡng | Tìm được | Phải mời | Precision |
|---|---|---|---|
| Sàng lọc 3,5% | 80,1% số ca (5.125 trên 6.396) | 34,9% số người | 9,0% |
| Nhóm Cao 7,8% | 50,9% số ca | 14,5% số người | 13,8% |

Mục tiêu đặt ra trên dữ liệu phát triển là 80% và 50%; trên mẫu năm 2025 đạt 80,1% và 50,9%. Ngưỡng chuyển được
sang một năm chưa thấy mà không cần chỉnh, với hai điều kiện đi kèm: con số này là của toàn bộ người trưởng thành
và tính trên mẫu. Có trọng số khảo sát thì recall là 77,4%; riêng người đang đi làm thì recall chỉ còn 55,2% (xem
"Người đang đi làm" và "Trên mẫu và có trọng số khảo sát" ở cuối mục này).

**Ba nhóm.**

| Nhóm | Tỉ lệ người | Tỉ lệ từng đột quỵ quan sát được | Phần số ca rơi vào nhóm |
|---|---|---|---|
| Thấp | 65,1% | 1,2% | 19,9% |
| Cần lưu ý | 20,5% | 5,6% | 29,3% |
| Cao | 14,5% | 13,8% | 50,9% |

**Hiệu chuẩn.** Mô hình học trên phân bố thật nên xác suất không cần hiệu chuẩn thêm.

| | Dự đoán trung bình | Tỉ lệ quan sát | Quan sát / kỳ vọng | Hệ số góc | ECE |
|---|---|---|---|---|---|
| Kiểm định chéo 2019 đến 2023 | 3,71% | 3,66% | 0,989 | 1,038 | 0,0012 |
| Kiểm định ngoài 2025 | 3,86% | 3,93% | 1,020 | 1,016 | 0,0012 |

**Theo tuổi.** Dưới 60 tuổi: mời 10,2% số người, tìm được 812 trên 1.523 ca. Từ 60 tuổi: mời 65,5% số người, tìm
được 4.313 trên 4.873 ca. Ở nhóm lớn tuổi mô hình gần như mời đa số; so với cách xếp theo tuổi, giá trị của nó rõ
nhất ở tuổi lao động (mục 8). Tuổi lao động không phải là lực lượng lao động: xem "Người đang đi làm" ngay dưới.

### Người đang đi làm

Tình trạng việc làm (`EMPLOY1`, cột `x_employment`) không phải đặc trưng của mô hình (mục 10) và chỉ được dùng ở
đây để soi kết quả. Bảng dưới chấm năm 2025 tại ngưỡng sàng lọc 3,5% (`reports/tables/test_2025_by_employment.csv`).

| Nhóm việc làm | Số người | Số ca | Tỉ lệ đột quỵ | Quan sát / kỳ vọng | Recall | Phải mời | Precision | ROC-AUC | AUC-PR |
|---|---|---|---|---|---|---|---|---|---|
| 1. Làm công ăn lương | 69.734 | 925 | 1,33% | 0,692 | 52,2% | 14,2% | 4,9% | 0,790 | 0,083 |
| 2. Tự làm chủ | 13.648 | 299 | 2,19% | 0,877 | 64,5% | 20,5% | 6,9% | 0,796 | 0,125 |
| 3. Thất nghiệp từ 1 năm trở lên | 3.270 | 155 | 4,74% | 1,354 | 66,5% | 29,8% | 10,6% | 0,787 | 0,183 |
| 4. Thất nghiệp dưới 1 năm | 4.287 | 103 | 2,40% | 1,046 | 61,2% | 17,1% | 8,6% | 0,806 | 0,129 |
| 5. Nội trợ | 6.276 | 176 | 2,80% | 0,877 | 77,8% | 27,9% | 7,8% | 0,817 | 0,153 |
| 6. Học sinh, sinh viên | 4.927 | 31 | 0,63% | 0,963 | 54,8% | 2,4% | 14,3% | 0,860 | 0,206 |
| 7. Nghỉ hưu | 49.015 | 3.520 | 7,18% | 1,033 | 89,5% | 70,3% | 9,1% | 0,701 | 0,167 |
| 8. Không thể làm việc | 8.186 | 1.087 | 13,28% | 1,680 | 83,3% | 63,9% | 17,3% | 0,687 | 0,257 |
| Không rõ | 3.294 | 100 | 3,04% | 1,049 | 75,0% | 25,3% | 9,0% | 0,840 | 0,218 |
| **Đang đi làm (1 và 2)** | **83.382** | **1.224** | **1,47%** | **0,730** | **55,2%** | **15,2%** | **5,3%** | **0,794** | **0,092** |
| Đang đi làm, 18 đến 64 tuổi | 73.983 | 833 | 1,13% | 0,697 | 44,3% | 10,3% | 4,8% | 0,775 | 0,073 |
| Không đi làm (3 đến 8) | 75.961 | 5.072 | 6,68% | 1,127 | 86,2% | 56,9% | 10,1% | 0,743 | 0,182 |
| Tất cả người trưởng thành | 162.637 | 6.396 | 3,93% | 1,020 | 80,1% | 34,9% | 9,0% | 0,810 | 0,165 |

Điều bảng này cho thấy:

- **Recall 80% là của toàn bộ người trưởng thành.** Người nghỉ hưu và người không thể làm việc chiếm 72,0% số ca
  (4.607 trên 6.396) và phần lớn họ được mời (70,3% và 63,9% số người). Người đang đi làm chỉ chiếm 1.224 ca
  (19,1%), và cùng ngưỡng chỉ tìm được **55,2%** số ca của họ (khoảng tin cậy 95% lấy mẫu lại theo vùng: 51,9%
  đến 58,8%); ở người đang đi làm 18 đến 64 tuổi là 44,3%. Với danh sách nhân viên của một doanh nghiệp, kỳ vọng đúng là khoảng một nửa số ca, không
  phải 80%. Trên dự đoán ngoài mẫu của kiểm định chéo con số cũng vậy (recall 55,1%, mời 14,8% người đang đi làm),
  nên đây không phải chuyện riêng của năm 2025.
- **Con số hiển thị cao hơn tỉ lệ thật ở người đang đi làm.** Quan sát / kỳ vọng là 0,730 (theo vùng: 0,685 đến
  0,773; có trọng số khảo sát: 0,710): con số mô hình đưa ra cao hơn tỉ lệ quan sát khoảng 1,4 lần. Tỉ lệ đột quỵ
  quan sát trong ba nhóm ở người đang đi làm là 0,78% (Thấp), 3,39% (Cần lưu ý), 10,11% (Cao), trong khi bộ ngưỡng
  chung hiển thị tỉ lệ của toàn bộ người trưởng thành: 1,2%, 5,6%, 13,8% (đợt khám dùng bộ cho người đang đi làm hiển
  thị tỉ lệ đo trên chính nhóm này, xem ý cuối của mục). Một cách giải thích hợp lý nhưng chưa được kiểm
  chứng: nhiều người sau đột quỵ thôi làm việc, nên ở cùng một hồ sơ, người còn đi làm ít khả năng từng đột quỵ hơn
  mức trung bình mô hình học được; ngược lại nhóm "không thể làm việc" có quan sát / kỳ vọng 1,680.
- **Mô hình vẫn xếp hạng tốt hơn hẳn cách xếp theo tuổi.** Trong người đang đi làm 18 đến 64 tuổi, cùng mời 7.616
  người (10,3%), mô hình tìm được 369 trên 833 ca, xếp theo tuổi tìm được 162; ROC-AUC 0,775 so với 0,667 (chênh
  lệch 0,093 đến 0,123, lấy mẫu lại từng hồ sơ 300 lần). Trên mọi người đang đi làm: mời 12.715 người, 676 so với
  463 ca; ROC-AUC 0,794 so với 0,709 (`reports/tables/test_2025_employed_vs_age.csv`).
- **Bộ ngưỡng riêng cho người đang đi làm (đã đưa vào ứng dụng).** Hai ngưỡng chọn theo đúng luật của bộ chung
  (ngưỡng cao nhất còn tìm được 80% số ca để mời khám, 50% số ca cho nhóm Cao) nhưng chỉ trên người đang đi làm của
  dữ liệu phát triển, dùng dự đoán ngoài fold (344.224 người, 4.689 ca): mời khám từ **1,39%**, nhóm Cao từ
  **4,05%**. Năm 2025 không tham gia vào việc chọn. Trên người đang đi làm năm 2025:

  | Bộ ngưỡng | Mời khám từ | Nhóm Cao từ | Tìm được | Phải mời | Precision | Tỉ lệ đột quỵ quan sát Thấp / Cần lưu ý / Cao |
  |---|---|---|---|---|---|---|
  | Người đang đi làm | 1,39% | 4,05% | 79,4% | 37,4% | 3,1% (1 trong 32) | 0,48% / 1,73% / 5,82% |
  | Mọi người trưởng thành | 3,49% | 7,77% | 55,2% | 15,2% | 5,3% (1 trong 19) | 0,78% / 3,39% / 10,11% |

  Ở người đang đi làm 18 đến 64 tuổi bộ riêng tìm được 70,2% số ca, mời 30,5%
  (`reports/tables/test_2025_employed_threshold_option.csv`). Cái giá là phải mời gấp khoảng 2,5 lần số người.

  Cách đưa vào ứng dụng: không huấn luyện lại, không đổi con số của từng người. `training.threshold_sets` tính cả hai
  bộ (kèm số liệu trên dữ liệu phát triển và năm 2025) và `scripts/04_train.py --attach-support` gắn chúng vào
  `metadata["threshold_sets"]` của engine. `PredictionEngine.for_population("employed")` trả về một bản dùng chung
  mô hình, dữ liệu nền và bộ giải thích SHAP với engine gốc, chỉ thay hai ngưỡng và tỉ lệ quan sát của từng nhóm.
  Mỗi đợt khám lưu bộ đã chọn (cột `population`); đợt mới mặc định là người đang đi làm, đợt tạo trước khi có cột này
  giữ bộ chung. Mọi trang của một đợt (danh sách, phân tích, phòng khám, báo cáo, tệp xuất, chấm lại khi thay tệp)
  dùng bộ của đợt; Chấm nhanh và API mặc định dùng bộ chung (API nhận `population`). Các mốc khác (phân vị, nguy cơ
  trung bình, bảng cùng giới cùng lứa tuổi) vẫn của toàn bộ người trưởng thành.

### Trên mẫu và có trọng số khảo sát

Mọi thước đo khác trong tài liệu này tính trên mẫu: mỗi người trả lời được tính như nhau, và mô hình, ngưỡng cũng
được chọn như vậy. BRFSS có trọng số `_MMSAWT` (cột `weight`) để suy ra quần thể người trưởng thành của các vùng đô
thị. Tính lại với trọng số đó (`reports/tables/test_2025_weighted.csv`):

| Dữ liệu | Cách tính | Tỉ lệ đột quỵ | Dự đoán trung bình | Quan sát / kỳ vọng | Recall tại ngưỡng sàng lọc | Phải mời | ROC-AUC | AUC-PR |
|---|---|---|---|---|---|---|---|---|
| Kiểm định ngoài 2025 | Trên mẫu | 3,93% | 3,86% | 1,020 | 80,1% | 34,9% | 0,810 | 0,165 |
| Kiểm định ngoài 2025 | Có trọng số khảo sát | 3,21% | 3,07% | 1,046 | 77,4% | 26,0% | 0,836 | 0,187 |
| Kiểm định chéo 2019 đến 2023 | Trên mẫu | 3,66% | 3,71% | 0,989 | 80,0% | 33,4% | 0,815 | 0,159 |
| Kiểm định chéo 2019 đến 2023 | Có trọng số khảo sát | 2,91% | 2,94% | 0,988 | 76,2% | 24,7% | 0,842 | 0,166 |

Người trả lời khảo sát có tỉ lệ từng đột quỵ cao hơn quần thể mà họ đại diện (3,93% so với 3,21% năm 2025). Theo
quần thể, ngưỡng sàng lọc tìm được khoảng 77% số ca và phải mời khoảng một phần tư người trưởng thành; mục tiêu
"80% số ca" là con số trên mẫu. Quan sát / kỳ vọng có trọng số của từng năm phát triển là 1,020 (2019), 0,965
(2021), 0,979 (2023), và 1,046 năm 2025.

### Theo chủng tộc và học vấn

Chủng tộc và học vấn không phải đặc trưng của mô hình (mục 10); hai cột `x_race` và `x_education` chỉ được dùng ở
đây. `training._subgroups` đã ghi kết quả theo tuổi, giới và chủng tộc vào `reports/tables/subgroups_test.csv`,
nhưng chủng tộc chỉ ghi bằng mã số và không có học vấn; hai bảng dưới thêm tên nhóm và học vấn (`reports/tables/test_2025_by_race.csv`,
`test_2025_by_education.csv`). Năm 2025, ngưỡng sàng lọc 3,5%, không có khoảng tin cậy; nhóm nhỏ dao động lớn.

Mã chủng tộc là biến tính sẵn `_RACE` của BRFSS; tên nhóm theo sổ mã biến tính sẵn năm 2023 của CDC. Sổ mã năm 2025
chưa được đối chiếu trực tiếp, nhưng phân bố từng mã gần như không đổi qua bốn năm (mã 1: 68% đến 72%, mã 2: 9% đến
10%, mã 8: 10% đến 13%).

| Mã | Nhóm | Số người | Số ca | Tỉ lệ đột quỵ | Dự đoán trung bình | Quan sát / kỳ vọng | Recall | Phải mời | ROC-AUC | AUC-PR |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Da trắng, không gốc Hispanic | 111.012 | 4.518 | 4,07% | 4,19% | 0,971 | 80,7% | 38,8% | 0,793 | 0,149 |
| 2 | Da đen, không gốc Hispanic | 16.313 | 841 | 5,16% | 4,03% | 1,280 | 81,5% | 36,7% | 0,815 | 0,227 |
| 3 | Người bản địa Mỹ hoặc Alaska, không gốc Hispanic | 1.405 | 81 | 5,77% | 4,30% | 1,342 | 77,8% | 33,4% | 0,802 | 0,234 |
| 4 | Người châu Á, không gốc Hispanic | 4.639 | 58 | 1,25% | 1,70% | 0,737 | 74,1% | 12,4% | 0,887 | 0,191 |
| 5 | Người bản địa Hawaii hoặc đảo Thái Bình Dương, không gốc Hispanic | 303 | 9 | 2,97% | 2,42% | 1,226 | 55,6% | 19,5% | 0,734 | 0,207 |
| 6 | Chủng tộc khác, không gốc Hispanic | 1.258 | 70 | 5,56% | 4,30% | 1,294 | 77,1% | 37,1% | 0,803 | 0,226 |
| 7 | Đa chủng tộc, không gốc Hispanic | 3.392 | 124 | 3,66% | 3,20% | 1,141 | 77,4% | 24,7% | 0,844 | 0,203 |
| 8 | Gốc Hispanic | 20.414 | 514 | 2,52% | 2,47% | 1,020 | 74,5% | 20,0% | 0,849 | 0,188 |
| | Không rõ | 3.901 | 181 | 4,64% | 3,85% | 1,206 | 83,4% | 32,2% | 0,842 | 0,248 |

Recall gần nhau giữa các nhóm lớn (74% đến 82%), nhưng mức xác suất thì không: mô hình ước tính **thấp hơn** thực
tế ở người da đen (quan sát 5,16% so với dự đoán 4,03%, quan sát / kỳ vọng 1,28), người bản địa Mỹ hoặc Alaska và
nhóm "chủng tộc khác", và **cao hơn** thực tế ở người châu Á (0,74). AUC-PR khác nhau chủ yếu vì tỉ lệ dương khác
nhau, không nên đọc là mô hình "tốt hơn" ở nhóm này hay nhóm khác.

| Mã `_EDUCAG` | Học vấn | Số người | Số ca | Tỉ lệ đột quỵ | Dự đoán trung bình | Quan sát / kỳ vọng | Recall | Phải mời | ROC-AUC | AUC-PR |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Chưa tốt nghiệp trung học | 8.526 | 539 | 6,32% | 4,98% | 1,270 | 85,7% | 41,2% | 0,816 | 0,254 |
| 2 | Tốt nghiệp trung học | 36.680 | 1.622 | 4,42% | 4,26% | 1,038 | 81,6% | 38,4% | 0,801 | 0,171 |
| 3 | Có học cao đẳng hoặc đại học, chưa tốt nghiệp | 40.264 | 1.922 | 4,77% | 4,37% | 1,094 | 82,0% | 39,6% | 0,800 | 0,173 |
| 4 | Tốt nghiệp cao đẳng hoặc đại học | 76.155 | 2.278 | 2,99% | 3,28% | 0,913 | 76,2% | 30,2% | 0,811 | 0,133 |
| | Không rõ | 1.012 | 35 | 3,46% | 3,20% | 1,080 | 74,3% | 27,7% | 0,825 | 0,233 |

Theo học vấn, ROC-AUC gần như bằng nhau (0,800 đến 0,816) và recall từ 76% đến 86%. Mức xác suất thì lệch theo
hướng có hệ thống: thấp hơn thực tế ở người chưa tốt nghiệp trung học (quan sát / kỳ vọng 1,27), cao hơn thực tế ở
người tốt nghiệp cao đẳng hoặc đại học (0,91). Đó là cái giá của việc không đưa học vấn vào mô hình (mục 10): khả năng
xếp hạng trong từng nhóm học vấn gần như bằng nhau, nhưng mức nguy cơ không được hiệu chỉnh theo nhóm, nên người ít
học bị ước tính thấp hơn thực tế. Các con số trên là ước lượng điểm, chưa có khoảng tin cậy.

## 7. Soi hướng tuổi

Mô hình được chọn không bị ràng buộc theo tuổi, nên phải đo xem điều đó tốn gì.
`evaluation.age_direction_audit` lấy 123.349 hồ sơ năm 2025 (những hồ sơ mà thêm 10 tuổi vẫn không quá 80), giữ
nguyên mọi mục khác, thêm 10 tuổi và chấm lại:

| Nhóm trước khi thêm tuổi | Số hồ sơ | Con số giảm | Tụt nhóm |
|---|---|---|---|
| Thấp | 98.284 | 23 | 0 |
| Cần lưu ý | 16.325 | 43 | 2 |
| Cao | 8.740 | 1.350 | 5 |
| **Tất cả** | **123.349** | **1.416 (1,1%)** | **7 (0,006%)** |

Mức giảm trung vị là 0,55 điểm phần trăm, lớn nhất 10,8. Nguyên nhân nằm ở dữ liệu: trong khảo sát, người trẻ
khai rất nhiều bệnh nền có tỉ lệ từng đột quỵ cao hơn người lớn tuổi khai như vậy (xem mục 8 của
`01_du_lieu_va_dac_trung.md`).

Hệ quả thực tế: **thứ tự giữa những người cùng ở nhóm Cao có thể không theo tuổi; việc ai thuộc nhóm nào gần như
không đổi** (7 trên 123.349 hồ sơ). Nấc có ràng buộc theo tuổi đưa số hồ sơ giảm về 0 nhưng mất 0,0028 AUC-PR
trên toàn bộ danh sách, nên theo luật nó không được chọn. Giới hạn này được ghi ở model card, ở trang Tiêu chí
và bằng chứng của ứng dụng, và hiện ngay trên biểu đồ "cùng hồ sơ ở các tuổi khác" khi đường có đoạn đi xuống.

## 8. Mô hình có hơn cách làm đơn giản không

Mỗi cách xếp hạng được mời đúng số người mà mô hình đưa vào diện sàng lọc, rồi đếm số ca tìm được trên năm 2025.

| Nhóm | Cách xếp hạng | ROC-AUC | Số người mời | Số ca tìm được |
|---|---|---|---|---|
| Tất cả người trưởng thành | Mô hình | 0,810 | 56.803 | 5.125 trên 6.396 (80,1%) |
| | Đếm số yếu tố nguy cơ | 0,781 | 56.803 | 4.792 (74,9%) |
| | Chỉ xếp theo tuổi | 0,718 | 56.803 | 4.120 (64,4%) |
| Tuổi lao động (18 đến 64) | Mô hình | 0,828 | 15.085 | 1.337 trên 2.186 (61,2%) |
| | Đếm số yếu tố nguy cơ | 0,797 | 15.085 | 1.198 (54,8%) |
| | Chỉ xếp theo tuổi | 0,708 | 15.085 | 695 (31,8%) |

Cùng số người được mời, mô hình tìm thêm 1.005 ca so với xếp theo tuổi trên toàn bộ người trưởng thành, và thêm
642 ca ở tuổi lao động, gần gấp đôi (1.337 so với 695). Với một doanh nghiệp, nhóm gần nhất không phải cả tuổi lao
động (nhóm này gồm cả người thất nghiệp, nghỉ hưu sớm hay không thể làm việc) mà là người đang đi làm 18 đến 64
tuổi: ở đó, cùng mời 10,3% số người, mô hình tìm được 369 ca so với 162 khi xếp theo tuổi, nhưng 369 chỉ là 44,3%
trong 833 ca của nhóm (mục 6, "Người đang đi làm"). Khoảng tin cậy của các chênh lệch ROC-AUC và AUC-PR ở mục này
(`reports/tables/baseline_comparison.csv`) lấy mẫu lại từng hồ sơ, không theo vùng.

### 8.1. Đường sức khám: thước đo của mục tiêu

Bảng trên cố định số người mời ở ngưỡng chung. Một doanh nghiệp thì ngược lại: số suất có trước, thường chỉ vài phần
trăm tới vài chục phần trăm danh sách. `goal.py` vì thế so ba cách xếp ở mọi mức mời từ 1% đến 100%, trên người đang đi
làm. Bảy tiêu chí, mốc và kết quả nằm trong `reports/goal_report.md`; ứng dụng, README và trang xem thử đọc cùng một tệp
bằng chứng (`models/goal_evidence.json`).

- **Khoảng tin cậy lấy mẫu lại theo vùng đô thị** (1.000 lần), kể cả của phần chênh lệch giữa hai cách xếp.
- **Đếm yếu tố nguy cơ** là việc một bảng tính làm được, nên nó là đối thủ thật của mô hình. Mô hình hơn rõ khi suất ít
  (5% danh sách: 32,7% so với 25,5%) và gần như ngang khi mời nhiều (37%: 79,4% so với 77,6%).
- **Phần hơn nằm ở người dưới 60 tuổi.** Cùng 5% suất, mô hình gặp 155 trên 667 ca ở nhóm này, đếm yếu tố nguy cơ gặp
  58, xếp theo tuổi không gặp ca nào.
- **Khi nào phép so được nghĩ ra.** Mốc 80% số ca và luật chọn ngưỡng có trước khi xem năm 2025. Hai phép so với cách xếp
  đơn giản ở từng mức mời được thêm sau, khi năm 2025 đã được xem. Để bù lại, chúng được lặp lại trên dự đoán ngoài fold
  của dữ liệu phát triển (344.224 người đang đi làm, 145 vùng): kết quả cùng chiều và cùng cỡ.

### 8.2. Tự chấm trên danh sách của chính nơi dùng

Mô hình học từ người Hoa Kỳ. Có đúng với người ở đây không thì chỉ danh sách ở đây trả lời được. Danh sách nào có cột Tiền sử
đột quỵ thì phần mềm làm như không biết cột đó: xếp cả danh sách theo con số, lấy 10% đầu, rồi đếm xem gặp mấy người từng đột
quỵ. Xếp theo tuổi và đếm yếu tố nguy cơ được đúng chừng ấy suất (`local_check.py`). Kết quả hiện ở trang Phân tích của từng
đợt, gộp ở trang Tiêu chí, và in ra bằng `stroke-advisor validate danh_sach.xlsx`.

**Luật kết luận, chốt ngày 27/12/2026, trước khi có một ca nào ở Việt Nam:**

- Mời 10% mỗi danh sách. Chỉ xét con số, không tính luật đặt người từng đột quỵ và người có rung nhĩ lên đầu.
- Dưới 100 người từng đột quỵ thì chưa kết luận. Hai nghiên cứu về cỡ mẫu cùng khuyên ít nhất 100 ca; một bài nói 200 thì tốt hơn
  ([Vergouwe 2005](https://doi.org/10.1016/j.jclinepi.2004.06.017), [Collins 2016](https://doi.org/10.1002/sim.6787)).
- "Hơn xếp theo tuổi" khi cận dưới của khoảng tin cậy 95% lớn hơn 0. Khoảng này tính cho hai tỉ lệ so cặp trên chính những người
  đó ([Agresti, Min 2005](https://doi.org/10.1002/sim.1781)).
- Người bằng điểm nhau được xếp ngẫu nhiên, vì tệp do ứng dụng xuất ra đã đặt người từng đột quỵ lên đầu.
- Danh sách cũ của cùng nhóm người (chung từ nửa số mã trở lên) chỉ đếm một lần; bệnh nhân nhập từng người không tính.

Luật này được thử trước trên danh sách giả lập 1.000 người, rút từ người đang đi làm năm 2025, 1.000 lần cho mỗi dòng
(`stroke-advisor validate --rehearse`). Ở đó phần hơn thật là 15,8 điểm phần trăm:

| Số ca | Thấy được phần hơn | Báo nhầm khi hai cách ngang nhau | Khoảng tin cậy chứa số thật |
|---:|---:|---:|---:|
| 30 | 39% số lần | 2,2% | 96% |
| 50 | 57% | 2,4% | 95% |
| 100 | 83% | 2,8% | 96% |
| 200 | 98% | 2,7% | 96% |

Phần hơn ở nơi khác nhỏ hơn thì cần nhiều ca hơn. Một nơi cũng chưa nói thay được cho cả nước, nên ô "Đúng với người Việt Nam"
vẫn để là chưa đo, chỉ ghi thêm nơi đó đã đo được gì.

**Dữ liệu người Việt có sẵn.** Khảo sát [STEPS 2021](https://extranet.who.int/ncdsmicrodata/index.php/catalog/948) của Bộ Y tế và WHO
có 4.435 người, 500 người trả lời "có" ở câu h17. Lệnh `stroke-advisor validate --steps vnm2021.csv` đọc thẳng tệp đó. Dự án chưa
chạy được, vì mỗi người phải tự đăng nhập và nhận điều kiện của WHO: chỉ dùng cho mục đích y tế công cộng phi lợi nhuận, ghi nguồn,
và báo cho WHO trước khi công bố. Câu h17 hỏi gộp đau tim, đau thắt ngực và đột quỵ, nên đây chỉ là phép thử gần đúng; nhồi máu cơ
tim và bệnh mạch vành để trống trong hồ sơ để mô hình không biết trước đáp án. Đừng đưa tệp dữ liệu lên GitHub (`data/steps/` đã
nằm trong `.gitignore`).

### 8.3. Thử trên khảo sát khác, và riêng người gốc Á

BRFSS năm 2025 vẫn là khảo sát mà mô hình đã học, chỉ khác năm. [NHANES](https://wwwn.cdc.gov/nchs/nhanes/) thì khác hẳn: CDC gặp từng
người, cân đo tại chỗ, hỏi bằng bộ câu hỏi khác, và từ năm 2011 cố ý mời nhiều người gốc Á hơn. `nhanes.py` đưa bốn đợt (2011 đến
tháng 3/2020) qua đúng mô hình đang dùng, không dạy lại, không chỉnh lại gì.

**Kế hoạch viết trước khi chạy** (nguyên văn ở đầu `src/stroke_advisor/nhanes.py`): dùng đúng luật của mục 8.2, mỗi đợt khảo sát là một
danh sách, mời 10%; phép thử chính là người đang đi làm; các nhóm khác được báo thêm dù đẹp hay xấu. Người gốc Á trong NHANES chỉ có
51 ca, chưa đủ 100, nên có phép thử thứ hai, cũng viết trước khi chạy: gộp họ với người gốc Á của BRFSS. Ba năm 2019, 2021, 2023 là dữ
liệu đã học, nên ở đó dùng con số của lượt kiểm định chéo, lúc mô hình chưa thấy vùng của người đó.

<!-- khao-sat-khac:bat-dau -->
| Nhóm | Số người | Từng đột quỵ | Con số trung bình / thật | AUC: mô hình, đếm, tuổi | Gặp khi mời 10%: mô hình, đếm, tuổi | Hơn xếp theo tuổi (điểm phần trăm) | Theo luật |
|---|---:|---:|---:|---:|---:|---:|---|
| NHANES: người đang đi làm | 14.606 | 181 | 1,89% / 1,24% | 0,827, 0,786, 0,728 | 79, 70, 49 | 16,6 (8,0 đến 24,8) | hơn |
| NHANES: mọi người từ 20 tuổi | 25.977 | 1.091 | 3,58% / 4,20% | 0,835, 0,811, 0,765 | 470, 422, 343 | 11,6 (8,1 đến 15,1) | hơn |
| NHANES: người gốc Á đang đi làm | 2.091 | 5 | 1,48% / 0,24% | 0,857, 0,767, 0,754 | 2, 2, 2 | 0,0 (-48,5 đến 48,5) | quá ít ca |
| NHANES: người gốc Á từ 20 tuổi | 3.241 | 51 | 2,28% / 1,57% | 0,906, 0,884, 0,847 | 38, 32, 29 | 17,6 (2,9 đến 31,0) | quá ít ca |
| Cả hai khảo sát: người gốc Á | 25.734 | 328 | 1,70% / 1,27% | 0,866, 0,849, 0,777 | 220, 202, 154 | 20,1 (14,2 đến 25,8) | hơn |
| Cả hai khảo sát: người gốc Á đang đi làm | 16.786 | 103 | 1,28% / 0,61% | 0,814, 0,782, 0,647 | 58, 54, 26 | 31,1 (20,7 đến 40,2) | hơn |
<!-- khao-sat-khac:ket-thuc -->

"Đếm" là đếm yếu tố nguy cơ. Khoảng trong ngoặc là khoảng tin cậy 95% của phần hơn.

- **Đứng được.** Ở cả sáu nhóm, AUC của mô hình cao hơn hai cách đơn giản. Ba nhóm chính (người đang đi làm trong NHANES, người gốc Á,
  người gốc Á đang đi làm) đều "hơn xếp theo tuổi" theo luật đã chốt.
- **Phần hơn so với đếm yếu tố nguy cơ thì mỏng.** Ở người đang đi làm trong NHANES và người gốc Á đang đi làm, mời 10% thì khoảng tin
  cậy của phần hơn này có chứa số 0. Đếm bằng bảng tính vẫn là đối thủ thật.
- **Con số phần trăm thì lệch.** Ở người đang đi làm trong NHANES, nó cao hơn tỉ lệ thật khoảng 1,5 lần; ở người gốc Á đang đi làm,
  khoảng 2,1 lần. Thứ tự dùng được, con số thì không đọc như xác suất.
- **Chưa phải người Việt Nam.** Đây là người gốc Á sống ở Hoa Kỳ, CDC không tách riêng người gốc Việt. Ô "Đúng với người Việt Nam" vẫn là chưa đo.

Tính lại theo cụm khảo sát (người cùng một nơi không độc lập với nhau) và theo trọng số khảo sát cho kết quả cùng chiều; cả hai nằm
trong `models/nhanes_evidence.json`.

**Hai khảo sát hỏi khác nhau ở đâu.** Những chỗ này làm phép thử khó hơn, không dễ hơn:

| Thông tin | NHANES | BRFSS |
|---|---|---|
| Từng bị đột quỵ | được bác sĩ hoặc nhân viên y tế báo (MCQ160F) | cùng câu hỏi |
| Bệnh mạch vành | hai câu: bệnh mạch vành, đau thắt ngực; có một là có | một câu hỏi gộp |
| Bệnh phổi | ba câu (khí phế thũng, viêm phế quản mạn, COPD); từ 2017 còn một câu | một câu hỏi gộp |
| Trầm cảm | không hỏi "từng được chẩn đoán"; dùng thang PHQ-9 của hai tuần gần nhất, từ 10 điểm | từng được chẩn đoán |
| Vận động | tập vừa hoặc nặng trong một tuần thường | có vận động ngoài giờ làm trong 30 ngày |
| Uống nhiều rượu bia | tính từ số ngày uống và số ly, nam trên 14, nữ trên 7 ly mỗi tuần | cùng mốc, CDC tính sẵn |
| Năm số đo không khí | để trống, vì không cho biết nơi ở | theo vùng đô thị |

Bảng của NHANES đọc từ [bản sao trên GitHub](https://github.com/ccb-hms/nhanes-data) của Trường Y Harvard, ghim đúng một lần chụp và kiểm
bằng SHA-256. Số người trả lời "có" ở câu đột quỵ của hai đợt cuối khớp với sổ mã CDC (209 và 487).

### 8.4. Giả lập: bệnh nền và thuốc lá như người Việt

Người Việt ít béo phì hơn người Mỹ nhiều, còn nam giới thì hút thuốc nhiều gấp năm lần. Khác như vậy, cách xếp của mô hình có còn hơn không?
Chưa có bộ dữ liệu mở nào ghi từng người Việt đã đột quỵ hay chưa kèm bệnh nền, nên không đo thẳng được. `vietnam.py` làm một việc khác: giữ
người Mỹ đang đi làm của năm 2025, **đổi trọng số từng người** cho tới khi cả nhóm có đúng những tỉ lệ đã công bố ở Việt Nam, rồi chấm lại.

**Kế hoạch viết trước khi chạy** (nguyên văn ở đầu `src/stroke_advisor/vietnam.py`): đúng luật của mục 8.2, mời 10%; năm số đo không khí để
trống và trầm cảm ghi "không", vì một nơi ở Việt Nam thường không có; báo cả hai cột dù đẹp hay xấu.

<!-- gia-lap:bat-dau -->
| | Người Mỹ đang đi làm, 25 đến 64 tuổi | Cũng những người đó, tỉ lệ đổi cho giống người Việt |
|---|---:|---:|
| Nam | 51,8% | 49,5% |
| Từ 55 tuổi | 24,5% | 19,3% |
| Huyết áp cao | 27,1% | 28,3% |
| Đái tháo đường | 7,5% | 7,0% |
| Mỡ máu cao | 29,0% | 15,6% |
| BMI từ 25; từ 30 | 65,4%; 40,7% | 20,5%; 1,7% |
| Đang hút thuốc: nam; nữ | 9,4%; 7,1% | 48,0%; 1,0% |
| Cỡ mẫu hiệu dụng: người; ca | 67.615; 814 | 8.855; 104 |
| Gặp khi mời 10%, trên 100 ca: phần mềm này | 41,8 (37,9 đến 45,0) | 40,5 (31,4 đến 49,7) |
| Gặp khi mời 10%, trên 100 ca: đếm yếu tố nguy cơ | 34,9 (31,8 đến 38,1) | 38,4 (28,3 đến 47,8) |
| Gặp khi mời 10%, trên 100 ca: xếp theo tuổi | 17,7 (15,4 đến 20,1) | 23,2 (15,3 đến 32,5) |
| Hơn xếp theo tuổi (điểm phần trăm) | 24,1 (20,5 đến 27,4) | 17,3 (9,0 đến 26,6) |
| Hơn đếm yếu tố nguy cơ (điểm phần trăm) | 6,9 (4,1 đến 9,5) | 2,1 (-3,2 đến 8,0) |
| AUC của mô hình | 0,761 (0,741 đến 0,776) | 0,755 (0,709 đến 0,794) |
<!-- gia-lap:ket-thuc -->

Khoảng trong ngoặc là khoảng tin cậy 95%, lấy mẫu lại theo vùng đô thị, coi trọng số là cố định.

- **Theo luật: hơn xếp theo tuổi.** Cận dưới của phần hơn vẫn trên 0. Nhưng số ca hiệu dụng chỉ vừa qua mốc 100: 814 ca thật co lại còn
  104, vì có người phải nhân trọng số tới 86 lần. Khoảng tin cậy rộng là vì vậy.
- **So với đếm yếu tố nguy cơ thì chưa thấy hơn.** Phần hơn còn khoảng 2 điểm và khoảng tin cậy chứa số 0. Ở một nơi như vậy, bảng tính đếm
  yếu tố nguy cơ có thể tốt ngang mô hình.
- **Hai giả định.** Mỗi yếu tố dẫn tới đột quỵ ở người Việt cũng mạnh như ở người Mỹ; và người đi làm có tỉ lệ bệnh như cả dân cùng tuổi, vì
  chưa có số riêng. Phép này không kiểm được cả hai, cũng không cho biết con số phần trăm có đúng với người Việt hay không. Ô "Đúng với người
  Việt Nam" vẫn là chưa đo.

Tỉ lệ ở Việt Nam lấy từ khảo sát STEPS của Bộ Y tế và Tổ chức Y tế Thế giới, qua sáu bài báo có bình duyệt:

| Yếu tố | Nguồn |
|---|---|
| Huyết áp cao, đái tháo đường, BMI từ 25, mỡ máu cao, theo giới và theo tuổi (25 đến 64 tuổi, 2021) | [Vu 2022](https://doi.org/10.3389/fpubh.2022.1045202) |
| Mắc cả huyết áp cao và đái tháo đường (2021) | [Vu 2023](https://doi.org/10.1186/s12889-023-17383-z) |
| Đang hút thuốc: nam 48,0%, nữ 1,0% (2021) | [Van Hoang 2026](https://doi.org/10.1186/s13104-026-07909-0) |
| Đã bỏ thuốc: nam 10,7%, nữ 1,2% (2020) | [PGATS 2023](https://doi.org/10.31557/APJCP.2023.24.5.1701) |
| BMI từ 23: 38,68% (2021) | [Int J Public Health 2026](https://doi.org/10.3389/ijph.2026.1609281) |
| BMI từ 30: 1,7% (2015) | [Lancet Reg Health West Pac 2023](https://doi.org/10.1016/j.lanwpc.2023.100859) |

Bài đầu không in phần của mỗi giới và mỗi nhóm tuổi, nên suy ngược từ tỉ lệ chung: nam 49,5%; bốn nhóm tuổi lần lượt 29,0%, 27,7%, 24,1%,
19,3%. Các phần này dựng lại đúng bốn tỉ lệ chung mà bài in ra (lệch dưới 0,02 điểm phần trăm).

### 8.5. Nhìn về sau: người chưa đột quỵ, theo dõi tới 20 năm

Mô hình học từ người đã từng đột quỵ. Với người chưa đột quỵ thì sao? CDC nối từng người dự NHANES từ 1999 đến 2014 với
[giấy chứng tử](https://www.cdc.gov/nchs/data-linkage/mortality-public.htm), theo tới hết năm 2019. `mortality.py` lấy người từ 20 tuổi chưa
từng đột quỵ, chấm bằng đúng mô hình đang dùng, rồi xem về sau ai chết vì đột quỵ.

**Kế hoạch viết trước khi chạy** (nguyên văn ở đầu `src/stroke_advisor/mortality.py`). Phép thử chính so người cùng đợt khảo sát, cùng giới,
cùng tuổi, nên phần hơn không thể là do tuổi: mỗi nhóm như vậy chia đôi theo con số của phần mềm, rồi so nửa trên với nửa dưới. Phép thử thứ
hai dùng đúng luật của mục 8.2: mời 10% mỗi đợt, đếm người về sau chết nằm trong phần được mời.

<!-- ve-sau:bat-dau -->
| Nhóm | Ca | Cùng đợt, giới, tuổi: nửa trên gấp mấy lần nửa dưới | Có trọng số khảo sát | Bỏ hai năm đầu | Gặp khi mời 10%: mô hình, đếm, tuổi | So với xếp theo tuổi (điểm phần trăm) | Theo luật |
|---|---:|---:|---:|---:|---:|---:|---|
| Mọi người từ 20 tuổi: 41.306 người | 390 chết vì đột quỵ | 1,74 (1,44 đến 2,11) | 1,60 (1,27 đến 2,08) | 1,68 (1,39 đến 2,03) | 131, 153, 169 | -9,7 (-15,3 đến -4,1) | kém |
| Mọi người từ 20 tuổi: 41.306 người | 2.287 chết vì tim hoặc đột quỵ | 1,94 (1,77 đến 2,12) | 2,21 (1,94 đến 2,49) | 1,93 (1,75 đến 2,13) | 928, 907, 1.071 | -6,3 (-8,7 đến -3,8) | kém |
| Từ 20 đến 64 tuổi: 31.575 người | 94 chết vì đột quỵ | 1,90 (1,31 đến 2,85) | 1,54 (0,94 đến 2,96) | 1,74 (1,18 đến 2,66) | 38, 36, 34 | 4,3 (-6,8 đến 15,1) | quá ít ca |
| Từ 20 đến 64 tuổi: 31.575 người | 553 chết vì tim hoặc đột quỵ | 2,90 (2,42 đến 3,51) | 3,36 (2,59 đến 4,47) | 2,69 (2,24 đến 3,27) | 247, 245, 182 | 11,8 (6,7 đến 16,8) | hơn |
| Người đang đi làm: 23.172 người | 64 chết vì đột quỵ | 1,20 (0,74 đến 1,94) | 0,93 (0,55 đến 2,03) | 1,14 (0,68 đến 1,86) | 24, 27, 31 | -10,9 (-23,6 đến 2,4) | quá ít ca |
| Người đang đi làm: 23.172 người | 398 chết vì tim hoặc đột quỵ | 2,07 (1,63 đến 2,57) | 2,18 (1,63 đến 3,01) | 2,09 (1,63 đến 2,62) | 181, 185, 186 | -1,3 (-6,8 đến 4,3) | chưa rõ |
| 30 đến 74 tuổi, chưa có bệnh tim mạch: 24.220 người | 135 chết vì đột quỵ | 2,10 (1,47 đến 3,09) | 1,66 (1,10 đến 2,89) | 2,03 (1,43 đến 3,05) | 46, 49, 51 | -3,7 (-13,5 đến 6,2) | chưa rõ |
| 30 đến 74 tuổi, chưa có bệnh tim mạch: 24.220 người | 656 chết vì tim hoặc đột quỵ | 2,45 (2,11 đến 2,91) | 2,53 (2,09 đến 3,15) | 2,39 (2,04 đến 2,84) | 210, 212, 209 | 0,2 (-4,4 đến 4,7) | chưa rõ |
<!-- ve-sau:ket-thuc -->

"Đếm" là đếm yếu tố nguy cơ. Khoảng trong ngoặc là khoảng tin cậy 95%; ba cột tỉ số lấy mẫu lại theo cụm khảo sát.

<!-- doc-ve-sau:bat-dau -->
- **Có nhìn trước được.** Cùng tuổi, cùng giới, nửa xếp cao về sau chết vì đột quỵ gấp 1,74 (1,44 đến 2,11) lần nửa xếp thấp. Tính theo trọng số khảo sát, hay bỏ hai năm đầu để loại người đã bệnh nặng sẵn, đều cho kết quả cùng chiều.
- **Chọn trong mọi lứa tuổi thì phần mềm kém cả hai cách xếp kia.** Mời 10%: phần mềm gặp 131, đếm yếu tố nguy cơ 153, xếp theo tuổi 169 trên 390 ca. 296 ca là người từ 65 tuổi lúc khảo sát, 196 ca từ 75 tuổi. Mô hình học từ người còn sống sau đột quỵ nên coi nhẹ tuổi hơn. Danh sách có cả người trẻ lẫn nhiều người từ 75 tuổi thì nên tính thêm tuổi: mục 8.6.
- **Trong tuổi lao động.** Ca chết vì đột quỵ chưa đủ 100 để kết luận (20 đến 64 tuổi: 94 ca; đang đi làm: 64 ca). Gộp cả chết vì tim thì ở người 20 đến 64 tuổi phần mềm hơn xếp theo tuổi, ngang đếm yếu tố nguy cơ.
- **Riêng người đang đi làm.** Tỉ số của đột quỵ chưa rõ: 1,20 (0,74 đến 1,94). Gộp cả tim thì cùng tuổi vẫn gấp 2,07 (1,63 đến 2,57) lần, nhưng mời 10% thì ngang cả hai cách xếp kia; nhóm này có cả người trên 65 tuổi còn đi làm.
- **Tính lại bằng cách khác** (thêm sau khi đã xem kết quả): hồi quy Cox chỉ so người cùng đợt, giới, tuổi cho 1,81 (1,48 đến 2,22) lần. Mỗi khi mức chênh của con số gấp đôi, nguy cơ chết vì đột quỵ gấp 1,47 (1,33 đến 1,63) lần.
<!-- doc-ve-sau:ket-thuc -->

**So với thang Framingham 2008** ([D'Agostino 2008](https://doi.org/10.1161/CIRCULATIONAHA.107.699579), bản dùng BMI, hệ số lấy ở
[trang của Framingham Heart Study](https://www.framinghamheartstudy.org/fhs-risk-functions/cardiovascular-disease-10-year-risk/)). Thang này cần số đo
huyết áp, phần mềm thì không. So trong đúng nhóm mà thang ấy được lập, 30 đến 74 tuổi, chưa có bệnh tim mạch:

<!-- thang-framingham:bat-dau -->
| Ca | Phần mềm này: AUC; gặp khi mời 10% | Đếm yếu tố nguy cơ: AUC; gặp khi mời 10% | Xếp theo tuổi: AUC; gặp khi mời 10% | Thang Framingham: AUC; gặp khi mời 10% | Phần mềm hơn thang Framingham (điểm phần trăm) |
|---|---:|---:|---:|---:|---:|
| 135 chết vì đột quỵ | 0,797; 46 | 0,784; 49 | 0,793; 51 | 0,813; 54 | -5,9 (-15,4 đến 3,7) |
| 656 chết vì tim hoặc đột quỵ | 0,784; 210 | 0,774; 212 | 0,758; 209 | 0,796; 236 | -4,0 (-8,1 đến 0,2) |
<!-- thang-framingham:ket-thuc -->

Thang Framingham gặp nhiều hơn phần mềm một chút; khoảng tin cậy còn chứa số 0 nên chưa rõ là hơn thật. Nơi nào đo được huyết áp cho mọi người thì thang
này ít nhất cũng tốt ngang. Phần mềm hợp với lúc chỉ có bệnh sử. Thang của WHO cho Đông Nam Á chưa thử.

**Phép này không nói được gì.** Chỉ đếm người chết vì đột quỵ, không đếm người đột quỵ mà qua khỏi. Đây là người Hoa Kỳ. Mời ai trước có làm bớt đột
quỵ hay không thì vẫn chưa đo. Tệp công khai đã được CDC thay ngày hoặc nguyên nhân tử vong ở một ít hồ sơ để không nhận ra được người. NHANES ghi
chung mọi người từ 80 tuổi (trước 2007 là 85) một con số. Năm số đo không khí để trống; ba đợt đầu không hỏi trầm cảm nên ghi "không"; trước 2007 câu
vận động hỏi 30 ngày qua, giống BRFSS hơn.

Tệp chứng tử đọc từ bản sao của khoá học [EpiMethods](https://github.com/ehsanx/EpiMethods) (Đại học British Columbia), ghim đúng một lần chụp. Cỡ của cả
tám tệp khớp với [danh mục của CDC](https://ftp.cdc.gov/pub/health_statistics/NCHs/datalinkage/linked_mortality/). CDC chỉ cho dùng dữ liệu này để thống
kê, không được tìm cách nhận ra ai.

### 8.6. Còn hơn được nữa không

Phần mềm chỉ được nghe người ta trả lời, không đo gì trên người họ, nên có một cái trần. `ceiling.py` tìm cái trần ấy: dạy một mô hình khác bằng **chính những người
về sau chết vì tim hoặc đột quỵ** của mục 8.5, cùng đúng những câu hỏi đó, rồi đếm xem nó gặp hơn phần mềm bao nhiêu. Mô hình ấy là hồi quy
Poisson, học từ bảy đợt khảo sát rồi xếp hạng đợt còn lại, lần lượt cả tám đợt, nên không ai được xếp bởi mô hình đã thấy họ.

![Người 20 đến 64 tuổi, mời 10%: cứ 100 người về sau chết vì tim hoặc đột quỵ thì gặp được mấy người, theo năm cách xếp](../reports/figures/28_ceiling.svg)

<!-- tran:bat-dau -->
| Nhóm, mức mời | Xếp theo tuổi | Đếm yếu tố nguy cơ | Phần mềm này | Phần mềm, cộng thêm tuổi | Học thẳng từ kết cục | Thêm một lần đo huyết áp | Học thẳng hơn phần mềm (điểm phần trăm) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Từ 20 đến 64 tuổi, 553 ca, mời 5% | 105 | 153 | 149 | 147 | 173 | 176 | 4,3 (0,9 đến 7,8) |
| Từ 20 đến 64 tuổi, 553 ca, mời 10% | 182 | 245 | 247 | 243 | 264 | 278 | 3,1 (-0,8 đến 6,9) |
| Từ 20 đến 64 tuổi, 553 ca, mời 20% | 303 | 333 | 365 | 367 | 375 | 381 | 1,8 (-1,2 đến 4,8) |
| Từ 20 đến 64 tuổi, 553 ca, mời 30% | 380 | 416 | 434 | 436 | 444 | 446 | 1,8 (-0,8 đến 4,4) |
| Người đang đi làm, 398 ca, mời 10% | 186 | 185 | 181 | 202 | 208 | 208 | 6,8 (2,0 đến 11,5) |
| Mọi người từ 20 tuổi, 2.287 ca, mời 10% | 1.071 | 907 | 928 | 1.090 | 1.103 | 1.107 | 7,7 (5,5 đến 9,8) |
| Chỉ người từ 65 tuổi, 1.734 ca, mời 10% | 277 | 297 | 318 | 351 | 334 | 330 | 0,9 (-0,9 đến 2,8) |
<!-- tran:ket-thuc -->

<!-- doc-tran:bat-dau -->
- **Trong tuổi lao động, phần mềm gần sát trần.** Mời 10%: học thẳng từ kết cục gặp 264, phần mềm gặp 247 trên 553 ca, hơn 3,1 (-0,8 đến 6,9) điểm, chưa rõ là hơn. Dạy bằng cây quyết định thì gặp 260. Vẫn còn chỗ để tốt lên: mời 5% thì hơn 4,3 (0,9 đến 7,8) điểm.
- **Đo huyết áp một lần thì thêm được ít.** Gặp 278, hơn trần của câu hỏi 2,5 (0,0 đến 5,0) điểm.
- **Có nhiều người trên 65 tuổi thì chưa sát.** Mọi lứa tuổi: học thẳng gặp 1.103, phần mềm gặp 928 trên 2.287 ca. Người đang đi làm, có cả người trên 65 tuổi: 208 và 181. Chỗ thiếu là tuổi: giữ nguyên con số của phần mềm, chỉ học thêm phần cộng cho tuổi, thì gặp 1.090 và 202.
- **Cộng thêm tuổi có cái giá của nó, nên không sửa mô hình.** Chấm lại trên BRFSS 2025, mời 10%: cứ 100 người từng đột quỵ thì ở người đang đi làm gặp 42 thay vì 45; ở mọi người từ 18 tuổi gặp 31 thay vì 41. Một bên là người còn sống sau đột quỵ, một bên là người về sau chết; muốn đổi thì phải dạy lại và đo lại mọi phép thử.
- **Danh sách lẫn cả người dưới 60 lẫn người từ 75 tuổi thì có nút "Xếp lại, tính thêm tuổi".** Luật chốt trước khi đếm: tính riêng ca chết vì đột quỵ, mời 10%, cộng thêm tuổi phải rõ là hơn phần mềm và không kém xếp theo tuổi. Trên 390 ca: cộng thêm tuổi 170, xếp theo tuổi 169, đếm yếu tố nguy cơ 153, phần mềm 131. Hơn phần mềm 10,0 (5,1 đến 14,8) điểm; so với xếp theo tuổi 0,3 (-2,7 đến 3,3) điểm. Chết vì tim hoặc đột quỵ, 2.287 ca: cộng thêm tuổi 1.090, xếp theo tuổi 1.071, đếm yếu tố nguy cơ 907, phần mềm 928. Con số của từng người giữ nguyên, chỉ thứ tự mời đổi, và chỉ khi nhân viên bấm nút.
- **Danh sách chỉ gồm người từ 65 tuổi thì phần mềm không kém hai cách kia.** Mời 10%: gặp 318, đếm yếu tố nguy cơ 297, xếp theo tuổi 277; cộng thêm tuổi thì 351.
<!-- doc-tran:ket-thuc -->

Kế hoạch viết trước khi chạy, nguyên văn ở đầu `src/stroke_advisor/ceiling.py`; phép so chính là người 20 đến 64 tuổi, mời 10%. Luật cho danh sách lẫn nhiều
lứa tuổi viết sau, khi đã biết tuổi là chỗ thiếu nhưng chưa đếm riêng ca chết vì đột quỵ của cách xếp ấy. Các mức mời khác, lần đo
huyết áp, cây quyết định, nhóm từ 65 tuổi và phép chấm lại trên BRFSS 2025 được thêm sau khi đã xem kết quả.

### 8.7. Lấy bước tuổi của người Việt Nam: đã thử

Chỗ thiếu ở mục 8.6 là tuổi. Thử lấy phần ấy từ người Việt Nam: [Yamanashi 2016](https://doi.org/10.1371/journal.pone.0160665) đếm ca đột quỵ lần đầu ở Nha Trang,
mỗi năm 41 ca trên 100.000 người ở tuổi 35 đến 44, 354 ca ở tuổi 55 đến 64, 1.051 ca ở tuổi 75 đến 84. Người cùng tuổi thì vẫn so bằng con số của phần mềm; người khác tuổi thì
so theo các số ca này. Mức phải đạt được chốt trước khi tính (`try_nha_trang` trong `ceiling.py`).

<!-- nha-trang:bat-dau -->
| Mời 10% | Ca | Phần mềm này | Bước tuổi của Nha Trang | Xếp theo tuổi | Hơn phần mềm (điểm phần trăm) | Hơn xếp theo tuổi (điểm phần trăm) |
|---|---:|---:|---:|---:|---:|---:|
| **Phép so chính.** Mọi người từ 20 tuổi, chết vì đột quỵ | 390 | 131 | 137 | 169 | 1,5 (-0,3 đến 3,3) | -8,2 (-13,6 đến -2,7) |
| Mọi người từ 20 tuổi, chết vì tim hoặc đột quỵ | 2.287 | 928 | 976 | 1.071 | 2,1 (1,2 đến 3,0) | -4,2 (-6,5 đến -1,8) |
| Từ 20 đến 64 tuổi, chết vì tim hoặc đột quỵ | 553 | 247 | 243 | 182 | -0,7 (-3,4 đến 1,9) | 11,0 (6,6 đến 15,4) |
| BRFSS 2025, đang đi làm, từng đột quỵ | 1.224 | 556 | 535 | 361 | -1,7 (-3,3 đến -0,2) | 14,2 (11,3 đến 17,0) |

**Không qua, nên không dùng.** Ở phép so chính, bước tuổi của Nha Trang chưa rõ là hơn phần mềm, vẫn kém xếp theo tuổi; người đang đi làm thì mất 1,7 điểm, mức đã hẹn là không mất quá 1.
<!-- nha-trang:ket-thuc -->

Bài ấy đếm người vào một bệnh viện, nên từ 85 tuổi số ca gần như không tăng nữa (1.056), trong khi một nửa số ca chết vì đột quỵ ở mục 8.5 đã từ 75 tuổi lúc khảo sát.
Vì vậy nút "Xếp lại, tính thêm tuổi" của ứng dụng dùng bước tuổi học từ người về sau chết (mục 8.6), không dùng bước tuổi này.

## 9. Yếu tố môi trường đóng góp bao nhiêu

Ba câu hỏi, ba câu trả lời đo được:

1. **Thêm biến môi trường có xếp hạng tốt hơn không? Không.** Cùng thuật toán (LightGBM tham số mặc định, không
   ràng buộc đơn điệu, không phải mô hình triển khai), cùng fold, chỉ khác có hay không có 5 biến môi trường
   (`reports/tables/sensitivity_feature_sets.csv`):
   - Kiểm định chéo theo vùng: có biến môi trường thì AUC-PR **kém hơn** 0,0012 tính trung bình, và kém hơn ở 4
     trên 5 fold (0,1558 so với 0,1570).
   - Năm 2025: chênh +0,0002 (khoảng tin cậy 95% theo vùng từ −0,0025 đến +0,0028), tức không phân biệt được với 0.

   Không có số đo nào cho thấy biến môi trường giúp xếp hạng. Lý do hợp lý: mọi người trong một vùng nhận cùng một
   giá trị, nên biến môi trường không phân biệt được hai người sống cạnh nhau.
2. **Mối liên hệ có đứng vững sau khi hiệu chỉnh không? Có, với PM2.5.** Hồi quy logistic hiệu chỉnh tuổi, giới,
   BMI, mọi bệnh nền, lối sống, năm khảo sát, học vấn, chủng tộc và nhà ở, sai số chuẩn theo cụm vùng: mỗi
   khoảng tứ phân vị PM2.5 (1,3 µg/m³) ứng với OR 1,042 (1,015 đến 1,070), và tái lập trên năm 2025 với OR 1,070
   (1,024 đến 1,117). Ozone, NO2 và ngày không khí xấu có khoảng tin cậy chứa 1 khi xét từng biến một.
   **NO2 đi ngược chiều ràng buộc của mô hình:** ước lượng điểm của OR dưới 1 ở cả bốn cách dựng mô hình (từng
   biến: 0,973; thêm kinh tế xã hội: 0,956, khoảng tin cậy 0,911 đến 1,002; năm 2025: 0,963, 0,901 đến 1,031), và
   khi đưa PM2.5, NO2, ozone, nhiệt độ vào cùng lúc thì OR của NO2 là 0,909 (0,869 đến 0,952), khoảng tin cậy nằm
   hẳn dưới 1. Mô hình triển khai vẫn bị ràng buộc để con số không giảm khi NO2 tăng. Ràng buộc đó đến từ y văn
   (`guidelines.py`), không đến từ dữ liệu này.
3. **Mô hình triển khai phản ứng thế nào?** Trên một mẫu 5.000 hồ sơ lấy ngẫu nhiên từ năm 2025 (hạt giống 42,
   `sensitivity.run`), đổi PM2.5 từ phân vị 10 (6,2 µg/m³) lên phân vị 90 (9,0 µg/m³) làm con số trung bình đi
   từ 3,73% lên 4,05% (nhân 1,085). Đổi cả ba biến ô nhiễm cùng lúc: 3,70% lên 4,09% (nhân 1,104).

Kết luận được phép rút ra: giữ biến môi trường trong mô hình là **một lựa chọn thiết kế**, để mô tả bối cảnh,
giải thích và cho người dùng mô phỏng "nếu không khí sạch hơn", không phải một cải thiện đã đo được; trên kiểm
định chéo, bản có môi trường còn kém hơn chút ít. Hướng tác động của ba biến ô nhiễm trong mô hình là hướng do y văn
áp đặt qua ràng buộc đơn điệu; với NO2, dữ liệu này nghiêng về chiều ngược lại. Dữ liệu là cắt ngang và phơi nhiễm
đo ở cấp vùng, nên các OR mô tả mối liên hệ, không chứng minh nhân quả.

## 10. Những biến cố ý không dùng

Mỗi tập biến bị loại vẫn được huấn luyện thử để biết mô hình bỏ lại bao nhiêu điểm. Như ở mục 9, phép thử dùng
LightGBM tham số mặc định trên 19 đặc trưng của tập triển khai làm mốc, không dùng chính mô hình triển khai.
Khoảng tin cậy của cột năm 2025 lấy mẫu lại theo vùng đô thị.

| Thêm vào tập triển khai | Chênh AUC-PR kiểm định chéo (số fold tốt hơn) | Chênh AUC-PR năm 2025 (khoảng tin cậy 95%) | Vì sao không dùng |
|---|---|---|---|
| Hen, viêm khớp, ung thư | +0,0017 (5 trên 5) | −0,0010 (−0,0031 đến +0,0011) | Không có cơ chế trực tiếp; biểu mẫu dài hơn mà không được gì rõ ràng |
| Thuốc huyết áp, thuốc mỡ máu | +0,0015 (4 trên 5) | +0,0037 (+0,0020 đến +0,0051) | Sau đột quỵ gần như ai cũng được kê: biến mang thông tin của chính kết cục |
| Học vấn, chủng tộc, hôn nhân, nhà ở, việc làm | +0,0147 (5 trên 5) | +0,0126 (+0,0085 đến +0,0166) | Chấm một người theo chủng tộc hay hoàn cảnh kinh tế là không công bằng; "không thể làm việc" còn là hậu quả của đột quỵ |
| Sức khỏe tự đánh giá, khó đi lại | +0,0156 (5 trên 5) | +0,0159 (+0,0123 đến +0,0193) | Là hậu quả của đột quỵ, không phải yếu tố có trước |

Hai tập cuối nâng điểm rõ rệt. Chúng vẫn bị loại: biến là hậu quả của đột quỵ thì vô dụng khi sàng lọc người
chưa đột quỵ, còn biến kinh tế xã hội biến điểm nguy cơ thành điểm hoàn cảnh. Mọi con số của mô hình triển khai
trong dự án đều được báo cáo không có các biến đó. Tập hen, viêm khớp, ung thư tốt hơn ở cả 5 fold kiểm định chéo
nhưng kém hơn trên năm 2025; việc loại nó là lựa chọn về độ gọn của biểu mẫu, không phải kết quả đo được.

Việc loại chỉ áp cho những biến *hiển nhiên* là hậu quả. Vì nhãn là tỉ lệ hiện mắc, vài đặc trưng vẫn được giữ cũng
có thể một phần là hậu quả của đột quỵ đã xảy ra: rối loạn trầm cảm, không vận động, uống ít rượu bia, đã bỏ thuốc,
BMI thấp hơn (`01_du_lieu_va_dac_trung.md`, mục 5). Dự án không có cách tách phần "yếu tố có trước" khỏi phần "hậu
quả" của các biến này, nên không có con số nào ở đây đo được phần đó.

### Thử cải thiện thêm (tháng 12/2026): không cách hợp lệ nào hơn được mô hình triển khai

Sau khi bản 2.0 hoàn tất, các hướng cải thiện còn lại được thử lại một lượt. Mọi phép thử chỉ dùng dữ liệu phát
triển, đúng 5 fold theo vùng đô thị của lần huấn luyện; năm 2025 không được chấm lại. Chênh lệch là so cặp trên
cùng các hồ sơ, khoảng tin cậy 95% lấy mẫu lại theo vùng đô thị. Mốc: mô hình triển khai, AUC-PR kiểm định chéo
0,1585 (dòng mã hoá dùng mốc LightGBM cùng tham số nhưng không ràng buộc, 0,1582, để thêm cột cho dễ).

| Hướng thử | Kết quả | Chênh AUC-PR (khoảng tin cậy 95%) |
|---|---|---|
| Thêm dữ liệu: học trên 25%, 50%, 75%, 100% phần huấn luyện | 0,1550 / 0,1568 / 0,1572 / 0,1585 | gấp 4 lần dữ liệu chỉ thêm 0,0035; thêm năm khảo sát cũ không đáng |
| Tinh chỉnh sâu 24 phép thử Optuna (mục 4) | 0,1584 | −0,0001, không nhận |
| Trung bình 5 LightGBM khác hạt giống | 0,1585 | +0,0000 (−0,0003 đến +0,0003) |
| Học chậm hơn (tốc độ học 1/3, gấp 3 số cây) | 0,1583 | −0,0001 (−0,0005 đến +0,0001) |
| Ghép LightGBM với CatBoost | 0,1587 | +0,0002 (−0,0001 đến +0,0006) |
| Ghép LightGBM, CatBoost và FT-Transformer | 0,1594 | +0,0007 (+0,0003 đến +0,0012); tốt nhất trong 5 tổ hợp đã thử, mất giải thích TreeSHAP chính xác |
| Chỉ học trên người 18 đến 64 tuổi (chấm trong 18 đến 64) | 0,1419 so với 0,1430 | −0,0011 (−0,0024 đến +0,0001) |
| Tăng trọng số người 18 đến 64 tuổi ×2 / ×4 (chấm trong 18 đến 64) | 0,1424 / 0,1420 | −0,0005 (−0,0012 đến +0,0001) / −0,0010 (−0,0018 đến −0,0001) |
| Huyết áp ba mức: thêm "ranh giới" (`BPHIGH` = 4, 0,95% hồ sơ) | 0,1584 | +0,0002 (−0,0002 đến +0,0005) |
| Số năm mắc đái tháo đường (tuổi trừ `DIABAGE`) | 0,1585 | +0,0004 (−0,0001 đến +0,0008) |
| Tách hút thuốc mỗi ngày khỏi thỉnh thoảng | 0,1582 | −0,0000 (−0,0004 đến +0,0003) |
| Ba mã hoá trên cùng lúc | 0,1587 | +0,0005 (−0,0001 đến +0,0011) |
| Số ly rượu bia mỗi tuần và uống say (`_DRNKWK`, `_RFBING`) | 0,1593 | +0,0012 (+0,0007 đến +0,0018), tín hiệu ngược y văn, không dùng |

Đọc bảng:

- Mô hình không thiếu dữ liệu và không thiếu tinh chỉnh: đường cong học đã phẳng, còn ghép hay làm chậm mô hình
  không thêm được gì. Giới hạn nằm ở thông tin của 19 đầu vào hợp lệ, không nằm ở cách học.
- Hướng duy nhất nâng điểm rõ là lượng rượu bia, và nó nâng điểm theo chiều sai. Trong dữ liệu phát triển, người
  không uống có tỉ lệ từng đột quỵ cao nhất ở mọi nhóm tuổi: từ 65 tuổi, 8,39% ở người không uống so với 4,67% ở
  người uống 3 đến 7 ly mỗi tuần; người uống say có tỉ lệ thấp hơn người không uống say. Đó là dấu vết của người
  đã bỏ rượu vì bệnh, cùng loại với thuốc huyết áp và sức khỏe tự đánh giá ở bảng trên. Dùng nó, phần mềm sẽ học
  rằng uống rượu làm giảm nguy cơ.
- Số năm mắc đái tháo đường đi đúng chiều y văn (ở tuổi 45 đến 64: 6,4% với người mắc dưới 2 năm, 12,1% với người
  mắc trên 20 năm), nhưng mô hình đã gần như nắm được điều đó qua tuổi và chẩn đoán; phần thêm nằm trong sai số.
- Ghép ba mô hình hơn được 0,0007, khoảng tin cậy không chứa 0, nhưng đó là tổ hợp tốt nhất trong 5 tổ hợp đã
  thử, thấp hơn nhiều so với mức 0,005 của luật chọn, và phải bỏ lời giải thích chính xác cho từng người.

Vì vậy mô hình triển khai không đổi. Các phép thử chạy bằng kịch bản riêng ngoài pipeline (đọc lại tệp XPT gốc
để lấy thêm cột), chưa đóng gói thành lệnh trong `scripts/`.

## 11. Giải thích

- Đóng góp của từng yếu tố tính bằng TreeSHAP can thiệp trong **không gian xác suất**, nên mức nền cộng tổng các
  đóng góp bằng đúng con số hiển thị. Kiểm thử giữ đẳng thức này.
- Các cột mã hoá one-hot được cộng gộp về đặc trưng gốc: người dùng thấy "Hút thuốc", không thấy tên cột.
- Mỗi đóng góp được đối chiếu với khuyến cáo y khoa (`guidelines.py`, nguồn ở `04_tai_lieu_tham_khao.md`) trước
  khi hiển thị. Yếu tố có hướng ngược khuyến cáo không được nêu là lý do.
- LIME và Anchor chạy làm đối chứng trong `reports/explanation_report.md`.
- Đóng góp đo mức độ một hồ sơ **giống người đã từng đột quỵ**, không đo nguyên nhân. Với các đặc trưng có thể một
  phần là hậu quả (rối loạn trầm cảm, không vận động, uống ít rượu bia, đã bỏ thuốc, BMI thấp hơn), một đóng góp đẩy
  con số lên có thể là dấu vết của một lần đột quỵ trước đó. Ví dụ rõ nhất: trong dữ liệu phát triển, người uống
  rượu bia nhiều có tỉ lệ từng đột quỵ 2,43%, thấp hơn người không uống nhiều (3,77%). Mô hình có thể học quan hệ
  đó; khi đóng góp của một yếu tố đi ngược khuyến cáo, ứng dụng không nêu nó làm lý do (gạch đầu dòng thứ ba ở
  trên), nhưng con số tổng vẫn chứa đóng góp ấy.

## 12. Giới hạn

- Nhãn là "đã từng được chẩn đoán đột quỵ" do tự khai, không phải "sẽ đột quỵ trong N năm tới". Mô hình xếp hạng
  mức độ giống với người đã từng đột quỵ; nó dùng để ưu tiên khám tầm soát, không dùng để chẩn đoán. Mục 8.5 thử
  thứ hạng này trên người chưa đột quỵ được theo dõi tới 20 năm: cùng tuổi thì có ích, chọn trong mọi lứa tuổi thì kém
  xếp theo tuổi.
- Dữ liệu là người trưởng thành ở các vùng đô thị Hoa Kỳ. Dùng cho quần thể khác, chẳng hạn Việt Nam, cần kiểm
  định lại. Nồng độ bụi mịn ở nhiều thành phố châu Á nằm ngoài khoảng mô hình đã học; ứng dụng cảnh báo khi đó.
- Môi trường đo ở cấp vùng đô thị, trung bình ba năm trước khảo sát, không phải phơi nhiễm của từng người.
- Con số có thể không tăng theo tuổi ở hồ sơ nhiều bệnh nền nặng (mục 7).
- Precision tại ngưỡng sàng lọc là 9,0%: trong 100 người được mời, khoảng 9 người thật sự từng đột quỵ. Đây là
  công cụ thu hẹp danh sách, không phải công cụ khẳng định.
- Recall 80% là của toàn bộ người trưởng thành. Với lực lượng lao động của một doanh nghiệp, cùng ngưỡng tìm được
  khoảng một nửa số ca (55,2%; 44,3% ở người đang đi làm 18 đến 64 tuổi) và con số hiển thị cao hơn tỉ lệ thật
  khoảng 1,4 lần (mục 6, "Người đang đi làm"); riêng người gốc Á đang đi làm thì khoảng 2,1 lần (mục 8.3).
- Mức xác suất lệch theo nhóm mà mô hình không dùng: ước tính thấp hơn thực tế ở người da đen (quan sát / kỳ vọng
  1,28) và người chưa tốt nghiệp trung học (1,27), cao hơn thực tế ở người châu Á (0,74) (mục 6).
- Mọi thước đo chính tính trên mẫu, không trọng số khảo sát; con số có trọng số ở mục 6.
- Một số đặc trưng được giữ có thể một phần là hậu quả của đột quỵ (mục 10, 11).
- Năm 2025 không hoàn toàn chưa được nhìn thấy: nó được chấm cho mọi ứng viên, được in ra trước lần sửa luật thứ
  hai, và làm mốc hiển thị trong ứng dụng (mục 2).
- Hai vùng đô thị của năm 2025 không ghép được số đo môi trường vì OMB đổi mã vùng năm 2023; 2.123 hồ sơ nhận trung
  vị (`01_du_lieu_va_dac_trung.md`, mục 10). Mã hoá "Không rõ" của vận động và mỡ máu đổi giữa các năm (cùng mục).
- Biến môi trường được giữ vì lựa chọn thiết kế, không vì đo được lợi ích; NO2 bị ràng buộc theo chiều mà dữ liệu
  không ủng hộ (mục 9).

## 13. Chạy lại

| Lệnh | Kết quả |
|---|---|
| `python scripts/00_download_data.py` | Tải BRFSS và EPA AQS về `data/raw/` |
| `python scripts/01_build_dataset.py` | Ghép thành `data/processed/dataset.parquet` |
| `python scripts/02_eda.py` | `reports/eda_report.md` |
| `python scripts/03_imbalance.py` | `reports/imbalance_report.md` |
| `python scripts/04_train.py` | Mô hình, ngưỡng, `reports/model_card.md` |
| `python scripts/05_sensitivity.py` | `reports/sensitivity_report.md` |
| `python scripts/06_explain.py` | `reports/explanation_report.md` |
| `python scripts/07_goal.py` | `models/goal_evidence.json`, `reports/goal_report.md`, các bảng của README |
| `python scripts/08_demo_page.py` | Trang xem thử `docs/index.html` |
| `python scripts/10_real_list.py` | Hình "danh sách phòng nhân sự" của README, vẽ từ câu trả lời của ứng dụng |
| `python scripts/11_nhanes.py` | Phép thử trên NHANES và người gốc Á (mục 8.3): tải 4 MB, khoảng hai phút |
| `python scripts/12_vietnam.py` | Phép giả lập theo bệnh nền và thuốc lá của người Việt (mục 8.4), khoảng một phút |
| `python scripts/13_mortality.py` | Người chưa đột quỵ, theo dõi tới 20 năm, và trần của bộ câu hỏi (mục 8.5, 8.6): tải 15 MB, khoảng một phút |
| `python scripts/run_pipeline.py` | Các bước từ 02 đến 08 theo đúng thứ tự |
| `stroke-advisor verify` | Tính lại các con số đã công bố rồi so với README, báo cáo và trang xem thử (khoảng 10 giây) |
| `stroke-advisor verify --full` | Thêm: huấn luyện lại 5 lượt kiểm định chéo, chọn lại bốn ngưỡng |
| `stroke-advisor validate --rehearse` | Thử luật kết luận của mục 8.2 trên danh sách giả lập |
| `pytest tests -q` | Toàn bộ bộ kiểm thử (hơn 800 bài, có phần cố ý gửi giá trị oái oăm và tệp hỏng) |

`scripts/09_anatomy.py` dựng lại lưới giải phẫu của hình 3D từ tệp gốc của Z-Anatomy. Nó không thuộc phần mô hình và chỉ
cần chạy khi muốn đổi hình.

Kết quả từng mô hình được lưu đệm trong `models/cache/`, nên chạy lại `04_train.py` chỉ huấn luyện phần còn thiếu.
