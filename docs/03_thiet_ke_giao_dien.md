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
| P1 | **Một việc mỗi bước, theo trình tự** | Năm bước đánh số: nhập → kết quả → vì sao → thử thay đổi → hỏi | [3] [4] |
| P2 | **Nói rõ hệ thống làm được gì và tốt đến đâu ngay từ đầu** | Cảnh báo cố định đầu trang; thẻ "Về mô hình và dữ liệu" nêu thước đo và giới hạn | [3] G1-G2, [4] |
| P3 | **Không bao giờ đưa kết quả mà không kèm lý do** | Bước 3 nằm ngay sau kết quả; mỗi yếu tố có số đóng góp và nguồn y khoa | [4] |
| P4 | **Cảnh báo sức khỏe phải nổi bật và tự đứng được** | Hộp cảnh báo kiểu NHS: tiêu đề ngắn có chữ "quan trọng", nền vàng, nội dung ngắn gọn, chỉ một hộp trên trang (NHS khuyên tối đa hai) | [1] |
| P5 | **Truyền đạt nguy cơ bằng nhiều dạng** | Phần trăm + số người trên 100 + lưới 100 chấm + nhóm định tính bằng chữ | [7] [8] [9] |
| P6 | **Luôn có mốc so sánh** | Vạch "trung bình" trên thang; ba ô so sánh với quần thể và tần suất thật | [8] [10] |
| P7 | **Không truyền đạt chỉ bằng màu** | Mỗi nhóm nguy cơ có màu + biểu tượng hình dạng riêng + nhãn chữ | [5] |
| P8 | **Chữ đủ tương phản; chữ không mang màu của dữ liệu** | Chữ luôn dùng mực `#191919` / `#666666`; màu chỉ nằm trên thanh, viền, biểu tượng | [6] [13] |
| P9 | **Cho người dùng tự thử** | Bước 4: thanh trượt, kết quả cập nhật tức thì | [4] |
| P10 | **Thừa nhận khi hệ thống có thể sai** | Nhãn "Trái với khuyến cáo", cảnh báo giá trị ngoài phạm vi huấn luyện, ghi chú "tương quan không phải nhân quả" | [3] G10-G11, [4], [11] |
| P11 | **Minh bạch về AI và dữ liệu** | Bước 5 ghi rõ mô hình ngôn ngữ nào, dữ liệu nào được gửi đi, và hiển thị mỗi lần trợ lý chạy mô phỏng | [3] [12] |
| P12 | **Hỏng một phần thì vẫn dùng được** | Thiếu mô hình: hướng dẫn chạy pipeline. Thiếu API: tóm tắt + gợi ý thay cho hội thoại | [3] G10 |

## 3. Kiến trúc thông tin

```text
┌─────────────────────────┬──────────────────────────────────────────────────────┐
│ THANH BÊN               │ TIÊU ĐỀ + mô tả một câu                              │
│ (•) Một hồ sơ ( ) Nhiều │ ┌──────────────────────────────────────────────────┐ │
│ Bước 1 · Hồ sơ sức khỏe │ │ ⚠ Công cụ tham khảo, không phải chẩn đoán ...    │ │
│                         │ └──────────────────────────────────────────────────┘ │
│  Thông tin cơ bản       │                                                      │
│   Tuổi, Giới tính       │ [Bước 2 · Kết quả] [Bước 3 · Vì sao?] [Bước 4 · Thử  │
│  Bệnh nền               │  thay đổi] [Bước 5 · Hỏi trợ lý AI]  [Về mô hình...] │
│   Huyết áp, Bệnh tim    │ ──────────────────────────────────────────────────── │
│  Chỉ số sức khỏe        │                                                      │
│   Đường huyết, BMI      │              nội dung của thẻ đang chọn              │
│  Lối sống và hoàn cảnh  │                                                      │
│   Hút thuốc, Công việc… │                                                      │
│                         │                                                      │
│ [ Ước tính nguy cơ ]    │                                                      │
│ ▸ Dùng thử hồ sơ mẫu    │                                                      │
└─────────────────────────┴──────────────────────────────────────────────────────┘
```

