"""Não bổ đôi theo mặt đứng ngang: chất xám đúng chỗ lưới bị cắt, vùng chết đúng phần động mạch não giữa nuôi, ổ máu đúng nhân bèo và đẩy lệch đường giữa."""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess

import numpy as np
import pytest

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
# Node không có canvas: nét vẽ được nhớ dưới dạng đường gấp khúc, đủ để hỏi một điểm nằm trong nét nào.
CANVAS = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
global.Path2D = class { constructor() { this.lines = []; } arc(x, y, r) { this.lines.push(Array.from({length: 17}, (_, i) => [x + r * Math.cos(i * Math.PI / 8), y + r * Math.sin(i * Math.PI / 8)])); } moveTo(x, y) { this.lines.push([[x, y]]); } lineTo(x, y) { this.lines.at(-1).push([x, y]); } closePath() { const l = this.lines.at(-1); l.push(l[0]); }
  bezierCurveTo(a, b, c, d, x, y) { const [p, q] = this.lines.at(-1).at(-1); for (let i = 1; i <= 8; i += 1) { const t = i / 8, s = 1 - t; this.lineTo(s * s * s * p + 3 * s * s * t * a + 3 * s * t * t * c + t * t * t * x, s * s * s * q + 3 * s * s * t * b + 3 * s * t * t * d + t * t * t * y); } } };
