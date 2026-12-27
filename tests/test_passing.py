"""Dấu hiệu tự hết sau vài phút (thiếu máu não thoáng qua): phim cho mọi người, câu chữ đúng nguồn, và hình cho thấy tay trở lại như cũ."""

from __future__ import annotations

import re

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
FILM = mechanism.PASSING


def scene(name: str) -> str:
    start = SCENE.index(f"{{key: '{name}'")
    return SCENE[start:SCENE.index("]]}", start)]


def test_the_message_is_go_now_even_when_it_is_gone():
    first, middle, last = FILM.beats
    assert "tự hết" in first.say and "Đi bệnh viện ngay, dù đã hết." == last.say and (last.leave, last.pair) == ("Ở nhà chờ", "Đi khám ngay")
    assert "Tự hết rồi cũng phải đi ngay." in mechanism.signs_html() and 'data-film="passing"' in mechanism.signs_html()
    assert "aspirin" not in " ".join(f"{beat.say} {beat.note}" for beat in FILM.beats).lower()          # chưa chụp phim thì chưa biết có chảy máu hay không
    assert not middle.pair and "passing" not in mechanism.STORIES and mechanism.EXTRAS["passing"] is FILM


def test_the_numbers_are_the_ones_in_the_papers():
    risk, urgent = FILM.beats[1].proof, FILM.beats[2].proof
    after90, after2 = (float(it.replace(",", ".")) for it in re.findall(r"([\d,]+)%? \((?:KTC 95%: )?[\d,]+-[\d,]+\) trong", risk.exact.replace("4,7%", "4,7").replace("2,4%", "2,4")))
    assert round(after90) == 5 and "khoảng 5 người" in risk.say and .45 < after2 / after90 < .55 and "một nửa" in risk.say
    late, now = 32 / 310, 6 / 281          # Rothwell 2007: trước và sau khi phòng khám đổi sang khám ngay
    assert f"{late:.1%}".replace(".", ",") in urgent.exact and f"{now:.1%}".replace(".", ",") in urgent.exact
    assert round(1 - now / late, 1) == .8 and urgent.dots == 80 and "ít đi khoảng 80%" in urgent.say
    assert "tránh được" not in urgent.say and "so trước và sau" in urgent.exact          # không bốc thăm nên không nói chắc như thử nghiệm


def test_the_arm_falls_and_comes_back_and_no_dead_area_is_left():
    play = scene("thoang-qua")
    fall, rise = re.search(r"liftR: 1 - \.97 \* \(ease\(span\(t, ([\d.]+), [\d.]+\)\) - ease\(span\(t, ([\d.]+), [\d.]+\)\)\)", play).groups()
    clears = float(re.search(r"embolus: t < ([\d.]+) \? 1 : -1", play).group(1))
    assert float(fall) < clears < float(rise) and "core:" not in play          # vùng đen là não đã chết: ở đây không có
    refill = float(re.search(r"block: 14 \* span\(t, ([\d.]+),", play).group(1))
    assert clears < refill < float(rise)          # máu về trước, rồi tín hiệu, rồi tay mới giơ lên được


def test_the_page_says_what_the_drawing_leaves_out():
    notes = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    part = notes[notes.index("### Méo miệng rồi tự hết"):]
    part = part[:part.index("\n### ", 5)]
    assert "không bốc thăm" in part and "một nhánh nhỏ" in part and "chống đông" in part and "mới đọc phần tóm tắt" in part
    for beat in FILM.beats:
        if beat.proof:
            assert f"| {FILM.name} | {beat.proof.say} | {beat.proof.exact} |" in notes