**Vì sao đầu vào ở thanh bên, đầu ra ở vùng chính.** Hồ sơ luôn nhìn thấy được khi đọc kết quả, nên người dùng sửa một ô và xem thay đổi mà không phải quay lại trang trước. Các công cụ tính nguy cơ lâm sàng phổ biến cũng giữ ô nhập và kết quả trên cùng một màn hình [10].

**Vì sao dùng thẻ đánh số.** Thứ tự thẻ là thứ tự câu hỏi tự nhiên của người dùng: *Tôi được bao nhiêu? → Vì sao? → Tôi làm gì được? → Tôi còn thắc mắc.* Thẻ kỹ thuật ("Về mô hình và dữ liệu") đặt cuối và không đánh số vì không thuộc luồng chính.

**Biểu mẫu có nút gửi.** Kết quả chỉ tính lại khi bấm "Ước tính nguy cơ", tránh con số nhảy liên tục khi đang gõ.

**Hai chế độ làm việc, một công tắc.** Đầu thanh bên có công tắc *Một hồ sơ / Nhiều hồ sơ*. Hai việc này có đầu vào khác hẳn nhau (biểu mẫu so với tệp) nên được tách thành hai chế độ thay vì thêm một thẻ thứ sáu vào luồng năm bước: ở chế độ *Nhiều hồ sơ* thanh bên chỉ còn lời dẫn ngắn và vùng chính dành trọn cho việc tải tệp và đọc bảng kết quả (mục 4.7). Chuyển chế độ không làm mất hồ sơ đang nhập dở hay kết quả đang xem.

## 4. Đặc tả từng màn hình

### 4.1. Trạng thái ban đầu (chưa có hồ sơ)

- Ba ô "Bắt đầu như thế nào?" tóm tắt luồng.
- Ba nút hồ sơ mẫu để xem ngay một kết quả mà không cần nhập liệu - cách thử ít cam kết giúp người dùng mới làm quen [4].
- Không hiển thị thẻ kết quả rỗng.

### 4.2. Bước 2 · Kết quả

```text
┌───────────────────────────────────────────────┬──────────────────────┐
│ NGUY CƠ ĐỘT QUỴ ƯỚC TÍNH                      │ HÌNH DUNG TRÊN 100   │
│ 7,3%                      ← con số chính 4rem │ NGƯỜI                │
│ (▲ Nhóm nguy cơ: Cần lưu ý)   ← viên nhãn     │  ● ● ● ● ● ● ● ● ● ● │
│ Trong 100 người có hồ sơ tương tự, mô hình    │  ● ● ● ● ● ● ● ● ● ● │
│ ước tính khoảng 7 người bị đột quỵ.           │  ...  lưới 10 × 10   │
│                                               │                      │
│      ○ trung bình     ▌Hồ sơ này: 7,3%        │  ● 7 người bị đột quỵ│
│ ▬▬▬▬▬▬▬▬▬▬ ▬▬▬▬▬▬▬▬▬▬ ▬▬▬▬▬▬▬▬▬▬              │  ● 93 người không    │
│ ✔ Thấp     ▲ Cần lưu ý  ⬣ Cao                 │                      │
└───────────────────────────────────────────────┴──────────────────────┘
┌──────────────────┐ ┌──────────────────────┐ ┌───────────────────────┐
│ So với mức       │ │ Vị trí trong quần thể│ │ Thực tế ở nhóm        │
│ trung bình       │ │ tham chiếu           │ │ "Cần lưu ý"           │
└──────────────────┘ └──────────────────────┘ └───────────────────────┘
┌─ Thẻ hướng dẫn theo nhóm nguy cơ ────────────────────────────────────┐
│ ▲ Nên trao đổi với bác sĩ trong lần khám tới                         │
└──────────────────────────────────────────────────────────────────────┘
```