const pen = canvas => new Proxy({canvas, lineWidth: 1}, {get: (own, key) => key in own ? own[key] : ({
  getImageData: (x, y, w, h) => ({data: new Uint8ClampedArray(w * h * 4), width: Math.floor(w), height: Math.floor(h)}), createLinearGradient: () => ({addColorStop() {}}), createRadialGradient: () => ({addColorStop() {}}), createImageData: (w, h) => ({data: new Uint8ClampedArray(w * h * 4), width: w, height: h}),
  isPointInPath: (path, x, y) => { let odd = false; for (const l of path.lines) for (let i = 1; i < l.length; i += 1) { const [a, b] = l[i - 1], [c, d] = l[i]; if (b > y !== d > y && x < (c - a) * (y - b) / (d - b) + a) odd = !odd; } return odd; },
  isPointInStroke: (path, x, y) => path.lines.some(l => l.some(([c, d], i) => { if (!i) return false; const [a, b] = l[i - 1], t = Math.max(0, Math.min(1, ((x - a) * (c - a) + (y - b) * (d - b)) / ((c - a) ** 2 + (d - b) ** 2 || 1))); return Math.hypot(a + (c - a) * t - x, b + (d - b) * t - y) <= own.lineWidth / 2; })),
})[key] || (() => {}), set: (own, key, value) => { own[key] = value; return true; }});
global.document = {createElement: () => { const canvas = {}; canvas.getContext = () => pen(canvas); return canvas; }};
"""
RUN = CANVAS + """
(async () => {
  const T = THREE, {unpack, slices} = StrokeMechanismParts, {groups} = await unpack(STROKE_ANATOMY), shades = {uBleed: {value: new T.Vector3()}}, kept = [];
  const mesh = name => { const {position, index, fields, parts} = groups[name], g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(position, 3)); if (fields.harm) g.setAttribute('harm', new T.BufferAttribute(fields.harm, 1)); g.setIndex(new T.BufferAttribute(index, 1)); const m = new T.Mesh(g); m.userData.parts = parts; return m; };
  const me = Object.assign(Object.create(StrokeMechanism.Mechanism.prototype), {T: {...T, DataTexture: function (data, w, h) { kept.push({data, w, h}); return new T.DataTexture(data, w, h); }}, u: new Proxy(shades, {get: (all, key) => all[key] || (all[key] = {value: 0})}), cortex: mesh('cortex'), stem: mesh('stem'), deep: mesh('deep')});
  const slab = me.brainSlice(), zone = kept.find(({w}) => w < 200), ask = JSON.parse(process.env.ASK), level = ask.level, cut = name => { const out = []; let start = 0; for (const [part, count] of groups[name].parts) { for (const loop of slices({...groups[name], note: groups[name].fields.harm}, start, start + count, level)) out.push([part, loop]); start += count; } return out; };
  const names = spots => spots.map(([x, y]) => (slab.userData.name(x, y) || [''])[0]);
  const calm = names(ask.names); shades.uBleed.value.z = ask.size; const bled = names(ask.bled); shades.uBleed.value.z = 0; me.u.uNick.value = 1; const nick = names(ask.nick);
  process.stdout.write(JSON.stringify({cortex: cut('cortex'), stem: cut('stem'), deep: cut('deep'), calm, bled, nick, zone: ask.harm.map(([x, y]) => zone.data[(Math.floor((1.04 - y) / 1.34 * zone.h) * zone.w + Math.floor((x + .74) / 1.48 * zone.w)) * 4] / 255),
    pushed: ask.pushed.map(([x, y]) => me.pushed(x, y, ask.size)), flat: Array.from(slab.geometry.attributes.position.array).filter((_, i) => i % 3 === 2)}));
})();
"""


def number(pattern: str) -> list[float]:
    found = re.search(pattern, SCENE)
    assert found, pattern
    return [float(value) for value in found.groups()]


LEVEL, BLEED_X, BLEED_Y = number(r"const CORONAL = ([\d.]+), BLEED = \[([\d.]+), ([\d.]+), 0\]")
SIZE = number(r"uBleed\.value\.z = ([\d.]+) \* s\.bleed")[0] * 1.5                                              # cỡ ổ máu ở cuối cảnh `chen-ep`
NAMES = {(.152, .32): "Bao trong trái: đường vận động đi qua đây", (-.08, .22): "Đồi thị phải", (0, .26): "Não thất ba", (.41, .25): "Thuỳ đảo trái", (.18, .30): "Nhân bèo trái", (-.20, .36): "Nhân bèo phải",
         (.09, .43): "Nhân đuôi trái", (.03, .49): "Não thất bên trái", (0, .54): "Thể chai", (-.29, .06): "Hải mã phải: trí nhớ", (.06, -.05): "Cầu não",
         (.222, .19): "Động mạch đậu vân trái"}
ALIVE = [(.20, .36), (.13, .30), (.09, .43), (.08, .28), (0, .60), (-.41, .25), (-.50, .40), (.05, -.05), (.29, .05)]          # nhân sâm, bao trong, đường giữa, bán cầu phải, cầu não, hải mã
DEAD = [(.41, .25), (.45, .36), (.52, .40), (.55, .20)]                                                                    # thuỳ đảo và phần não quanh rãnh bên
NICK = {name: json.loads(re.sub(r"(?<!\d)\.(\d)", r"0.\1", value)) for name, value in re.findall(r"(path|plug|vessel|wide): (\[\[.*?\]\]|\[[^\[\]]*\]|[\d.]+)", SCENE[SCENE.index("const NICK = "):][:260])}
PUSHED = [(x / 500, .26) for x in range(-60, 60)] + [(x / 500, .345) for x in range(-20, 80)]


@pytest.fixture(scope="module")
def cut() -> dict:
    ask = {"level": LEVEL, "size": SIZE, "names": list(NAMES), "bled": [[BLEED_X, BLEED_Y], [BLEED_X + .1, BLEED_Y], [-.20, .36]], "harm": ALIVE + DEAD, "pushed": PUSHED, "nick": [*NICK["path"], NICK["plug"], [.41, .25]]}
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))],
                          capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "ASK": json.dumps(ask)})
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def area(loop) -> float:
    x, y = np.array(loop)[:, :2].T
    return abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2 * 100                                        # cm2


def test_the_plane_cuts_every_part_into_closed_rings(cut):
    for name, loop in cut["cortex"] + cut["stem"] + cut["deep"]:
        p = np.array(loop)[:, :2]
        assert np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1).max() < .12, name                               # điểm cuối nối lại điểm đầu, không có cạnh nào dài hơn 12 mm
    left = sum(area(loop) for name, loop in cut["cortex"] if "trái" in name)
    right = sum(area(loop) for name, loop in cut["cortex"] if "phải" in name)
    assert abs(left - right) < .06 * left and 12 < left < 30                                                     # diện tích chất xám mỗi bên, cm2
    assert {name for name, _ in cut["deep"]} >= {"Nhân bèo trái", "Nhân đuôi trái", "Đồi thị trái"} and any("Cầu não" in name for name, _ in cut["stem"])
    wide = np.concatenate([np.array(loop)[:, 0] for _, loop in cut["cortex"]])
    assert 11.5 < (wide.max() - wide.min()) * 10 < 14.5                                                           # cm
    assert all(LEVEL <= z < LEVEL + .005 for z in cut["flat"])


def test_white_matter_stops_at_the_grey_ribbon(cut):
    """Chất trắng loang từ giữa bán cầu ra tới chất xám. Còn một khe hở là nó tràn ra khắp khung hình."""
    pytest.importorskip("PIL")
    from PIL import Image, ImageDraw
    wide, scale = 512, 512 / 1.48
    high = round(1.34 * scale)
    at = lambda spot: ((spot[0] + .74) * scale, (1.04 - spot[1]) * scale)  # noqa: E731
    ink = Image.new("L", (wide, high), 0)
    draw = ImageDraw.Draw(ink)
    for _, loop in cut["cortex"] + cut["stem"]:
        ring = [at(spot) for spot in loop]
        draw.polygon(ring, fill=1)
        draw.line([*ring, ring[0]], fill=1, width=2)                                                             # mảnh hơn nét thật trên trang, nên khắt khe hơn
    body = SCENE[SCENE.index("    brainSlice() {"):]
    lines = {name: json.loads(re.sub(r"(?<![\d])\.(\d)", r"0.\1", re.search(name + r" = (\[\[.*?\]\])[,;]", body).group(1))) for name in ("INSULA", "UNCUS", "ROOF")}
    for name, line in lines.items():
        for side in (1, -1):
            draw.line([at((x * side, y)) for x, y in line], fill=1, width=10 if name == "INSULA" else 4)
    for side in (1, -1):
        ImageDraw.floodfill(ink, tuple(map(int, at((.25 * side, .56)))), 2)
    got = np.array(ink)
    assert not (got[0] == 2).any() and not (got[:, 0] == 2).any() and not (got[-1] == 2).any() and not (got[:, -1] == 2).any()
    white, grey = (got == 2).sum(), (got == 1).sum()
    assert .7 < white / grey < 1.6


def test_what_dies_is_what_the_blocked_artery_feeds(cut):
    """Cục máu nằm sau chín nhánh đậu vân (test_mechanism.py) nên nhân bèo và bao trong vẫn sống; thuỳ đảo và phần não quanh rãnh bên chết."""
    alive, dead = cut["zone"][:len(ALIVE)], cut["zone"][len(ALIVE):]
    assert max(alive) < 1 - .93 and min(dead) > .6                                                               # .93: ngưỡng của vùng tím trong cảnh
    seen = {name: np.array(loop)[:, 2].mean() for name, loop in cut["cortex"]}
    assert seen["Hồi trán dưới, phần nắp (vùng Broca), trái"] > .8 and seen["Hồi đai trái"] < .02 and all(value == 0 for name, value in seen.items() if "phải" in name)


def test_the_bleed_sits_in_the_lentiform_nucleus_and_pushes_the_midline(cut):
    nucleus = np.concatenate([np.array(loop)[:, :2] for name, loop in cut["deep"] if name == "Nhân bèo trái"])
    assert np.linalg.norm(nucleus - [BLEED_X, BLEED_Y], axis=1).min() < .04 and nucleus[:, 0].mean() < BLEED_X          # bờ ngoài nhân bèo
    across, along = number(r"Math\.hypot\(a \* ([\d.]+) \+ b \* \.10, b \* ([\d.]+)\)")
    half = [SIZE / across * 10, SIZE / along * 10]
    volume = 4 / 3 * math.pi * half[0] * half[1] * math.sqrt(half[0] * half[1])
    assert 22 < volume < 30                                                                                      # ml; từ 30 ml thì thang điểm ICH coi là khối máu lớn
    was = {spot: BLEED_X + (spot[0] - BLEED_X) * before / now for spot, (before, now) in zip(PUSHED, cut["pushed"])}
    midline = min((spot for spot in was if spot[1] == .26), key=lambda spot: abs(was[spot]))[0]
    assert -.065 < midline < -.03                                                                                # đường giữa lệch sang phải 3 đến 6,5 mm
    label, _ = number(r"\['Não bị đẩy lệch', V\((-?[\d.]+), ([\d.]+), CORONAL\)")
    assert abs(label - midline) < .01
    capsule = min((spot for spot in was if spot[1] == .345), key=lambda spot: abs(was[spot] - .138))[0]
    label, _ = number(r"\['Yếu nửa người bên phải', V\((-?[\d.]+), ([\d.]+), CORONAL\)")
    assert abs(label - capsule) < .012                                                                           # nhãn chỉ vào bao trong đã bị ép
    assert cut["bled"] == ["Khối máu tụ", "Khối máu tụ", "Nhân bèo phải"]


def test_the_small_infarct_follows_one_small_artery_across_the_motor_tract(cut):
    """Tắc một mạch nhỏ: ổ chết hình ống dọc theo mạch đó, bề ngang dưới 20 mm, vắt qua bao trong là nơi mọi sợi vận động chụm lại (Wardlaw 2013, đọc bản đầy đủ)."""
    path, vessel, plug = np.array(NICK["path"]), np.array(NICK["vessel"]), np.array(NICK["plug"])
    long = np.linalg.norm(np.diff(path, axis=0), axis=1).sum() + 2 * NICK["wide"]
    assert .12 < long < .20 and .04 < 2 * NICK["wide"] < .10                                                     # 1 đơn vị là 100 mm
    dense = lambda line: np.concatenate([a + np.linspace(0, 1, 40)[:, None] * (b - a) for a, b in zip(line[:-1], line[1:])])  # noqa: E731
    assert max(np.linalg.norm(dense(vessel) - spot, axis=1).min() for spot in path) < .012                       # ổ chết nằm dọc theo mạch
    assert np.linalg.norm(vessel - plug, axis=1).min() < .001 and plug[1] < path[:, 1].min()                     # tắc ở phía dưới, phần não phía trên mới chết
    capsule = np.array([[.146, .455], [.128, .385], [.150, .315]])
    assert np.linalg.norm(dense(path)[:, None] - dense(capsule)[None], axis=2).min() < .01
    assert set(cut["nick"][:3]) == {"Ổ não chết do tắc mạch nhỏ"} and "Ổ não chết" not in " ".join(cut["nick"][3:])


def test_the_picture_and_the_tap_use_one_formula():
    """Card đồ hoạ đẩy mô theo cùng công thức mà máy dùng để đọc tên chỗ vừa bấm."""
    paint = SCENE[SCENE.index("vec2 away = v_at.xy - uBleed.xy"):][:420]
    assert "length(vec2(away.x * 1.18 + away.y * .10, away.y * .86))" in paint and "1. - smoothstep(.28, .52, r)" in paint
    assert "Math.hypot(a * 1.18 + b * .10, b * .86), k = clamp((r - .28) / .24)" in SCENE


def test_tapping_the_slice_reads_the_right_name(cut):
    assert dict(zip(NAMES, cut["calm"])) == NAMES


def test_on_a_phone_the_labels_leave_the_slice_alone():
    ask = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
const put = (y, h) => ({y, h, w: 150, left: 12, x: 170, keep: [110, 390]}), list = [put(240, 44), put(275, 26)]; StrokeMechanism.Mechanism.prototype.stack.call({}, list, 64, 520);
process.stdout.write(JSON.stringify(list.map(({top, h}) => [top, top + h])));"""
    done = subprocess.run(["node", "-e", ask, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    spans = json.loads(done.stdout)
    assert all(low <= 110 or high >= 390 for high, low in spans) and spans[0][1] <= spans[1][0]
    for key in ("chen-ep", "vung-chet", "thieu-mau"):
        assert re.search(rf"key: '{key}'[^\n]*clear: \[", SCENE), key
