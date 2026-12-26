"""Dòng lệnh của web doanh nghiệp.

    python -m stroke_advisor.web create-admin --username quantri --full-name "Nguyễn Văn A"
    python -m stroke_advisor.web serve --host 0.0.0.0 --port 8000
    python -m stroke_advisor.web demo            # cơ sở dữ liệu thử với tài khoản và một đợt khám mẫu

Cơ sở dữ liệu mặc định: instance/stroke_web.db (đổi bằng --db hoặc biến môi trường STROKE_WEB_DB).
"""

from __future__ import annotations

import argparse
import getpass
import os
import socket
import sys
from dataclasses import replace
from pathlib import Path

from .. import config
from . import db as storage
from . import security


def _settings(path: str | None):
    from .app import Settings

    settings = Settings.from_env()
    return replace(settings, database=Path(path)) if path else settings


def _create_admin(args: argparse.Namespace) -> int:
    database = storage.Database(_settings(args.db).database)
    if database.user_by_name(args.username) is not None:
        print(f"Tên đăng nhập \"{args.username}\" đã có.", file=sys.stderr)
        return 1
    password = os.environ.get(args.password_env, "") if args.password_env else ""
    if not password:
        password = getpass.getpass("Mật khẩu: ")
        if getpass.getpass("Gõ lại mật khẩu: ") != password:
            print("Hai lần gõ không khớp.", file=sys.stderr)
            return 1
    problem = security.password_problem(password)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    database.create_user(args.username, args.full_name, storage.ROLE_ADMIN, password, must_change=False)
    database.log(None, "tao_tai_khoan", f"{args.username} (Quản trị, tạo từ dòng lệnh)")
    print(f"Đã tạo tài khoản quản trị \"{args.username}\" trong {database.path}.")
    return 0


DEMO_DB = config.PROJECT_ROOT / "instance" / "demo.db"


def demo_credentials(path: Path) -> Path:
    """Tệp ghi tên đăng nhập và mật khẩu thử, nằm cạnh cơ sở dữ liệu thử."""
    return path.with_name(path.stem + "-tai-khoan.txt")


def create_demo(path: Path) -> Path:
    """Cơ sở dữ liệu để xem thử: hai tài khoản (mật khẩu ngẫu nhiên) và một đợt khám 50 hồ sơ mẫu, 10 suất khám.

    Đợt thử dùng bộ ngưỡng cho người đang đi làm, như một đợt mới tạo trên trang web. Trả về tệp ghi tài khoản.
    """
    from ..prediction_engine import POPULATION_EMPLOYED, PredictionEngine
    from . import service

    database = storage.Database(path)
    accounts = [("quantri", "Quản trị thử", storage.ROLE_ADMIN), ("ytecongty", "Phòng y tế (thử)", storage.ROLE_STAFF)]
    lines = []
    for username, full_name, role in accounts:
        password = security.temporary_password()
        database.create_user(username, full_name, role, password, must_change=False)
        lines.append(f"{username}\t{password}\t{storage.ROLE_LABELS[role]}")
    credentials = demo_credentials(path)
    credentials.write_text("Tài khoản thử (chỉ dùng trên máy phát triển)\n" + "\n".join(lines) + "\n", encoding="utf-8")
    engine = PredictionEngine.load().for_population(POPULATION_EMPLOYED)
    filename, data = service.demo_upload(engine)
    service.import_campaign(database, engine, user=database.user_by_name("quantri"),
                            name="Khám định kỳ thử - 50 hồ sơ mẫu", exam_date="",
                            note="Dữ liệu thử: hồ sơ mẫu lấy từ dữ liệu phần mềm đã học, không phải người thật của công ty.",
                            filename=filename, data=data, slots=service.DEMO_SLOTS)
    return credentials


def _demo(args: argparse.Namespace) -> int:
    path = Path(args.db or DEMO_DB)
    if path.exists():
        print(f"{path} đã có; xoá tệp này nếu muốn tạo lại.", file=sys.stderr)
        return 1
    credentials = create_demo(path)
    print(f"Đã tạo {path}. Tên đăng nhập và mật khẩu thử: {credentials}")
    print(f"Chạy: python -m stroke_advisor.web serve --db {path}")
    return 0


def network_address() -> str:
    """Địa chỉ của máy này trong mạng nội bộ, để điện thoại cùng Wi-Fi mở được trang; rỗng khi không nối mạng."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))        # không gửi gì đi, chỉ hỏi hệ điều hành sẽ đi từ địa chỉ nào
            return str(probe.getsockname()[0])
        except OSError:
            return ""


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .app import create_app

    app = create_app(_settings(args.db))
    with app.state.db.connect() as conn:
        has_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if not has_users:
        print("Chưa có tài khoản nào. Tạo tài khoản quản trị trước:\n"
              "  python -m stroke_advisor.web create-admin --username quantri --full-name \"Họ tên\"", file=sys.stderr)
    if args.host == "0.0.0.0" and (address := network_address()):
        print(f"Máy khác và điện thoại trong cùng mạng mở: http://{address}:{args.port}")
    # Chỉ tin tiêu đề X-Forwarded-For từ proxy được khai: nếu không, mọi người dùng sau proxy (hoặc sau cổng Docker)
    # mang chung một địa chỉ IP, và việc khoá tạm theo IP sau nhiều lần đăng nhập sai sẽ chặn tất cả họ cùng lúc.
    trusted = args.forwarded_allow_ips or os.environ.get("STROKE_WEB_FORWARDED_ALLOW_IPS", "") or "127.0.0.1"
    # access_log=False: đường dẫn mô phỏng "nếu ... thì sao" mang số đo sức khỏe trong chuỗi truy vấn, nhật ký truy
    # cập của uvicorn sẽ ghi nguyên văn chúng. Nhật ký thao tác của ứng dụng (bảng audit) vẫn ghi đủ ai làm gì.
    uvicorn.run(app, host=args.host, port=args.port, proxy_headers=True, forwarded_allow_ips=trusted,
                log_level="info", access_log=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m stroke_advisor.web",
                                     description="Web sàng lọc nguy cơ đột quỵ cho doanh nghiệp.")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Chạy máy chủ web")
    serve.add_argument("--host", default="127.0.0.1", help="0.0.0.0 để máy khác trong mạng công ty truy cập")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--db", help="Đường dẫn tệp cơ sở dữ liệu")
    serve.add_argument("--forwarded-allow-ips", default="",
                       help="Địa chỉ của reverse proxy được tin để lấy IP thật của người dùng (mặc định 127.0.0.1; "
                            "hoặc biến môi trường STROKE_WEB_FORWARDED_ALLOW_IPS)")
    serve.set_defaults(handler=_serve)

    admin = sub.add_parser("create-admin", help="Tạo tài khoản quản trị (lần đầu cài đặt)")
    admin.add_argument("--username", required=True)
    admin.add_argument("--full-name", required=True)
    admin.add_argument("--password-env", help="Đọc mật khẩu từ biến môi trường này thay vì hỏi")
    admin.add_argument("--db")
    admin.set_defaults(handler=_create_admin)

    demo = sub.add_parser("demo", help="Tạo cơ sở dữ liệu thử với tài khoản và một đợt khám mẫu")
    demo.add_argument("--db", help="Mặc định instance/demo.db")
    demo.set_defaults(handler=_demo)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