| Thành phần | Quy cách | Lý do |
|---|---|---|
| Con số chính | Một con số duy nhất, cỡ 4rem, chữ số đều nhau (tabular) | Một màn hình - một thông điệp; mọi thứ khác phục vụ việc hiểu con số này |
| Câu tần suất | "Trong 100 người có hồ sơ tương tự, mô hình ước tính khoảng *n* người bị đột quỵ" | Số đếm trên một mẫu số cố định dễ hình dung hơn phần trăm; kết hợp chữ và số giúp người ít quen số liệu [8] [9] |
| Lưới 100 chấm | 10 × 10, chấm cam = bị đột quỵ, chú giải ghi cả hai con số (bị / không bị) | Biểu đồ biểu tượng giúp người có kỹ năng số thấp hiểu nguy cơ chính xác hơn [7]; hiển thị cả hai con số cho mức hiểu cao nhất [9] |
| Viên nhãn nhóm | Biểu tượng + chữ, viền màu nhóm, chữ màu mực | P7, P8 |
| Thang ba đoạn | Ba đoạn bằng nhau, vạch "Hồ sơ này" và vòng tròn rỗng "trung bình" | Cho thấy vị trí tương đối và khoảng cách tới ngưỡng; nguy cơ luôn cần bối cảnh so sánh [8] |
| Ba ô so sánh | So với trung bình · phân vị · tần suất thật ở nhóm | Mốc so sánh; ô thứ ba là số đo trên tập kiểm thử, không phải lời hứa của mô hình |
| Thẻ hướng dẫn | Viền trên màu nhóm, biểu tượng, tiêu đề nêu việc nên làm, một đoạn ngắn | Mượn cấu trúc của "care card" NHS: tiêu đề là một lời kêu gọi hành động rõ ràng, không dựa vào màu để truyền đạt mức độ [2] |
| Cảnh báo ngoài phạm vi | Hiện khi giá trị nhập vượt khoảng dữ liệu huấn luyện | P10 |

**Ba nhóm nguy cơ.**

| Nhóm | Màu | Biểu tượng | Ý nghĩa vận hành |
|---|---|---|---|
| Thấp | `#0aac23` | Hình tròn có dấu tích | Dưới ngưỡng sàng lọc |
| Cần lưu ý | `#fbb315` | Hình tam giác có dấu chấm than | Từ ngưỡng sàng lọc (recall 80%) |
| Cao | `#dc3c3d` | Hình bát giác có dấu chấm than | Từ ngưỡng nhóm cao (recall 50%) |

**Điểm lệch có chủ ý so với hướng dẫn của NHS.** NHS khuyên dùng care card (không phải hộp cảnh báo) khi cần bảo người dùng tìm trợ giúp y tế, và không dùng care card cho thông tin chung [1] [2]. Ứng dụng này lệch ở hai chỗ: thẻ của nhóm "Thấp" mang thông tin chung chứ không kêu gọi đi khám, và lời nhắc gọi cấp cứu 115 nằm trong hộp cảnh báo đầu trang. Lý do: ứng dụng không phải trang triệu chứng, cần một khối hướng dẫn nhất quán cho cả ba nhóm, và lời nhắc cấp cứu phải hiện ở mọi trạng thái của trang.

Ba hình dạng khác nhau để phân biệt được cả khi in đen trắng hoặc với người mù màu [5]. Tên nhóm giữa là "Cần lưu ý" thay cho "Trung bình" để không bị nhầm với "mức trung bình của quần thể".

