# Đặc tả thiết kế giao diện web

Tài liệu này mô tả giao diện của ứng dụng Streamlit và **căn cứ** của từng lựa chọn thiết kế. Mỗi nguyên tắc được gắn với tài liệu tham khảo tương ứng; ký hiệu `[n]` trỏ tới mục cùng số trong [04_tai_lieu_tham_khao.md](04_tai_lieu_tham_khao.md).

## 1. Người dùng và bối cảnh

| | |
|---|---|
| **Người dùng chính** | Người trưởng thành không có chuyên môn y khoa hay thống kê, muốn hiểu nguy cơ của bản thân hoặc người thân |
| **Người dùng phụ** | Giảng viên, người chấm, người học máy - cần thấy phương pháp và giới hạn |
| **Trạng thái tâm lý** | Có thể lo lắng; một con số về sức khỏe dễ bị hiểu nặng hơn hoặc nhẹ hơn thực tế |
| **Thiết bị** | Trình duyệt máy tính là chính; bố cục co giãn được trên màn hình hẹp |
| **Rủi ro lớn nhất của giao diện** | Người dùng tin con số hơn mức nó xứng đáng, hoặc coi kết quả là chẩn đoán |

Từ đó, mục tiêu của giao diện không phải là "gây ấn tượng" mà là **giúp người dùng hiểu đúng và tin đúng mức**.

## 2. Nguyên tắc thiết kế

| # | Nguyên tắc | Áp dụng trong ứng dụng | Căn cứ |
|---|---|---|---|
| P1 | **Một việc mỗi bước, theo trình tự** | Năm bước: nhập hồ sơ, rồi bốn thẻ *Kết quả → Vì sao? → Thử thay đổi → Hỏi trợ lý AI*; cuối ba thẻ đầu có nút "Tiếp theo" dẫn sang thẻ kế | [3] [4] |
| P2 | **Nói rõ hệ thống làm được gì và tốt đến đâu ngay từ đầu** | Dải lưu ý cố định ngay dưới thanh trên cùng; thẻ "Về mô hình" nêu thước đo và giới hạn | [3] G1-G2, [4] |
| P3 | **Không bao giờ đưa kết quả mà không kèm lý do** | Thẻ *Vì sao?* nằm ngay sau kết quả; mỗi yếu tố có số đóng góp và nguồn y khoa | [4] |
| P4 | **Cảnh báo sức khỏe phải nổi bật và tự đứng được** | Dải lưu ý theo tinh thần hộp cảnh báo NHS: nền vàng nhạt, viền đủ bốn cạnh, biểu tượng tam giác; câu đầu in đậm nêu giới hạn, câu sau nêu dấu hiệu cần gọi 115; chỉ một dải trên trang (NHS khuyên tối đa hai) | [1] |
| P5 | **Truyền đạt nguy cơ bằng nhiều dạng** | Phần trăm + số người trên 100 + lưới 100 chấm + nhóm định tính bằng chữ | [7] [8] [9] |
| P6 | **Luôn có mốc so sánh** | Vòng tròn "trung bình" trên thang; danh sách "Để so sánh" với quần thể và tần suất thật | [8] [10] |
| P7 | **Không truyền đạt chỉ bằng màu** | Mỗi nhóm nguy cơ có màu + biểu tượng hình dạng riêng + nhãn chữ | [5] |
| P8 | **Chữ đủ tương phản; chữ không mang màu của dữ liệu** | Chữ luôn dùng mực `#17212b` / `#55606b`; màu chỉ nằm trên thanh, viền, biểu tượng | [6] [13] |
| P9 | **Cho người dùng tự thử** | Bước 4: thanh trượt, kết quả cập nhật tức thì | [4] |
| P10 | **Thừa nhận khi hệ thống có thể sai** | Nhãn "Trái với khuyến cáo", cảnh báo giá trị ngoài phạm vi huấn luyện, ghi chú "tương quan không phải nhân quả" | [3] G10-G11, [4], [11] |
| P11 | **Minh bạch về AI và dữ liệu** | Bước 5 ghi rõ mô hình ngôn ngữ nào, dữ liệu nào được gửi đi, và hiển thị mỗi lần trợ lý chạy mô phỏng | [3] [12] |
| P12 | **Hỏng một phần thì vẫn dùng được** | Thiếu mô hình: hướng dẫn chạy pipeline. Thiếu API: tóm tắt + gợi ý thay cho hội thoại | [3] G10 |

## 3. Kiến trúc thông tin

Trang có một cột, rộng tối đa 1.120px, không có thanh bên. Hai phần đầu trang có mặt ở mọi màn hình:

```text
┌───────────────────────────────────────────────────────────────────────────────┐
│ ▦ Stroke Risk Explainer                          [ Một hồ sơ | Nhiều hồ sơ ]  │  thanh trên cùng
│   Ước tính và giải thích nguy cơ đột quỵ                                      │
├───────────────────────────────────────────────────────────────────────────────┤
│ ⚠ Công cụ tham khảo, không phải chẩn đoán y khoa. Nếu ... gọi cấp cứu 115.    │  dải lưu ý
└───────────────────────────────────────────────────────────────────────────────┘
```

Bên dưới là **một trong hai màn hình** của chế độ *Một hồ sơ*:

```text
MÀN HÌNH NHẬP (chưa có hồ sơ, hoặc bấm "Sửa hồ sơ")
  Ước tính nguy cơ đột quỵ
  [ Đầu vào ] → [ Đầu ra ] → [ Dùng để ]      + một dòng nguồn dữ liệu, khuyến cáo
  Chưa có số liệu trong tay? [Nữ 35 tuổi…] [Nam 58 tuổi…] [Nam 76 tuổi…]
  ┌─ Biểu mẫu ──────────────────────────────────────────────────────────────────┐
  │ Về bạn: Tuổi, Giới tính            │ Chỉ số sức khỏe:                       │
  │ Bệnh nền: Tăng huyết áp, Bệnh tim  │   Đường huyết [ 95 ] (mg/dL|mmol/L)    │
  │                                    │   BMI (Nhập số|Chiều cao, cân nặng|    │
  │                                    │        Không biết)                     │
  │ Lối sống và hoàn cảnh: Hút thuốc, Công việc, Hôn nhân, Nơi sống             │
  ├─ thanh nút dính ở đáy màn hình ─────────────────────────────────────────────┤
  │ Kết quả hiện ngay sau khi bấm…                          [ Xem kết quả → ]   │
  └─────────────────────────────────────────────────────────────────────────────┘

MÀN HÌNH KẾT QUẢ
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │ Kết quả cho hồ sơ: Nam, 76 tuổi              [✎ Sửa hồ sơ] [⤓ Tải báo cáo] │
  │ Tăng huyết áp và Bệnh tim · đường huyết 228 mg/dL · BMI 31,0 · hút thuốc…  │
  └─────────────────────────────────────────────────────────────────────────────┘
  (Kết quả) (Vì sao?) (Thử thay đổi) (Hỏi trợ lý AI) (Về mô hình)
  ─────────────────────────────────────────────────────────────────────────────
  nội dung của thẻ đang chọn …                [ Tiếp theo: vì sao lại là con số này? → ]
```

Trong tài liệu, các bước vẫn được gọi bằng số để dễ đối chiếu: **Bước 1** là màn hình nhập, **Bước 2-5** là bốn thẻ *Kết quả*, *Vì sao?*, *Thử thay đổi*, *Hỏi trợ lý AI*. Trên giao diện, thẻ chỉ ghi tên, không ghi số.

