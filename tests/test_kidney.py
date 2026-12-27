"""Mạch thận phải vào tới rốn thận, và niệu quản phải đi từ bể thận xuống: lưới gốc cắt cụt mạch ở giữa đường nên phần còn lại được dựng thêm."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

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
