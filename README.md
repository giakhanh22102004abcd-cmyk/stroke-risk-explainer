<div align="center">

# Stroke Risk Explainer

**Ước tính và giải thích nguy cơ đột quỵ bằng học máy, kèm trợ lý AI tiếng Việt**

[Bài viết đầy đủ trên Notion](https://www.notion.so/42dadf769ce0816cb68bf00b5a2d2890) · [Hồ sơ tác giả](https://github.com/giakhanh22102004abcd-cmyk) · Vai trò: **Trưởng nhóm**

| **80%** | **0,833** | **0,229** | **169** |
|:---:|:---:|:---:|:---:|
| Recall ở ngưỡng sàng lọc | ROC-AUC tập kiểm thử | AUC-PR (ngẫu nhiên 0,049) | bài kiểm thử |

</div>

## Tóm tắt

Dự án xây dựng hệ thống hai lớp ước tính và giải thích nguy cơ đột quỵ từ 10 thông tin sức khỏe cơ bản. Lớp mô hình (LightGBM, tinh chỉnh bằng Optuna) ước tính xác suất và giải thích từng dự đoán bằng SHAP; lớp tư vấn (Claude) diễn giải kết quả bằng tiếng Việt và tự gọi lại mô hình để trả lời câu hỏi "nếu thay đổi thì sao". Dữ liệu lệch mạnh (4,87% ca dương tính), nên nhóm chọn AUC-PR làm thước đo chính và xử lý mất cân bằng bằng ngưỡng thay vì lấy mẫu lại.

> **Lưu ý.** Đây là dự án học thuật trên bộ dữ liệu công khai nhỏ. Ứng dụng hỗ trợ hiểu biết, **không phải thiết bị y tế và không thay thế chẩn đoán của bác sĩ**.

## 1. Giới thiệu

**Bài toán.** Từ 10 thông tin sức khỏe (tuổi, giới tính, tăng huyết áp, bệnh tim, hôn nhân, công việc, nơi sống, đường huyết, BMI, hút thuốc), ước tính xác suất đột quỵ và giải thích vì sao. Chỉ 249/5.109 hồ sơ là ca đột quỵ, nên accuracy không dùng được làm thước đo.

**Mục tiêu.**

1. So sánh 5 chiến lược xử lý mất cân bằng bằng số liệu trước khi chọn.
2. Chọn mô hình theo AUC-PR bằng kiểm định chéo, giữ tập kiểm thử làm đánh giá cuối.
3. Giải thích từng dự đoán bằng SHAP, đối chứng bằng LIME và Anchor.
4. Trợ lý LLM chỉ diễn giải, mọi con số truy được về mô hình.

## 2. Phương pháp và kiến trúc

- **Giai đoạn 0 · Dữ liệu:** khám phá, so sánh giữ nguyên phân bố, trọng số lớp, SMOTE, ADASYN, giảm mẫu.
- **Giai đoạn 1 · Mô hình:** 7 mô hình, LightGBM + Optuna (30 phép thử), chọn ngưỡng theo recall mục tiêu.
- **Giai đoạn 2 · Giải thích:** SHAP trong không gian xác suất, LIME, Anchor, đối chiếu khuyến cáo y khoa.
- **Giai đoạn 3 · Trợ lý:** Claude với đúng một công cụ `simulate_risk` chạy cục bộ.
- **Giai đoạn 4 · Ứng dụng:** Streamlit 5 bước, chấm điểm hàng loạt, báo cáo từng hồ sơ.

## 3. Kết quả

| Hạng mục | Kết quả |
|---|---|
| ROC-AUC | 0,833 (0,769–0,885) |
| AUC-PR | 0,229 (0,167–0,344), mức ngẫu nhiên 0,049 |
| Brier | 0,0431; nguy cơ dự đoán TB 4,8% so với thật 4,9% |
| Recall tại ngưỡng 5,6% | 80% (40/50 ca), precision 14% |

## 4. Giới hạn và hướng tiếp theo

**Giới hạn.**

- Dữ liệu Kaggle nhỏ, chưa kiểm định ngoài.
- Tương quan, không phải nhân quả.
- Thiếu huyết áp, cholesterol, rung nhĩ.
- Phần hội thoại mới kiểm thử bằng máy chủ giả lập.

**Hướng tiếp theo.**

1. Kiểm định trên dữ liệu lâm sàng độc lập.
2. Thử SMOTENC cho biến phân loại.
3. Đánh giá trợ lý với API thật và người dùng.

## 5. Tài liệu tham khảo

1. Saito T., Rehmsmeier M. (2015). *The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets.* PLOS ONE.
2. van den Goorbergh R. et al. (2022). *The harm of class imbalance corrections for risk prediction models.* JAMIA.
3. Ke G. et al. (2017). *LightGBM: A Highly Efficient Gradient Boosting Decision Tree.* NeurIPS.
4. Akiba T. et al. (2019). *Optuna: A Next-generation Hyperparameter Optimization Framework.* KDD.
5. Lundberg S. M., Lee S.-I. (2017). *A Unified Approach to Interpreting Model Predictions.* NeurIPS.
6. Ribeiro M. T. et al. (2016). *"Why Should I Trust You?": Explaining the Predictions of Any Classifier.* KDD.
7. Collins G. S. et al. (2024). *TRIPOD+AI statement.* BMJ.

Danh mục đầy đủ 31 nguồn có chú giải: [docs/04_tai_lieu_tham_khao.md](docs/04_tai_lieu_tham_khao.md).

---

## 6. Phụ lục kỹ thuật

Cài đặt, cách dùng, cấu trúc mã nguồn và kiểm thử.

### Tổng quan sản phẩm

**Ước tính và giải thích nguy cơ đột quỵ bằng học máy, kèm trợ lý AI trả lời bằng tiếng Việt.**

Hệ thống hai lớp ước tính và giải thích nguy cơ đột quỵ:

1. **Lớp mô hình** - mô hình cây (LightGBM) ước tính xác suất đột quỵ từ 10 thông tin sức khỏe cơ bản, kèm lời giải thích SHAP cho từng dự đoán.
2. **Lớp tư vấn** - trợ lý AI (Claude) diễn giải kết quả bằng tiếng Việt và tự gọi lại mô hình để trả lời câu hỏi "nếu... thì sao?".

Người dùng tương tác qua một ứng dụng web Streamlit gồm 5 bước: nhập hồ sơ → xem kết quả → hiểu vì sao → thử thay đổi → hỏi trợ lý.

Để dùng hằng ngày cho nhanh, dự án còn có: chế độ **Nhiều hồ sơ** (chấm cả một tệp CSV/Excel), nút **tải báo cáo** cho từng hồ sơ, và công cụ dòng lệnh `stroke-advisor` gom mọi thao tác thành một lệnh - xem mục [Làm việc hằng ngày](#làm-việc-hằng-ngày).

Cho doanh nghiệp còn có một **web riêng** (FastAPI): phòng nhân sự tải danh sách khám sức khỏe định kỳ, phần mềm xếp từng người theo nguy cơ, chia ba nhóm (Cao từ 8,8%, Cần lưu ý từ 5,6%, Thấp) và chỉ ra ai nên được mời khám chuyên sâu trước. Có đăng nhập theo vai trò, lưu các đợt khám, theo dõi ai đã được mời, xuất Excel, nhật ký truy cập, API cho phần mềm nhân sự và Docker. Hướng dẫn dùng và cài đặt: [docs/05_web_doanh_nghiep.md](docs/05_web_doanh_nghiep.md).

> **Lưu ý quan trọng.** Đây là dự án học thuật, huấn luyện trên một bộ dữ liệu công khai nhỏ (5.109 hồ sơ, 249 ca đột quỵ). Ứng dụng là công cụ hỗ trợ hiểu biết, **không phải thiết bị y tế và không thay thế chẩn đoán của bác sĩ**.

Dự án trước đây mang tên *AI Stroke Risk Advisor* (tên trong đề cương gốc). Tên mới nói đúng việc công cụ làm: **giải thích** nguy cơ, không đưa lời khuyên y khoa. Lệnh `stroke-advisor` và gói Python `stroke_advisor` giữ tên cũ để các cài đặt có sẵn không bị hỏng.

### Kết quả chính

Mọi con số dưới đây được sinh từ mã nguồn; bản đầy đủ nằm trong [reports/model_card.md](reports/model_card.md).

| Hạng mục | Kết quả |
|---|---|
| Dữ liệu | 5.109 hồ sơ sau làm sạch, 249 ca đột quỵ (4,87%, tỉ lệ 1 : 19,5) |
| Chiến lược mất cân bằng | Giữ nguyên phân bố lớp, chọn ngưỡng theo recall mục tiêu ([báo cáo](reports/imbalance_report.md)) |
| Mô hình cuối | LightGBM, tinh chỉnh bằng Optuna (30 phép thử) |
| AUC-PR (kiểm định chéo 5×3) | 0,211 ± 0,045 - mô hình mốc Decision Tree: 0,146 ± 0,032 |
| AUC-PR (tập kiểm thử) | 0,229 (khoảng tin cậy 95%: 0,167-0,344) - mức ngẫu nhiên: 0,049 |
| ROC-AUC (tập kiểm thử) | 0,833 (0,769-0,885) |
| Độ chính xác của xác suất | Brier 0,0431; nguy cơ dự đoán trung bình 4,8% so với tỉ lệ thật 4,9% |
| Tại ngưỡng sàng lọc 5,6% | Phát hiện 40/50 ca (recall 80%), precision 14%, 27% số người được gắn cờ |
| Yếu tố chi phối (SHAP) | Tuổi 50%, đường huyết 18%, BMI 11% ([báo cáo](reports/explanation_report.md)) |

Ba nhóm nguy cơ hiển thị trong ứng dụng (tần suất thật trên tập kiểm thử):

| Nhóm | Ngưỡng | Tỉ trọng dân số | Tần suất đột quỵ thật |
|---|---|---|---|
| Thấp | dưới 5,6% | 73% | 1,3% (10/741) |
| Cần lưu ý | 5,6% - 8,8% | 14% | 7,9% (11/140) |
| Cao | từ 8,8% | 14% | 20,6% (29/141) |

**Đọc kết quả thế nào cho đúng.** Mô hình xếp hạng nguy cơ tốt hơn ngẫu nhiên khoảng 4-5 lần và cho xác suất sát thực tế, nhưng ở ngưỡng sàng lọc cứ 7 người được gắn cờ thì khoảng 1 người thật sự bị đột quỵ. Với chỉ 50 ca dương tính trong tập kiểm thử, khoảng tin cậy rất rộng; chênh lệch giữa các mô hình boosting nằm trong sai số.

### Trình tự thực hiện

Dự án đi theo đúng 5 giai đoạn của đề cương ([docs/01_de_cuong_du_an.md](docs/01_de_cuong_du_an.md)). Mỗi giai đoạn có một mô-đun, một lệnh chạy và một sản phẩm đầu ra.

| Giai đoạn | Nội dung | Mô-đun chính | Lệnh | Đầu ra |
|---|---|---|---|---|
| 0 | Khám phá dữ liệu, xử lý mất cân bằng | `data`, `eda`, `imbalance` | `scripts/01_eda.py`, `scripts/02_imbalance.py` | `reports/imbalance_report.md`, hình 01-06 |
| 1 | Huấn luyện, so sánh, đóng gói mô hình | `modeling`, `training`, `prediction_engine` | `scripts/03_train.py` | `models/prediction_engine.joblib`, `reports/model_card.md`, hình 07-12 |
| 2 | Giải thích mô hình | `explanation_engine`, `guidelines`, `explain_report` | `scripts/04_explain.py` | `reports/explanation_report.md`, hình 13-15 |
| 3 | Trợ lý LLM | `agent` | thẻ *Hỏi trợ lý AI* của ứng dụng, hoặc `.\run chat` | hội thoại + công cụ `simulate_risk` |
| 4 | Ứng dụng web | `ui/*`, `app.py` | `streamlit run app.py` | giao diện 5 bước |

Ngoài 5 giai đoạn của đề cương, bản 1.1 thêm ba mô-đun tiện ích dùng lại nguyên lớp mô hình (không thêm logic dự đoán): `batch` (chấm điểm hàng loạt), `report` (báo cáo một hồ sơ) và `cli` (lệnh `stroke-advisor`). Bản 1.2 rà soát lại lớp trợ lý trước khi chạy với API thật: lệnh `chat`, tệp `.env`, và cảnh báo khi một mô phỏng đi ngược khuyến cáo y khoa hoặc vượt khỏi dữ liệu mô hình đã học.

### Cài đặt

Yêu cầu Python 3.10 trở lên và Git. Tải mã nguồn về:

```powershell
git clone https://github.com/giakhanh22102004abcd-cmyk/stroke-risk-explainer.git
cd stroke-risk-explainer
```

Trên Windows, một lệnh là đủ để tạo `.venv` và cài thư viện:

```powershell
.\run setup
```

Mô hình đã huấn luyện không nằm trong repo vì đó là tệp sinh ra từ dữ liệu. Lần đầu, hãy dựng lại nó (khoảng 4 phút; mọi số liệu trong `reports/` được tính lại theo đúng quy trình):

```powershell
.\run pipeline
```

Hoặc làm thủ công trên mọi hệ điều hành: `python -m venv .venv`, kích hoạt môi trường (`.venv\Scripts\Activate.ps1`), rồi `pip install -r requirements.txt`.

Kiểm tra xem mọi thứ đã sẵn sàng chưa (thư viện, dữ liệu, mô hình; với trợ lý AI: đang dùng khoá nào, gửi tới máy chủ nào - lệnh này không gọi API):

```powershell
.\run check
```

### Làm việc hằng ngày

Tệp `run.cmd` ở thư mục gốc gọi công cụ `stroke-advisor` bằng đúng Python của `.venv`, nên **không cần kích hoạt môi trường**. Khi đã kích hoạt `.venv`, có thể gõ `stroke-advisor ...` (hoặc `python -m stroke_advisor ...`) thay cho `.\run ...`.

| Việc cần làm | Lệnh |
|---|---|
| Mở ứng dụng web | `.\run app` |
| Ước tính nhanh cho một hồ sơ mẫu | `.\run predict --sample 2` |
| Ước tính cho hồ sơ tự nhập | `.\run predict --age 58 --gender nam --hypertension có --heart-disease không --married yes --work "tự kinh doanh" --residence "nông thôn" --glucose 140 --bmi 29,5 --smoking "đang hút"` |
| Thử "nếu... thì sao?" | thêm `--what-if smoking="never smoked" bmi=25` vào lệnh `predict` |
| Xuất báo cáo của hồ sơ | thêm `--report bao_cao.html` (hoặc `.md`) vào lệnh `predict` |
| Tạo tệp mẫu để điền nhiều hồ sơ | `.\run template` |
| Chấm điểm cả một tệp | `.\run score ho_so_mau.csv` |
| Hỏi trợ lý AI về một hồ sơ (cần khoá API, có tính phí) | `.\run chat --sample 2` - thêm `-q "câu hỏi"` để hỏi một câu rồi thoát, `--save tro_chuyen.md` để ghi lại |
| Chạy thử trợ lý với API thật (3 câu hỏi cố định, tự kiểm tra kết quả) | `.\run chat --smoke` |
| Xem mô hình đang dùng (chất lượng, ngưỡng) | `.\run info` |
| Chạy lại toàn bộ pipeline (3-4 phút) | `.\run pipeline` |
| Chỉ chạy lại một số bước | `.\run pipeline --steps train explain` |
| Chạy kiểm thử (169 bài, không gọi mạng) | `.\run test` |
| Dựng lại notebook trình bày | `.\run notebooks` |

Mọi lệnh đều có `--help`. Giá trị gõ vào được hiểu rộng rãi: tiếng Việt có dấu hoặc không dấu (`nam`, `đang hút`, `dang hut`), Có/Không cho bệnh nền, dấu phẩy thập phân (`29,5`).

#### Chấm điểm nhiều hồ sơ

Dùng lệnh `score` hoặc công tắc **Nhiều hồ sơ** ở thanh trên cùng của ứng dụng web - hai cách cho cùng một kết quả.

- **Đầu vào:** tệp `.csv` (dấu phẩy, chấm phẩy hoặc tab) hoặc `.xlsx`, mỗi dòng một hồ sơ, đủ 10 cột như tệp mẫu. Tên cột không phân biệt hoa/thường và nhận cả nhãn tiếng Việt (*Tuổi*, *Giới tính*...). Các cột khác (mã hồ sơ, họ tên) được giữ nguyên.
- **Đầu ra:** mặc định là `<tên tệp>_ket_qua.xlsx` cạnh tệp gốc (đổi bằng `-o`, hỗ trợ `.csv`). Mỗi dòng có nguy cơ (%), nhóm nguy cơ, có vượt ngưỡng sàng lọc không, vị trí so với quần thể tham chiếu, ba yếu tố làm tăng và làm giảm nguy cơ mạnh nhất. Tệp Excel có thêm trang *Ghi chú* về mô hình, ngưỡng và ý nghĩa các nhóm.
- **Dòng lỗi không làm hỏng cả tệp:** dòng thiếu hoặc sai dữ liệu vẫn nằm trong kết quả, đúng vị trí, với trạng thái *Lỗi* và ghi chú nói rõ cần sửa gì.
- **Tuỳ chọn:** `--sort` (xếp theo nguy cơ giảm dần), `--no-explain` (bỏ cột yếu tố, nhanh hơn), `--headers en` (tên cột ổn định cho chương trình khác đọc).
- **Tốc độ và giới hạn:** khoảng 10 giây cho 5.000 hồ sơ kèm giải thích (đo trên máy phát triển 16 nhân); tối đa 20.000 dòng mỗi lần.
- **Riêng tư:** tệp chỉ được xử lý trên máy đang chạy, không gửi cho trợ lý AI hay dịch vụ nào. Tệp kết quả chứa dữ liệu sức khỏe - hãy bảo quản như tệp gốc.

Danh sách chấm điểm dùng để **sắp xếp ưu tiên tầm soát**, không để kết luận về từng người: ở ngưỡng sàng lọc, khoảng 6 trong 7 người được gắn cờ không bị đột quỵ trong dữ liệu kiểm thử.

#### Báo cáo một hồ sơ

Nút **Tải báo cáo** cạnh dòng tóm tắt hồ sơ trên màn hình kết quả (hoặc `--report` của lệnh `predict`) tạo một tệp tự chứa gồm kết quả, hồ sơ đã nhập, tác động của từng yếu tố, điều nên trao đổi với bác sĩ và các giới hạn. Mở bằng trình duyệt; muốn có PDF thì chọn In → Lưu thành PDF. Báo cáo được dựng từ mô hình và bảng khuyến cáo trong mã nguồn, không gọi trợ lý AI.

### Chạy từng phần

Các lệnh `.\run ...` ở trên là lối tắt của những lệnh gốc sau (dùng khi đã kích hoạt `.venv`, hoặc trên macOS/Linux):

| Lối tắt | Lệnh gốc |
|---|---|
| `.\run pipeline` | `python scripts/run_pipeline.py` - hoặc từng bước theo thứ tự `scripts/01_eda.py` → `02_imbalance.py` → `03_train.py` → `04_explain.py` |
| `.\run app` | `streamlit run app.py` |
| `.\run test` | `pytest` |
| `.\run notebooks` | `python scripts/build_notebooks.py` |

Thêm `--trials 10` (hoặc `--quick`, 5 phép thử) cho bước huấn luyện khi chỉ cần chạy thử; cả hai đều ghi đè mô hình và báo cáo bằng bản tinh chỉnh sơ sài hơn, nên hãy chạy lại bản đầy đủ trước khi dùng số liệu để báo cáo.

### Web doanh nghiệp

Cài thêm phần web rồi tạo một cơ sở dữ liệu thử (hai tài khoản và một đợt khám 50 hồ sơ mẫu; mật khẩu ghi vào `instance\demo-tai-khoan.txt`):

```powershell
.venv\Scripts\pip install -e ".[web]"
.venv\Scripts\python -m stroke_advisor.web demo
.venv\Scripts\python -m stroke_advisor.web serve --db instance\demo.db
```

Mở http://localhost:8000. Cài cho công ty (tài khoản quản trị, mạng nội bộ, HTTPS, sao lưu, Docker): [docs/05_web_doanh_nghiep.md](docs/05_web_doanh_nghiep.md).

### Bật trợ lý AI (thẻ "Hỏi trợ lý AI" của ứng dụng)

Bốn bước đầu của ứng dụng chạy hoàn toàn cục bộ. Riêng phần trò chuyện gọi Claude qua Anthropic API nên cần **một khoá API của riêng bạn**. Khi chưa có khoá, ứng dụng vẫn hoạt động và hiển thị phần tóm tắt cùng gợi ý dựa trên khuyến cáo y khoa thay cho hội thoại.

1. Tạo khoá tại <https://platform.claude.com/settings/keys>. Đây là tài khoản Console, tính phí theo lượng dùng và tách biệt với gói thuê bao claude.ai.
2. Sao chép [.env.example](.env.example) thành `.env` trong thư mục dự án, dán khoá vào sau `ANTHROPIC_API_KEY=` rồi lưu. Tệp `.env` đã nằm trong `.gitignore`; đừng gửi khoá qua tin nhắn hay đưa vào mã nguồn.
3. Xem khoá đã được nhận chưa (lệnh này không gọi API, không tốn phí):

```powershell
.\run check
```

4. Chạy thử với API thật - ba câu hỏi cố định trên hồ sơ mẫu số 2, **có tính phí**:

```powershell
.\run chat --smoke
```

Lệnh in từng câu trả lời, các lần trợ lý gọi mô phỏng, số token đã dùng, rồi tự kiểm tra: cả ba câu đều có câu trả lời, câu hỏi giả định có gọi công cụ, con số công cụ trả về khớp với mô hình trên máy, câu hỏi về thuốc được hướng tới bác sĩ. Những mục nó không tự kết luận được (đánh dấu `[--]`) cần bạn đọc lại câu trả lời. Sau khi lệnh này đạt, mở `.\run app` và dùng thẻ *Hỏi trợ lý AI* như bình thường.

**Trợ lý dùng khoá nào.** Thứ tự ưu tiên: khoá trong tệp `.env` của dự án → biến môi trường `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` → phiên đăng nhập `ant auth login` (nếu máy có công cụ `ant`). Khoá trong `.env` thắng cả khi máy đã có sẵn biến `ANTHROPIC_*` do chương trình khác đặt. Thẻ *Hỏi trợ lý AI* và lệnh `check` luôn ghi rõ đang dùng nguồn nào, gửi tới máy chủ nào, và cảnh báo nếu thông tin đăng nhập có vẻ được thừa hưởng từ một chương trình khác chứ không phải của bạn.

**Tuỳ chỉnh** (ghi trong `.env` hoặc đặt biến môi trường cùng tên): `STROKE_ADVISOR_MODEL` (mặc định `claude-opus-5-5`), `STROKE_ADVISOR_EFFORT`, `STROKE_ADVISOR_MAX_TOKENS`, `STROKE_ADVISOR_FALLBACKS`.

**Chi phí và dữ liệu.** Mỗi câu hỏi gửi hồ sơ, kết quả và lời giải thích của mô hình tới Anthropic API và được tính phí theo số token. Không có gì được gửi đi trước khi bạn đặt câu hỏi.

### Cấu trúc thư mục

```text
stroke-risk-explainer/
├── app.py                      Ứng dụng Streamlit (chỉ điều phối)
├── run.cmd                     Lối tắt Windows: .\run <lệnh> (không cần kích hoạt .venv)
├── pyproject.toml              Khai báo gói và phụ thuộc
├── requirements.txt
├── .env.example                Mẫu cấu hình trợ lý AI: sao chép thành .env rồi điền khoá
├── .streamlit/config.toml      Chủ đề giao diện
├── Dockerfile, docker-compose.yml   Đóng gói web doanh nghiệp
├── data/
│   ├── raw/                    Dữ liệu gốc (không chỉnh sửa)
│   └── processed/              train.csv, test.csv (sinh tự động)
├── src/stroke_advisor/
│   ├── config.py               Đường dẫn, hằng số thí nghiệm, đọc tệp .env
│   ├── schema.py               Lược đồ 10 đặc trưng - nguồn sự thật duy nhất
│   ├── data.py                 Nạp, làm sạch, chia tập
│   ├── preprocessing.py        ColumnTransformer dùng chung
│   ├── eda.py                  Giai đoạn 0: bảng và hình khám phá
│   ├── imbalance.py            Giai đoạn 0: so sánh chiến lược mất cân bằng
│   ├── modeling.py             Giai đoạn 1: pipeline, kiểm định chéo, Optuna
│   ├── evaluation.py           Thước đo, ngưỡng, khoảng tin cậy bootstrap
│   ├── training.py             Giai đoạn 1: huấn luyện, chọn mô hình, model card
│   ├── prediction_engine.py    Giai đoạn 1: PredictionEngine (predict / predict_proba / explain / what_if)
│   ├── explanation_engine.py   Giai đoạn 2: SHAP, LIME, Anchor → JSON có cấu trúc
│   ├── guidelines.py           Giai đoạn 2: đối chiếu khuyến cáo y khoa
│   ├── explain_report.py       Giai đoạn 2: báo cáo giải thích
│   ├── agent.py                Giai đoạn 3: trợ lý Claude + công cụ simulate_risk
│   ├── batch.py                Tiện ích: chấm điểm nhiều hồ sơ từ CSV/Excel
│   ├── report.py               Tiện ích: báo cáo một hồ sơ (HTML/Markdown)
│   ├── cli.py                  Tiện ích: lệnh stroke-advisor (app, predict, score, chat, ...)
│   ├── viz.py, formatting.py   Quy ước biểu đồ và định dạng số tiếng Việt
│   ├── ui/                     Giai đoạn 4: theme, components, charts, sections
│   └── web/                    Web doanh nghiệp (FastAPI): app, db, security, service, templates, static
├── scripts/                    Điểm vào dòng lệnh cho từng giai đoạn
├── notebooks/                  00_eda_imbalance, 01_model_training, 02_shap_analysis
├── tests/                      Bộ kiểm thử pytest
├── models/                     prediction_engine.joblib (sinh tự động)
├── reports/                    Báo cáo .md, figures/, tables/ (sinh tự động)
└── docs/                       Đề cương, kiến trúc, thiết kế giao diện, tài liệu tham khảo, web doanh nghiệp
```

### Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [docs/01_de_cuong_du_an.md](docs/01_de_cuong_du_an.md) | Đề cương dự án viết lại: mục tiêu, phương pháp, 5 giai đoạn, kết quả, giới hạn |
| [docs/02_kien_truc_he_thong.md](docs/02_kien_truc_he_thong.md) | Kiến trúc mã nguồn, luồng dữ liệu, các quyết định thiết kế |
| [docs/03_thiet_ke_giao_dien.md](docs/03_thiet_ke_giao_dien.md) | Đặc tả thiết kế web: nguyên tắc, bố cục, màu sắc, biểu đồ, khả năng tiếp cận |
| [docs/04_tai_lieu_tham_khao.md](docs/04_tai_lieu_tham_khao.md) | Danh mục tài liệu tham khảo có chú giải (thiết kế web, y khoa, phương pháp) |
| [docs/05_web_doanh_nghiep.md](docs/05_web_doanh_nghiep.md) | Web doanh nghiệp: đầu vào, đầu ra, quy trình một đợt khám, vai trò, API, cài đặt, sao lưu |
| [reports/model_card.md](reports/model_card.md) | Thẻ mô hình: dữ liệu, thước đo, ngưỡng, giới hạn |
| [reports/imbalance_report.md](reports/imbalance_report.md) | Báo cáo chọn chiến lược mất cân bằng |
| [reports/explanation_report.md](reports/explanation_report.md) | Báo cáo giải thích mô hình |

### Giới hạn

- **Dữ liệu nhỏ và không rõ nguồn gốc lâm sàng.** Bộ dữ liệu Kaggle không công bố quần thể, thời gian theo dõi hay định nghĩa biến; mô hình chưa được kiểm định ngoài.
- **Tương quan, không phải nhân quả.** Kết quả "thử thay đổi" cho biết mô hình dự đoán gì cho một hồ sơ khác đi, không chứng minh rằng thay đổi đó sẽ làm giảm nguy cơ của một người cụ thể.
- **Thiếu các yếu tố nguy cơ quan trọng** như trị số huyết áp, cholesterol, rung nhĩ, tiền sử gia đình.
- **BMI được mô hình xử lý kém nhất quán với y văn** (18% hồ sơ kiểm thử có hướng đóng góp trái khuyến cáo); ứng dụng gắn nhãn cảnh báo cho từng trường hợp.
- **Phần hội thoại với Claude chưa được chạy thử với API thật.** Máy phát triển chưa có khoá API của chủ dự án nên chưa có lời gọi tính phí nào được thực hiện. Lớp trợ lý đã được kiểm thử bằng chính thư viện `anthropic` nối với một máy chủ giả lập trả về các luồng sự kiện soạn sẵn (gọi công cụ, từ chối, bị cắt, lỗi giữa chừng, mô hình dự phòng) - cách này xác nhận mã xử lý đúng các tình huống đó, nhưng **không** xác nhận được rằng tài khoản của bạn dùng được mô hình mặc định, rằng API thật nhận mọi tham số đang gửi, hay rằng câu trả lời thật tuân thủ lời nhắc hệ thống. Hãy chạy `.\run chat --smoke` một lần trước khi trình diễn.

### Dữ liệu

Stroke Prediction Dataset (fedesoriano, Kaggle): <https://www.kaggle.com/datasets/fedesoriano/stroke-prediction-dataset>. File gốc được giữ nguyên tại `data/raw/`.