**Vì sao biểu mẫu nằm ở vùng chính, không ở thanh bên.** Thanh bên hẹp làm biểu mẫu thành một cột dài, và trên điện thoại nó bị giấu sau nút menu, nên người dùng mới không biết phải bắt đầu từ đâu. Đặt biểu mẫu ở vùng chính cho mỗi màn hình đúng một việc: nhập, rồi đọc kết quả. Ưu điểm cũ của thanh bên (luôn thấy hồ sơ khi đọc kết quả, như các công cụ tính nguy cơ lâm sàng [10]) được giữ bằng **dòng tóm tắt hồ sơ** ở đầu màn hình kết quả, với nút *Sửa hồ sơ* cách một lần bấm. Muốn thử thay đổi một yếu tố mà không sửa hồ sơ thì đã có thẻ *Thử thay đổi*.

**Vì sao dùng thẻ theo trình tự.** Thứ tự thẻ là thứ tự câu hỏi tự nhiên của người dùng: *Tôi được bao nhiêu? → Vì sao? → Tôi làm gì được? → Tôi còn thắc mắc.* Cuối ba thẻ đầu có nút *Tiếp theo* để người không quen giao diện thẻ vẫn đi hết luồng. Thẻ kỹ thuật ("Về mô hình") đặt cuối vì không thuộc luồng chính.

**Biểu mẫu có nút gửi, nút luôn trong tầm mắt.** Kết quả chỉ tính lại khi bấm *Xem kết quả*, tránh con số nhảy liên tục khi đang gõ. Nút nằm trên một thanh dính ở đáy màn hình trong lúc cuộn (trên điện thoại nút rộng hết hàng), nên không phải cuộn hết biểu mẫu mới thấy cách gửi. Biểu mẫu không dùng `st.form`, để những gì cần phản hồi tức thì được phản hồi tức thì: đổi đơn vị đường huyết thì con số được quy đổi, nhập chiều cao và cân nặng thì BMI hiện ra, chọn mâu thuẫn (người lớn chọn công việc "Trẻ em") thì lỗi hiện ngay dưới nhóm câu hỏi đó và dòng chữ cạnh nút đổi thành lời nhắc sửa. Từ màn hình kết quả, *Sửa hồ sơ* mở lại biểu mẫu với đúng giá trị đang xem (kể cả đơn vị và cách nhập BMI đã chọn); *Quay lại kết quả* bỏ các thay đổi chưa gửi.

**Hai chế độ làm việc, một công tắc.** Thanh trên cùng có công tắc phân đoạn *Một hồ sơ / Nhiều hồ sơ*. Hai việc này có đầu vào khác hẳn nhau (biểu mẫu so với tệp) nên được tách thành hai chế độ thay vì thêm một thẻ thứ sáu vào luồng năm bước; ở chế độ *Nhiều hồ sơ* vùng chính dành trọn cho việc tải tệp và đọc bảng kết quả (mục 4.7). Chuyển chế độ không làm mất hồ sơ đang nhập dở hay kết quả đang xem.

**Đợt làm lại giao diện tháng 12/2026.** Mục tiêu: thân thiện, dễ dùng, hiện đại nhưng không màu mè. Các quyết định chính: một màu nhấn duy nhất (xanh than `#1f4e8c`), màu xanh lá / vàng / đỏ chỉ dành cho ba nhóm nguy cơ; bỏ nhãn chữ nhỏ viết hoa phía trên tiêu đề ("nhãn mắt") và bỏ viền màu một bên của các hộp; dùng điều khiển quen thuộc (nút, công tắc phân đoạn, thẻ dạng viên) thay cho kiểu dáng tự chế; chuyển động ngắn (khoảng 150-250 ms) và chỉ để báo trạng thái; dấu hiệu nhận diện duy nhất là lưới "100 người" (mục 4.2).

**Tiêu chí của chủ dự án và cách đáp ứng.**

| Tiêu chí | Cách đáp ứng |
|---|---|
| **Gọn** | Một cột, không thanh bên; mỗi màn hình một việc; phần kỹ thuật (bảng số liệu, phương pháp, LIME/Anchor, hồ sơ đầy đủ) nằm trong phần mở rộng thu gọn; trên điện thoại phần đầu trang được thu lại để tiêu đề nằm trong một phần ba màn hình đầu, và dải lưu ý chuyển sang bản rút gọn cùng nội dung (méo miệng, yếu tay chân một bên, nói khó: gọi 115) |
| **Hiệu quả** | Ba hồ sơ mẫu cho kết quả sau một lần bấm; biểu mẫu có sẵn giá trị hợp lệ; nút *Xem kết quả* dính ở đáy màn hình; nhập đường huyết theo mmol/L hoặc BMI theo chiều cao, cân nặng mà không phải tự quy đổi; ở *Thử thay đổi* các kịch bản thường gặp chỉ cần một lần bấm; *Sửa hồ sơ* và *Tải báo cáo* luôn trong tầm tay ở dòng tóm tắt; nút *Tiếp theo* dẫn hết luồng; chuyển màn hình mất khoảng 0,3 giây (không phải chờ khởi động nguội, mục 9) |
| **Màu sắc rõ ràng** | Một màu nhấn cho mọi thứ bấm được hoặc đang chọn; xanh lá / vàng / đỏ chỉ nói về nhóm nguy cơ và luôn kèm hình dạng và chữ; phần còn lại là trắng và xám (mục 5.1) |
| **Bố cục rõ ràng** | Thứ tự cố định: thanh trên cùng → dải lưu ý → tiêu đề màn hình → nội dung; khung trắng viền mảnh nhóm những gì đi cùng nhau; con số chính lớn nhất trang, mọi thứ khác nhỏ dần theo mức quan trọng |
| **Rõ đầu vào, đầu ra** | Màn hình đầu và chế độ *Nhiều hồ sơ* mở bằng ba ô *Đầu vào → Đầu ra → Dùng để* (mục 4.1, 4.7): nhập gì, nhận lại gì, dùng vào việc gì, ngay trên giao diện chứ không chỉ trong tài liệu |
| **Rõ ứng dụng thực tế** | Ô *Dùng để* nêu việc cụ thể (xếp thứ tự ưu tiên khám tầm soát, tư vấn yếu tố thay đổi được) kèm hiệu quả đo trên tập kiểm thử: gắn cờ 27% số người thì tìm ra 40/50 ca đột quỵ, luôn đi kèm khoảng tin cậy 95% (67-89% số ca) vì tập kiểm thử chỉ có 50 ca. Chế độ *Nhiều hồ sơ* nói thêm cái giá (khoảng 7 người được mời, trong khoảng 5 đến 9, mới có 1 ca thật) và giới hạn (chưa kiểm định trên người Việt Nam). Con số nguy cơ luôn kèm câu nói nó không phải nguy cơ trong một số năm cụ thể. Mọi con số đọc từ metadata của mô hình đang chạy (`ui/content.py`), huấn luyện lại thì câu chữ tự khớp |
| **Dùng được cho doanh nghiệp** | Chế độ *Nhiều hồ sơ* chấm cả danh sách khám sức khỏe định kỳ từ tệp CSV/Excel, có quy trình bốn bước (chuẩn bị danh sách → tải tệp → mời khám theo thứ tự → tư vấn và lưu hồ sơ), xuất Excel kèm trang ghi chú để lưu hồ sơ đợt khám; tệp xử lý ngay trên máy |
| **Có nguồn** | Dòng nguồn ngay dưới ba ô ở màn hình đầu (bộ dữ liệu Kaggle [21], CDC [16], AHA/ASA [17], ADA [20], WHO [19]); danh sách nguồn đầy đủ có đường dẫn và ghi rõ mỗi nguồn dùng vào việc gì ở cuối *Về mô hình* (mục 4.6); nhãn đối chiếu khuyến cáo ở *Vì sao?* có đường dẫn tới nguồn |

