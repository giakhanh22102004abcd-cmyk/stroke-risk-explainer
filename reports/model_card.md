# Model card - Stroke Risk Explainer 2.0

*Sinh tự động ngày 2026-12-08 bởi `stroke_advisor.training`.*

## Mục đích sử dụng

- **Câu hỏi được trả lời.** Khi số suất khám chuyên sâu có hạn, nên mời ai trước và vì sao?
- **Người dùng.** Phòng y tế hoặc nhân sự của một doanh nghiệp, ngay sau đợt khám sức khỏe định kỳ.
- **Quyết định được hỗ trợ.** Chọn số người vừa đủ suất ở đầu danh sách để mời khám, kèm lý do của từng người cho bác sĩ.
- **Không dùng để làm gì.** Chẩn đoán một người. Dự báo ai sẽ đột quỵ trong những năm tới. Quyết định tuyển dụng, bố trí công việc hay bảo hiểm.
- Mô hình đạt mục tiêu đó tới đâu, theo từng tiêu chí: `reports/goal_report.md`.

## 1. Mô hình và dữ liệu

- Mô hình triển khai: **LightGBM ràng buộc đơn điệu (môi trường)** - mô hình cây có AUC-PR kiểm định chéo cao nhất, đồng thời bị cấm học ngược y văn ở 3 yếu tố; mức chặt hơn (LightGBM ràng buộc đơn điệu) kém 0,0035, mức chặt hơn (LightGBM ràng buộc đơn điệu (tuổi + môi trường)) kém 0,0028 nên vượt dung sai.
- Dữ liệu: CDC SMART BRFSS 2019-2025 (hồ sơ cá nhân) + EPA AQS 2016-2024 (môi trường).
- Phát triển: khảo sát 2019, 2021, 2023 - 647.463 người trưởng thành, 23.729 ca từng đột quỵ (3,7%), 145 vùng đô thị.
- Kiểm định ngoài: khảo sát 2025 - 162.637 người, 6.396 ca (3,9%), 97 vùng đô thị. Huấn luyện, tinh chỉnh, luật chọn mô hình và hai ngưỡng chỉ dùng dữ liệu phát triển. Năm này thì có được dùng: để báo cáo kết quả ở mục 3 và 4; được chấm cho mọi mô hình ứng viên (cột 2025 ở mục 2); và làm mốc hiển thị cho người dùng (phân vị và nguy cơ trung bình, tỉ lệ đột quỵ quan sát của từng nhóm, bảng người cùng giới cùng lứa tuổi). Lần sửa luật chọn thứ hai được làm sau một lần chạy đã in kết quả năm này (xem mục 2).
- 19 đặc trưng: tuổi, giới tính, chỉ số khối cơ thể (bmi), tăng huyết áp, mỡ máu cao, đái tháo đường, từng nhồi máu cơ tim, bệnh mạch vành, bệnh thận mạn, bệnh phổi tắc nghẽn mạn tính, rối loạn trầm cảm, hút thuốc, uống rượu bia nhiều, vận động thể lực, bụi mịn pm2.5, ozone mặt đất, khí no2, ngày không khí xấu, nhiệt độ trung bình năm.
- Mọi con số trong tệp này tính trên mẫu khảo sát, mỗi người trả lời được tính như nhau; không dùng trọng số khảo sát. Con số có trọng số đặt cạnh ở cuối mục 3.

## 2. So sánh mô hình

Kiểm định chéo chia fold theo vùng đô thị (mỗi fold chấm trên các vùng mô hình chưa từng thấy). Cột 2025 được tính cho mọi ứng viên ngay khi huấn luyện và chỉ để đối chiếu; luật chọn mô hình chỉ đọc cột kiểm định chéo.

