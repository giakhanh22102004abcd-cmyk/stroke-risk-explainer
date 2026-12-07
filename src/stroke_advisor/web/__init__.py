"""Web doanh nghiệp: sàng lọc nguy cơ đột quỵ sau đợt khám sức khỏe định kỳ.

Khác ứng dụng Streamlit (một người, một máy), phần này chạy trên máy chủ của công ty cho nhiều người dùng:

    db.py        lưu trữ SQLite: tài khoản, phiên đăng nhập, khoá API, đợt khám, người, nhật ký truy cập
    security.py  băm mật khẩu (scrypt), mã phiên, khoá API, chặn đoán mật khẩu
    service.py   chấm cả danh sách, thống kê, theo dõi mời khám, xuất Excel/CSV
    app.py       FastAPI: các trang HTML (Jinja2) và API JSON /api/v1
    __main__.py  dòng lệnh: chạy máy chủ, tạo tài khoản quản trị, tạo dữ liệu thử

Không có lời gọi mạng nào mang dữ liệu sức khỏe ra ngoài máy chủ: không trợ lý AI, không dịch vụ phân tích.
"""