## 4. Đặc tả từng màn hình

### 4.1. Trạng thái ban đầu (chưa có hồ sơ)

- Tiêu đề "Ước tính nguy cơ đột quỵ" và **ba ô nối bằng mũi tên** (trên điện thoại xếp dọc, mũi tên quay xuống):
  - *Đầu vào*: 10 thông tin sức khỏe cơ bản, khoảng hai phút; cả danh sách thì dùng chế độ *Nhiều hồ sơ*.
  - *Đầu ra*: % nguy cơ ước tính, nhóm Thấp / Cần lưu ý / Cao, các yếu tố làm nguy cơ tăng hay giảm, mô phỏng thay đổi lối sống, báo cáo in được.
  - *Dùng để*: xếp thứ tự ưu tiên khám tầm soát và tư vấn yếu tố thay đổi được, kèm hiệu quả đo trên tập kiểm thử (gắn cờ 27% số người, tìm ra 40/50 ca đột quỵ, khoảng tin cậy 95%: 67-89% số ca) và câu "Không dùng để chẩn đoán".
- Dưới ba ô là một dòng nguồn: bộ dữ liệu (có đường dẫn), các khuyến cáo dùng để đối chiếu, và câu nói đúng khi nào dữ liệu rời máy: thông tin nhập vào được tính trên máy đang chạy ứng dụng, hồ sơ chỉ được gửi tới dịch vụ AI bên ngoài khi người dùng dùng thẻ *Hỏi trợ lý AI* (thẻ đó ghi rõ trước khi gửi). Không viết "không được gửi đi đâu": câu đó sai khi dùng trợ lý AI hoặc khi ứng dụng chạy trên máy chủ. Ba ô thay cho đoạn dẫn cũ vì người dùng doanh nghiệp cần biết công cụ nhận gì, trả gì và giải quyết việc gì trước khi đọc biểu mẫu.
- Ba nút hồ sơ mẫu ("Chưa có số liệu trong tay?") đặt **trước** biểu mẫu để xem ngay một kết quả mà không cần nhập liệu - cách thử ít cam kết giúp người dùng mới làm quen [4].
- Biểu mẫu hiện luôn, chia bốn nhóm câu hỏi trong một khung; mỗi ô có giá trị mặc định hợp lệ nên có thể bấm *Xem kết quả* ngay.
- **Nhập theo con số người dùng đang có trong tay.** Đường huyết nhập được bằng mg/dL (đơn vị của mô hình) hoặc mmol/L (đơn vị thường in trên phiếu xét nghiệm ở Việt Nam); đổi đơn vị thì con số đang nhập được quy đổi theo (1 mmol/L ≈ 18 mg/dL) và khi gửi luôn được chuyển về mg/dL. BMI có ba cách: nhập số, tính từ chiều cao và cân nặng (BMI hiện ngay dưới hai ô, báo lỗi nếu ra ngoài khoảng 10-70), hoặc *Không biết* (mô hình dùng giá trị trung vị).
- Không hiển thị thẻ kết quả rỗng.

### 4.2. Bước 2 · Kết quả

```text
┌───────────────────────────────────────────────┬──────────────────────┐
│ Nguy cơ đột quỵ ước tính                      │ Hình dung trên 100   │
│ 15,3%                   ← con số chính 3,6rem │ người                │
│ (⬣ Nhóm nguy cơ: Cao)         ← viên nhãn     │  ● ● ● ● ● ● ● ● ● ● │
│ Cứ 100 người có hồ sơ tương tự, mô hình ước   │  ● ● ● ● ● ○ ○ ○ ○ ○ │
│ tính khoảng 15 người bị đột quỵ.              │  ...  lưới 10 × 10   │
│                                               │                      │
│            ○ trung bình    ▌Hồ sơ này: 15,3%  │  ● 15 người bị đột   │
│ ▬▬▬▬▬▬▬▬▬▬ ▬▬▬▬▬▬▬▬▬▬ ▬▬▬▬▬▬▬▬▬▬              │    quỵ ○ 85 người    │
│ ✔ Thấp     ▲ Cần lưu ý  ⬣ Cao                 │    không             │
└───────────────────────────────────────────────┴──────────────────────┘
┌─ Thẻ hướng dẫn theo nhóm nguy cơ ────────────────────────────────────┐
│ ⬣ Nên sắp xếp khám tầm soát sớm                                      │
└──────────────────────────────────────────────────────────────────────┘
Để so sánh
  Gấp 3,2 lần     so với mức trung bình của quần thể tham chiếu (4,7%).
  Cao hơn 99%     số hồ sơ trong dữ liệu huấn luyện (xét theo nguy cơ ước tính).
  20,6%           số người trong nhóm "Cao" thực sự bị đột quỵ, đo trên tập kiểm thử…
▸ Xem đầy đủ hồ sơ đã nhập
[ Tiếp theo: vì sao lại là con số này? → ]
```

| Thành phần | Quy cách | Lý do |
|---|---|---|
| Con số chính | Một con số duy nhất, cỡ 3,6rem (3rem trên màn hình hẹp), chữ số đều nhau (tabular) | Một màn hình - một thông điệp; mọi thứ khác phục vụ việc hiểu con số này |
| Câu tần suất | "Cứ 100 người có hồ sơ tương tự, mô hình ước tính **khoảng *n* người** bị đột quỵ" | Số đếm trên một mẫu số cố định dễ hình dung hơn phần trăm; kết hợp chữ và số giúp người ít quen số liệu [8] [9] |
| Ghi chú khung thời gian | Một dòng nhỏ ngay dưới câu tần suất: con số không phải nguy cơ trong một khoảng thời gian cụ thể (chẳng hạn 10 năm tới) vì dữ liệu chỉ ghi có bị đột quỵ hay không, không ghi thời gian theo dõi. Cùng câu này có trong báo cáo, trong *Giới hạn cần biết*, và trợ lý AI được dặn không nói "nguy cơ 10 năm" | Người dùng quen các thang lâm sàng tính nguy cơ 10 năm sẽ hiểu sai nếu không được nói; bộ dữ liệu là dữ liệu cắt ngang (thẻ mô hình) |
| Lưới 100 chấm | 10 × 10, chấm cam = bị đột quỵ, chú giải ghi cả hai con số (bị / không bị). Các chấm cam lần lượt hiện ra khi mở kết quả (tắt khi hệ điều hành yêu cầu giảm chuyển động) | Biểu đồ biểu tượng giúp người có kỹ năng số thấp hiểu nguy cơ chính xác hơn [7]; hiển thị cả hai con số cho mức hiểu cao nhất [9]. Đây cũng là dấu hiệu nhận diện của ứng dụng: biểu tượng ở thanh trên cùng là một lưới chấm thu nhỏ |
| Viên nhãn nhóm | Biểu tượng + chữ, viền và nền nhạt theo màu nhóm, chữ màu mực | P7, P8 |
| Thang ba đoạn | Ba đoạn bằng nhau, vạch "Hồ sơ này" và vòng tròn rỗng "trung bình", dưới mỗi đoạn ghi khoảng phần trăm | Cho thấy vị trí tương đối và khoảng cách tới ngưỡng; nguy cơ luôn cần bối cảnh so sánh [8] |
| Danh sách "Để so sánh" | Ba dòng, mỗi dòng một con số đậm và một câu giải thích: so với trung bình · vị trí trong quần thể · tần suất thật ở nhóm | Viết thành câu để không phải đoán nghĩa của một nhãn ngắn. Vị trí trong quần thể được làm tròn **xuống** (99,7 thành "Cao hơn 99%") để câu luôn đúng. Dòng thứ ba là số đo trên tập kiểm thử, không phải lời hứa của mô hình |
| Thẻ hướng dẫn | Nền nhạt và viền đủ bốn cạnh theo màu nhóm, biểu tượng, tiêu đề nêu việc nên làm, một đoạn ngắn | Mượn cấu trúc của "care card" NHS: tiêu đề là một lời kêu gọi hành động rõ ràng, không dựa vào màu để truyền đạt mức độ [2] |
| Cảnh báo ngoài phạm vi | Hiện khi giá trị nhập vượt khoảng dữ liệu huấn luyện | P10 |

