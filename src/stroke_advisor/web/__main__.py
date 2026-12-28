"""Dòng lệnh của web doanh nghiệp.

    python -m stroke_advisor.web create-admin --username quantri --full-name "Nguyễn Văn A"
    python -m stroke_advisor.web serve --host 0.0.0.0 --port 8000
    python -m stroke_advisor.web demo            # cơ sở dữ liệu thử với tài khoản và một đợt khám mẫu
    python -m stroke_advisor.web backup --to D:/sao-luu        # sao lưu ngay, máy chủ vẫn chạy
    python -m stroke_advisor.web restore sao-luu/stroke_web-20261227.db

Cơ sở dữ liệu mặc định: instance/stroke_web.db (đổi bằng --db hoặc biến môi trường STROKE_WEB_DB).
"""

from __future__ import annotations

import argparse
import getpass
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from dataclasses import replace
from pathlib import Path

from .. import config
from ..formatting import utf8_console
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

    engine = PredictionEngine.load().for_population(POPULATION_EMPLOYED)          # nạp trước: mô hình hỏng thì dừng ở đây, không để lại cơ sở dữ liệu dở dang
    database = storage.Database(path)
    accounts = [("quantri", "Quản trị thử", storage.ROLE_ADMIN), ("ytecongty", "Phòng y tế (thử)", storage.ROLE_STAFF)]
    lines = []
    for username, full_name, role in accounts:
        password = security.temporary_password()
        database.create_user(username, full_name, role, password, must_change=False)
        lines.append(f"{username}\t{password}\t{storage.ROLE_LABELS[role]}")
    credentials = demo_credentials(path)
    credentials.write_text("Tài khoản thử (chỉ dùng trên máy phát triển)\n" + "\n".join(lines) + "\n", encoding="utf-8")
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


def _backup(args: argparse.Namespace) -> int:
    database = storage.Database(_settings(args.db).database)
    folder = Path(args.to) if args.to else backup_folder(database)
    target = database.backup(folder / f"{database.path.stem}-{storage.here():%Y%m%d-%H%M%S}.db")
    print(f"Đã sao lưu vào {target}. Tệp này chứa hồ sơ sức khỏe: hãy cất ở nơi khoá được.")
    return 0


def _restore(args: argparse.Namespace) -> int:
    database = storage.Database(_settings(args.db).database)
    try:
        before = database.restore(args.file)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    database.log(None, "phuc_hoi", Path(args.file).name)
    print(f"Đã phục hồi từ {args.file}. Dữ liệu ngay trước đó nằm ở {before}. Mọi người cần đăng nhập lại.")
    return 0


def backup_folder(database: storage.Database) -> Path:
    """Nơi để bản sao hằng ngày khi không khai nơi khác: thư mục sao-luu cạnh cơ sở dữ liệu."""
    return database.path.parent / "sao-luu"


def keep_backing_up(database: storage.Database, folder: Path, every: float = 3600) -> None:
    """Chạy nền cùng máy chủ: mỗi giờ xem hôm nay đã có bản sao chưa. Lỗi thì báo ra và giờ sau thử lại, không làm dừng máy chủ."""
    while True:
        try:
            if made := database.daily_backup(folder):
                print(f"Đã sao lưu vào {made}.")
        except Exception as error:  # noqa: BLE001 - đĩa đầy, ổ mạng rớt... đều không được làm sập ứng dụng
            print(f"Chưa sao lưu được vào {folder}: {error}", file=sys.stderr)
        time.sleep(every)


