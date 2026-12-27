"""Thành động mạch cảnh phóng to: cỡ đúng như thật, đặt đúng chỗ, và các bước xơ vữa xảy ra đúng thứ tự mà y văn mô tả."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
STEP = SCENE[SCENE.index("{key: 'trong-thanh', seconds: 13"):SCENE.index("// --- Trong lòng động mạch cảnh ---")]
KINDS = {kind for pair in re.findall(r"agents: \['(\w+)'(?:, '(\w+)')?\]", SCENE) for kind in pair if kind}      # mọi thứ trôi trong máu ở mọi cảnh
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, cloudTexture, OpenVessel, Wall, span} = StrokeMechanismParts, {Mechanism} = StrokeMechanism, {lines} = await unpack(STROKE_ANATOMY), one = value => ({value});
  const {born, plays, agents} = JSON.parse(require('fs').readFileSync(0, 'utf8')), make = (0, eval)(`(span => ${born})`)(span), m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3();
  const read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x, size.y]; }), films = {};
  for (const [key, {start, load}] of Object.entries(plays)) { const it = new Wall(T, one(null)), play = make(...start); films[key] = [];
    for (let t = 2; t <= 13.01; t += .25) { const s = {load, ...play(t)}; it.step(t, s, 0, []); films[key].push({t, injury: s.injury, intake: s.intake, fats: read(it.fats).map(f => [...f, it.thick(f[0], f[2])]), cells: read(it.cells).map(c => [...c, it.thick(c[0], 0)]), hooks: read(it.hooks).filter(h => h[3] > .3).length}); } }
  // Lúc chuyển sang cảnh kế tiếp, khối này còn hiện trong khi danh sách thứ trôi trong máu đã là của cảnh kia, có cả mỡ
  const late = new Wall(T, one(null)); late.step(13, {load: 1, ...make(2, 3)(13)}, 0, agents); late.step(13.1, {load: 1, ...make(2, 3)(13)}, 0);
  // Đặt khối này vào đúng động mạch cảnh của cảnh
  const like = Mechanism.prototype.neckAxis.call({T}, lines).like, live = Object.fromEntries(['uTime', 'uBeat', 'uPress', 'uHarm', 'uHard'].map(name => [name, one(0)])), carotid = new OpenVessel(T, {...like, live, cloud: one(cloudTexture(T))});
  const me = {T, carotid, neck: {curve: like.curve}, u: {uCloud: one(null)}, grown: 0}, group = Mechanism.prototype.wallUp.call(me), L = like.curve.getLength(), s = like.plaque.at / L, way = new T.Matrix4().makeRotationFromQuaternion(group.quaternion), [x, y, z] = [0, 1, 2].map(i => new T.Vector3().setFromMatrixColumn(way, i));
  const centre = like.curve.getPointAt(s), flow = like.curve.getTangentAt(s), into = centre.clone().sub(group.position); carotid.grow = 1; const core = carotid.core(new T.Vector3(), like.plaque.at); carotid.grow = 0;
  const wall = me.wall, tap = y => wall.name({intersectObjects: () => [{object: wall.cut, point: wall.body.localToWorld(new T.Vector3(0, y, 0))}]}); wall.group.updateMatrixWorld(true);
  process.stdout.write(JSON.stringify({films, place: {along: x.dot(flow), inward: y.dot(into.normalize()), off: core.distanceTo(group.position), up: flow.y, hand: x.clone().cross(y).dot(z)}, layers: [.03, 0, -.1].map(tap), names: wall.names.map(([, text, pro]) => [text, pro])}));
})();
"""
UNIT = 200.0                                                   # một đơn vị của cảnh này là 200 µm


def number(name: str) -> float:
    return float(re.search(rf"\b{name} = ([\d.]+)", VESSEL).group(1))