**Ba nhóm nguy cơ.**

| Nhóm | Màu | Biểu tượng | Ý nghĩa vận hành |
|---|---|---|---|
| Thấp | `#0aac23` | Hình tròn có dấu tích | Dưới ngưỡng sàng lọc |
| Cần lưu ý | `#fbb315` | Hình tam giác có dấu chấm than | Từ ngưỡng sàng lọc (recall 80%) |
| Cao | `#dc3c3d` | Hình bát giác có dấu chấm than | Từ ngưỡng nhóm cao (recall 50%) |

**Điểm lệch có chủ ý so với hướng dẫn của NHS.** NHS khuyên dùng care card (không phải hộp cảnh báo) khi cần bảo người dùng tìm trợ giúp y tế, và không dùng care card cho thông tin chung [1] [2]. Ứng dụng này lệch ở hai chỗ: thẻ của nhóm "Thấp" mang thông tin chung chứ không kêu gọi đi khám, và lời nhắc gọi cấp cứu 115 nằm trong hộp cảnh báo đầu trang. Lý do: ứng dụng không phải trang triệu chứng, cần một khối hướng dẫn nhất quán cho cả ba nhóm, và lời nhắc cấp cứu phải hiện ở mọi trạng thái của trang.

Ba hình dạng khác nhau để phân biệt được cả khi in đen trắng hoặc với người mù màu [5]. Tên nhóm giữa là "Cần lưu ý" thay cho "Trung bình" để không bị nhầm với "mức trung bình của quần thể".

**Tải báo cáo.** Nút *Tải báo cáo* nằm trong dòng tóm tắt hồ sơ nên dùng được từ mọi thẻ; chú thích khi rê chuột hoặc chuyển tiêu điểm tới nút nói rõ đó là tệp HTML và cách lưu thành PDF. Tệp là bản đóng gói của Bước 2 và Bước 3 để lưu, in hoặc mang đi khám (mục 4.8), và chỉ được dựng khi bấm nút.

### 4.3. Bước 3 · Vì sao?

1. **Hai đến ba câu bằng lời thường** nêu yếu tố đẩy lên và kéo xuống mạnh nhất - đọc được mà không cần nhìn biểu đồ.
2. **Biểu đồ đóng góp**: thanh ngang phân kỳ quanh mốc 0, yếu tố mạnh nhất ở trên; đỏ = tăng nguy cơ, xanh = giảm nguy cơ; nhãn số trực tiếp trên từng thanh; rê chuột để xem chi tiết. Đây là cùng thông tin với biểu đồ waterfall của SHAP [15], trình bày ở dạng người không chuyên đọc nhanh hơn.
3. **Bảng số liệu** trong phần mở rộng - bản thay thế không phụ thuộc màu sắc và đọc được bằng trình đọc màn hình.
4. **"Điều này có hợp lý về mặt y khoa không?"**: mỗi yếu tố có nhãn *Phù hợp khuyến cáo* / *Trái với khuyến cáo* / *Biến gián tiếp* / *Không có khuyến cáo định hướng*, một câu tóm tắt hiểu biết lâm sàng và đường dẫn tới nguồn [16] [17]. Khi mô hình đi ngược y văn, giao diện nói thẳng "hãy tin khuyến cáo hơn mô hình".
5. **"Điều bạn có thể trao đổi với bác sĩ"**: gợi ý dựa trên hồ sơ và khuyến cáo, không dựa trên trọng số mô hình.
6. **Phần kỹ thuật thu gọn**: phương pháp, tính cộng, nút chạy LIME và Anchor. Giấu mặc định để không làm rối người dùng chính - "giải thích từng phần, đúng người đúng mức" [4].

Căn cứ cho cách trình bày này: các nghiên cứu lấy người dùng làm trung tâm về XAI trong hỗ trợ quyết định lâm sàng cho thấy lời giải thích thuần kỹ thuật ít giúp ích nếu không gắn với tri thức chuyên môn và hành động cụ thể [11].

### 4.4. Bước 4 · Thử thay đổi

- Chỉ đưa ra các yếu tố **thay đổi được** (đường huyết, BMI, hút thuốc) và "số năm trôi qua". Biến gián tiếp (hôn nhân, công việc, nơi cư trú) cố ý không có ở đây.
- Một dòng chú thích ở đầu thẻ nêu rõ: đây là mô phỏng trên mô hình, không phải bằng chứng nhân quả.
- **Hàng "Thử nhanh".** Các nút kịch bản có sẵn, chỉ hiện khi hợp với hồ sơ: *Bỏ thuốc lá* (khi đang hút), *Đường huyết về 100 mg/dL* (khi trên 110), *BMI về 24,9* (khi từ 25), *Cả hai/ba thay đổi trên* (khi có từ hai thay đổi lối sống), và *10 năm sau*. Mỗi nút đặt lại mọi điều khiển rồi mới đổi phần của nó, nên bấm lần lượt từng nút là so được tác động riêng của từng thay đổi; nút *Đặt lại như hồ sơ* đưa mọi thứ về ban đầu. Người không quen kéo thanh trượt vẫn thử được trong một lần bấm.
- Bố cục hai cột: bên trái là khung chứa các điều khiển, bên phải là kết quả. Trên điện thoại cột kết quả lên trước, ngay dưới hàng *Thử nhanh*, để bấm nút là thấy con số mới mà không phải cuộn. Khi chưa đổi gì, cột kết quả nói người dùng cần làm gì ("**Chưa có kịch bản nào.** Bấm một nút *Thử nhanh*…") thay vì để trống.
- Kết quả: hai con số *Hiện tại* → *Kịch bản*, chênh lệch bằng chữ ("Giảm 1,0 điểm %"), biểu đồ hai thanh có vạch ngưỡng, câu cho biết nhóm nguy cơ có đổi không, bảng các yếu tố đã đổi.
- **Cảnh báo đi kèm con số.** Ngay dưới kết quả, một hộp cảnh báo xuất hiện khi kịch bản cần đọc thận trọng: thay đổi làm nguy cơ ước tính đi *ngược* khuyến cáo y khoa (ví dụ đổi "Đang hút" sang "Đã bỏ thuốc" làm con số tăng 0,3 điểm %), giá trị nằm ngoài khoảng dữ liệu mô hình đã học (tuổi trên 82), hoặc mô hình gần như không phản ứng với một thay đổi lớn. Lời cảnh báo nói rõ đây là đặc thù của bộ dữ liệu, không phải bằng chứng rằng thay đổi đó có hại - để người dùng không rút ra kết luận sai từ một con số đúng về mặt tính toán [3] G2.