| Mô hình | Họ | AUC-PR (CV) | ROC-AUC (CV) | Brier (CV) | AUC-PR (2025) | ROC-AUC (2025) |
|---|---|---|---|---|---|---|
| Trung bình logit: LightGBM ràng buộc đơn điệu (môi trường) + FT-Transformer (PyTorch) | ensemble | 0,1594 ± 0,0073 | 0,8154 | 0,03291 | 0,1669 | 0,8107 |
| Stacking 10 mô hình | ensemble | 0,1592 ± 0,0071 | 0,8153 | 0,03292 | 0,1667 | 0,8110 |
| LightGBM ràng buộc đơn điệu (môi trường) **(được chọn)** | tree | 0,1585 ± 0,0075 | 0,8148 | 0,03292 | 0,1654 | 0,8101 |
| CatBoost | tree | 0,1582 ± 0,0076 | 0,8148 | 0,03292 | 0,1649 | 0,8099 |
| LightGBM | tree | 0,1582 ± 0,0073 | 0,8147 | 0,03292 | 0,1654 | 0,8102 |
| FT-Transformer (PyTorch) | deep | 0,1580 ± 0,0075 | 0,8143 | 0,03296 | 0,1666 | 0,8097 |
| XGBoost | tree | 0,1578 ± 0,0066 | 0,8147 | 0,03293 | 0,1655 | 0,8103 |
| LightGBM ràng buộc đơn điệu (tuổi + môi trường) | tree | 0,1557 ± 0,0077 | 0,8144 | 0,03296 | 0,1630 | 0,8095 |
| MLP + embedding (PyTorch) | deep | 0,1555 ± 0,0079 | 0,8106 | 0,03350 | 0,1635 | 0,8080 |
| HistGradientBoosting | tree | 0,1553 ± 0,0065 | 0,8125 | 0,03299 | 0,1639 | 0,8096 |
| LightGBM ràng buộc đơn điệu | tree | 0,1550 ± 0,0078 | 0,8140 | 0,03298 | 0,1615 | 0,8089 |
| Logistic Regression | linear | 0,1487 ± 0,0067 | 0,8099 | 0,03324 | 0,1538 | 0,8041 |

**Bậc thang ràng buộc đơn điệu.** Mô hình cây tốt nhất theo kiểm định chéo là LightGBM ràng buộc đơn điệu (môi trường). Mức ràng buộc chặt nhất còn nằm trong dung sai 0,001 AUC-PR được ưu tiên:

| Mức ràng buộc | Số yếu tố bị cấm học ngược | Kém mô hình cây tốt nhất (AUC-PR) | Trong dung sai |
|---|---|---|---|
| LightGBM ràng buộc đơn điệu | 10 | 0,0035 | Không |
| LightGBM ràng buộc đơn điệu (tuổi + môi trường) | 4 | 0,0028 | Không |
| LightGBM ràng buộc đơn điệu (môi trường) | 3 | 0,0000 | Có |

*Ghi chú về luật chọn:* Luật ban đầu chỉ có một mức ràng buộc (10 yếu tố). Sau khi kiểm định chéo cho thấy mức đó vượt dung sai, mức 'chỉ ràng buộc 3 biến ô nhiễm' được bổ sung - vì bản không ràng buộc có thể học ngược y văn đúng ở nhóm biến môi trường (tín hiệu yếu, đo ở cấp vùng). Khi soi kết quả trên hồ sơ mẫu, bản 3 biến đó cho con số giảm khi tuổi tăng ở hồ sơ có rất nhiều bệnh nền (dữ liệu khảo sát có những người trẻ trả lời 'có' cho mọi câu hỏi), nên mức 'tuổi + 3 biến ô nhiễm' được bổ sung vào giữa. Dung sai 0,001 giữ nguyên qua cả hai lần sửa, và luật chọn chỉ đọc kết quả kiểm định chéo của dữ liệu phát triển. Dù vậy, lần sửa thứ hai được làm sau một lần chạy đầy đủ đã chấm và in kết quả năm 2025 của mô hình đang được chọn, nên không thể nói năm 2025 chưa được nhìn thấy khi sửa luật; mức mới vượt dung sai nên mô hình triển khai không đổi. Nhật ký huấn luyện không cho thấy kết quả năm 2025 nào được in trước lần sửa thứ nhất.

**Tinh chỉnh sâu.** Sau khi chọn, riêng LightGBM ràng buộc đơn điệu (môi trường) được tinh chỉnh thêm 24 phép thử Optuna (khởi động từ bộ tham số tốt nhất vòng đầu, cùng các fold theo vùng). AUC-PR kiểm định chéo 0,1585 -> 0,1584: không cải thiện nên giữ bộ tham số vòng đầu.

