"""Cục máu đông phóng to 4.000 lần: kích thước và thành phần như cục máu trong động mạch người, mọc đúng thứ tự, và aspirin chỉ làm nó nhỏ đi."""

import json
import math
import re
import shutil
import subprocess
from statistics import fmean

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
GROWS, LESS = (SCENE[SCENE.index("{key: '" + key + "'"):].split("\n        {key: '")[0].split("\n\n        //")[0] for key in ("dong-mau", "dong-mau-it"))
UNIT = 25.0                                                  # một đơn vị của hai cảnh này là 25 µm
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, Math.cbrt(Math.abs(size.x * size.y * size.z))]; });
const it = new StrokeMechanismParts.Thrombus(T), wide = mesh => { mesh.geometry.computeBoundingBox(); const b = mesh.geometry.boundingBox; return b.max.x - b.min.x; }, out = {red: wide(it.reds), loose: wide(it.loose), seats: it.seats.map(({p, when}) => [p.x, p.y, p.z, when]), frames: {}, big: it.caught.map(c => c.size.x * c.size.y * c.size.z)};
for (const [name, state] of [['none', {stuck: 0, woven: 0}], ['half', {stuck: .5, woven: .1}], ['full', {stuck: 1, woven: 1}], ['aspirin', {stuck: .34, woven: .26}]]) { const seen = {stuck: 0, kept: 0, near: 9}; for (let t = 0; t < 12; t += 1.5) { it.step(t, state); const stuck = read(it.stuck).filter(p => p[3] > .3); seen.stuck = stuck.length; seen.kept = read(it.kept).filter(p => p[3] > .3).length; for (const r of read(it.reds)) if (r[3] > .3) for (const p of stuck) seen.near = Math.min(seen.near, Math.hypot(r[0] - p[0], r[1] - p[1], r[2] - p[2])); } out.frames[name] = seen; }
out.names = it.names.map(([, text, pro]) => [text, pro]); process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def starts(scene: str, name: str) -> float:
    return float(re.search(rf"\b{name}: (?:[\d.]+ \* )?span\(t, ([\d.]+)", scene).group(1))


def test_cells_have_human_sizes_and_shares(seen):
    """Hồng cầu rộng 7-8 µm, tiểu cầu 2-3 µm. Chernysh 2020: tiểu cầu chiếm 31% thể tích, hồng cầu 17%, tức gần gấp đôi."""
    assert 7 < seen["red"] * UNIT < 8 and 2 < seen["loose"] * UNIT < 3
    platelets = len(seen["seats"]) * 4 / 3 * math.pi * (float(re.search(r"SphereGeometry\(([\d.]+), 8, 6\)\]", VESSEL).group(1)) * UNIT) ** 3
    reds = 90 * sum(seen["big"])                                  # một hồng cầu chừng 90 µm³
    assert .8 * 31 / 17 < platelets / reds < 1.25 * 31 / 17


def test_the_clot_starts_at_the_wound_and_grows_outward(seen):
    """Tiểu cầu gần chỗ nứt bám trước; lưới sợi tơ dệt sau khi đã có tiểu cầu."""
    first, last = ([seat[0] for seat in seen["seats"] if low <= seat[3] < high] for low, high in ((0, .2), (.8, 1.01)))
    assert fmean(first) > fmean(last) + .5                                      # bên phải là chỗ nứt, bên trái là lòng mạch
    assert starts(GROWS, "stuck") < starts(GROWS, "woven") and starts(LESS, "stuck") < starts(LESS, "woven")
    frames = seen["frames"]
    assert frames["none"]["stuck"] == frames["none"]["kept"] == 0 and frames["half"]["stuck"] < frames["full"]["stuck"] == len(seen["seats"]) and frames["half"]["kept"] < frames["full"]["kept"] == len(seen["big"])


def test_flowing_blood_goes_round_the_clot(seen):
    assert seen["frames"]["full"]["near"] > .08 and "bulge(y)" in VESSEL


def test_aspirin_makes_it_smaller_not_gone(seen):
    aspirin, full = seen["frames"]["aspirin"], seen["frames"]["full"]
    assert .15 < aspirin["stuck"] / full["stuck"] < .6 and aspirin["kept"] < full["kept"] / 2
    left, right = LESS.split("pair: {")[1], LESS.split("pair: {")[0]
    assert ".34 * span(t, 3" in right and "stuck: span(t, 3" in left                          # hai bên bắt đầu cùng lúc, giống nhau
    beat = mechanism.STORIES["heart_attack"].beats[-1]
    assert "aspirin" in beat.say and "tự ngưng" in beat.then and beat.scenes == "dong-mau-it tim-khoe" and "patrono" in mechanism.STORIES["heart_attack"].sources


def test_only_plaque_stories_show_a_clot_on_a_torn_plaque():
    """Cục máu từ tim (rung nhĩ, sau nhồi máu cơ tim) và mạch vỡ không mọc trên mảng xơ vữa bị nứt."""
    shown = {key for key, story in mechanism.STORIES.items() if any("dong-mau" in beat.scenes.split() for beat in story.beats)}
    assert shown == {key for key, story in mechanism.STORIES.items() if any("cuc-mau" in beat.scenes.split() for beat in story.beats)} and not shown & {"atrial_fibrillation", "heart_attack", "bleeding", "lacunar", "heavy_drinking"}
    assert any("dong-mau" in beat.scenes.split() for beat in mechanism.TOGETHER.beats)


def test_every_part_has_a_name(seen):
    assert {"Activated platelet", "Resting platelet", "Fibrin", "Ruptured fibrous cap", "Fibrous cap and lipid core", "Exposed collagen"} <= {pro for _, pro in seen["names"]} and all(text for text, _ in seen["names"])