### 4.5. Bước 5 · Hỏi trợ lý AI

- Mở đầu bằng bản tóm tắt soạn từ số liệu (không cần gọi API).
- Một dòng chú thích nêu mô hình ngôn ngữ đang dùng, **thông tin đăng nhập lấy từ đâu** (tệp `.env`, biến môi trường hay phiên đăng nhập), **yêu cầu gửi tới máy chủ nào**, dữ liệu nào được gửi đi và việc có tính phí (P11). Chú thích hiện trước khi người dùng gửi bất cứ thứ gì; nếu máy chủ đích khác `api.anthropic.com` hoặc khoá có vẻ không phải của người dùng thì có thêm một hộp cảnh báo.
- Ba câu hỏi gợi ý cho lượt đầu; bấm một câu là gửi đúng một lần và các nút biến mất. Sau đó là ô nhập tự do, bị khoá trong lúc trợ lý đang trả lời.
- Trong lúc chờ chữ đầu tiên có dòng "Đang suy nghĩ…" để người dùng biết yêu cầu đã được gửi.
- Nút **Cuộc trò chuyện mới** xoá lịch sử và bắt đầu lại với cùng hồ sơ (dùng khi cuộc trò chuyện quá dài hoặc đi lạc hướng).
- **Màn hình luôn khớp với trí nhớ của trợ lý.** Lượt hỏi bị lỗi, bị từ chối, bị cắt trước khi có câu trả lời hoặc bị gián đoạn vẫn hiện trên màn hình, nhưng luôn kèm một dòng nói rõ trợ lý không ghi nhớ lượt đó và người dùng nên hỏi lại. Khi lượt hỏng vì lỗi, các dòng mô phỏng của lượt đó bị gỡ đi; khi bị từ chối, phần chữ đã hiện dở cũng bị gỡ. Người dùng không bao giờ bị để mặc với một câu trả lời mà trợ lý không còn nhớ.
- Câu trả lời hiện dần theo luồng; mỗi lần trợ lý chạy mô phỏng có một dòng chú thích riêng (ví dụ: "Mô phỏng: Hút thuốc → Chưa bao giờ hút · nguy cơ 7,3% → 6,3%") để người dùng thấy con số đến từ đâu [3] [12]. Dòng này mang theo cả cảnh báo của mô phỏng (mục 4.4) nếu có, nên cảnh báo vẫn đến được người dùng kể cả khi câu trả lời của trợ lý quên nhắc.
- Đổi hồ sơ thì cuộc trò chuyện bắt đầu lại, tránh trộn ngữ cảnh.
- Thành phần hội thoại dùng đúng các phần tử chuẩn của Streamlit [14].

### 4.6. Về mô hình và dữ liệu

Thước đo chính dạng ô số, bảng so sánh mô hình, bảng ba nhóm nguy cơ, danh sách giới hạn, các hình đánh giá trong phần mở rộng. Nội dung theo tinh thần báo cáo minh bạch của TRIPOD+AI [18] và nguyên tắc minh bạch, giải thích được của WHO [12].

Cuối thẻ là mục **Nguồn**, chia ba nhóm: *Dữ liệu* [21], *Khuyến cáo y khoa dùng để đối chiếu* [16] [17] [19] [20], *Phương pháp* (LightGBM, SHAP, LIME, Anchors, TRIPOD+AI). Mỗi nguồn có đường dẫn mở ở thẻ mới và một dòng nói nó được dùng vào việc gì; một dòng chú thích trỏ tới thẻ mô hình và danh sách đầy đủ trong `docs/04`.

### 4.7. Chế độ Nhiều hồ sơ

Dành cho người cần chấm cả một danh sách (ví dụ một đợt khám sàng lọc) thay vì nhập tay từng người.

| Thành phần | Thiết kế | Lý do |
|---|---|---|
| Ba ô Đầu vào → Đầu ra → Dùng để | Đầu vào: tệp CSV/Excel, mỗi dòng một người, 10 cột (nhận cả tên cột tiếng Việt), giới hạn số dòng, cột khác được giữ. Đầu ra: bảng xếp người nguy cơ cao nhất lên đầu, tải Excel hoặc CSV. Dùng để: chọn ai được mời khám chuyên sâu trước, kèm hiệu quả trên tập kiểm thử. Dưới ba ô là câu "tệp được xử lý ngay trên máy, **không** gửi cho trợ lý AI hay dịch vụ nào" | Cùng khuôn với màn hình đầu; dữ liệu sức khỏe của nhiều người nên nói rõ dữ liệu đi đâu trước khi tải lên [3] [12] |
| Tải tệp | Một ô tải tệp (`.csv`, `.xlsx`) và một ô đánh dấu "Kèm các yếu tố ảnh hưởng chính" | Một hành động chính; tuỳ chọn duy nhất có giải thích chi phí thời gian |
| "Chưa có tệp?" | Nút tải tệp mẫu và nút "Xem thử với 50 hồ sơ có sẵn" | Lối thử ít cam kết, tương tự hồ sơ mẫu ở màn hình chào [4] |
| Hướng dẫn cột | Phần mở rộng với bảng sinh từ lược đồ: cột, ý nghĩa, giá trị hợp lệ | Không bao giờ lệch với phép kiểm tra thật |
| Quy trình gợi ý (khi chưa có tệp) | Bốn bước đánh số: Chuẩn bị danh sách → Tải tệp lên → Mời khám theo thứ tự → Tư vấn và lưu hồ sơ (bốn cột, hai cột dưới 1000px, một cột trên điện thoại) | Doanh nghiệp, phòng khám thấy công cụ nằm ở đâu trong quy trình khám sức khỏe định kỳ của họ |
| Hiệu quả và cái giá (khi chưa có tệp) | Một đoạn: mời khám người vượt ngưỡng (27% danh sách) tìm ra 40/50 ca, chọn ngẫu nhiên cùng số người chỉ khoảng 14 ca; nhóm Cao chiếm 14% danh sách nhưng chứa 29/50 ca; cứ khoảng 7 người được mời mới có 1 ca thật; khoảng tin cậy 95% (Wilson) cho hai con số chính: 67-89% số ca được tìm ra, 5 đến 9 người được mời cho mỗi ca thật; chưa kiểm định trên người Việt Nam | Người ra quyết định cần cả lợi ích lẫn chi phí, đo trên dữ liệu mô hình chưa từng thấy, không phải lời quảng cáo [3] G2 |
| Tóm tắt | Bốn ô số: số hồ sơ đã chấm, rồi ba nhóm theo thứ tự Cao → Cần lưu ý → Thấp | Ba con số thì dùng ô số, không cần biểu đồ; nhóm cần chú ý nhất đứng trước |
| Câu đọc kết quả | Số hồ sơ vượt ngưỡng, nguy cơ trung bình, và nhắc rằng trên tập kiểm thử chỉ khoảng 14% người được gắn cờ thật sự bị đột quỵ (khoảng tin cậy 95%: 11-19%) | Danh sách dễ bị hiểu thành "danh sách người sắp đột quỵ"; phải nói ngay độ chính xác thật [3] G2 |
| Dòng lỗi | Hộp cảnh báo nêu số dòng + bảng "Dòng / Ghi chú" trong phần mở rộng | Người dùng biết chính xác dòng nào của tệp gốc cần sửa và sửa gì |
| Bảng kết quả | Xếp theo nguy cơ giảm dần; nhóm nguy cơ ghi bằng chữ; mọi cột gốc của người dùng được giữ | Việc cần làm là ưu tiên; trạng thái không truyền đạt bằng màu [5] |
| Tải về | Nút chính *Tải kết quả (Excel)*, nút phụ *CSV*; tệp tải về giữ thứ tự dòng gốc | Excel hiển thị đúng tiếng Việt và số thập phân trên mọi máy; giữ thứ tự để dán lại vào sổ gốc |
| Miễn trừ | Dải lưu ý đầu trang vẫn hiển thị; cuối màn hình và trong trang *Ghi chú* của tệp Excel lặp lại lưu ý | Lưu ý phải đi theo dữ liệu khi tệp rời khỏi ứng dụng |

