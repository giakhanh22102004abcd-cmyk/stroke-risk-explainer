# Kiến trúc hệ thống

Tài liệu này mô tả cách mã nguồn được tổ chức, dữ liệu đi qua hệ thống như thế nào và vì sao các quyết định thiết kế chính được đưa ra. Đọc sau [01_de_cuong_du_an.md](01_de_cuong_du_an.md).

## 1. Nguyên tắc tổ chức

| Nguyên tắc | Thể hiện trong mã |
|---|---|
| **Một nguồn sự thật cho mỗi loại thông tin** | Lược đồ đặc trưng chỉ nằm ở `schema.py`; tham số thí nghiệm chỉ nằm ở `config.py`; màu và quy ước biểu đồ chỉ nằm ở `viz.py` |
| **Logic trong gói, điểm vào thì mỏng** | `scripts/*.py`, `app.py`, `run.cmd` và notebook chỉ gọi hàm trong `src/stroke_advisor/`; không có logic bị chép hai nơi |
| **Mỗi giai đoạn một mô-đun, một sản phẩm** | Tên mô-đun trùng với sản phẩm trong đề cương (`prediction_engine`, `explanation_engine`, `agent`) |
| **Báo cáo sinh từ số liệu thật** | `reports/*.md` do mã sinh ra sau mỗi lần chạy; không có con số gõ tay |
| **Giao diện không biết chi tiết mô hình** | Ứng dụng, trợ lý, dòng lệnh và chấm điểm hàng loạt chỉ nói chuyện với `PredictionEngine` |
| **Một hồ sơ, một con số, ở mọi lối vào** | Ứng dụng web, lệnh `predict`, lệnh `score` và chế độ Nhiều hồ sơ cùng đi qua một lược đồ và một engine; kiểm thử khẳng định kết quả trùng nhau |