**Soi hướng tuổi.** Lấy 123.349 hồ sơ năm 2025 (những hồ sơ mà thêm 10 tuổi vẫn không quá 80), giữ nguyên mọi mục khác và thêm 10 tuổi: **1.416 hồ sơ (1,1%)** có con số giảm, trong đó 1.350 hồ sơ thuộc nhóm Cao; **7 hồ sơ (0,006%)** tụt xuống nhóm thấp hơn. Mức giảm trung vị 0,55 điểm phần trăm, lớn nhất 10,8 điểm phần trăm.

Con số giảm khi tuổi tăng xuất hiện ở hồ sơ có nhiều bệnh nền nặng: trong dữ liệu khảo sát, người trẻ khai rất nhiều bệnh nền có tỉ lệ từng đột quỵ cao hơn người lớn tuổi khai như vậy. Mức ràng buộc theo tuổi đã được thử trong bậc thang ở trên. Hệ quả thực tế: thứ tự giữa những người cùng ở nhóm Cao có thể không theo tuổi; việc ai thuộc nhóm nào gần như không đổi.

Đối chứng mạnh nhất ngoài họ cây là **Trung bình logit: LightGBM ràng buộc đơn điệu (môi trường) + FT-Transformer (PyTorch)**: chênh AUC-PR so với mô hình được chọn 0,0004 (khoảng tin cậy 95%: -0,0002 đến 0,0011), tính trên dự đoán ngoài mẫu gộp của dữ liệu phát triển, lấy mẫu lại từng hồ sơ (không theo vùng). Chưa đạt ngưỡng 0,005 đã ấn định trước, nên độ phức tạp thêm vào không đáng đổi lấy việc mất lời giải thích TreeSHAP chính xác.
Trên năm 2025 (chỉ để đối chiếu, không dùng để quyết định) chênh lệch là 0,0015, khoảng tin cậy 95% lấy mẫu lại theo vùng đô thị 0,0005 đến 0,0027.

## 3. Kết quả kiểm định ngoài (năm 2025)

| Thước đo | Giá trị (KTC 95% lấy mẫu lại từng hồ sơ) | KTC 95% lấy mẫu lại theo vùng đô thị |
|---|---|---|
| AUC-PR | 0,165 (0,159–0,173) - gấp 4,2 lần đoán ngẫu nhiên | 0,157–0,175 |
| ROC-AUC | 0,810 (0,805–0,815) | 0,804–0,816 |
| Brier | 0,0351 (0,0350–0,0353) | 0,0334–0,0372 |
| Recall tại ngưỡng sàng lọc | 80,1% (79,1%–81,1%) | 78,7%–81,6% |

Cột giữa lấy mẫu lại từng hồ sơ (1.000 lần, phân tầng theo nhãn), tức coi mọi người là độc lập. Người cùng vùng đô thị có chung số đo môi trường và giống nhau ở nhiều mặt, nên cột phải lấy mẫu lại cả vùng (97 vùng, 1.000 lần); khoảng này rộng hơn và gần hơn với độ bất định khi đem mô hình sang vùng khác. Cột phải tính từ dự đoán đã lưu đệm (`reports/tables/test_2025_ci_clustered.csv`), ngoài bước huấn luyện.

Tại ngưỡng sàng lọc **3,5%** (chọn trên dữ liệu phát triển để bắt 80% số ca): bắt được **80,1%** số ca (5.125/6.396), cần mời 34,9% số người, precision 9,0%, specificity 66,9%.
Tại ngưỡng nhóm cao **7,8%**: 14,5% số người chứa 50,9% số ca, precision 13,8%.

| Nhóm nguy cơ | Tỉ lệ người | Tỉ lệ đột quỵ quan sát | Phần số ca rơi vào nhóm |
|---|---|---|---|
| Thấp | 65,1% | 1,2% | 19,9% |
| Cần lưu ý | 20,5% | 5,6% | 29,3% |
| Cao | 14,5% | 13,8% | 50,9% |

Ưu tiên theo mô hình: 10% người nguy cơ cao nhất chứa 40,9% số ca (lift 4,1×); 20% chứa 61,5%; 30% chứa 75,3%.