Ô tải tệp là thành phần chuẩn của Streamlit nên nhãn bên trong nó ("Upload", "200MB per file") hiện bằng tiếng Anh; nhãn và trợ giúp phía trên do ứng dụng đặt bằng tiếng Việt.

### 4.8. Báo cáo một hồ sơ (tệp HTML)

Một trang tự chứa, đọc được trên điện thoại và in được trên giấy A4.

- **Thứ tự nội dung** lặp lại luồng của ứng dụng: lưu ý miễn trừ → con số và nhóm nguy cơ → việc nên làm → mốc so sánh → hồ sơ đã nhập → tác động của từng yếu tố → điểm mô hình đi ngược khuyến cáo → điều nên trao đổi với bác sĩ → giới hạn → nguồn.
- **Con số chính** đi kèm tần suất tự nhiên ("trong 100 người có hồ sơ tương tự...") và bảng ba nhóm có đánh dấu "◀ hồ sơ này" [8] [9].
- **Tác động của từng yếu tố** là một bảng; cột thanh ngang dùng đúng cặp màu của Bước 3 (đỏ `#ec4647` sang phải = tăng, xanh `#257de0` sang trái = giảm), và luôn có cột chữ "Hướng" cùng con số nên không phụ thuộc vào màu [5]. Trên màn hình hẹp cột thanh được ẩn, bảng vẫn đủ thông tin.
- **In ấn:** nền trắng, ẩn nút "In hoặc lưu thành PDF", không ngắt trang giữa một dòng bảng, bật in màu nền để thanh không biến mất.
- **Không có nội dung do LLM sinh:** mọi câu trong báo cáo đến từ mô hình, lược đồ và bảng khuyến cáo, nên hai lần xuất cho cùng một hồ sơ cho cùng một nội dung.

## 5. Hệ thống thị giác

### 5.1. Màu

| Vai trò | Mã màu | Dùng ở đâu |
|---|---|---|
| Mực chính | `#17212b` | Mọi văn bản chính, con số |
| Mực phụ | `#55606b` | Chú thích, câu giải thích, thẻ chưa chọn |
| Nền | `#ffffff` | Trang, khung biểu mẫu, khối kết quả |
| Nền phụ | `#f3f5f8` / `#f6f8fa` | Ô nhập, nền khi rê chuột lên thẻ |
| Viền | `#d8dee6` (ô nhập) / `#dfe4ea` (khung, đường kẻ) | Khung, ô, đường phân cách |
| Màu nhấn | `#1f4e8c` | Nút chính, liên kết, thẻ đang chọn, công tắc đang chọn, vòng tiêu điểm, biểu tượng ứng dụng - **màu nhấn duy nhất** |
| Định danh: không đột quỵ / đột quỵ | `#257de0` / `#f47230` | Biểu đồ EDA, lưới 100 chấm |
| Phân cực: giảm / trung tính / tăng | `#257de0` / `#efefef` / `#ec4647` | Biểu đồ đóng góp |
| Trạng thái: tốt / cảnh báo / nghiêm trọng | `#0aac23` / `#fbb315` / `#dc3c3d` | Ba nhóm nguy cơ - **không dùng cho việc khác** |
| Nền cảnh báo | `#fffaeb`, viền `#f1d58b` đủ bốn cạnh | Dải lưu ý đầu trang |

Mỗi màu làm đúng một nhiệm vụ: định danh, độ lớn, phân cực hoặc trạng thái. Màu trạng thái không bao giờ được tái sử dụng làm màu chuỗi dữ liệu. Ngoài các màu này, giao diện chỉ dùng trắng và xám; không có dải màu chuyển, không có màu nền trang trí.

### 5.2. Kiểm định bảng màu

Hai cặp màu biểu đồ được kiểm tra bằng công cụ tính toán (không ước lượng bằng mắt) trên nền trắng:

| Cặp màu | Tách biệt khi mù màu (ΔE, protan) | Tách biệt thị lực thường (ΔE) | Tương phản với nền | Kết luận |
|---|---|---|---|---|
| Xanh `#257de0` - Cam `#f47230` | 26,6 (yêu cầu ≥ 8) | 35,2 (yêu cầu ≥ 15) | Cam đạt 2,88 : 1, dưới mức 3 : 1 | Đạt, **với điều kiện** luôn có nhãn chữ hoặc bảng đi kèm |
| Xanh `#257de0` - Đỏ `#ec4647` | 23,1 | 34,2 | Cả hai ≥ 3 : 1 | Đạt mọi tiêu chí |

Hệ quả thiết kế: mọi nơi dùng màu cam đều có chú giải chữ, nhãn số trực tiếp hoặc bảng số liệu (lưới 100 chấm có chú giải; biểu đồ EDA có nhãn trực tiếp).

### 5.3. Chữ và khoảng cách

- Phông của hệ điều hành (Segoe UI trên Windows, phông hệ thống trên máy khác): hiển thị tốt tiếng Việt, không tải phông từ máy chủ bên ngoài.
- Thang cỡ chữ (đặt trong `config.toml`): h1 1,75rem · h2 1,375rem · h3 1,125rem · nội dung 1rem · chú thích khoảng 0,9rem; con số chính 3,6rem.
- Chữ số đều nhau (`tabular-nums`) ở mọi con số, bảng và ô số liệu để các cột thẳng hàng.
- Tiêu đề được ngắt dòng cân đối, đoạn văn tránh để một chữ lẻ ở dòng cuối (`text-wrap-style`).
- Chiều rộng nội dung tối đa 1.120px để dòng chữ không quá dài.
- Không dùng nhãn mắt (chữ nhỏ viết hoa phía trên tiêu đề): tiêu đề tự nói đủ.
- Bo góc 10px cho ô và nút, 14px cho khung lớn; khung có viền mảnh và bóng rất nhẹ.

### 5.4. Quy ước biểu đồ

| Quy ước | Chi tiết |
|---|---|
| Hình thức theo nhiệm vụ | Một con số quan trọng → con số lớn, không phải biểu đồ; so sánh có hướng → thanh phân kỳ |
| Một trục | Không dùng biểu đồ hai trục tung |
| Thanh mảnh | Đầu thanh bo 4px, gốc thanh bám trục |
| Lưới và trục chìm | Lưới mảnh `#e7e7e7`, không viền thừa |
| Nhãn trực tiếp | Số liệu ghi ngay trên thanh; không buộc người đọc dò trục |
| Chữ không mang màu chuỗi | Nhãn luôn màu mực |
| Tương tác | Rê chuột xem chi tiết; tắt thanh công cụ và kéo-thu phóng của Plotly vì không cần |
| Bản thay thế | Mỗi biểu đồ có bảng số liệu tương ứng |

Các hình trong `reports/figures/` (matplotlib) dùng cùng bảng màu và quy ước qua `viz.py`, nên báo cáo và ứng dụng trông như một hệ thống.

## 6. Ngôn ngữ

