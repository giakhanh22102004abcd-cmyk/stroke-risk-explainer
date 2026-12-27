"""Tim trái bổ dọc khi rung nhĩ: tiểu nhĩ trái, van hai lá, dây chằng và cơ nhú phải đúng chỗ, đúng cỡ như trên người thật."""

from __future__ import annotations

import json
import shutil
import subprocess

import numpy as np
import pytest
from test_atrial_fibrillation import within

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, smooth} = StrokeMechanismParts, scene = StrokeMechanism.Mechanism.prototype, {groups} = await unpack(STROKE_ANATOMY), shades = {uPlane: {value: new T.Vector4()}};
  const me = Object.assign(Object.create(scene), {T, u: new Proxy(shades, {get: (all, key) => all[key] || (all[key] = {value: 0})})}), list = v => v.toArray(), flat = a => Array.from(a);
  me.joinAorta(groups.artery); let from = 0, chest = []; for (const [name, count] of groups.artery.parts) { if (name === 'Động mạch chủ ngực') chest = [...new Set(groups.artery.index.subarray(from * 3, (from + count) * 3))].map(v => flat(groups.artery.position.subarray(v * 3, v * 3 + 3))); from += count; }
  me.atrium = me.chamber(groups.heart); const heart = smooth(groups.heart, name => /^(Tâm thất|Tâm nhĩ trái|Thân động mạch phổi)/.test(name)), g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(heart.position, 3)); g.setIndex(new T.BufferAttribute(heart.index, 1)); me.heart = {geometry: g, userData: {parts: heart.parts}};
  me.apex = me.tip('heart', 'Tâm thất trái', [.55, -.62, .5]); me.sliced = me.ventricle();
  const {fine, inner, cut, plane, comb} = me.atrium.userData, valve = me.mitral, spot = id => flat(valve.grid.subarray(id * 3, id * 3 + 3)); valve.turn(0);
  const leaf = id => id < valve.first[1] ? 0 : 1, wall = me.beyond.userData.wall.map(hits => hits ? hits[1] - hits[0] : null), base = me.beyond.children[1].geometry.attributes, tones = {}; for (const d of base.deep.array) if (d > 1.5) tones[d] = (tones[d] || 0) + 1;
  me.state = {atrium: 1, slice: 0, dead: 0}; shades.uPlane.value.copy(plane); const out = new T.Vector3(plane.x, plane.y, plane.z), at = (p, back = .004) => p.clone().addScaledVector(out, plane.w - p.dot(out) - back);          // chiếu lên mặt cắt rồi lùi vào trong một chút
  const tap = p => { const got = me.inside(new T.Raycaster(p.clone().addScaledVector(out, 1), out.clone().negate())); return got && got.text; }; for (const mesh of [me.atrium, me.beyond, me.pillars, me.mitral.mesh]) { mesh.visible = true; mesh.updateMatrixWorld(true); }
  const taps = {van: tap(valve.leaves[0][0].root.clone().lerp(valve.mid, .3)), nhu: valve.cords.map(({head}) => tap(at(head.at.clone().add(new T.Vector3(.04, -.06, .04))))), tui: tap(new T.Vector3(.455, -2.690, .235)), nhi: tap(new T.Vector3(.17, -2.90, -.14)), that: tap(me.apex.clone().lerp(me.cavity.mid, .12))};
  process.stdout.write(JSON.stringify({taps, plane: list(plane), apex: list(me.apex), mid: list(me.cavity.mid), valve: list(valve.mid), ring: valve.leaves.flat().map(it => list(it.root)), p: flat(fine.position), f: flat(fine.index), inner: flat(inner), cut: {p: cut.position, deep: cut.deep}, comb: comb.position, chest, wall, tones,
    cords: valve.cords.map(({head, ends}) => ({side: head.side, head: list(head.at), ends: ends.map(spot), leaf: leaf(ends[0])})), flatness: Math.max(...Array.from({length: base.position.count}, (_, i) => Math.abs(base.position.getX(i) * plane.x + base.position.getY(i) * plane.y + base.position.getZ(i) * plane.z - plane.w)))}));
})();
"""
# Đo trên 57 quả tim lành (Sakai và cộng sự 1999, 10.1016/S0022-5223(99)70008-5, chỉ đọc tóm tắt): đầu cơ nhú cách vòng van 23,5 ± 3,7 mm (trước
# ngoài) và 23,5 ± 4,0 mm (sau trong); dây chằng chính dài 17,2 ± 3,9 và 17,9 ± 4,3 mm. Lưới 3D: 1 đơn vị là 100 mm.


@pytest.fixture(scope="module")
def left() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    made = json.loads(done.stdout)
    for key in ("p", "inner", "comb"):
        made[key] = np.array(made[key]).reshape(-1, 3)
    made["f"] = np.array(made["f"]).reshape(-1, 3)
    return made


def test_one_plane_opens_the_pouch_the_valve_and_the_tip(left):
    """Mặt cắt hai buồng của siêu âm tim: giữa van hai lá, giữa lòng thất và mỏm tim nằm trên cùng một mặt phẳng, và nó mở dọc tiểu nhĩ."""
    normal, level = np.array(left["plane"][:3]), left["plane"][3]
    away = lambda spot: abs(np.dot(normal, spot) - level) * 100  # noqa: E731
    assert abs(np.linalg.norm(normal) - 1) < 1e-6
    assert max(away(left["apex"]), away(left["mid"]), away(left["valve"])) < 3
    pouch = left["inner"][(left["inner"][:, 2] > .15) & (left["inner"][:, 1] > -2.95)]
    side = pouch @ normal > level
    assert .15 < side.mean() < .6                                                                                # cắt qua lòng túi, giữ lại hơn một nửa để thấy thành trong
    assert left["flatness"] < .0035                                                                              # cả mặt cắt phẳng; miệng các mạch nhô ra 0,3 mm cho khỏi lẫn vào mỡ


def test_the_atrial_wall_is_thin_and_closed(left):
    points, deep = np.array(left["cut"]["p"]).reshape(-1, 3), np.array(left["cut"]["deep"])
    outside, inside = points[deep > .999], points[deep < .001]
    thick = np.array([np.linalg.norm(inside - spot, axis=1).min() for spot in outside]) * 100
    assert np.isfinite(points).all() and len(outside) > 100 and 2 < np.median(thick) < 2.7 and np.percentile(thick, 90) < 3.5
    healthy = np.array([row for row in left["wall"] if row]) * 100
    assert 8 < np.median(healthy) < 12                                                                           # cùng mặt cắt đó, thành thất trái dày gấp bốn


def test_the_ridges_stay_inside_the_pouch(left):
    """Cơ lược chỉ có trong tiểu nhĩ, tâm nhĩ trái còn lại thì nhẵn. Veinot 1997 (10.1161/01.cir.96.9.3112, chỉ đọc tóm tắt): phần lớn bó rộng từ 1 mm."""
    ridges = left["comb"]
    assert len(ridges) > 1500 and np.isfinite(ridges).all() and ridges[:, 2].min() > 0
    assert within(ridges[::9], left["p"], left["f"]).mean() > .95


def test_the_papillary_muscles_hold_the_valve_at_the_right_distance(left):
    ring, cords = np.array(left["ring"]), left["cords"]
    for side in (-1, 1):
        mine = [cord for cord in cords if cord["side"] == side]
        assert {cord["leaf"] for cord in mine} == {0, 1} and len(mine) >= 8                                          # mỗi cơ nhú giữ cả hai lá van
        heads = np.unique(np.round([cord["head"] for cord in mine], 6), axis=0)
        gaps = np.array([np.linalg.norm(ring - head, axis=1).min() for head in heads]) * 100
        assert len(heads) >= 2 and 23.5 - 5 < gaps.mean() < 23.5 + 5, gaps
    long = np.array([np.linalg.norm(np.mean(cord["ends"], axis=0) - cord["head"]) for cord in cords]) * 100
    assert 14 < np.median(long) < 26 and long.max() < 32


def test_the_groove_holds_fat_an_artery_and_two_veins(left):
    """Rãnh nhĩ thất: mỡ (2), động mạch mũ (3, 4), tĩnh mạch tim lớn và xoang vành (5, 6)."""
    assert set(left["tones"]) == {"2", "3", "4", "5", "6"} and left["tones"]["5"] == 2 * left["tones"]["3"]


def test_the_chest_aorta_runs_behind_the_atrium(left):
    """Trong lưới gốc nó lấn vào tâm nhĩ trái 8 mm."""
    aorta = np.array(left["chest"])
    near = aorta[(aorta[:, 1] < -2.6) & (aorta[:, 1] > -3.45)]
    assert len(near) > 40 and not within(near, left["p"], left["f"]).any()


def test_tapping_the_opened_heart_reads_the_right_part(left):
    """Bấm vào tim đang bổ dọc thì đọc được tên phần nhìn thấy, không phải tên của phần thành tim đã bỏ đi."""
    taps = left["taps"]
    assert taps["nhi"] == "Tâm nhĩ trái" and taps["tui"].startswith("Tiểu nhĩ trái") and taps["that"] == "Cơ tâm thất trái"
    assert taps["van"] == "Van hai lá và dây chằng" and "Cơ nhú" in taps["nhu"]
