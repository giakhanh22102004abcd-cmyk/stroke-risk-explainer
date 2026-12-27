# Stroke Risk Explainer · Nguồn dữ liệu và cách kiểm tra kết quả

[Tổng quan dự án](README.md) · [Báo cáo mục tiêu](reports/goal_report.md) · [Hồ sơ mô hình](reports/model_card.md) · [Portfolio của Đặng Gia Khánh](https://giakhanh22102004abcd-cmyk.github.io/#du-an-health)

**Câu hỏi của dự án** · Khi số suất khám chuyên sâu có hạn, nên mời ai trước và vì sao?

**Đo bằng gì** · Trong khảo sát sức khỏe người trưởng thành tại Hoa Kỳ, mời một phần danh sách theo thứ tự của mô hình thì gặp bao nhiêu người tự khai từng đột quỵ, so với xếp theo tuổi và đếm yếu tố nguy cơ. Trang này cho biết dữ liệu lấy từ đâu và cách tự kiểm tra từng con số.

> Khảo sát ghi nhận **tiền sử tự khai** tại thời điểm phỏng vấn. Khảo sát mà mô hình học không theo dõi ai về sau. Đây chỉ là mô hình nghiên cứu, không thay thế cho bác sĩ chuyên khoa. Mọi chẩn đoán y khoa phải được thực hiện bởi nhân viên y tế có chuyên môn.

## 1. Dữ liệu gốc và số hồ sơ giữ lại

Nhóm dùng [SMART BRFSS của CDC](https://www.cdc.gov/brfss/smart/smart_data.htm), bộ dữ liệu có mã vùng đô thị MMSA. Chọn từng năm để xem tài liệu CDC về trọng số, cấu trúc cột và hướng dẫn so sánh.

| Năm | Hồ sơ gốc | Trả lời hợp lệ |
| --- | ---: | ---: |
| [2019](https://www.cdc.gov/brfss/smart/smart_2019.html) | 210.771 | 210.097 |
| [2021](https://www.cdc.gov/brfss/smart/smart_2021.html) | 227.792 | 227.061 |
| [2023](https://www.cdc.gov/brfss/smart/smart_2023.html) | 229.226 | 228.511 |
| [2025](https://www.cdc.gov/brfss/smart/smart_2025.html) | **169.221** | **168.671** |

Các số đếm lấy từ [nhật ký lọc hồ sơ](reports/tables/dataset_flow.json). Trường `raw` ghi số dòng đọc từ tệp. Trường `stroke_answered` đếm số hồ sơ có câu trả lời hợp lệ về tiền sử đột quỵ. Nhóm tiếp tục lọc các trường bắt buộc để thu được mẫu phân tích.

| Năm | Hồ sơ giữ lại | Có tiền sử tự khai |
| --- | ---: | ---: |
| 2019 | 204.449 | 8.068 |
| 2021 | 220.800 | 7.515 |
| 2023 | 222.214 | 8.146 |
| **2025** | **162.637** | **6.396** |

Hai cột số tương ứng với `core_complete` và `strokes`. Tệp XPT nén do [mã tải dữ liệu](scripts/00_download_data.py) sử dụng có thể tải trực tiếp từ CDC theo từng năm.

[2019 · ZIP](https://www.cdc.gov/brfss/annual_data/2019/files/MMSA2019_XPT.zip) · [2021 · ZIP](https://www.cdc.gov/brfss/annual_data/2021/files/MMSA2021_XPT.zip) · [2023 · ZIP](https://www.cdc.gov/brfss/annual_data/2023/files/MMSA2023_XPT.zip) · [2025 · ZIP](https://www.cdc.gov/brfss/annual_data/2025/files/MMSA2025_XPT.zip)

**Chênh lệch cần lưu ý.** Trang CDC năm 2021 ghi 227.191 hồ sơ, thấp hơn 601 so với 227.792 trong nhật ký dự án. Chưa xác định nguyên nhân. Để đối chiếu đúng phiên bản, cần so mã SHA-256 của tệp XPT nén giữa các lần tải. [Chương trình tải](scripts/00_download_data.py) ghi mã này vào `data/raw/MANIFEST.json` trên máy chạy.

**Khảo sát thứ hai, chỉ để thử lại.** [NHANES của CDC](https://wwwn.cdc.gov/nchs/nhanes/), 2011 đến tháng 3/2020, 44 bảng. Mô hình không học từ đây. Kho lưu trữ đọc [bản sao của Trường Y Harvard](https://github.com/ccb-hms/nhanes-data), ghim đúng một lần chụp và kiểm bằng SHA-256 trong [`nhanes.py`](src/stroke_advisor/nhanes.py). Kết quả: [mục 8.3](docs/02_huan_luyen_va_kiem_dinh.md#83-thử-trên-khảo-sát-khác-và-riêng-người-gốc-á).

**Theo dõi về sau, chỉ để thử lại.** NHANES 1999 đến 2014 nối với [giấy chứng tử công khai của CDC](https://www.cdc.gov/nchs/data-linkage/mortality-public.htm), theo tới hết năm 2019. Mô hình không học từ đây. Mã tải và kiểm SHA-256 nằm trong [`mortality.py`](src/stroke_advisor/mortality.py). CDC chỉ cho dùng để thống kê, không được tìm cách nhận ra ai. Kết quả: [mục 8.5](docs/02_huan_luyen_va_kiem_dinh.md#85-nhìn-về-sau-người-chưa-đột-quỵ-theo-dõi-tới-20-năm).

## 2. Nhãn và 19 đặc trưng

**Nhãn đích** là `CVDSTRK3`, câu trả lời về việc người tham gia đã từng được nhân viên y tế cho biết bị đột quỵ. Dự án mã hóa 1 là có, 2 là không và loại các câu trả lời 7, 9 hoặc trống. Trường này nằm ở cột 46 của [bố cục tệp MMSA 2025](https://www.cdc.gov/brfss/annual_data/2025/pdf/MMSA_VarLayout_25-508.pdf).

| Nhóm đầu vào | Số đặc trưng |
| --- | ---: |
| Thông tin cơ bản | 3 |
| Sức khỏe | 8 |
| Lối sống | 3 |
| Môi trường | 5 |
| **Tổng** | **19** |

<details>
<summary>Tra cứu tên biến và cách mã hóa</summary>

| Trường CDC | Ý nghĩa |
| --- | --- |
| `_AGE80` | Tuổi, gộp người từ 80 tuổi trở lên |
| `_SEX` | Giới tính |
| `_BMI5` | BMI bằng giá trị nguồn chia 100 |
| `BPHIGH*` | Tăng huyết áp |
| `TOLDHI*` | Cholesterol cao |
| `DIABETE4` | Đái tháo đường |
| `CVDINFR4` | Nhồi máu cơ tim |
| `CVDCRHD4` | Bệnh mạch vành hoặc đau thắt ngực |
| `CHCKDNY2` | Bệnh thận |
| `CHCCOPD*` | Bệnh phổi tắc nghẽn mạn tính |
| `ADDEPEV3` | Trầm cảm |
| `_SMOKER3` | Hút thuốc |
| `_RFDRHV*` | Uống nhiều rượu bia |
| `EXERANY2` | Vận động ngoài công việc trong 30 ngày qua |

| Mã EPA | Ý nghĩa |
| --- | --- |
| `88101` | Bụi mịn PM2.5 |
| `44201` | Ozone |
| `42602` | NO₂ |
| AQI theo vùng | Tỉ lệ ngày AQI trên 100 |
| `62101` | Nhiệt độ |

</details>

Dấu `*` chỉ phần tên trường thay đổi theo năm. Xem [bảng mã của dự án](reports/tables/codebook.json) và `_YEAR_VARIABLES` trong [mã xử lý](src/stroke_advisor/sources.py). Ví dụ, trường uống nhiều rượu bia là `_RFDRHV7` năm 2019 và 2021, `_RFDRHV8` năm 2023 và `_RFDRHV9` năm 2025.

Nhóm loại hồ sơ thiếu nhãn, tuổi, giới tính hoặc một trong bảy biến sức khỏe bắt buộc. Cholesterol cao được phép nhận giá trị chưa rõ. [Bước tiền xử lý](src/stroke_advisor/preprocessing.py) điền giá trị số còn thiếu bằng trung vị học từ phần huấn luyện. `EMPLOY1` dùng để phân tích nhóm đi làm, `_MMSAWT` dùng để tính kết quả có trọng số. Cả hai đều nằm ngoài 19 đặc trưng.

### Ghép dữ liệu môi trường

[EPA AirData](https://aqs.epa.gov/aqsweb/airdata/download_files.html) cung cấp hai nhóm tệp năm 2016–2024, gồm `annual_conc_by_monitor` theo trạm và `annual_aqi_by_cbsa` theo vùng. Nhóm quy mã MMSA về CBSA và ghép trung bình ba năm trước năm khảo sát. Ví dụ, hồ sơ 2025 dùng số đo 2022–2024.

Số đo theo vùng không phản ánh chính xác mức tiếp xúc của từng cá nhân. Năm 2025 có 2.123 hồ sơ ở hai vùng không ghép được cả năm số đo do thay đổi mã địa lý. Xem [quy tắc ghép và xử lý thiếu dữ liệu](docs/01_du_lieu_va_dac_trung.md), mục 3 và 10.

## 3. Phát triển và kiểm định mô hình

- **Phát triển** · Cộng ba năm 2019, 2021 và 2023 được 647.463 hồ sơ, trong đó 23.729 người tự khai từng đột quỵ. Nhóm kiểm định chéo theo vùng địa lý, chọn LightGBM có ràng buộc đơn điệu trên một số biến môi trường và đặt ngưỡng trên dữ liệu phát triển.
- **Đánh giá theo thời gian** · Năm 2025 còn 162.637 hồ sơ sau lọc. Kết quả của năm này đã hiển thị trước lần sửa quy tắc chọn mô hình cuối cùng. Lần sửa đó giữ nguyên cấu hình được chọn. Xem [nhật ký quyết định](docs/02_huan_luyen_va_kiem_dinh.md), mục 2 và 4.

## 4. Kiểm tra các tỉ lệ trong portfolio

Ở ngưỡng điểm **3,5%** của nghiên cứu, bảng sau tính mỗi người như nhau. Đây là ngưỡng thực nghiệm của mô hình, không phải chỉ định y tế.

| Chỉ số | Toàn mẫu | Đang đi làm |
| --- | ---: | ---: |
| Tổng số hồ sơ | 162.637 | 83.382 |
| Có tiền sử tự khai | 6.396 | 1.224 |
| Đạt ngưỡng | 56.803 | 12.715 |
| Đạt ngưỡng và có tiền sử | 5.125 | 676 |
| Tỉ lệ đạt ngưỡng | 34,9% | 15,2% |
| Độ nhạy | **80,1%** | **55,2%** |
| Giá trị dự báo dương | 9,0% | 5,3% |

Hai chỉ số cuối dùng cùng tử số nhưng khác mẫu số. Trên toàn mẫu, 5.125/6.396 người có tiền sử đạt ngưỡng, trong khi 5.125/56.803 người đạt ngưỡng có tiền sử. Ở nhóm đang đi làm, hai tỉ lệ tương ứng là 676/1.224 và 676/12.715.

Đối chiếu hai hàng `Tất cả người trưởng thành` và `Đang đi làm (1-2)` trong [kết quả theo việc làm](reports/tables/test_2025_by_employment.csv). Nhóm thứ hai gồm người làm công và tự làm chủ. Đoạn Python dưới đây chỉ đọc CSV tổng hợp, chạy từ thư mục gốc và không cần cài thêm thư viện.

```python
import csv
from pathlib import Path

path = Path("reports/tables/test_2025_by_employment.csv")
with path.open(encoding="utf-8-sig", newline="") as file:
    rows = {row["group"]: row for row in csv.DictReader(file)}

for group in ("Tất cả người trưởng thành", "Đang đi làm (1-2)"):
    row = rows[group]
    n, prior = int(row["n"]), int(row["strokes"])
    selected = round(n * float(row["invite_share"]))
    found = round(prior * float(row["recall"]))
    print(group, selected, found, f"{selected/n:.1%}", f"{found/prior:.1%}", f"{found/selected:.1%}")
```

Muốn tính lại từ gốc thay vì đọc bảng đã lưu, chạy `stroke-advisor verify`: lệnh này chấm lại toàn bộ hồ sơ năm 2025 bằng mô hình trong repo rồi so với những con số trên và với [bảng theo số suất khám](reports/tables/goal_capacity.csv).

[Bảng đối chứng](reports/tables/baseline_comparison.csv) ghi trực tiếp hai số đếm 56.803 và 5.125 trên toàn mẫu. [Khoảng tin cậy 95% theo vùng](reports/tables/test_2025_ci_clustered.csv) của độ nhạy toàn mẫu là 78,7–81,6%. Khi dùng [trọng số khảo sát](reports/tables/test_2025_weighted.csv), độ nhạy là 77,4%. Mỗi cách tính trả lời một câu hỏi khác nhau về mẫu khảo sát.

## 5. Tài liệu phương pháp và giới hạn diễn giải

- [Bushnell và cộng sự, AHA/ASA 2024](https://pubmed.ncbi.nlm.nih.gov/39429201/) là hướng dẫn về dự phòng đột quỵ lần đầu. Nhóm dùng tài liệu để đối chiếu ngữ cảnh y khoa. Hướng dẫn này không xác nhận ngưỡng 3,5% hay hiệu quả lâm sàng của dự án.
- [Lundberg và cộng sự, 2020](https://pubmed.ncbi.nlm.nih.gov/32607472/) và [tài liệu TreeExplainer](https://shap.readthedocs.io/en/stable/generated/shap.TreeExplainer.html) mô tả cách phân bổ đóng góp của đặc trưng vào đầu ra mô hình cây. Giá trị SHAP không chứng minh quan hệ nhân quả.
- [Phân tích độ nhạy](reports/sensitivity_report.md) cho thấy việc bổ sung năm biến môi trường làm AUC-PR thay đổi +0,0002 trên mẫu 2025. Khoảng tin cậy 95% từ −0,0025 đến +0,0028 chứa 0. Chưa có bằng chứng rõ rằng năm biến này cải thiện khả năng xếp hạng.

Khảo sát cắt ngang chỉ ghi nhận người còn sống và trả lời được phỏng vấn. Một số đặc trưng có thể đã thay đổi sau đột quỵ. Kết quả từ Hoa Kỳ chưa xác lập hiệu năng trên người lao động Việt Nam.

[Bản dữ liệu và báo cáo dùng để đối chiếu tại commit 3ee4736c](https://github.com/giakhanh22102004abcd-cmyk/stroke-risk-explainer/tree/3ee4736c0221f10983fa7397618dc5d52da14116/reports) · [Danh mục tham khảo đầy đủ](docs/04_tai_lieu_tham_khao.md)