| Quy tắc | Ví dụ |
|---|---|
| Tiếng Việt thông dụng, câu ngắn, chủ động | "Điền thông tin rồi bấm **Xem kết quả**" |
| Số theo quy ước Việt Nam | `7,3%`, `1.022 hồ sơ` |
| Xác suất luôn kèm số người trên 100 | "7,3%" đi cùng "trong 100 người... ước tính khoảng 7 người" |
| Thay đổi tính bằng điểm phần trăm | "+1,8 điểm %", không viết "+1,8%" |
| "Ước tính", không "chẩn đoán" hay "dự báo chắc chắn" | "Nguy cơ ước tính" |
| Thuật ngữ kỹ thuật chỉ ở phần kỹ thuật | SHAP, AUC-PR chỉ xuất hiện trong phần mở rộng và thẻ "Về mô hình" |
| Không dọa dẫm, không trấn an quá mức | Nhóm thấp: "không có nghĩa là nguy cơ bằng 0" |
| Nhãn nút là hành động | "Xem kết quả", "Sửa hồ sơ", "Tải báo cáo", "Tiếp theo: thử thay đổi một vài yếu tố", "Chạy LIME và Anchor cho hồ sơ này" |

## 7. Khả năng tiếp cận

| Tiêu chí | Cách đáp ứng |
|---|---|
| WCAG 1.4.1 - Không chỉ dùng màu [5] | Nhóm nguy cơ: màu + hình dạng + chữ. Biểu đồ: màu + nhãn số + bảng |
| WCAG 1.4.3 - Tương phản chữ tối thiểu 4,5 : 1 [6] | Đo bằng công thức WCAG: mực chính `#17212b` đạt 16,3 : 1 trên nền trắng và 15,6 : 1 trên nền vàng của dải lưu ý; mực phụ `#55606b` đạt 6,4 : 1 và 6,2 : 1; màu nhấn `#1f4e8c` đạt 8,3 : 1 |
| WCAG 2.4.7 - Tiêu điểm nhìn thấy được | Mọi nút, thẻ và phần mở rộng có viền tiêu điểm đặc 2px màu nhấn, cách 2px. Vòng mặc định của Streamlit (quầng mờ 50%, khoảng 2,4 : 1) bị thay thế |
| Vùng bấm đủ lớn | Nút cao tối thiểu 44px; thẻ dạng viên cao 40px |
| Giảm chuyển động | Khi hệ điều hành bật "giảm chuyển động", mọi hiệu ứng (lưới chấm hiện dần, nút nhích lên khi rê chuột) đều tắt |
| Tiêu đề có cấu trúc | Mỗi màn hình có một h1 (tên màn hình hoặc "Kết quả cho hồ sơ: …"); mỗi thẻ mở đầu bằng h2; dải lưu ý có vai trò `note` và mở đầu bằng một câu in đậm |
| Trợ giúp tại chỗ | Mỗi ô nhập có chú giải (biểu tượng "?") giải thích cần nhập gì |
| Cho phép "không biết" | Lựa chọn "Không biết" cho BMI (hoặc tính BMI từ chiều cao, cân nặng); lựa chọn "Không rõ" cho hút thuốc; đường huyết nhập được theo đơn vị trên phiếu xét nghiệm |
| Không phụ thuộc rê chuột | Mọi thông tin trong chú thích khi rê chuột đều có trong bảng |
| Chủ đề sáng cố định | Màu trạng thái và biểu đồ chỉ được kiểm tra tương phản trên nền sáng |

**Chưa làm:** kiểm tra với trình đọc màn hình thật và với người dùng thật; chủ đề tối; bản địa hoá ngoài tiếng Việt.

## 8. Trạng thái và lỗi

| Tình huống | Hành vi |
|---|---|
| Chưa có mô hình đã huấn luyện | Thông báo lỗi + đúng một lệnh cần chạy |
| Chưa nhập hồ sơ | Màn hình nhập: đoạn dẫn, ba nút hồ sơ mẫu và biểu mẫu; chưa có thẻ kết quả nào |
| Lần xem kết quả đầu tiên sau khi khởi động máy chủ | Bộ giải thích SHAP và thư viện Anthropic được nạp sẵn ở nền ngay khi mô hình nạp xong, nên kết quả hiện ngay thay vì chờ vài giây |
| Tệp hàng loạt thiếu cột, rỗng, sai định dạng hoặc quá 20.000 dòng | Một thông báo lỗi nêu đúng nguyên nhân (ví dụ liệt kê các cột còn thiếu); không hiển thị bảng |
| Một số dòng trong tệp không hợp lệ | Vẫn chấm các dòng còn lại; dòng lỗi được giữ trong kết quả với trạng thái "Lỗi" và ghi chú cần sửa gì |
| Tệp hàng loạt có ô BMI trống hoặc giá trị ngoài khoảng huấn luyện | Vẫn chấm, kèm ghi chú ở dòng đó |
| Dữ liệu nhập mâu thuẫn (người lớn chọn công việc "Trẻ em") | Báo lỗi ngay khi chọn, dưới nhóm câu hỏi đó; dòng chữ cạnh nút gửi nhắc sửa; bấm gửi cũng không tính |
| Chiều cao và cân nặng cho BMI ngoài khoảng 10-70 | Dòng dưới hai ô báo ngay; bấm gửi thì hiện lỗi cạnh nút, không tính |
| Giá trị ngoài khoảng huấn luyện | Vẫn tính, kèm cảnh báo kết quả kém tin cậy |
| BMI không rõ | Không cho mô phỏng BMI, giải thích lý do |
| Chưa cấu hình API | Bước 5 hiển thị tóm tắt, gợi ý và hướng dẫn bật trợ lý |
| Lỗi mạng hoặc API khi đang trò chuyện | Thông báo tiếng Việt theo từng loại lỗi (khoá sai, chưa có quyền dùng mô hình, hết hạn mức, quá tải, mất kết nối) kèm thông điệp gốc của API; lượt hỏi được đánh dấu "chưa được trợ lý ghi nhận"; các lượt trước giữ nguyên, cho hỏi lại |
| Trợ lý từ chối, câu trả lời bị cắt, hoặc hết 6 lượt mô phỏng | Một dòng thông báo riêng cho từng trường hợp, nói rõ lượt đó có được ghi vào cuộc trò chuyện hay không và nên làm gì tiếp |
| Gửi câu hỏi mới khi trợ lý đang trả lời | Ô nhập bị khoá cho tới khi xong; nếu lượt cũ vẫn bị ngắt (bấm sang điều khiển khác), nó được ghi chú là bị gián đoạn và không được lưu |
| Mô phỏng đi ngược khuyến cáo hoặc ra ngoài khoảng dữ liệu | Vẫn hiện con số, kèm hộp cảnh báo ngay bên dưới (Bước 4) và trong dòng chú thích mô phỏng (Bước 5) |
| LIME hoặc Anchor lỗi | Cảnh báo cục bộ, phần còn lại của trang không ảnh hưởng |

## 9. Ghi chú triển khai trên Streamlit

