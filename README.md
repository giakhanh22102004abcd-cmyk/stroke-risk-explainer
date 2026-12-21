[![Stroke Risk Explainer · Đặng Gia Khánh](docs/images/portfolio-cover.jpg)](https://giakhanh22102004abcd-cmyk.github.io/#du-an-health)

# Stroke Risk Explainer · Giải thích điểm số từ dữ liệu khảo sát

[Portfolio](https://giakhanh22102004abcd-cmyk.github.io/) · [Dự án trên website](https://giakhanh22102004abcd-cmyk.github.io/#du-an-health) · [Nhật ký dự án](https://app.notion.com/p/Stroke-Risk-Explainer-f539a2d45069836bbbc0014ea7b398a5) · [CV PDF](https://giakhanh22102004abcd-cmyk.github.io/assets/Dang-Gia-Khanh-CV.pdf)

**Vì sao hai hồ sơ có cùng tuổi lại được xếp ở hai vị trí khác nhau?** Nhóm dùng LightGBM để xếp hạng hồ sơ theo mức độ tương đồng với những người tự khai từng được bác sĩ cho biết đã bị đột quỵ. TreeSHAP cho biết từng đặc trưng đóng góp thế nào vào điểm số.

**Đặng Gia Khánh** · Trưởng nhóm · Học máy có thể giải thích · Phiên bản 2.0

**[Nguồn dữ liệu và cách kiểm tra số liệu](NGUON.md)** · [CDC SMART BRFSS](https://www.cdc.gov/brfss/smart/smart_data.htm) · [Khảo sát 2025](https://www.cdc.gov/brfss/smart/smart_2025.html)

> **Phạm vi nghiên cứu.** Dữ liệu ghi nhận tiền sử tự khai. Mô hình không dự báo thời điểm đột quỵ trong tương lai. Đây chỉ là mô hình nghiên cứu, không thay thế cho bác sĩ chuyên khoa. Mọi chẩn đoán y khoa phải được thực hiện bởi nhân viên y tế có chuyên môn.

## Kết quả và phạm vi

Trên 162.637 hồ sơ khảo sát tại Hoa Kỳ năm 2025, nhóm đạt ngưỡng điểm 3,5% chiếm **34,9%** số người tham gia và bao gồm **80,1%** những người tự khai từng đột quỵ. Với cùng ngưỡng, độ nhạy ở người đang đi làm giảm còn **55,2%**.

| Chỉ số | Toàn mẫu | Đang đi làm |
| --- | ---: | ---: |
| Số hồ sơ | 162.637 | 83.382 |
| Đạt ngưỡng | 56.803 | 12.715 |
| Tỉ lệ đạt ngưỡng | 34,9% | 15,2% |
| Độ nhạy | **80,1%** | **55,2%** |
| Giá trị dự báo dương | 9,0% | 5,3% |

Nhóm chọn ngưỡng trên dữ liệu phát triển. Hai chỉ số cuối dùng cùng tử số nhưng khác mẫu số.

- **Độ nhạy** cho biết bao nhiêu người có tiền sử tự khai đạt ngưỡng. Toàn mẫu có 5.125/6.396 người, nhóm đang đi làm có 676/1.224 người.
- **Giá trị dự báo dương** cho biết bao nhiêu người đạt ngưỡng có tiền sử tự khai. Toàn mẫu có 5.125/56.803 người, nhóm đang đi làm có 676/12.715 người.

## Cách kiểm chứng

<details>
<summary>Chạy kiểm thử trên dữ liệu mẫu với Python 3.12</summary>

Từ thư mục gốc trong môi trường ảo đã kích hoạt, cài các thư viện cho web và kiểm thử. Ba nhóm dưới đây dùng [dữ liệu mẫu](tests/data/sample.parquet) và [mô hình nhỏ dựng trong phiên kiểm thử](tests/conftest.py). Bạn không cần tải lại bộ dữ liệu CDC hay cung cấp khóa API.

```bash
python -m pip install -e ".[web,dev]"
python -m pytest -q tests/test_schema_and_data.py tests/test_engine_and_explanation.py tests/test_web.py
```

Các ca này kiểm tra dữ liệu đầu vào, điểm mô hình, đóng góp của đặc trưng và giao diện web. Để đối chiếu kết quả trên tập khảo sát 2025, dùng các bảng ở phần dưới.

</details>

1. Mở [bảng theo tình trạng việc làm](reports/tables/test_2025_by_employment.csv), đối chiếu hai hàng `Tất cả người trưởng thành` và `Đang đi làm (1-2)`. Tính số người đạt ngưỡng từ `n × invite_share` và số người có tiền sử trong nhóm đó từ `strokes × recall`.
2. Kiểm tra [ước lượng theo cụm vùng](reports/tables/test_2025_ci_clustered.csv). Trên toàn mẫu, ROC-AUC đạt 0,810 và AUC-PR đạt 0,165. Khoảng tin cậy 95% của độ nhạy khi lấy mẫu lại theo vùng là 78,7–81,6%.
3. Đọc [hồ sơ mô hình](reports/model_card.md) và [quy trình kiểm định](docs/02_huan_luyen_va_kiem_dinh.md). Bảng trên tính mỗi người như nhau. Khi áp dụng [trọng số khảo sát](reports/tables/test_2025_weighted.csv), độ nhạy trên toàn mẫu còn 77,4%.

![Tỉ lệ hồ sơ được chọn và tỉ lệ người tự khai từng đột quỵ trong nhóm được chọn](reports/figures/13_gains.png)

## So sánh ở cùng quy mô danh sách

Nếu chỉ xem 56.803 hồ sơ đầu tiên, có bao nhiêu người trong số 6.396 người có tiền sử tự khai xuất hiện trong danh sách?

| Cách xếp hạng | Có tiền sử | Độ nhạy |
| --- | ---: | ---: |
| Theo tuổi | 4.120 | 64,4% |
| Đếm yếu tố nguy cơ | 4.792 | 74,9% |
| **LightGBM** | **5.125** | **80,1%** |

[Bảng đối chứng](reports/tables/baseline_comparison.csv) còn có kết quả của nhóm 18–64 tuổi. Nhóm này được xác định theo tuổi, còn nhóm đang đi làm ở bảng đầu được xác định theo câu trả lời về việc làm.

## Thiết kế thí nghiệm

- **Dữ liệu phát triển.** Nhóm dùng 647.463 hồ sơ từ các năm 2019, 2021 và 2023. Kiểm định chéo theo 145 vùng đô thị giúp hạn chế việc cùng một số đo môi trường xuất hiện ở cả hai phía của một lần chia.
- **Đánh giá theo thời gian.** Tập 2025 có 97 vùng. Nhóm dùng dữ liệu phát triển để huấn luyện và chọn ngưỡng. Một lượt chạy đã hiển thị điểm 2025 trước lần sửa quy tắc chọn mô hình cuối cùng. Cấu hình được chọn không thay đổi, nhưng kết quả 2025 đã được xem trong quá trình nghiên cứu.
- **Đặc trưng môi trường.** Khi so hai cấu hình LightGBM mặc định, thêm năm biến môi trường làm AUC-PR năm 2025 thay đổi +0,0002. Khoảng tin cậy 95% từ −0,0025 đến +0,0028 chứa 0. [Phân tích độ nhạy](reports/sensitivity_report.md) chưa cho thấy lợi ích xếp hạng rõ ràng từ nhóm biến này.

<details>
<summary>Xem so sánh mô hình, hiệu chuẩn và kết quả theo nhóm</summary>

![So sánh các mô hình bằng kiểm định chéo theo vùng](reports/figures/07_model_comparison.png)

![Hiệu chuẩn xác suất trên năm kiểm định ngoài](reports/figures/10_calibration.png)

![Kết quả theo từng nhóm người trên năm kiểm định ngoài](reports/figures/15_subgroups.png)

</details>

## Giải thích từng hồ sơ bằng TreeSHAP

Biểu đồ phân rã điểm số của một hồ sơ thành các đóng góp của 19 đặc trưng. Dấu và độ dài của từng thanh thể hiện hướng và mức đóng góp vào dự đoán. Thay đổi một giá trị trong giao diện chỉ mô phỏng phản ứng của mô hình. Biểu đồ không xác lập quan hệ nhân quả hay hiệu quả điều trị.

![Giải thích cục bộ cho ba hồ sơ mẫu](reports/figures/21_local_explanation.png)

<details>
<summary>Giao diện mô phỏng và biểu đồ toàn bộ tập dữ liệu</summary>

![Tầm quan trọng toàn cục của 19 yếu tố theo SHAP](reports/figures/19_shap_importance.png)

![Màn hình tổng quan](docs/anh/01_trang_gioi_thieu.png)

![Xếp hạng hồ sơ và hiển thị ngưỡng](docs/anh/02_dot_kham.png)

![Mô phỏng thay đổi một đặc trưng](docs/anh/03_ho_so.png)

![So sánh điểm số và giải thích một hồ sơ](docs/anh/08_bieu_do_ho_so.png)

![Kiểm tra tác động của các trường còn thiếu](docs/anh/09_muc_con_thieu.png)

Xem [quy trình web và API](docs/03_web_va_quy_trinh.md) để tìm hiểu cách nhập dữ liệu, hiển thị tiêu chí, theo dõi và xuất báo cáo. Nên dùng hồ sơ mẫu khi trình diễn.

</details>

## Nguồn và giới hạn dữ liệu

- [CDC SMART BRFSS 2025](https://www.cdc.gov/brfss/smart/smart_2025.html) công bố 169.221 bản ghi gốc. Dự án sử dụng 162.637 hồ sơ sau khi áp dụng [tiêu chí chọn mẫu](docs/01_du_lieu_va_dac_trung.md). Khảo sát qua điện thoại chỉ ghi nhận người còn sống và có thể trả lời.
- [EPA AirData](https://www.epa.gov/outdoor-air-quality-data) cung cấp số đo môi trường theo khu vực. Khi mã địa lý thay đổi, 2.123 hồ sơ ở hai vùng thiếu cả năm số đo và được điền trung vị từ tập phát triển.
- Mẫu khảo sát Hoa Kỳ chưa cho biết hiệu năng trên người lao động Việt Nam. Dự án chưa có kết quả đánh giá lâm sàng tại Việt Nam.

Xem [tài liệu tham khảo](docs/04_tai_lieu_tham_khao.md) và [báo cáo thí nghiệm](reports/).

[README trước khi biên tập](https://github.com/giakhanh22102004abcd-cmyk/stroke-risk-explainer/blob/3ee4736c0221f10983fa7397618dc5d52da14116/README.md)

---

[Đặng Gia Khánh](https://giakhanh22102004abcd-cmyk.github.io/) · [Liên hệ](https://giakhanh22102004abcd-cmyk.github.io/#lien-he) · [GitHub](https://github.com/giakhanh22102004abcd-cmyk)