**Tải báo cáo.** Cuối Bước 2 có nút *Tải báo cáo (HTML)* - bản đóng gói của Bước 2 và Bước 3 để lưu, in hoặc mang đi khám (mục 4.8).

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
- Hộp thông tin ở đầu thẻ nêu rõ: đây là mô phỏng trên mô hình, không phải bằng chứng nhân quả.
- Kết quả: hai con số trước → sau, chênh lệch bằng chữ ("Giảm 1,0 điểm %"), biểu đồ hai thanh có vạch ngưỡng, câu cho biết nhóm nguy cơ có đổi không, bảng các yếu tố đã đổi.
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

### 4.7. Chế độ Nhiều hồ sơ

Dành cho người cần chấm cả một danh sách (ví dụ một đợt khám sàng lọc) thay vì nhập tay từng người.

| Thành phần | Thiết kế | Lý do |
|---|---|---|
| Lời dẫn | Một đoạn: tệp cần gì, ứng dụng trả về gì, và câu "tệp được xử lý ngay trên máy, **không** gửi cho trợ lý AI" | Dữ liệu sức khỏe của nhiều người: nói rõ dữ liệu đi đâu trước khi người dùng tải lên [3] [12] |
| Tải tệp | Một ô tải tệp (`.csv`, `.xlsx`) và một ô đánh dấu "Kèm các yếu tố ảnh hưởng chính" | Một hành động chính; tuỳ chọn duy nhất có giải thích chi phí thời gian |
| "Chưa có tệp?" | Nút tải tệp mẫu và nút "Xem thử với 50 hồ sơ có sẵn" | Lối thử ít cam kết, tương tự hồ sơ mẫu ở màn hình chào [4] |
| Hướng dẫn cột | Phần mở rộng với bảng sinh từ lược đồ: cột, ý nghĩa, giá trị hợp lệ | Không bao giờ lệch với phép kiểm tra thật |
| Tóm tắt | Bốn ô số: số hồ sơ đã chấm, rồi ba nhóm theo thứ tự Cao → Cần lưu ý → Thấp | Ba con số thì dùng ô số, không cần biểu đồ; nhóm cần chú ý nhất đứng trước |
| Câu đọc kết quả | Số hồ sơ vượt ngưỡng, nguy cơ trung bình, và nhắc rằng trên tập kiểm thử chỉ khoảng 14% người được gắn cờ thật sự bị đột quỵ | Danh sách dễ bị hiểu thành "danh sách người sắp đột quỵ"; phải nói ngay độ chính xác thật [3] G2 |
| Dòng lỗi | Hộp cảnh báo nêu số dòng + bảng "Dòng / Ghi chú" trong phần mở rộng | Người dùng biết chính xác dòng nào của tệp gốc cần sửa và sửa gì |
| Bảng kết quả | Xếp theo nguy cơ giảm dần; nhóm nguy cơ ghi bằng chữ; mọi cột gốc của người dùng được giữ | Việc cần làm là ưu tiên; trạng thái không truyền đạt bằng màu [5] |
| Tải về | Nút chính *Tải kết quả (Excel)*, nút phụ *CSV*; tệp tải về giữ thứ tự dòng gốc | Excel hiển thị đúng tiếng Việt và số thập phân trên mọi máy; giữ thứ tự để dán lại vào sổ gốc |
| Miễn trừ | Hộp cảnh báo đầu trang vẫn hiển thị; cuối màn hình và trong trang *Ghi chú* của tệp Excel lặp lại lưu ý | Lưu ý phải đi theo dữ liệu khi tệp rời khỏi ứng dụng |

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
| Mực chính | `#191919` | Mọi văn bản chính, con số |
| Mực phụ | `#666666` | Chú thích, nhãn trục |
| Nền | `#ffffff` | Trang |
| Nền phụ | `#f4f6f9` | Thanh bên, ô nhập |
| Viền | `#e1e4e8` | Thẻ, ô |
| Màu nhấn | `#1b64be` | Nút chính, liên kết, thẻ đang chọn |
| Định danh: không đột quỵ / đột quỵ | `#257de0` / `#f47230` | Biểu đồ EDA, lưới 100 chấm |
| Phân cực: giảm / trung tính / tăng | `#257de0` / `#efefef` / `#ec4647` | Biểu đồ đóng góp |
| Trạng thái: tốt / cảnh báo / nghiêm trọng | `#0aac23` / `#fbb315` / `#dc3c3d` | Ba nhóm nguy cơ - **không dùng cho việc khác** |
| Nền cảnh báo | `#fff8e6`, viền trái `#fbb315` | Hộp miễn trừ |