| Vấn đề | Cách xử lý |
|---|---|
| Chủ đề | `.streamlit/config.toml`: nền sáng, màu nhấn, nền phụ, viền, bo góc, phông và thang cỡ tiêu đề [13] |
| Không có thanh bên | `initial_sidebar_state="collapsed"`, `showSidebarNavigation = false` và CSS ẩn nút mở thanh bên |
| Hai màn hình nhập / kết quả | `st.session_state["view"]` chọn màn hình; callback của *Xem kết quả*, *Sửa hồ sơ*, *Quay lại kết quả* và các nút hồ sơ mẫu đổi giá trị này trước lượt vẽ kế tiếp |
| Nút "Tiếp theo" chuyển thẻ | `st.tabs(..., key="step", on_change="rerun")` là điều khiển có trạng thái; callback của nút gán `st.session_state["step"]` bằng tên thẻ kế |
| Kiểu dáng thẻ dạng viên | Thẻ của Streamlit 1.68 dựng bằng react-aria: CSS nhắm `[role="tablist"]` và `[data-testid="stTab"][aria-selected]`, ẩn `.react-aria-SelectionIndicator` |
| Nhãn giá trị của thanh trượt bị xuống dòng từng chữ số | Dùng `text-wrap-style: pretty`, không dùng `text-wrap: pretty`: dạng viết tắt đặt lại `text-wrap-mode` và phá `white-space: nowrap` của Streamlit |
| CSS của Streamlit thắng CSS của ứng dụng | Một số luật của Streamlit có độ ưu tiên cao hơn (`.stHtml ul` thêm lề trái, vòng tiêu điểm của nút): dùng selector mạnh hơn hoặc `!important` có chú thích lý do, chỉ ở những chỗ đó |
| Khởi động nguội | `load_engine` (`st.cache_resource`) mở một luồng nền dựng sẵn bộ giải thích SHAP (khoảng 2 giây) và nạp thư viện Anthropic (vài giây); không có bước này, lần xem kết quả đầu tiên chờ khoảng 6 giây với các phần tử cũ mờ đi trên màn hình |
| `st.html` loại bỏ thẻ `<svg>` viết trực tiếp | Biểu tượng và lưới 100 chấm được nhúng dưới dạng ảnh SVG mã hoá base64 (`theme.svg_image`) |
| CSS tuỳ biến | Một khối `<style>` duy nhất trong `ui/theme.py`, mọi lớp có tiền tố `sa-` |
| Trạng thái theo hồ sơ | Khoá của các điều khiển ở Bước 4 và Bước 5 gắn với số phiên bản hồ sơ; đổi hồ sơ thì chúng tự đặt lại |
| Biểu tượng liên kết cạnh tiêu đề | Ẩn bằng CSS để giao diện gọn |
| Thanh công cụ nhà phát triển | `toolbarMode = "minimal"` |
| Giữ giá trị biểu mẫu khi biểu mẫu không được vẽ (màn hình kết quả, chế độ Nhiều hồ sơ) | Streamlit xoá trạng thái của điều khiển không được vẽ; `sections.keep_form_values` gán lại các khoá `in_*` ở mỗi lượt chạy để giữ chúng. Biểu mẫu cũng gọi hàm này, vì mỗi lúc chỉ một trong hai ô đường huyết (`in_avg_glucose_level`, `in_glucose_mmol`) và một trong hai cách nhập BMI được vẽ |
| Thanh nút dính ở đáy | Streamlit bọc mỗi container trong một `stLayoutWrapper` cao đúng bằng nó, nên `position: sticky` đặt trên lớp bọc (`[data-testid="stLayoutWrapper"]:has(> .st-key-actionbar)`), không đặt trên container: cha của lớp bọc là cả khung biểu mẫu, nhờ vậy thanh dính ở đáy màn hình khi cuộn và nằm gọn ở đáy khung khi cuộn tới cuối |
| Nút "Thử nhanh" đặt giá trị thanh trượt | Thanh trượt ở Bước 4 không truyền giá trị mặc định mà lấy từ `st.session_state` (khởi tạo bằng `setdefault`); callback của nút gán khoá `wi_*` trước lượt vẽ kế tiếp, tránh cảnh báo "giá trị đặt hai nơi" của Streamlit |
| Chấm lại tệp ở mỗi lượt chạy | Kết quả và hai tệp tải về được `st.cache_data` ghi nhớ theo nội dung tệp, tuỳ chọn và phiên bản mô hình |
| Nút tải về làm trang chạy lại | `on_click="ignore"` cho mọi nút tải |
| Kiểm thử giao diện | `streamlit.testing.v1.AppTest` chạy đầu-cuối trong `tests/test_agent_and_app.py` (luồng một hồ sơ; nhập biểu mẫu, lỗi mâu thuẫn, nút "Tiếp theo", sửa hồ sơ rồi quay lại; đường huyết theo mmol/L, BMI từ chiều cao và cân nặng; nút "Thử nhanh" và "Đặt lại như hồ sơ"; ba ô Đầu vào / Đầu ra / Dùng để, quy trình cho doanh nghiệp và đủ đường dẫn của mục Nguồn; khoảng tin cậy Wilson, câu quyền riêng tư và ghi chú khung thời gian), `tests/test_batch_and_cli.py` (chế độ Nhiều hồ sơ, nút tải báo cáo, ghi chú khung thời gian trong báo cáo) và `tests/test_assistant_safeguards.py` (cảnh báo ở Bước 4, hội thoại ở Bước 5) |
| Trả lời theo luồng mà vẫn lưu được lịch sử | Bước 5 tự ghi từng đoạn chữ và từng dòng mô phỏng vào `st.session_state` ngay khi nhận, rồi `st.rerun()` khi xong; nếu lượt chạy bị ngắt giữa chừng thì phần đã nhận vẫn còn và được ghi chú là gián đoạn |
| Nút gợi ý gửi trùng câu hỏi | Nút dùng `on_click` để xếp câu hỏi vào hàng chờ trước lượt vẽ kế tiếp; `st.chat_input(submit_mode="disable")` khoá ô nhập khi đang trả lời |

## 10. Bảng đối chiếu nhanh

Dùng khi rà soát một thay đổi giao diện:

- [ ] Miễn trừ y khoa vẫn hiển thị ở mọi trạng thái?
- [ ] Mọi xác suất có kèm tần suất hoặc mốc so sánh?
- [ ] Mọi trạng thái có biểu tượng và nhãn chữ, không chỉ màu?
- [ ] Mọi biểu đồ có bảng số liệu thay thế?
- [ ] Văn bản dùng màu mực, không dùng màu chuỗi dữ liệu?
- [ ] Số viết theo quy ước Việt Nam; thay đổi tính bằng "điểm %"?
- [ ] Có nêu giới hạn ở nơi người dùng dễ suy diễn quá mức (mô phỏng, trợ lý)?
- [ ] Trang vẫn dùng được khi thiếu API hoặc thiếu mô hình?
- [ ] Mọi tệp tải về (báo cáo, kết quả hàng loạt) có mang theo lưu ý miễn trừ và ý nghĩa các nhóm?
- [ ] Màn hình nào nhận dữ liệu của người dùng cũng nói rõ dữ liệu đó có rời khỏi máy hay không?
- [ ] Gọn: không thêm khung, nhãn hay màu nào không mang thông tin? Phần kỹ thuật vẫn thu gọn mặc định?
- [ ] Màu nhấn vẫn chỉ có một (`#1f4e8c`), và màu nhóm nguy cơ không bị dùng cho việc khác?
- [ ] Mọi nút, thẻ, phần mở rộng có viền tiêu điểm thấy được khi dùng bàn phím?
- [ ] Trang vẫn đọc được ở chiều rộng 390px (điện thoại), tiêu đề không bị đẩy xuống nửa dưới màn hình?
- [ ] Màn hình mới vẫn nói rõ đầu vào, đầu ra và dùng để làm gì? Con số hiệu quả lấy từ metadata, không viết cứng?
- [ ] Mọi khẳng định về dữ liệu, khuyến cáo, phương pháp có nguồn kèm đường dẫn?
