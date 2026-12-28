"""Màn hình phòng chờ: phim tự chạy vòng, không kẹt, không có hồ sơ của ai, và chỉ mở được từ trang không gắn với ai."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR, PAGE_ASSETS

CODE = (MECHANISM_DIR / "lobby.js").read_text(encoding="utf-8")
FILMS = re.findall(r"'(\w+)'", re.search(r"const FILMS = \[(.*?)\]", CODE).group(1))


def test_the_loop_opens_with_the_emergency_and_every_film_exists():
    assert FILMS[0] == "rescue" and set(FILMS) <= {*mechanism.STORIES, *mechanism.EXTRAS} and set(mechanism.EXTRAS) <= set(FILMS) and len(FILMS) == len(set(FILMS)) == 11
    assert "Mười một phim bản ngắn" in (config.PROJECT_ROOT / "docs" / "03_web_va_quy_trinh.md").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã")
def test_the_loop_never_sticks():
    """Đi từng nhịp với một phim giả dài 40 giây: hết phim thì nghỉ, hiện bảng gọi 115, sang phim kế; máy không chạy được phim thì tự lật từng hình."""
    script = f"globalThis.window = globalThis; require({json.dumps(str(MECHANISM_DIR / 'lobby.js'))}); const {{FILMS, decide}} = globalThis.StrokeLobby;" + """
      function run(still, stray) {
        let at = 0, calling = false, mark = 0, slide = 0, began = 0, pages = 0, key = stray ? null : FILMS[0]; const seen = [];
        for (let t = .25; t < 1500; t += .25) {
          const done = key && (still ? pages >= 4 : t - began > 40), what = decide({calling, mark, slide}, {key, done, still}, FILMS[at], t);
          if (what === 'skip') { at = (at + 1) % FILMS.length; calling = false; mark = 0; } if (what === 'skip' || what === 'start') { key = FILMS[at]; began = slide = t; pages = 0; mark = 0; }
          if (what === 'rest') mark = t; if (what === 'call') { mark = t; calling = true; seen.push(FILMS[at]); } if (what === 'slide') { slide = t; pages += 1; }
        } return seen; }
      process.stdout.write(JSON.stringify([run(false, false), run(true, false), run(false, true), FILMS]));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-1500:]
    *runs, films = json.loads(done.stdout)
    for seen in runs:
        assert len(seen) > 2 * len(films) and all(key == films[i % len(films)] for i, key in enumerate(seen))          # đủ hai vòng, đúng thứ tự, không bỏ phim nào


def test_the_screen_carries_nobodys_record_and_calls_nowhere():
    assert "fetch(" not in CODE and "XMLHttpRequest" not in CODE and "http" not in CODE and {"lobby.js", "lobby.css"} <= set(PAGE_ASSETS) <= set(mechanism.ASSETS)
    assert "wakeLock" in CODE and "'Escape'" in CODE and "aria-live', 'off'" in CODE


def test_only_pages_that_belong_to_nobody_offer_it():
    assert 'href="#phong-cho"' in mechanism.section_html("/3d/", lobby=True) and "phong-cho" not in mechanism.section_html("/3d/", [("smoking", 1.0)])
    assert "if (tv) { tv.addEventListener('click', lobby);" in (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    page = (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert page.count('href="#phong-cho"') == 1


def test_the_app_shows_the_four_signs_on_that_screen(tmp_path, engine):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from stroke_advisor.web.app import Settings, create_app

    client = TestClient(create_app(Settings(database=tmp_path / "thu.db"), engine=engine))
    page = client.get("/co-che").text
    assert 'href="#phong-cho"' in page and page.count('class="signs"') == 1 and all(name in page for name, *_ in mechanism.SIGNS)


def test_both_halves_of_a_split_picture_are_even_on_a_wide_screen():
    """Kiểu chữ chung của ứng dụng giới hạn bề ngang của mọi đoạn văn; đường chia đôi khung hình cũng là một đoạn văn nên phải bỏ giới hạn đó."""
    css = (MECHANISM_DIR / "mechanism.css").read_text(encoding="utf-8")
    assert "max-width: none" in re.search(r"\.m3__pair \{[^}]*\}", css).group(0)
