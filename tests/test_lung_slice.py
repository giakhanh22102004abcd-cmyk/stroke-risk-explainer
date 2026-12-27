"""Phổi phải bổ dọc: mặt phẳng đi đúng cây phế quản, tiểu thuỳ đúng cỡ, đốm than và hốc khí nằm đúng chỗ như phổi mổ ra (Takahashi 2008, đọc bản đầy đủ)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

import numpy as np
import pytest
from test_brain_slice import CANVAS, SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = CANVAS + """
(async () => {
  const T = THREE, {unpack} = StrokeMechanismParts, {groups} = await unpack(STROKE_BODY), one = value => ({value}), own = {uTar: one(0), uSwollen: one(0), uHalf: one(1), uDim: one(0), uShow: one(1)}, {at, right, up, out} = eval('(' + process.env.PLANE + ')'), list = eval('(' + process.env.BRONCHI + ')');
  const me = Object.create(StrokeMechanism.Mechanism.prototype); Object.assign(me, {T, u: new Proxy({}, {get: () => one(0)}), organ: {lung: own}});
  const shape = ({position, index, parts}) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(position, 3)); g.setIndex(new T.BufferAttribute(index, 1)); return Object.assign(new T.Mesh(g), {userData: {parts}}); }; me.lung = shape(groups.lung);
  const sharp = StrokeMechanismParts.curve(groups.lung, .001, 2), plain = me.lung; me.lung = shape(sharp); const fine = me.lungSlice().userData.plan; me.lung = plain; const slab = me.lungSlice(), {lobes, lobules, spots, holes, pipes} = slab.userData.plan, name = ([x, y]) => (slab.userData.name(x, y) || [''])[0], all = tar => { own.uTar.value = tar; own.uSwollen.value = 1 - tar; return {spots: spots.map(name), holes: holes.map(name)}; };
  const tubes = []; let start = 0; for (const [, count, pro] of groups.airway.parts) { if (/[Rr]ight/.test(pro)) for (const v of new Set(groups.airway.index.subarray(start * 3, (start + count) * 3))) { const d = at.map((c, k) => groups.airway.position[v * 3 + k] - c); tubes.push([right, up, out].map(axis => axis.reduce((sum, x, k) => sum + x * d[k], 0))); } start += count; }
  process.stdout.write(JSON.stringify({plane: [right, up, out], list, tubes, lobes: lobes.map(({loop}) => loop.map(p => p.slice(0, 2))), lobules: lobules.map(({at, cell, lobe}) => ({at, cell, lobe})), spots, holes, pipes: pipes.map(({node: {at, r}}) => [...at, r]), smoker: all(1), copd: all(0),
    fine: fine.spots, ring: list.map(([line]) => name(line[1])), flat: Array.from(slab.geometry.attributes.position.array)}));
})();
"""


@pytest.fixture(scope="module")
def lung() -> dict:
    plane, bronchi = re.search(r"const CARINA = (\{.*?\});", SCENE).group(1), re.search(r"const BRONCHI = (\[.*?\]);\n", SCENE, re.DOTALL).group(1)
    files = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in files)], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PLANE": plane, "BRONCHI": bronchi})
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def away(points: np.ndarray, loop: list) -> np.ndarray:
    """Khoảng cách từ từng điểm tới một đường viền khép kín."""
    a, b = np.array(loop)[:, :2], np.roll(np.array(loop)[:, :2], -1, axis=0)
    t = np.clip(((points[:, None] - a) * (b - a)).sum(-1) / np.maximum(((b - a) ** 2).sum(-1), 1e-12), 0, 1)
    return np.linalg.norm(a + t[..., None] * (b - a) - points[:, None], axis=-1).min(axis=1)


def area(loop: list) -> float:
    x, y = np.array(loop)[:, 0], np.array(loop)[:, 1]
    return abs((x * np.roll(y, -1) - y * np.roll(x, -1)).sum()) / 2


def test_the_plane_follows_the_real_bronchial_tree(lung):
    """1 đơn vị là 100 mm. Phế quản chính và phế quản thuỳ nằm ngay trên mặt cắt; nhánh nào cũng cách phế quản thật của lưới không quá 8 mm."""
    axes, tubes = np.array(lung["plane"]), np.array(lung["tubes"])
    assert np.abs(axes @ axes.T - np.eye(3)).max() < .01
    for (path, start, end), name in zip(lung["list"], lung["ring"], strict=True):
        gaps = [np.linalg.norm(tubes[:, :2] - point, axis=1).min() for point in path]
        assert max(gaps) < .08 and start > end, path[0]
        assert name.startswith("Phế quản"), path[0]
    for path, *_ in lung["list"][:2]:
        for point in path[:6]:
            near = tubes[np.linalg.norm(tubes[:, :2] - point, axis=1) < .09]
            assert np.percentile(np.abs(near[:, 2]), 25) < .07, point


def test_the_three_lobes_have_a_human_size(lung):
    upper, middle, lower = (np.array(loop) for loop in lung["lobes"])
    everything = np.vstack([upper, middle, lower])
    wide, tall = np.ptp(everything, axis=0) * 10                                                                    # cm
    assert 23 < tall < 28 and 10 < wide < 13.5
    assert upper[:, 1].min() < middle[:, 1].max() and middle[:, 1].min() - lower[:, 1].max() < .02          # ba thuỳ áp sát nhau, chỉ cách một khe
    assert all(np.linalg.norm(loop - np.roll(loop, -1, axis=0), axis=1).max() < .33 for loop in (upper, middle, lower))          # nối đúng đầu: chỗ hở duy nhất là rốn phổi


def test_lobules_are_one_to_three_centimetres(lung):
    """Vách tiểu thuỳ cách nhau 1 đến 3 cm."""
    across = [np.sqrt(area(one["cell"]) * 4 / np.pi) * 10 for one in lung["lobules"]]
    assert 1 < np.percentile(across, 5) and np.percentile(across, 95) < 3 and 60 < len(across) < 120


def test_spots_and_holes_sit_mid_lobule_and_mostly_up_high(lung):
    """Đốm than và hốc khí nằm giữa tiểu thuỳ, cách vách và màng phổi 2,5 mm; hốc khí dày ở thuỳ trên, thưa ở đáy phổi."""
    for kind in ("spots", "holes"):
        points = np.array(lung[kind])
        home = np.array([np.linalg.norm(np.array([one["at"] for one in lung["lobules"]]) - p[:2], axis=1).argmin() for p in points])
        for i, p in enumerate(points):
            one = lung["lobules"][home[i]]
            gap = min(away(p[None, :2], one["cell"])[0], away(p[None, :2], lung["lobes"][one["lobe"]])[0])
            assert gap > (.0249 + p[2] if kind == "holes" else .0249), (kind, p)
    holes, lobe = np.array(lung["holes"]), [np.array(loop) for loop in lung["lobes"]]
    share = lambda keep, loop: (np.pi * holes[keep, 2] ** 2).sum() / area(loop)
    high, low = holes[:, 1] > lobe[1][:, 1].max(), holes[:, 1] < -.35
    assert share(high, lobe[0]) > 3 * share(low, lobe[2]) and .03 < share(high, lobe[0]) < .30


def test_tapping_reads_what_the_disease_shows(lung):
    """Người hút thuốc: bấm vào đốm đen đọc được đốm than. Người phổi tắc nghẽn: bấm vào hốc đọc được hốc khí. Không lẫn sang nhau."""
    for who, kind, text in (("smoker", "spots", "Đốm than"), ("copd", "holes", "Hốc khí")):
        assert np.mean([name.startswith(text) for name in lung[who][kind]]) > .7, who
    assert not any(name.startswith("Hốc khí") for name in lung["smoker"]["holes"])
    assert not any(name.startswith("Đốm than") for name in lung["copd"]["spots"])


def test_phone_and_computer_draw_the_same_spots(lung):
    """Lưới trên điện thoại thô hơn trên máy tính, nhưng đốm nào vẫn ở chỗ đó, để nhãn chỉ đúng trên mọi máy."""
    rough, fine = np.array(lung["spots"]), np.array(lung["fine"])
    apart = np.linalg.norm(rough[:, None, :2] - fine[None, :, :2], axis=2).min(axis=1)
    assert (apart < .002).mean() > .93


def test_the_cut_is_shown_for_every_illness_of_the_lung():
    """Người chỉ hít không khí ô nhiễm có ít đốm than hơn người hút thuốc (Takano 2019), và không có hốc khí."""
    tar = {key: float(re.search(rf"organ\('{key}'.*?look: \{{tar: ([\d.]+)", SCENE).group(1)) for key in ("smoking", "air")}
    assert .3 < tar["air"] < .6 * tar["smoking"] and re.search(r"organ\('air'.*?swollen: \.12, lungHalf: 1", SCENE)
    for key, shown in (("smoking", True), ("copd", True), ("air", True)):
        scene = SCENE[SCENE.index(f"organ('{key}'"):]
        assert ("lungHalf: 1" in scene[:scene.index("labels:")]) is shown, key
    points = [tuple(float(x) for x in spot) for spot in re.findall(r"onLung\((-?[\d.]+), (-?[\d.]+)\)", SCENE)]
    assert len(points) == 4


def test_labels_point_at_the_thing_they_name(lung):
    """Nhãn đốm đen chỉ đúng một đốm, nhãn hốc khí chỉ đúng một hốc, nhãn đường thở chỉ đúng một phế quản."""
    soot, hole, tube, dust = ([float(x) for x in spot] for spot in re.findall(r"onLung\((-?[\d.]+), (-?[\d.]+)\)", SCENE))
    for point, things in ((soot, lung["spots"]), (dust, lung["spots"]), (hole, lung["holes"]), (tube, lung["pipes"])):
        near = min(things, key=lambda thing: np.hypot(thing[0] - point[0], thing[1] - point[1]))
        assert np.hypot(near[0] - point[0], near[1] - point[1]) < max(near[2], .012), point