Mỗi màu làm đúng một nhiệm vụ: định danh, độ lớn, phân cực hoặc trạng thái. Màu trạng thái không bao giờ được tái sử dụng làm màu chuỗi dữ liệu.

### 5.2. Kiểm định bảng màu

Hai cặp màu biểu đồ được kiểm tra bằng công cụ tính toán (không ước lượng bằng mắt) trên nền trắng:

| Cặp màu | Tách biệt khi mù màu (ΔE, protan) | Tách biệt thị lực thường (ΔE) | Tương phản với nền | Kết luận |
|---|---|---|---|---|
| Xanh `#257de0` - Cam `#f47230` | 26,6 (yêu cầu ≥ 8) | 35,2 (yêu cầu ≥ 15) | Cam đạt 2,88 : 1, dưới mức 3 : 1 | Đạt, **với điều kiện** luôn có nhãn chữ hoặc bảng đi kèm |
| Xanh `#257de0` - Đỏ `#ec4647` | 23,1 | 34,2 | Cả hai ≥ 3 : 1 | Đạt mọi tiêu chí |

Hệ quả thiết kế: mọi nơi dùng màu cam đều có chú giải chữ, nhãn số trực tiếp hoặc bảng số liệu (lưới 100 chấm có chú giải; biểu đồ EDA có nhãn trực tiếp).

### 5.3. Chữ và khoảng cách

- Phông hệ thống (sans-serif), không tải phông ngoài.
- Thang cỡ chữ: tiêu đề trang 1,9rem · con số chính 4rem · tiêu đề mục (h4) · nội dung · chú thích 0,82-0,9rem.
- Chiều rộng nội dung tối đa 1.180px để dòng chữ không quá dài.
- Nhãn mắt ("NGUY CƠ ƯỚC TÍNH") viết hoa, giãn chữ, màu mực phụ.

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
| Tiếng Việt thông dụng, câu ngắn, chủ động | "Điền thông tin rồi bấm **Ước tính nguy cơ**" |
| Số theo quy ước Việt Nam | `7,3%`, `1.022 hồ sơ` |
| Xác suất luôn kèm số người trên 100 | "7,3%" đi cùng "trong 100 người... ước tính khoảng 7 người" |
| Thay đổi tính bằng điểm phần trăm | "+1,8 điểm %", không viết "+1,8%" |
| "Ước tính", không "chẩn đoán" hay "dự báo chắc chắn" | "Nguy cơ ước tính" |
| Thuật ngữ kỹ thuật chỉ ở phần kỹ thuật | SHAP, AUC-PR chỉ xuất hiện trong phần mở rộng và thẻ "Về mô hình" |
| Không dọa dẫm, không trấn an quá mức | Nhóm thấp: "không có nghĩa là nguy cơ bằng 0" |
| Nhãn nút là hành động | "Ước tính nguy cơ", "Chạy LIME và Anchor cho hồ sơ này" |

## 7. Khả năng tiếp cận

