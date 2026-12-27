"""Bấm đúp một tệp là mở được ứng dụng: mo-ung-dung.cmd (Windows), và tự mở trình duyệt khi máy chủ đã trả lời."""

from __future__ import annotations

import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

pytest.importorskip("fastapi")

from stroke_advisor import cli, config  # noqa: E402
from stroke_advisor.web import __main__ as web  # noqa: E402
from test_web import admin, app, csrf  # noqa: E402, F401
from test_web_patient import save  # noqa: E402

ROOT = config.PROJECT_ROOT
START = (ROOT / "mo-ung-dung.cmd").read_text(encoding="ascii")          # có dấu thì cửa sổ lệnh hiện sai chữ


@pytest.fixture
def opened(monkeypatch) -> list[str]:
    seen: list[str] = []
    monkeypatch.setattr(web.webbrowser, "open", lambda url: seen.append(url) or True)
    return seen


@pytest.fixture
def server():
    """Một máy chủ nhỏ ở cổng còn trống; ``page`` là nội dung nó trả về."""
    class Page(BaseHTTPRequestHandler):
        page = b'<form method="post" action="/dang-nhap">'

        def do_GET(self) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(self.page)

        def log_message(self, *_: object) -> None: ...

    box = HTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=box.serve_forever, daemon=True).start()
    yield box, Page
    box.shutdown()
    box.server_close()


def test_the_browser_opens_only_when_this_app_answers(server, opened):
    box, page = server
    port = box.server_address[1]
    assert web.answering(port) and web.open_when_ready(port, 1) and opened == [f"http://127.0.0.1:{port}/dang-nhap"]
    page.page = b"mot trang khac"          # cổng đó đang là phần mềm khác
    assert not web.answering(port) and not web.open_when_ready(port, 1) and len(opened) == 1
    assert not web.answering(web.free_port(port)) and web.free_port(port) > port          # cổng bận thì sang cổng kế tiếp


def test_a_second_double_click_only_opens_the_page_again(server, opened, tmp_path, capsys):
    port = server[0].server_address[1]
    assert web.main(["serve", "--open", "--port", str(port), "--db", str(tmp_path / "khong-tao.db")]) == 0
    assert "đang chạy rồi" in capsys.readouterr().out and len(opened) == 1 and not (tmp_path / "khong-tao.db").exists()


def test_app_demo_open_passes_everything_on(monkeypatch, tmp_path):
    """Windows mở luôn tệp ghi mật khẩu thử; máy khác không có lệnh đó thì thôi."""
    shown, sent = [], []
    monkeypatch.setattr(cli.os, "startfile", shown.append, raising=False)
    monkeypatch.setattr(web, "create_demo", lambda path: path)
    monkeypatch.setattr(web, "main", lambda command: sent.append(command) or 0)
    assert cli.main(["app", "--demo", "--open", "--db", str(tmp_path / "thu.db")]) == 0
    assert "--open" in sent[0] and shown == [tmp_path / "thu-tai-khoan.txt"]
    assert cli.main(["app", "--demo", "--db", str(tmp_path / "thu.db")]) == 0 and "--open" not in sent[1] and len(shown) == 1


def test_the_double_click_file_matches_the_project():
    project, readme = (ROOT / "pyproject.toml").read_text(encoding="utf-8"), (ROOT / "README.md").read_text(encoding="utf-8")
    versions = re.search(r"for %%V in \(([\d. ]+)\)", START).group(1).split()
    assert versions[-1] == re.search(r'requires-python = ">=([\d.]+)', project).group(1) and versions[0] == "3.13" and "Python 3.10 đến 3.13" in readme
    assert "`mo-ung-dung.cmd`" in readme and "call run.cmd app --demo --open" in START and "call run.cmd setup web" in START
    # Mỗi nhãn nhảy tới đều có thật, và mọi chỗ dừng chờ phím đều bỏ qua trên máy kiểm thử tự động
    labels = set(re.findall(r"^:(\w+)", START, re.M))
    assert set(re.findall(r"goto (\w+)", START)) == labels and START.count("pause") == START.count("if not defined CI pause") == 2
    assert "mo-ung-dung.cmd" in (ROOT / ".github" / "workflows" / "windows.yml").read_text(encoding="utf-8")


def test_the_download_size_in_the_readme_is_the_real_one():
    packed = subprocess.run(["git", "archive", "--format=zip", "HEAD"], cwd=ROOT, capture_output=True)
    if packed.returncode:
        pytest.skip("không phải bản git")
    for name in ("README.md", "README.en.md"):
        told = int(re.search(r"main\.zip\) \((\d+) MB\)|Tải repo về \((\d+) MB\)", (ROOT / name).read_text(encoding="utf-8")).group(1 if name.endswith("en.md") else 2))
        assert abs(len(packed.stdout) / 1e6 - told) <= 2, name


def test_a_newcomer_sees_three_steps_until_the_first_patient_is_in(admin):
    admin.post("/dot-kham/moi", data={"csrf": csrf(admin), "demo": "1", "so_suat": "10"})
    assert "trong ba bước" in admin.get("/tong-quan").text
    save(admin)
    assert "trong ba bước" not in admin.get("/tong-quan").text