def network_address() -> str:
    """Địa chỉ của máy này trong mạng nội bộ, để điện thoại cùng Wi-Fi mở được trang; rỗng khi không nối mạng."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))        # không gửi gì đi, chỉ hỏi hệ điều hành sẽ đi từ địa chỉ nào
            return str(probe.getsockname()[0])
        except OSError:
            return ""


def answering(port: int) -> bool:
    """Ứng dụng này đã trả lời ở cổng ``port`` của máy này chưa."""
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))          # máy công ty có proxy thì cũng hỏi thẳng máy này
    try:
        with direct.open(f"http://127.0.0.1:{port}/dang-nhap", timeout=2) as page:
            return b'action="/dang-nhap"' in page.read()
    except OSError:
        return False


def free_port(port: int) -> int:
    """Cổng còn trống đầu tiên từ ``port`` trở đi: máy đang có phần mềm khác giữ cổng 8000 thì vẫn mở được."""
    for it in range(port, port + 20):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", it))
                return it
            except OSError:
                continue
    return port


def open_when_ready(port: int, tries: int = 240) -> bool:
    """Đợi máy chủ trả lời rồi mở trang đăng nhập bằng trình duyệt của máy này; cho người bấm đúp mo-ung-dung.cmd."""
    for _ in range(tries):
        if answering(port):
            return webbrowser.open(f"http://127.0.0.1:{port}/dang-nhap")
        time.sleep(.5)
    return False


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .app import create_app

    if args.open and answering(args.port):
        print("Ứng dụng đang chạy rồi, chỉ mở thêm trang.")
        open_when_ready(args.port, 1)
        return 0
    if args.open:
        args.port = free_port(args.port)
    settings = _settings(args.db)
    if args.backup_dir != "khong":
        settings = replace(settings, backups=Path(args.backup_dir) if args.backup_dir else settings.backups or settings.database.parent / "sao-luu")
    app = create_app(settings)
    with app.state.db.connect() as conn:
        has_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if not has_users:
        print("Chưa có tài khoản nào. Tạo tài khoản quản trị trước:\n"
              "  python -m stroke_advisor.web create-admin --username quantri --full-name \"Họ tên\"", file=sys.stderr)
    if args.host == "0.0.0.0" and (address := network_address()):
        print(f"Máy khác và điện thoại trong cùng mạng mở: http://{address}:{args.port}")
    print(f"Màn hình phòng chờ, phim tự chạy: http://localhost:{args.port}/co-che#phong-cho")
    # Chỉ tin tiêu đề X-Forwarded-For từ proxy được khai: nếu không, mọi người dùng sau proxy (hoặc sau cổng Docker)
    # mang chung một địa chỉ IP, và việc khoá tạm theo IP sau nhiều lần đăng nhập sai sẽ chặn tất cả họ cùng lúc.
    trusted = args.forwarded_allow_ips or os.environ.get("STROKE_WEB_FORWARDED_ALLOW_IPS", "") or "127.0.0.1"
    if settings.backups:
        threading.Thread(target=keep_backing_up, args=(app.state.db, settings.backups), daemon=True, name="sao-luu").start()
    if args.open:
        threading.Thread(target=open_when_ready, args=(args.port,), daemon=True, name="mo-trang").start()
    # access_log=False: đường dẫn mô phỏng "nếu ... thì sao" mang số đo sức khỏe trong chuỗi truy vấn, nhật ký truy
    # cập của uvicorn sẽ ghi nguyên văn chúng. Nhật ký thao tác của ứng dụng (bảng audit) vẫn ghi đủ ai làm gì.
    uvicorn.run(app, host=args.host, port=args.port, proxy_headers=True, forwarded_allow_ips=trusted,
                log_level="info", access_log=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_console()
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
    serve.add_argument("--backup-dir", default="", help="Nơi để bản sao lưu mỗi ngày (mặc định: thư mục sao-luu cạnh cơ sở dữ liệu; nên là "
                                                        "một ổ khác). Ghi 'khong' để tắt")
    serve.add_argument("--open", action="store_true", help="Tự mở trang bằng trình duyệt của máy này")
    serve.set_defaults(handler=_serve)

    backup = sub.add_parser("backup", help="Sao lưu ngay, không cần tắt máy chủ")
    backup.add_argument("--to", help="Thư mục để bản sao (mặc định: thư mục sao-luu cạnh cơ sở dữ liệu)")
    backup.add_argument("--db")
    backup.set_defaults(handler=_backup)

    restore = sub.add_parser("restore", help="Đưa dữ liệu của một bản sao lưu trở lại")
    restore.add_argument("file", help="Tệp .db đã sao lưu")
    restore.add_argument("--db")
    restore.set_defaults(handler=_restore)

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