| Tiêu chí | Cách đáp ứng |
|---|---|
| WCAG 1.4.1 - Không chỉ dùng màu [5] | Nhóm nguy cơ: màu + hình dạng + chữ. Biểu đồ: màu + nhãn số + bảng |
| WCAG 1.4.3 - Tương phản chữ tối thiểu 4,5 : 1 [6] | Mực `#191919` và `#666666` trên nền trắng và nền cảnh báo đều vượt ngưỡng |
| Tiêu đề có cấu trúc | Mỗi thẻ mở đầu bằng tiêu đề mục; hộp cảnh báo có tiêu đề riêng theo khuyến nghị của NHS [1] |
| Trợ giúp tại chỗ | Mỗi ô nhập có chú giải (biểu tượng "?") giải thích cần nhập gì |
| Cho phép "không biết" | Ô "Tôi không biết BMI của mình"; lựa chọn "Không rõ" cho hút thuốc |
| Không phụ thuộc rê chuột | Mọi thông tin trong chú thích khi rê chuột đều có trong bảng |
| Chủ đề sáng cố định | Màu trạng thái và biểu đồ chỉ được kiểm tra tương phản trên nền sáng |

**Chưa làm:** kiểm tra với trình đọc màn hình thật và với người dùng thật; chủ đề tối; bản địa hoá ngoài tiếng Việt.

## 8. Trạng thái và lỗi

| Tình huống | Hành vi |
|---|---|
| Chưa có mô hình đã huấn luyện | Thông báo lỗi + đúng một lệnh cần chạy |
| Chưa nhập hồ sơ | Màn hình chào với ba bước, hồ sơ mẫu và lời nhắc về chế độ Nhiều hồ sơ |
| Tệp hàng loạt thiếu cột, rỗng, sai định dạng hoặc quá 20.000 dòng | Một thông báo lỗi nêu đúng nguyên nhân (ví dụ liệt kê các cột còn thiếu); không hiển thị bảng |
| Một số dòng trong tệp không hợp lệ | Vẫn chấm các dòng còn lại; dòng lỗi được giữ trong kết quả với trạng thái "Lỗi" và ghi chú cần sửa gì |
| Tệp hàng loạt có ô BMI trống hoặc giá trị ngoài khoảng huấn luyện | Vẫn chấm, kèm ghi chú ở dòng đó |
| Dữ liệu nhập mâu thuẫn (người lớn chọn công việc "Trẻ em") | Báo lỗi ngay tại biểu mẫu, không tính |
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
| Chủ đề | `.streamlit/config.toml`: nền sáng, màu nhấn, nền phụ [13] |
| `st.html` loại bỏ thẻ `<svg>` viết trực tiếp | Biểu tượng và lưới 100 chấm được nhúng dưới dạng ảnh SVG mã hoá base64 (`theme.svg_image`) |
| CSS tuỳ biến | Một khối `<style>` duy nhất trong `ui/theme.py`, mọi lớp có tiền tố `sa-` |
| Trạng thái theo hồ sơ | Khoá của các điều khiển ở Bước 4 và Bước 5 gắn với số phiên bản hồ sơ; đổi hồ sơ thì chúng tự đặt lại |
| Biểu tượng liên kết cạnh tiêu đề | Ẩn bằng CSS để giao diện gọn |
| Thanh công cụ nhà phát triển | `toolbarMode = "minimal"` |
| Giữ giá trị biểu mẫu khi sang chế độ Nhiều hồ sơ | Streamlit xoá trạng thái của điều khiển không được vẽ; `mode_switch` gán lại các khoá `in_*` ở mỗi lượt chạy để giữ chúng |
| Chấm lại tệp ở mỗi lượt chạy | Kết quả và hai tệp tải về được `st.cache_data` ghi nhớ theo nội dung tệp, tuỳ chọn và phiên bản mô hình |
| Nút tải về làm trang chạy lại | `on_click="ignore"` cho mọi nút tải |
| Kiểm thử giao diện | `streamlit.testing.v1.AppTest` chạy đầu-cuối trong `tests/test_agent_and_app.py` (luồng một hồ sơ), `tests/test_batch_and_cli.py` (chế độ Nhiều hồ sơ, nút tải báo cáo) và `tests/test_assistant_safeguards.py` (cảnh báo ở Bước 4, hội thoại ở Bước 5) |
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
