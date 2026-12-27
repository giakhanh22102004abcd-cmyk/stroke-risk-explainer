"""Mạch thận phải vào tới rốn thận, niệu quản đi từ bể thận xuống, và thận bổ đôi phải có đủ vỏ, tháp, đài, bể thận đúng chỗ, đúng cỡ."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest
from test_brain_slice import CANVAS, SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

# Nối mạch đúng như lúc mở trang, rồi đọc lại từng ống: tâm và bán kính của từng vòng, khoảng cách tới thận và bể thận.
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, rims} = StrokeMechanismParts, {groups} = await unpack(STROKE_BODY), before = Object.fromEntries(['belly', 'vein', 'kidney'].map(name => [name, groups[name].parts.length])), scene = Object.assign(Object.create(StrokeMechanism.Mechanism.prototype), {T});
  scene.renal(groups);
  const spots = (group, wanted) => { const all = new Set(); let start = 0; for (const [name, count] of group.parts) { if (wanted(name)) for (let i = start * 3; i < (start + count) * 3; i += 1) all.add(group.index[i]); start += count; } return [...all].map(v => [0, 1, 2].map(k => group.position[v * 3 + k])); };
  const far = (a, b) => Math.hypot(...a.map((x, k) => x - b[k])), out = [];
  for (const layer of ['belly', 'vein', 'kidney']) {
    const group = groups[layer], old = group.index.subarray(0, group.parts.slice(0, before[layer]).reduce((sum, part) => sum + part[1], 0) * 3); let start = 0;
    group.parts.forEach(([name, count, latin], at) => {
      if (at >= before[layer]) {
        const own = [...new Set(group.index.subarray(start * 3, (start + count) * 3))].sort((a, b) => a - b), rings = []; for (let i = 0; i < own.length; i += 14) { const ring = own.slice(i, i + 14).map(v => [0, 1, 2].map(k => group.position[v * 3 + k])), mid = [0, 1, 2].map(k => ring.reduce((sum, p) => sum + p[k], 0) / 14); rings.push([...mid, far(ring[0], mid)]); }
        const side = /trái/.test(name) ? 'trái' : 'phải', from = group.parts.findIndex(part => part[0] === name), skip = group.parts.slice(0, from).reduce((sum, part) => sum + part[1], 0) * 3;
        const mouths = from < before[layer] ? rims(old.subarray(skip, skip + group.parts[from][1] * 3)).map(ring => [0, 1, 2].map(k => ring.reduce((sum, v) => sum + group.position[v * 3 + k], 0) / ring.length)) : [], flesh = spots(groups.kidney, x => x === `Thận ${side}`), cup = spots(groups.kidney, x => x === `Bể thận ${side}`), near = (p, all) => Math.min(...all.map(q => far(p, q)));
        out.push({name, latin, rings, join: mouths.length ? Math.min(...rings.slice(0, 8).map(ring => near(ring.slice(0, 3), mouths))) : null, kidney: near(rings[rings.length - 1].slice(0, 3), flesh), cup: near(rings[0].slice(0, 3), cup), kind: group.fields.kind ? group.fields.kind[own[0]] : null, box: [0, 1, 2].map(k => [Math.min(...flesh.map(p => p[k])), Math.max(...flesh.map(p => p[k]))])});
      }
      start += count;
    });
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


@pytest.fixture(scope="module")
def tubes() -> list[dict]:
    files = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in files)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def main(tubes, name: str) -> dict:
    return max((tube for tube in tubes if tube["name"] == name), key=lambda tube: tube["rings"][0][3])


def test_every_renal_vessel_reaches_its_kidney(tubes):
    """1 đơn vị là 100 mm. Ống chính đi qua đúng giữa miệng cắt của mạch cũ, và ống nào cũng kết thúc bên trong thận cùng bên."""
    vessels = [tube for tube in tubes if "thận" in tube["name"]]
    assert len(vessels) == 11 and {tube["name"] for tube in vessels} == {f"{kind} thận {side}" for kind in ("Động mạch", "Tĩnh mạch") for side in ("trái", "phải")}
    for tube in vessels:
        end = tube["rings"][-1]
        assert all(low < x < high for x, (low, high) in zip(end, tube["box"])), tube["name"]
        assert tube["kidney"] < .12 and (end[0] > 0) == ("trái" in tube["name"])
    for name in {tube["name"] for tube in vessels}:
        assert main(vessels, name)["join"] < .015, name


def test_the_hilum_is_ordered_vein_artery_pelvis_from_front_to_back(tubes):
    """Ở rốn thận: tĩnh mạch ở trước, bể thận ở sau, động mạch ở khoảng giữa."""
    for side in ("trái", "phải"):
        gate = .42 if side == "trái" else -.42                                      # ngang rốn thận
        depth = {name: min(main(tubes, f"{name} {side}")["rings"], key=lambda ring: abs(ring[0] - gate))[2] for name in ("Tĩnh mạch thận", "Động mạch thận", "Niệu quản")}
        assert depth["Tĩnh mạch thận"] > depth["Động mạch thận"] > depth["Niệu quản"], (side, depth)


def test_the_ureter_leaves_the_pelvis_and_runs_down(tubes):
    """Niệu quản rộng 3 đến 4 mm, nối vào bể thận, đi xuống liền một mạch."""
    for side in ("trái", "phải"):
        tube = main(tubes, f"Niệu quản {side}")
        heights, widths = [ring[1] for ring in tube["rings"]], [ring[3] * 200 for ring in tube["rings"]]
        assert tube["cup"] < .07 and tube["kind"] == 2
        assert all(b < a for a, b in zip(heights, heights[1:])) and heights[-1] < -6
        assert all(3 <= width <= 4 for width in widths[len(widths) // 2 + 4:])


# Mặt cắt của thận, tính đúng như trên trang: viền ngoài, bể thận, và tên đọc được ở từng chỗ.
CUT = CANVAS + """
(async () => {
  const T = THREE, {unpack, slices, settle} = StrokeMechanismParts, {groups} = await unpack(STROKE_BODY), scene = StrokeMechanism.Mechanism.prototype, me = Object.create(scene); Object.assign(me, {T, u: new Proxy({}, {get: () => ({value: 0})}), organ: {kidney: {uWorn: {value: 0}, uShow: {value: 1}, uHalf: {value: 1}, uDim: {value: 0}}}});
  me.renal(groups); const sort = groups.kidney.fields.kind; groups.kidney = settle(groups.kidney, (x, y, z, i) => sort[i] > .5 ? 1 : 0, 3); const {position, index, parts} = groups.kidney, g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(position, 3)); g.setIndex(new T.BufferAttribute(index, 1));
  me.kidney = new T.Mesh(g); me.kidney.userData.parts = parts; const slab = me.kidneySlice(), corners = Array.from(slab.geometry.attributes.position.array), {at, right, up, out} = JSON.parse(process.env.HILUM), dot = (a, b) => a.reduce((sum, x, k) => sum + x * b[k], 0);
  const turned = new Float32Array(position.length); for (let i = 0; i < position.length; i += 3) { const d = at.map((c, k) => position[i + k] - c); [right, up, out].forEach((axis, k) => { turned[i + k] = dot(d, axis); }); }
  const rings = {}; let start = 0; for (const [name, count] of parts) { if (/^(Thận|Bể thận) trái$/.test(name)) { rings[name] = slices({position: turned, index}, start, start + count, 0); const own = [...new Set(index.subarray(start * 3, (start + count) * 3))]; rings[name + ' sâu'] = own.map(v => turned[v * 3 + 2]); } start += count; }
  const names = []; for (let y = .56; y > -.56; y -= .01) names.push(Array.from({length: 62}, (_, i) => (slab.userData.name(-.30 + i * .01, y) || [''])[0]));
  process.stdout.write(JSON.stringify({rings, names, corners}));
})();
"""


@pytest.fixture(scope="module")
def cut() -> dict:
    shape = re.search(r"const HILUM = (\{.*?\}), onKidney", SCENE).group(1)
    plane = {key: [float(x) for x in values.split(",")] for key, values in re.findall(r"(at|right|up|out): \[([^\]]+)\]", shape)}
    files = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", CUT, *(str(MECHANISM_DIR / name) for name in files)], capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "HILUM": json.dumps(plane)})
    assert done.returncode == 0, done.stderr[-2000:]
    return {**json.loads(done.stdout), "plane": plane}


def test_the_plane_opens_the_kidney_through_its_pelvis(cut):
    """Mặt phẳng bổ đôi đi qua giữa bể thận, và ba hướng của nó vuông góc nhau."""
    axes = np.array([cut["plane"][key] for key in ("right", "up", "out")])
    assert np.abs(axes @ axes.T - np.eye(3)).max() < .01
    assert abs(np.median(cut["rings"]["Bể thận trái sâu"])) < .02
    outline = np.array(max(cut["rings"]["Thận trái"], key=len))[:, :2]
    long, wide = np.ptp(outline[:, 1]) * 10, np.ptp(outline[:, 0]) * 10
    assert 9.5 < long < 12 and 4.5 < wide < 7                                                                    # cm
    assert np.linalg.norm(outline - np.roll(outline, 1, axis=0), axis=1).max() < .08
    assert np.ptp(np.array(cut["corners"]).reshape(-1, 3) @ np.array(cut["plane"]["out"])) < .002


def test_cortex_pyramids_and_calyces_are_where_they_belong(cut):
    """Từ ngoài vào: vỏ thận, tháp thận, đài và bể thận. Vỏ mỏng như ở người bệnh thận mạn: trung bình 5,9 mm, từ 3,2 tới 11 mm (Beland 2010)."""
    names = np.array([[name.split(":")[0] for name in row] for row in cut["names"]])
    seen = {name: (names == name).sum() for name in set(names.ravel()) if name}
    assert set(seen) == {"Vỏ thận", "Tháp thận", "Bể thận", "Sẹo", "Nang nước nhỏ"}
    assert seen["Tháp thận"] > .10 * (names != "").sum()
    outline = np.array(max(cut["rings"]["Thận trái"], key=len))[:, :2]
    inside = np.argwhere(names == "Tháp thận") @ np.array([[0, -.01], [.01, 0]]) + [-.30, .56]
    gap = np.sort(np.linalg.norm(inside[:, None] - outline[None], axis=2).min(axis=1))
    assert .032 < gap[0] < .075 and gap[-1] > .10                                                                # chỗ mỏng nhất vẫn trong khoảng đo được


def test_the_cut_is_shown_for_kidney_disease_only():
    scene = SCENE[SCENE.index("organ('kidney_disease'"):][:700]
    assert "half: 1" in scene and "onKidney(" in scene and SCENE.count("half: 1") == 2 and "half: 1" in SCENE[SCENE.index("{key: 'cau-than'"):][:400]