## 2. Sơ đồ phân lớp

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│  TRÌNH BÀY        app.py ─► ui/sections ─► ui/{components, charts, theme}    │
│                   cli.py  (lệnh stroke-advisor; run.cmd gọi vào đây)         │
├──────────────────────────────────────────────────────────────────────────────┤
│  TƯ VẤN           agent.py   (Claude + công cụ simulate_risk)                │
├──────────────────────────────────────────────────────────────────────────────┤
│  PHỤC VỤ          prediction_engine.py  ◄──►  explanation_engine.py          │
│  (thời gian chạy)        │                          │                        │
│                          │                     guidelines.py                 │
│                   batch.py (nhiều hồ sơ)     report.py (báo cáo một hồ sơ)   │
├──────────────────────────┼───────────────────────────────────────────────────┤
│  HUẤN LUYỆN       eda.py  imbalance.py  training.py  explain_report.py       │
│  (ngoại tuyến)           └──────► modeling.py ◄── evaluation.py              │
├──────────────────────────────────────────────────────────────────────────────┤
│  NỀN TẢNG         config.py   schema.py   data.py   preprocessing.py         │
│                   viz.py      formatting.py                                  │
└──────────────────────────────────────────────────────────────────────────────┘
```

Phụ thuộc chỉ đi **từ trên xuống**. `batch.py` và `report.py` thuộc lớp phục vụ: chúng không chứa logic mô hình, chỉ gọi engine cho nhiều dòng hoặc đóng gói kết quả của một hồ sơ thành tệp. Lớp huấn luyện tạo ra một tệp duy nhất (`models/prediction_engine.joblib`); lớp phục vụ, tư vấn và trình bày chỉ cần tệp đó để chạy.

## 3. Trách nhiệm của từng mô-đun

### 3.1. Nền tảng

| Mô-đun | Trách nhiệm | Điểm đáng chú ý |
|---|---|---|
| `config.py` | Đường dẫn, seed, số fold, số phép thử Optuna, recall mục tiêu, cấu hình LLM; đọc tệp `.env` của dự án | `setting()` tra theo thứ tự biến môi trường → `.env` → mặc định; tệp `.env` được đọc vào một từ điển riêng, không ghi vào `os.environ` |
| `schema.py` | Định nghĩa 10 đặc trưng: nhãn tiếng Việt, kiểu, miền giá trị, nhóm, có thay đổi được không; `validate_profile` (chặt, cho mã gọi mã) và `parse_value` / `parse_profile` (rộng rãi ở đầu vào cho giá trị người dùng gõ: nhãn tiếng Việt, Có/Không, dấu phẩy thập phân - đầu ra vẫn qua cùng phép kiểm tra) | Biểu mẫu nhập liệu, lược đồ công cụ của trợ lý và bước kiểm tra hợp lệ cùng đọc nhãn, lựa chọn và miền giá trị từ một khai báo |
| `data.py` | Nạp, báo cáo chất lượng, làm sạch, chia tập phân tầng | Giữ nguyên giá trị thiếu để pipeline xử lý |
| `preprocessing.py` | `ColumnTransformer`: số (điền trung vị + chuẩn hoá), nhị phân (giữ nguyên), danh mục (one-hot với tập giá trị cố định) | `encoded_feature_groups` ánh xạ 17 cột mã hoá về 10 đặc trưng gốc |
| `viz.py` | Bảng màu, kiểu matplotlib, tiện ích vẽ | Dùng chung cho báo cáo và ứng dụng |
| `formatting.py` | Định dạng số kiểu Việt Nam (dấu phẩy thập phân) | `pct`, `signed_pp`, `in_100`, `relative_to_average` |

### 3.2. Huấn luyện (ngoại tuyến)

| Mô-đun | Trách nhiệm |
|---|---|
| `eda.py` | Bảng và hình khám phá dữ liệu |
| `evaluation.py` | AUC-PR, ROC-AUC, Brier; chọn ngưỡng theo recall; khoảng tin cậy bootstrap; bảng hiệu chuẩn và bảng nhóm nguy cơ; các hình đánh giá |
| `modeling.py` | Dựng pipeline thống nhất, kiểm định chéo lặp lại (trả về dự đoán ngoài mẫu), danh mục 7 mô hình, tinh chỉnh Optuna |
| `imbalance.py` | So sánh 5 chiến lược, áp dụng quy tắc chọn, sinh báo cáo |
| `training.py` | Huấn luyện mọi ứng viên, chọn mô hình cuối, chọn ngưỡng, đánh giá kiểm thử, lưu engine, sinh thẻ mô hình |
| `explain_report.py` | SHAP toàn cục, đối chiếu khuyến cáo, ví dụ cục bộ, sinh báo cáo giải thích |

### 3.3. Phục vụ (thời gian chạy)

| Mô-đun | Trách nhiệm |
|---|---|
| `prediction_engine.py` | Lớp `PredictionEngine`: gói pipeline + ngưỡng + dữ liệu nền + siêu dữ liệu; cung cấp `predict`, `predict_proba`, `assess`, `explain`, `what_if`, `save`, `load`. `what_if` trả về tác động riêng của từng yếu tố và danh sách `cautions` (xem D18) |
| `explanation_engine.py` | Lớp `ExplanationEngine`: TreeSHAP trong không gian xác suất (dự phòng: Permutation SHAP), LIME, Anchor; xuất `Explanation` có `to_dict()` cho LLM |
| `guidelines.py` | Tri thức y khoa dạng dữ liệu: tóm tắt, nguồn, đường dẫn, hướng kỳ vọng; hàm `concordance` (đánh giá một giá trị), `expected_change` / `change_check` (đánh giá một bước chuyển, ví dụ "đang hút → đã bỏ thuốc") và `advice_for` |
| `batch.py` | Chấm điểm hàng loạt: đọc CSV/Excel (`read_table`), khớp tên cột kể cả nhãn tiếng Việt (`match_columns`), chấm từng dòng và giữ lại dòng lỗi kèm lý do (`score_frame` → `BatchResult`), ghi `.xlsx` / `.csv`, sinh tệp mẫu và bảng hướng dẫn cột từ lược đồ |
| `report.py` | Báo cáo một hồ sơ: `build_report` gom kết quả + giải thích + khuyến cáo thành `Report`, xuất `to_html()` (tự chứa, in được) hoặc `to_markdown()`; không gọi LLM |

### 3.4. Tư vấn và trình bày

| Mô-đun | Trách nhiệm |
|---|---|
| `agent.py` | Lời nhắc hệ thống, định nghĩa công cụ, vòng lặp hội thoại có gọi công cụ (ghi lịch sử theo nguyên tắc "chỉ ghi khi trọn vẹn"), chọn thông tin đăng nhập (`credentials`, `new_client`), diễn giải lỗi API bằng tiếng Việt, phương án dự phòng khi không có API |
| `ui/theme.py` | Màu nhóm nguy cơ, biểu tượng, CSS |
| `ui/components.py` | Khối HTML tái sử dụng: cảnh báo, con số chính, thang nguy cơ, lưới 100 chấm, thẻ hướng dẫn |
| `ui/charts.py` | Biểu đồ Plotly: đóng góp từng yếu tố, so sánh kịch bản |
| `ui/sections.py` | Công tắc chế độ, năm bước của luồng một hồ sơ (theo đúng thứ tự người dùng đi qua), nút tải báo cáo và màn hình Nhiều hồ sơ |
| `app.py` | Điều phối: nạp engine → chọn chế độ → biểu mẫu → các thẻ (hoặc màn hình Nhiều hồ sơ) |
| `cli.py` | Lệnh `stroke-advisor`: `app`, `predict`, `score`, `chat`, `template`, `info`, `check`, `pipeline`, `test`, `notebooks`. Tuỳ chọn của `predict` sinh từ lược đồ; `chat --smoke` là bài chạy thử với API thật; lỗi do người dùng được in gọn bằng tiếng Việt với mã thoát 2 |
| `run.cmd` | Lối tắt Windows: `.\run <lệnh>` chạy `python -m stroke_advisor` bằng Python của `.venv`; `.\run setup` tạo môi trường |

## 4. Luồng dữ liệu

### 4.1. Huấn luyện

```text
data/raw/*.csv
   │  data.load_dataset()      bỏ id, bỏ 1 dòng gender=Other
   ▼
data.split()                   80/20 phân tầng, seed 42
   │
   ├─► tập huấn luyện (4.087) ─► imbalance.run()      ─► reports/tables/imbalance_decision.json
   │                         └─► training.run()
   │                               ├─ tune()            Optuna cho 3 mô hình boosting
   │                               ├─ cross_validate()  5×3 fold → dự đoán ngoài mẫu
   │                               ├─ select_final()    AUC-PR cao nhất trong họ cây
   │                               └─ threshold_for_recall()  ngưỡng 80% và 50%
   │
   └─► tập kiểm thử (1.022)   ─► đánh giá một lần ─► reports/model_card.md
                                                  └─► models/prediction_engine.joblib
```

### 4.2. Một yêu cầu trong ứng dụng

```text
Biểu mẫu (sections.profile_form)
   │  schema.validate_profile()         kiểm tra kiểu và miền giá trị
   ▼
PredictionEngine.assess(profile)        xác suất, nhóm nguy cơ, phân vị, cảnh báo ngoài phạm vi
PredictionEngine.explain(profile)       10 đóng góp SHAP + nhãn đối chiếu khuyến cáo
   │
   ├─► Bước 2  con số, thang, lưới 100 chấm, thẻ hướng dẫn
   ├─► Bước 3  biểu đồ đóng góp, nhãn khuyến cáo, bảng
   ├─► Bước 4  PredictionEngine.what_if(profile, changes)
   └─► Bước 5  agent.StrokeAdvisor.ask(question)
```

### 4.3. Một tệp nhiều hồ sơ

```text
Tệp CSV / Excel  (ứng dụng: chế độ Nhiều hồ sơ · dòng lệnh: stroke-advisor score)
   │  batch.read_table()                 tự nhận dấu phân cách và bảng mã
   │  batch.match_columns()              tên cột gốc, nhãn tiếng Việt hoặc bí danh → 10 đặc trưng
   ▼
Với từng dòng: schema.parse_value() cho 10 ô, rồi schema.consistency_issues()
   ├─ hợp lệ ─► gom thành một DataFrame
   │              PredictionEngine.predict_proba_frame()   một lần cho cả tệp
   │              ExplanationEngine.shap_values()          một lần cho cả tệp (tuỳ chọn)
   │              risk_band(), percentile()                cùng hàm với màn hình một hồ sơ
   └─ lỗi ────► giữ nguyên dòng, trạng thái "Lỗi", ghi chú nêu cần sửa gì
   ▼
BatchResult  ─►  bảng trên màn hình / tóm tắt trên dòng lệnh
             ─►  .xlsx (trang Kết quả + trang Ghi chú) hoặc .csv
```

### 4.4. Vòng lặp của trợ lý

```text
Người dùng: "Nếu tôi bỏ thuốc thì sao?"
   │
   ▼
StrokeAdvisor.ask()
   │  lượt đầu: đính kèm <du_lieu_ho_so> (hồ sơ + nguy cơ + SHAP JSON)
   ▼
Claude ──────────────► văn bản trả về theo luồng ──────────► giao diện
   │
   │  stop_reason = "tool_use": simulate_risk({"changes": {"smoking_status": "formerly smoked"}})
   ▼
schema.validate_changes()          sai → trả lỗi cho Claude, không chạy mô hình
PredictionEngine.what_if()         chạy cục bộ
   │
   ▼
Kết quả (trước, sau, chênh lệch, cautions) ──► Claude ──► câu trả lời cuối
   │
   ▼
Chỉ khi có câu trả lời dùng được: ghi cả lượt hỏi-đáp vào StrokeAdvisor.messages
```

Tối đa 6 vòng công cụ cho mỗi câu hỏi; ở vòng cuối trợ lý bị buộc trả lời bằng chữ (`tool_choice: none`) thay vì gọi thêm công cụ.

**Lịch sử chỉ ghi khi trọn vẹn.** Một lượt hỏi-đáp được dựng trong một danh sách tạm và chỉ nối vào lịch sử khi kết thúc bằng một câu trả lời dùng được. Lượt bị lỗi mạng, bị từ chối, bị cắt trước khi có chữ, hết vòng công cụ, hoặc bị bỏ dở vì người dùng gửi câu hỏi khác trong lúc trợ lý đang trả lời đều không để lại gì - nên câu hỏi kế tiếp luôn gửi đi một lịch sử hợp lệ. Mỗi lần gọi `ask()` nhận một số thứ tự; nếu hai lượt chồng nhau, chỉ lượt bắt đầu sau cùng được ghi. Giao diện được báo qua `Notice.dropped` để hiển thị đúng những gì trợ lý thật sự còn nhớ.

**Các trường hợp kết thúc khác thường** đều có thông báo riêng bằng tiếng Việt: trợ lý từ chối (`refusal`), câu trả lời bị cắt vì quá dài (`max_tokens`) hoặc vì cuộc trò chuyện đã đầy (`model_context_window_exceeded`), trợ lý không viết gì, hết 6 vòng mô phỏng. Khi API chuyển sang mô hình dự phòng giữa chừng, phần trước điểm chuyển chỉ được giữ lại chữ (bỏ suy luận và lời gọi công cụ của mô hình đã bị thay), và công cụ chỉ chạy cho các lời gọi sau điểm đó.

## 5. Các quyết định thiết kế

| # | Quyết định | Phương án đã cân nhắc | Lý do |
|---|---|---|---|
| D1 | Đóng gói thành gói Python cài được (`src/stroke_advisor`) thay cho ba tệp rời trong `src/` | Giữ đúng cấu trúc phẳng của đề cương | Script, notebook, kiểm thử và ứng dụng cùng nhập một nguồn; tên ba mô-đun chính vẫn giữ nguyên như đề cương |
| D2 | Tiền xử lý và lấy mẫu lại nằm trong pipeline | Tiền xử lý trước rồi mới chia fold | Tránh rò rỉ dữ liệu trong kiểm định chéo |
| D3 | Giữ nguyên phân bố lớp, xử lý mất cân bằng bằng ngưỡng | Trọng số lớp, SMOTE, ADASYN, giảm mẫu | Cùng khả năng xếp hạng nhưng xác suất không bị thổi phồng (xem báo cáo Giai đoạn 0) |
| D4 | Chọn mô hình bằng kiểm định chéo, không bằng tập kiểm thử | Chọn theo kết quả kiểm thử | Giữ tập kiểm thử làm đánh giá khách quan, dù mô hình khác nhỉnh hơn trên đó |
| D5 | Seed kiểm định chéo khác seed tinh chỉnh | Dùng chung fold | Tránh ước lượng lạc quan do tinh chỉnh khớp vào đúng các fold đó |
| D6 | SHAP trong không gian xác suất, cộng gộp one-hot về đặc trưng gốc | SHAP trên log-odds; hiển thị 17 cột mã hoá | Đơn vị "điểm phần trăm" người dùng hiểu được; tổng khớp với con số hiển thị |
| D7 | Không dùng chỉ báo "BMI bị thiếu" | Thêm cột chỉ báo thiếu | Tín hiệu đến từ cách thu thập dữ liệu, không phải y khoa |
| D8 | Tri thức y khoa là dữ liệu (`guidelines.py`), không viết cứng trong giao diện | Chuỗi văn bản rải trong UI | Một nơi để rà soát và cập nhật nguồn; dùng chung cho báo cáo, ứng dụng và trợ lý |
| D9 | Trợ lý chỉ có một công cụ và mô hình chạy cục bộ | Cho LLM tự tính nguy cơ | LLM không được bịa số; mọi con số truy được về mô hình |
| D10 | Gọi Messages API trực tiếp với vòng lặp công cụ tự quản | Dịch vụ agent được quản lý phía máy chủ | Công cụ phải chạy trong tiến trình có sẵn mô hình; vòng lặp ngắn và dễ kiểm thử |
| D11 | Ứng dụng chạy được khi không có API | Bắt buộc có khoá API | Bốn bước đầu không phụ thuộc mạng; phần hội thoại có phương án dự phòng |
| D12 | Chủ đề sáng cố định | Hỗ trợ cả sáng và tối | Màu trạng thái và biểu đồ chỉ được kiểm tra tương phản trên nền sáng |
| D13 | Một lệnh `stroke-advisor` cho mọi thao tác, `run.cmd` chỉ là lối tắt | Mỗi việc một script riêng; tệp tác vụ PowerShell | Một nơi để nhớ và để kiểm thử; tệp `.cmd` chạy được mà không cần kích hoạt môi trường hay nới chính sách thực thi script của PowerShell |
| D14 | Đọc rộng rãi ở biên, kiểm tra chặt bên trong | Bắt người dùng gõ đúng giá trị gốc tiếng Anh | Tệp do người dùng soạn thường có nhãn tiếng Việt, Có/Không, dấu phẩy thập phân; `parse_value` chuẩn hoá rồi vẫn gọi đúng phép kiểm tra của lược đồ |
| D15 | Chấm hàng loạt giữ lại dòng lỗi thay vì dừng cả tệp | Dừng ở lỗi đầu tiên; lặng lẽ bỏ dòng lỗi | Người dùng thấy đủ số dòng, biết dòng nào cần sửa và sửa gì; không có hồ sơ nào biến mất mà không báo |
| D16 | Báo cáo và kết quả hàng loạt dựng từ mô hình và bảng khuyến cáo, không qua LLM | Nhờ trợ lý viết báo cáo | Tái lập được, không tốn chi phí, không gửi dữ liệu sức khỏe ra ngoài; mọi tệp tải về đều kèm lưu ý miễn trừ |
| D17 | Lịch sử hội thoại chỉ ghi khi lượt hỏi-đáp trọn vẹn | Ghi dần rồi khôi phục khi có lỗi | Khôi phục bỏ sót các đường thoát không ném lỗi (từ chối, bị cắt, người dùng bấm nút khác giữa chừng) và để lại `tool_use` thiếu `tool_result` khiến mọi câu hỏi sau bị API từ chối |
| D18 | Mô phỏng tự gắn cảnh báo (`cautions`) khi kết quả đi ngược khuyến cáo, vượt khỏi khoảng dữ liệu huấn luyện, hoặc mô hình không phản ứng | Chỉ dặn trong lời nhắc hệ thống | Mô hình thật có những chỗ như "đã bỏ thuốc" làm nguy cơ ước tính tăng 0,3 điểm %; cảnh báo phải đi kèm con số ở mọi nơi nó xuất hiện (Bước 4, kết quả công cụ, dòng chú thích) chứ không phụ thuộc vào việc LLM có nhớ nhắc hay không |
| D19 | Khoá trong `.env` của dự án thắng biến môi trường `ANTHROPIC_*`; luôn hiển thị nguồn và máy chủ đích | Để SDK tự chọn theo thứ tự mặc định | Biến môi trường có thể được thừa hưởng từ chương trình khác (IDE, trợ lý lập trình) với khoá và địa chỉ máy chủ không phải của người dùng; dữ liệu sức khỏe không nên đi tới nơi người dùng không chủ động chọn |
| D20 | Thông báo lỗi API rẽ nhánh theo lớp lỗi và mã trạng thái, không dò chữ trong thông điệp | So khớp chuỗi trong nội dung lỗi | Nội dung lỗi của API có thể đổi; thông điệp gốc và mã yêu cầu được in nguyên văn bên cạnh lời giải thích tiếng Việt |
| D21 | Ngữ cảnh gửi cho trợ lý chứa đúng các chuỗi số người dùng thấy trên màn hình ("7,3%") | Gửi số thực rồi để LLM tự làm tròn | Câu trả lời không thể lệch với con số ở Bước 2-4 vì LLM không phải làm tròn |

## 6. Cấu hình

| Tham số | Giá trị | Ý nghĩa |
|---|---|---|
| `RANDOM_STATE` | 42 | Seed chung |
| `TEST_SIZE` | 0,20 | Tỉ lệ tập kiểm thử |
| `CV_FOLDS` × `CV_REPEATS` | 5 × 3 | Kiểm định chéo lặp lại |
| `OPTUNA_TRIALS` | 30 | Số phép thử cho mỗi mô hình boosting |
| `TARGET_RECALL` | 0,80 | Recall của ngưỡng sàng lọc |
| `HIGH_BAND_RECALL` | 0,50 | Recall của ngưỡng nhóm "Cao" |
| `SHAP_BACKGROUND_SIZE` | 300 | Số hồ sơ nền cho SHAP |
| `STROKE_ADVISOR_MODEL` *(biến môi trường hoặc `.env`)* | `claude-opus-5-5` | Mô hình ngôn ngữ |
| `STROKE_ADVISOR_EFFORT` *(như trên)* | `medium` | Mức nỗ lực suy luận |
| `STROKE_ADVISOR_MAX_TOKENS` *(như trên)* | 16000 | Giới hạn độ dài câu trả lời |
| `STROKE_ADVISOR_FALLBACKS` *(như trên)* | 1 | Nhờ API chuyển sang mô hình dự phòng khi mô hình chính từ chối (beta). Nếu API không nhận tham số, trợ lý gọi lại đúng một lần không kèm nó rồi tắt hẳn cho phiên đó |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_BASE_URL` *(tệp `.env`)* | - | Khoá của người dùng và (tuỳ chọn) máy chủ đích; thắng các biến môi trường cùng tên |
| `STROKE_ADVISOR_ENV_FILE` *(biến môi trường)* | `.env` ở gốc dự án | Đổi tệp cấu hình; chuỗi rỗng = không đọc tệp nào (bộ kiểm thử dùng cách này) |

## 7. Chiến lược kiểm thử

| Tệp | Phạm vi | Số bài |
|---|---|---|
| `tests/test_schema_and_data.py` | Kiểm tra hợp lệ hồ sơ, làm sạch, chia tập, ánh xạ cột mã hoá | 14 |
| `tests/test_engine_and_explanation.py` | Thước đo, `PredictionEngine`, tính cộng của SHAP, đối chiếu khuyến cáo, lý do nêu cho người dùng, việc nên xử lý theo khuyến cáo, hiệu quả theo nhóm tuổi, LIME, làm tròn phân vị | 23 |
| `tests/test_agent_and_app.py` | Vòng lặp công cụ với client giả lập; ứng dụng Streamlit chạy đầu-cuối; luồng nhập hồ sơ và chuyển thẻ | 13 |
| `tests/test_live_sdk_contract.py` | Thư viện `anthropic` thật nối với máy chủ giả lập (`httpx2.MockTransport`): hình dạng yêu cầu gửi đi, luồng sự kiện có gọi công cụ, từ chối, bị cắt, lỗi giữa luồng, mô hình dự phòng, thông báo lỗi theo mã trạng thái, lệnh `chat` | 29 |
| `tests/test_assistant_safeguards.py` | Tệp `.env` và thứ tự ưu tiên thông tin đăng nhập; kiểu dữ liệu sai từ công cụ; `expected_change` và các cảnh báo mô phỏng; lượt hỏi chồng nhau; vòng công cụ cuối; Bước 4 và Bước 5 của ứng dụng (chú thích nguồn khoá, nút gợi ý, lượt lỗi, cuộc trò chuyện mới) | 32 |
| `tests/test_batch_and_cli.py` | Đọc giá trị người dùng gõ; chấm điểm hàng loạt (tiêu đề tiếng Việt, dòng lỗi, khứ hồi Excel/CSV, đường huyết mmol/L, Có/Không, dòng thiếu BMI, cột lý do); báo cáo; lệnh `stroke-advisor`; chế độ Nhiều hồ sơ của ứng dụng | 37 |
| `tests/test_web.py` | Web doanh nghiệp: trang công khai và CSP, đăng nhập, CSRF, khoá khi sai mật khẩu, đổi mật khẩu tạm, phân quyền, đợt khám (lọc, trạng thái, xuất Excel/CSV, tải tệp, chặn tải trùng, thay tệp đã sửa, người dưới 18 tuổi, nâng cấp cơ sở dữ liệu cũ, người thiếu BMI, việc nên xử lý theo khuyến cáo), trang giới thiệu nói hiệu quả bằng lời thường, chấm một người, quản trị tài khoản, nhật ký không chứa dữ liệu sức khỏe, API | 17 |

Tổng cộng 177 bài, chạy trong khoảng một phút.

Đặc điểm:

- Kiểm thử dùng một engine nhỏ huấn luyện tại chỗ, không phụ thuộc `models/`.
- **Không bài nào gọi mạng.** Trợ lý được kiểm thử ở hai mức: client giả lập trả về phản hồi soạn sẵn, và thư viện `anthropic` thật với tầng truyền tải bị thay bằng máy chủ giả lập trong bộ nhớ. `tests/conftest.py` xoá mọi biến `ANTHROPIC_*` và tắt việc đọc tệp `.env` cho cả bộ kiểm thử, nên khoá thật của người dùng không bao giờ lọt vào một bài kiểm thử.
- **Điều bộ kiểm thử không chứng minh được.** Máy chủ giả lập trả về đúng những gì bài kiểm thử soạn ra; nó không biết tài khoản nào dùng được mô hình nào, API thật có nhận mọi tham số hay không, hay mô hình thật trả lời ra sao. Những điều đó chỉ lệnh `stroke-advisor chat --smoke` (gọi API thật, có tính phí) mới kiểm tra được.
- Các tính chất quan trọng được khẳng định trực tiếp: ngưỡng đạt recall mục tiêu, `what_if` chỉ đổi đúng các yếu tố được yêu cầu, tổng SHAP bằng xác suất, tham số sai của công cụ không được thực thi, lịch sử hội thoại sạch sau lỗi và sau lượt bị bỏ dở, cảnh báo mô phỏng có mặt trong cả kết quả công cụ lẫn giao diện, khoá trong `.env` thắng biến môi trường, chấm hàng loạt cho đúng con số của màn hình một hồ sơ, lệnh sai trả mã thoát 2 thay vì traceback.

## 8. Mở rộng

| Muốn làm gì | Sửa ở đâu |
|---|---|
| Thêm một mô hình ứng viên | Thêm `ModelSpec` vào `MODEL_SPECS` trong `modeling.py` |
| Thêm một chiến lược mất cân bằng | Thêm vào `STRATEGIES` và `build_pipeline` trong `modeling.py` |
| Thêm một đặc trưng | Khai báo trong `schema.py` (tiền xử lý, kiểm tra hợp lệ, lược đồ công cụ của trợ lý, tuỳ chọn của lệnh `predict`, tệp mẫu và bảng hướng dẫn cột tự cập nhật), thêm ô nhập vào `ui/sections.profile_form`, thêm khuyến cáo vào `guidelines.py`, rồi huấn luyện lại |
| Thêm một lệnh | Viết hàm `_cmd_...` và đăng ký trong `cli.build_parser` |
| Thêm một cột vào kết quả hàng loạt | `batch.score_frame` và `batch.VI_HEADERS` |
| Nhận thêm một cách đặt tên cột | `_EXTRA_ALIASES` trong `batch.py` |
| Đổi ngưỡng recall | `TARGET_RECALL` trong `config.py`, chạy lại `scripts/03_train.py` |
| Đổi mô hình ngôn ngữ | `STROKE_ADVISOR_MODEL` trong tệp `.env` hoặc biến môi trường |
| Thêm một kỳ vọng y khoa cho bước chuyển của một yếu tố | `guidelines.expected_change`; cảnh báo ở Bước 4 và trong kết quả công cụ tự cập nhật |
| Đổi màu hoặc kiểu biểu đồ | `viz.py` (biểu đồ) và `ui/theme.py` (giao diện) |

## 9. Bảo mật và quyền riêng tư

- Ứng dụng **không lưu** hồ sơ người dùng; dữ liệu chỉ tồn tại trong phiên làm việc của trình duyệt.
- Khi dùng trợ lý AI, hồ sơ và kết quả được gửi tới Anthropic API để sinh câu trả lời. Bốn bước đầu không gửi dữ liệu đi đâu.
- Khoá API đọc từ tệp `.env` của dự án, biến môi trường hoặc phiên đăng nhập `ant` (theo thứ tự đó); tệp `.env` và `.streamlit/secrets.toml` nằm trong `.gitignore`. Khoá không bao giờ được in ra: lệnh `check` và Bước 5 chỉ nêu *nguồn* của khoá và máy chủ đích.
- Bước 5 cảnh báo khi yêu cầu sẽ đi tới một máy chủ khác `api.anthropic.com`, hoặc khi thông tin đăng nhập có vẻ được thừa hưởng từ một chương trình khác thay vì do người dùng đặt.
- Tham số do trợ lý sinh ra cho công cụ luôn được kiểm tra lại phía ứng dụng trước khi chạy mô hình.
- Chấm điểm hàng loạt (ứng dụng và dòng lệnh) và báo cáo một hồ sơ chạy hoàn toàn trên máy: không có lời gọi mạng, không gửi gì cho trợ lý. Tệp kết quả và tệp báo cáo chứa dữ liệu sức khỏe, do người dùng tự lưu và bảo quản; ứng dụng không giữ bản sao.