**Người đang đi làm.** Con số ở trên là của toàn bộ người trưởng thành, gồm cả người nghỉ hưu và người không thể làm việc. Ở người đang đi làm (làm công hoặc tự làm chủ: 83.382 người, tỉ lệ từng đột quỵ 1,47%), cùng ngưỡng sàng lọc chỉ tìm được **55,2%** số ca (KTC 95% theo vùng 51,9%–58,8%) khi mời 15,2% số người, precision 5,3%, ROC-AUC 0,794, AUC-PR 0,092. Quan sát/Kỳ vọng là 0,730: con số hiển thị cao hơn tỉ lệ thật khoảng 1,4 lần. Riêng người đang đi làm 18-64 tuổi: tìm được 44,3% số ca, mời 10,3%, quan sát/kỳ vọng 0,697. Tỉ lệ đột quỵ quan sát theo nhóm ở người đang đi làm: Thấp 0,78%, Cần lưu ý 3,39%, Cao 10,11% (theo ngưỡng chung).
Mô hình vẫn xếp hạng tốt hơn hẳn cách xếp theo tuổi: cùng mời 7.616 trong 73.983 người đang đi làm 18-64 tuổi, mô hình tìm được 369 ca, xếp theo tuổi tìm được 162 (trên 833 ca).

**Bộ ngưỡng cho người đang đi làm.** Ứng dụng có bộ ngưỡng thứ hai, chọn theo từng đợt khám (đợt mới mặc định dùng bộ này): mời khám từ 1,39%, nhóm Cao từ 4,05%. Hai ngưỡng chọn theo đúng luật của bộ chung (tìm 80% và 50% số ca) nhưng chỉ trên người đang đi làm của dữ liệu phát triển (dự đoán ngoài fold), không nhìn năm 2025. Trên người đang đi làm năm 2025: tìm được **79,4%** số ca khi mời 37,4% số người, precision 3,1%; tỉ lệ đột quỵ quan sát theo nhóm Thấp 0,48%, Cần lưu ý 1,73%, Cao 5,82%. Con số nguy cơ, phân vị và lời giải thích không đổi; chỉ hai vạch chia nhóm và tỉ lệ quan sát của từng nhóm đổi. Mọi trang của một đợt khám (danh sách, phân tích, phòng khám, báo cáo, tệp xuất) dùng bộ của đợt đó; Chấm nhanh và API mặc định dùng bộ chung.

**Theo chủng tộc** (không phải đặc trưng của mô hình; mã `_RACE` của BRFSS; nhóm dưới 30 ca không ghi). Quan sát/Kỳ vọng năm 2025: Da trắng, không gốc Hispanic 0,97; Da đen, không gốc Hispanic 1,28; Người bản địa Mỹ hoặc Alaska, không gốc Hispanic 1,34; Người châu Á, không gốc Hispanic 0,74; Chủng tộc khác, không gốc Hispanic 1,29; Đa chủng tộc, không gốc Hispanic 1,14; Gốc Hispanic 1,02; Không rõ 1,21. Dưới 1 là mô hình ước tính cao hơn thực tế, trên 1 là thấp hơn.

**Theo học vấn** (không phải đặc trưng của mô hình; mã `_EDUCAG`). ROC-AUC của bốn nhóm có mã từ 0,800 đến 0,816; quan sát/kỳ vọng: Chưa tốt nghiệp trung học 1,27; Tốt nghiệp trung học 1,04; Có học cao đẳng hoặc đại học, chưa tốt nghiệp 1,09; Tốt nghiệp cao đẳng hoặc đại học 0,91; Không rõ 1,08. Khả năng xếp hạng gần như bằng nhau giữa các nhóm, nhưng mức nguy cơ không được hiệu chỉnh theo học vấn. Bảng đầy đủ: `reports/tables/test_2025_by_education.csv`; giải thích ở `docs/02_huan_luyen_va_kiem_dinh.md`, mục 6.

**Trên mẫu và có trọng số khảo sát.** Mọi con số ở trên tính trên mẫu. BRFSS có trọng số (`_MMSAWT`) để suy ra quần thể người trưởng thành của các vùng đô thị; tính lại với trọng số đó:

| Dữ liệu | Cách tính | Tỉ lệ đột quỵ | Quan sát/Kỳ vọng | Recall tại ngưỡng sàng lọc | Phải mời | ROC-AUC | AUC-PR |
|---|---|---|---|---|---|---|---|
| Kiểm định ngoài 2025 | Trên mẫu | 3,93% | 1,020 | 80,1% | 34,9% | 0,810 | 0,165 |
| Kiểm định ngoài 2025 | Có trọng số khảo sát | 3,21% | 1,046 | 77,4% | 26,0% | 0,836 | 0,187 |
| Kiểm định chéo 2019-2023 | Trên mẫu | 3,66% | 0,989 | 80,0% | 33,4% | 0,815 | 0,159 |
| Kiểm định chéo 2019-2023 | Có trọng số khảo sát | 2,91% | 0,988 | 76,2% | 24,7% | 0,842 | 0,166 |

## 4. Hiệu chuẩn xác suất

| | Dự đoán trung bình | Tỉ lệ quan sát | Quan sát/Kỳ vọng | Hệ số góc | ECE |
|---|---|---|---|---|---|
| Kiểm định chéo 2019-2023 | 3,71% | 3,66% | 0,989 | 1,038 | 0,0012 |
| Kiểm định ngoài 2025 | 3,86% | 3,93% | 1,020 | 1,016 | 0,0012 |

Mô hình học trên phân bố thật (không lấy mẫu lại, không trọng số lớp) nên xác suất không cần hiệu chuẩn thêm.

## 5. Giới hạn cần biết

- Nhãn là *đã từng được chẩn đoán đột quỵ* (tự khai), không phải *sẽ đột quỵ trong N năm tới*: mô hình xếp hạng mức độ giống với người đã từng đột quỵ, dùng để ưu tiên khám tầm soát, không dùng để chẩn đoán.
- Dữ liệu là người trưởng thành sống ở các vùng đô thị Hoa Kỳ. Dùng cho quần thể khác (ví dụ Việt Nam) cần kiểm định lại; nồng độ bụi mịn ở nhiều thành phố châu Á nằm ngoài khoảng mô hình đã thấy và ứng dụng sẽ cảnh báo.
- Yếu tố môi trường đo ở cấp vùng đô thị (trung bình 3 năm trước khảo sát), không phải phơi nhiễm cá nhân.
- Mô hình không dùng thu nhập, học vấn, chủng tộc, thuốc đang dùng hay các biến *hiển nhiên* là *hậu quả* của đột quỵ (sức khỏe tự đánh giá, khó đi lại, tình trạng việc làm) - xem phân tích độ nhạy trong `reports/sensitivity_report.md`. Vì nhãn là tỉ lệ hiện mắc, một số đặc trưng được giữ vẫn có thể một phần là hậu quả của đột quỵ đã xảy ra: rối loạn trầm cảm, không vận động, uống ít rượu bia, đã bỏ thuốc, BMI thấp hơn. Lời giải thích nêu các yếu tố này cho biết hồ sơ giống người từng đột quỵ ở điểm nào, không phải nguyên nhân.
- Ô trống của BMI và số đo môi trường được điền bằng trung vị của dữ liệu phát triển bên trong pipeline; mô hình không tự xử lý ô trống. Hai vùng đô thị của năm 2025 (Cleveland và Lakewood-New Brunswick) không ghép được số đo môi trường do OMB đổi mã vùng năm 2023, nên nhận trung vị (xem `docs/01_du_lieu_va_dac_trung.md`, mục 10).
- Mốc hiển thị cho người dùng (phân vị, nguy cơ trung bình, tỉ lệ đột quỵ quan sát của từng nhóm, bảng cùng giới cùng lứa tuổi) lấy từ toàn bộ người trưởng thành năm 2025. Với lực lượng lao động của một doanh nghiệp, tỉ lệ thật thấp hơn; bộ ngưỡng riêng cho người đang đi làm (mục 3) chỉ thay vạch chia nhóm và tỉ lệ quan sát của nhóm, các mốc còn lại vẫn của toàn bộ người trưởng thành.
