"""Bản phim ngắn cho người ít thời gian: bỏ cảnh nhìn gần, mỗi đoạn vẫn còn cảnh chính, và lời dặn cuối không mất."""

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
PLAYER = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
FILMS = {**mechanism.STORIES, "together": mechanism.TOGETHER, **mechanism.EXTRAS}
RUN = """
global.window = global; global.document = {}; global.matchMedia = () => ({}); global.StrokeMechanismParts = {}; global.StrokeMechanism = {};
(0, eval)(require('fs').readFileSync(process.argv[1], 'utf8')); let text = ''; process.stdin.on('data', part => { text += part; }).on('end', () => { const data = StrokeMechanism.read(text);
process.stdout.write(JSON.stringify(Object.fromEntries([...Object.entries(data.stories), ['together', data.together], ...Object.entries(data.extra)].map(([key, film]) => [key, StrokeMechanism.shorter(film.beats, data.closer)])))); });
"""


def seconds(name: str) -> float:
    """Độ dài của một cảnh, đọc từ mechanism.js; cảnh cơ quan không ghi riêng thì dài 8,4 giây."""
    own = re.search(rf"\{{key: '{name}', seconds: ([\d.]+)", SCENE)
    line = re.search(rf"organ\('{name}'[^\n]*", SCENE)
    more = line and re.search(r"seconds: ([\d.]+)", line.group())
    return float((own or more).group(1)) if own or more else 8.4


@pytest.fixture(scope="module")
def brief() -> dict:
    if not shutil.which("node"):
        pytest.skip("cần Node.js")
    done = subprocess.run(["node", "-e", RUN, str(MECHANISM_DIR / "player.js")], input=mechanism.stories_json().replace("<\\/", "</"), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_close_up_names_are_real_scenes():
    for name in mechanism.CLOSER:
        assert f"{{key: '{name}'" in SCENE and any(name in beat.scenes.split() for film in FILMS.values() for beat in film.beats), name


def test_every_beat_keeps_its_main_scene(brief):
    for key, film in FILMS.items():
        assert [beat["title"] for beat in brief[key]] == [beat.title for beat in film.beats]
        for beat, full in zip(brief[key], film.beats):
            only = set(full.scenes.split()) <= set(mechanism.CLOSER)          # đoạn chỉ có cảnh nhìn gần thì giữ nguyên
            assert beat["say"] == full.say and (beat["scenes"] or not full.scenes) and (only or not set(beat["scenes"]) & set(mechanism.CLOSER)), (key, full.title)
        assert brief[key][-1]["pair"] == film.beats[-1].pair


def test_the_last_warning_is_never_dropped(brief):
    assert brief["heart_attack"][-1]["note"] == mechanism.STORIES["heart_attack"].beats[-1].then and "tự ngưng" in brief["heart_attack"][-1]["note"]
    assert "tự ngưng" in brief[mechanism.AFIB][-1]["say"] and not brief[mechanism.AFIB][-1]["note"]          # câu về sợi tơ đi với cảnh nhìn gần, bỏ cảnh thì bỏ câu


def test_it_is_about_a_minute(brief):
    for key, film in FILMS.items():
        if key == "together":
            continue
        short, full = (sum(seconds(name) for beat in beats for name in beat) for beats in ([beat["scenes"] for beat in brief[key]], [beat.scenes.split() for beat in film.beats]))
        assert short <= 72 and (short < .75 * full or full < 75), (key, short, full)


def test_the_button_is_only_there_when_it_saves_time():
    assert "quick.innerHTML = less === long ? ''" in PLAYER and "quick.hidden = go.hidden || !quick.textContent" in PLAYER
    assert "begin(pick.dataset.disease, brief && pick === after)" in PLAYER and '<button type="button" class="m3__quick" hidden></button>' in mechanism.section_html("/x/")
