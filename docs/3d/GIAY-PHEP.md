# Giấy phép của phần 3D

| Tệp | Nguồn | Giấy phép |
|---|---|---|
| `anatomy.js`, `body.js`, `poster.jpg` | Lưới giải phẫu từ [Z-Anatomy](https://www.z-anatomy.com/), bản FBX trong kho [LluisV/Z-Anatomy](https://github.com/LluisV/Z-Anatomy). Z-Anatomy dựng trên [BodyParts3D](https://lifesciencedb.jp/bp3d/) của The Database Center for Life Science | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.vi) |
| `three.slim.min.js` | [three.js](https://github.com/mrdoob/three.js) r187, chỉ gồm các lớp được dùng | MIT |
| `vessel.js`, `mechanism.js`, `player.js`, `review.js`, `mechanism.css`, `review.css` | Viết cho dự án này | Giấy phép của dự án |

Ghi công theo yêu cầu của tác giả:

- "BodyParts3D - The Database Center for Life Science - CC-BY-SA 2.1 Japan"
- "Z-Anatomy - The open source atlas of anatomy - CC-BY-SA 4.0"

Ba tệp ở dòng đầu là bản phái sinh của Z-Anatomy, nên cũng mang giấy phép CC BY-SA 4.0: ai dùng lại, kể cả bản đã sửa, thì ghi
công như trên và giữ nguyên giấy phép.

Đã sửa so với bản gốc (`scripts/09_anatomy.py`):

- chọn não, sọ, tim, phổi, gan, tụy, thận, tuyến thượng thận, các động mạch lên não và mạch lớn trong thân người; giảm số tam giác; đổi tên sang tiếng Việt;
- thu động mạch cảnh chung và cảnh ngoài về đường kính thường gặp (bản gốc 8,4 mm và 5,8 mm, còn 6,8 mm và 4,6 mm);
- dựng lại lớp da thành một mặt liền, bỏ phần dưới hông; tệp chỉ giữ nửa trái, trang soi gương ra nửa phải;
- lấy đường tâm của đường vận động, dây mặt, dây giữa, dây trụ, dây quay và tuỷ sống;
- tính thêm bóng tiếp xúc, khoảng cách theo dòng máu và vùng não do động mạch não giữa trái nuôi.

Trong lúc chạy, trang thêm đỉnh để mọi bề mặt tròn trịa, làm mịn quả tim, các đốt sống cổ, xương móng và lớp da ở đỉnh đầu, cổ, thân, nắn lớp da theo giới tính và BMI của người xem, giơ hai tay, kéo trễ khoé miệng ở cảnh yếu liệt, và dựng thêm vài thứ không có trong bản gốc: lòng mạch mở, mảng xơ vữa cùng tinh thể cholesterol và tế bào bọt, hồng cầu và các hạt trong máu (vẽ
to hơn thật), sợi cơ và mao mạch phóng to 1.000 lần (insulin, đường và cửa cho đường vẽ to hơn nữa), thành động mạch cảnh phóng to 500 lần (hạt mỡ và móc giữ bạch cầu vẽ to hơn nữa), động mạch nhỏ ở cẳng tay phóng to 500 lần, mặt tế bào gan phóng to 100.000 lần, túi phổi, mô mỡ và cầu thận phóng to 500 lần, tế bào não phóng to 2.000 lần (hạt oxy vẽ to hơn nữa), cục máu đông phóng to 4.000 lần (sợi tơ vẽ dày hơn nữa), máu đứng yên trong tiểu nhĩ, mạch nhỏ trong não, mạch vành và cơ tim, cục máu đông, hai lá của van hai lá, mỡ trên mặt tim, hai động mạch phổi từ gốc tới rốn phổi, chỗ hẹp ở mạch vành, đại tràng ngang và tấm mỡ trong bụng, các động mạch đậu vân bên trái (thay cho mẩu gốc trong lưới), và độ tách của hai nhánh động mạch cảnh cho dễ nhìn. Thời gian
cũng được rút lại: mảng xơ vữa lớn dần trong hàng chục năm, trên hình chỉ còn vài giây.