@pytest.fixture(scope="module")
def wall() -> dict:
    born = re.search(r"\bborn = (\(hurt, fat\) => t => \(\{.*?\}\)),", SCENE).group(1)
    first = tuple(float(x) for x in re.search(r"play: born\(([\d.]+), ([\d.]+)\),\n", STEP).groups())
    fat = tuple(float(x) for x in re.search(r"high_cholesterol: \{look: \{load: 1\}, play: born\(([\d.]+), ([\d.]+)\)", STEP).groups())
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8",
                          input=json.dumps({"born": born, "agents": sorted(KINDS), "plays": {"smoking": {"start": first, "load": .4}, "high_cholesterol": {"start": fat, "load": 1}}}))
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_cells_have_their_true_size(wall):
    """Tế bào lót dài 30-50 µm, rộng 10-30 µm (Krüger-Genge 2019); hồng cầu khoảng 8 µm; bạch cầu đang trôi 6-8 µm, bạch cầu đơn nhân thuộc loại lớn nhất (Downey 1990)."""
    long, wide = (float(x) * UNIT for x in re.search(r"TILE = \[([\d.]+), ([\d.]+)\]", VESSEL).groups())
    red = float(re.search(r"this\.reds = this\.swarm\(redcell\(T, ([\d.]+)\)", VESSEL).group(1)) * 2 * UNIT
    white, fed = number("small") * 2 * UNIT, [cell[3] * 2 * UNIT for cell in wall["films"]["smoking"][-1]["cells"]]
    assert 30 <= long <= 50 and 10 <= wide <= 30 and red == pytest.approx(7.8, abs=.3)
    assert 7.5 <= white <= 10 and max(fed) > 2 * white                                       # ăn no mỡ thì phình ra gấp đôi


def test_fat_goes_through_the_lining_and_stays_in_the_intima(wall):
    """Mỡ chỉ có thể đi từ máu vào áo trong. Lá đàn hồi trong giữ nó lại: không hạt nào sang tới áo giữa (Penn 1997)."""
    for key, film in wall["films"].items():
        inside = [sum(1 for x, y, z, a, b, top in frame["fats"] if a > .1 and y < top) for frame in film]
        assert inside[0] == 0 and inside[-1] > 100 and all(after >= before - 1 for before, after in zip(inside, inside[1:])), key
        assert all(y > .004 for frame in film for x, y, z, a, b, top in frame["fats"] if a > .1), key
    deep = [y / top for x, y, z, a, b, top in wall["films"]["smoking"][-1]["fats"] if a > .1 and y < top]
    assert np.median(deep) < .4                                                              # mỡ lắng ở phần sâu của áo trong (Nakashima 2007)
    blood = {key: sum(1 for x, y, z, a, b, top in film[0]["fats"] if a > .1) for key, film in wall["films"].items()}
    assert blood["high_cholesterol"] > 2 * blood["smoking"]                                  # mỡ máu cao: trong máu phải thấy nhiều mỡ hơn hẳn


def test_each_cause_starts_where_it_should(wall):
    """Khói thuốc, đường, huyết áp làm hại lớp lót trước, mỡ vào theo. Mỡ máu cao thì mỡ vào trước, mỡ mắc lại mới làm lớp lót viêm (Borén 2020)."""
    half = {key: {name: next(frame["t"] for frame in film if frame[name] >= .5) for name in ("injury", "intake")} for key, film in wall["films"].items()}
    assert half["smoking"]["injury"] < half["smoking"]["intake"] and wall["films"]["high_cholesterol"][5]["injury"] == 0 < wall["films"]["high_cholesterol"][5]["intake"]
    for key, film in wall["films"].items():
        first = next(frame for frame in film if any(b > .01 and y < top for x, y, z, a, b, top in frame["cells"]))
        assert first["hooks"] > 40 and first["intake"] > .1, key                              # lớp lót mọc móc rồi bạch cầu mới bám được mà lách vào


def test_swollen_cells_stay_under_the_lining(wall):
    for key, film in wall["films"].items():
        over = [y + b - top for frame in film for x, y, z, a, b, top in frame["cells"] if a > .026 and a < 1.02 * b and y < top]
        assert max(over) < .02, key                                                          # đẩy lớp lót gồ lên, không chọc thủng
        thick = [frame["cells"][4][5] for frame in film]
        assert thick[-1] > 3 * thick[0] and all(after >= before for before, after in zip(thick, thick[1:])), key


def test_the_block_sits_where_the_plaque_will_grow(wall):
    """Đúng chỗ và đúng hướng của mảng xơ vữa ở cảnh kế tiếp: máu chảy lên não, lòng mạch ở phía các hạt máu đang trôi."""
    place = wall["place"]
    assert place["along"] == pytest.approx(1) and place["inward"] > .95 and place["off"] < 1e-6 and place["up"] > .9 and place["hand"] == pytest.approx(1)


def test_a_tap_names_the_layer(wall):
    assert [layer["pro"] for layer in wall["layers"]] == ["Tunica intima", "Internal elastic lamina", "Tunica media"] and [layer["text"].split(":")[0] for layer in wall["layers"]] == ["Áo trong", "Lá đàn hồi trong", "Áo giữa"]
    assert all(text and pro for text, pro in wall["names"]) and len(wall["names"]) == 8
    assert KINDS - {"fat"} <= set(re.findall(r"(\w+): \['", VESSEL[VESSEL.index("FOES = {"):].split("}")[0]))      # thứ gì trôi trong máu ở phim gộp cũng phải có tên khi bấm vào


def test_with_age_the_elastic_sheets_tear_and_the_wall_stops_moving():
    """Lá đàn hồi đứt dần theo tuổi (Fritze 2012) nên thành mạch giãn ít hơn theo nhịp tim (O'Rourke 2007). Lúc trẻ phải nguyên vẹn, và cảnh này không có mỡ chui vào."""
    step = SCENE[SCENE.index("{key: 'dan-hoi'"):].split("\n        // ---")[0]
    top, start, end = map(float, re.search(r"fray: ([\d.]+) \* span\(t, ([\d.]+), ([\d.]+)\)", step).groups())
    assert .5 < top < .8 and start >= 3 and end < float(re.search(r"rest: ([\d.]+)", step).group(1)) and "born(2, 3)(Math.min(t, 2))" in step
    left = 1 - float(re.search(r"\(1 - ([\d.]+) \* s\.fray\) \* thud, this\.step\.agents", SCENE).group(1)) * top
    assert left < .5 and "uFray * 1.1 - chance(" in VESSEL                                      # còn chưa tới nửa mức giãn lúc trẻ; đứt từng đoạn, không đứt hết một lượt
    story = mechanism.STORIES["age"]
    assert story.beats[0].scenes == "age dan-hoi" and "30 triệu" in story.beats[0].then and {"orourke", "fritze"} <= set(story.sources)


def test_only_stories_with_evidence_show_the_wall():
    """Năm bệnh có bài báo nói rõ lớp lót bị hại hoặc mỡ lọt vào nhiều hơn thì có cảnh này, mỗi bệnh một nhãn riêng; bệnh khác thì thôi."""
    shown = {key for key, story in mechanism.STORIES.items() if any("trong-thanh" in beat.scenes.split() for beat in story.beats)}
    assert shown == {"hypertension", "high_cholesterol", "diabetes", "smoking", "air"} == set(re.findall(r"(\w+): \{(?:look|agents): [^\n]*?\.\.\.harm\(", STEP))
    assert all("boren" in mechanism.STORIES[key].sources for key in shown) and "boren" in mechanism.TOGETHER.sources
    assert {"nielsen"} <= set(mechanism.STORIES["hypertension"].sources) & set(mechanism.STORIES["smoking"].sources) and "kornerup" in mechanism.STORIES["diabetes"].sources
    neck = mechanism.STORIES["air"].beats[1]
    assert "có thể" in neck.then and "mạch vành" in neck.then                                 # Kaufman 2016: thấy ở mạch vành, chưa thấy ở mạch cảnh
