"""Quả tim và mỡ trong bụng trên hình 3D: những phần dựng thêm lúc chạy phải nằm đúng chỗ mà sách giải phẫu mô tả."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest
from test_mechanism import SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, smooth} = StrokeMechanismParts, {groups} = await unpack(STROKE_ANATOMY), body = (await unpack(STROKE_BODY)).groups, scene = StrokeMechanism.Mechanism.prototype, me = {T, u: {}};
  const spots = ({position, index, parts}) => { let from = 0; return parts.map(([name, count, latin]) => { const own = [...new Set(index.slice(from * 3, (from + count) * 3))].sort((a, b) => a - b); from += count; return [name, latin, own.map(v => [...position.slice(v * 3, v * 3 + 3)]), own]; }); };
  const raw = spots(groups.heart), heart = scene.lungArteries.call(me, smooth(groups.heart, name => /^(Tâm thất|Tâm nhĩ trái|Thân động mạch phổi)/.test(name))); scene.rooms(heart); scene.lard.call(me, heart);
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(heart.position, 3)); g.setAttribute('fat', new T.BufferAttribute(heart.fields.fat, 1)); g.setIndex(new T.BufferAttribute(heart.index, 1));
  const seat = scene.stenosis.call({T, heart: {geometry: g, userData: {parts: heart.parts}}}).toArray(), seams = scene.joinAorta(groups.artery), apron = scene.apron.call(me).geometry.attributes.position.array, at = v => [...groups.artery.position.slice(v * 3, v * 3 + 3)];
  process.stdout.write(JSON.stringify({raw: raw.map(([name, , points]) => [name, points]), now: spots(heart).map(([name, latin, points, own]) => [name, latin, points, own.map(v => heart.fields.fat[v])]), seat, seams: seams.map(([v, w]) => [at(v), at(w)]),
    near: [...spots(groups.artery), ...spots(body.airway), ...spots(body.vein)].filter(([name]) => /^(Động mạch chủ|Cung động|Khí quản|Phế quản chính|Tĩnh mạch chủ trên)/.test(name)).map(([name, , points]) => [name, points]),
    apron: Array.from({length: apron.length / 3}, (_, i) => [...apron.slice(i * 3, i * 3 + 3)]), skin: [...body.skin.position], gut: [...body.belly.position], pancreas: [...body.pancreas.position]}));
})();
"""


@pytest.fixture(scope="module")
def built() -> dict:
    files = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in files)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    out = json.loads(done.stdout)
    out["heart"] = {name: (np.array(points), np.array(fat)) for name, _, points, fat in out["now"] if not name.startswith("Động mạch phổi")}
    out["lung"] = {latin: np.array(points) for name, latin, points, _ in out["now"] if name.startswith("Động mạch phổi")}
    return out


def gaps(points: np.ndarray, others: np.ndarray) -> np.ndarray:
    return np.array([np.linalg.norm(others - p, axis=1).min() for p in points])


def test_smoothing_keeps_every_chamber_where_it_was(built):
    for name, points in built["raw"]:
        old, now = np.array(points), built["heart"][name][0]
        size = np.ptp(old, axis=0).max()
        assert np.abs(now.min(0) - old.min(0)).max() < .06 * size and np.abs(now.max(0) - old.max(0)).max() < .06 * size, name


def test_fat_follows_the_coronary_arteries_and_favours_the_right_ventricle(built):
    """Mỡ thượng tâm mạc nằm dọc mạch vành, bên thất phải nhiều hơn thất trái (Rabkin 2007)."""
    vessels = np.concatenate([built["heart"][name][0] for name in ("Động mạch vành trái", "Động mạch vành phải", "Nhánh gian thất trước", "Nhánh mũ")])
    share = {}
    for name in ("Tâm thất trái", "Tâm thất phải", "Tâm nhĩ trái", "Tâm nhĩ phải"):
        points, fat = built["heart"][name]
        share[name] = (fat > .53).mean()
        assert not (fat > .53).any() or gaps(points[fat > .53], vessels).max() < .10, name                  # không quá 1 cm quanh mạch vành
    assert 1.5 < share["Tâm thất phải"] / share["Tâm thất trái"] < 5 and .1 < share["Tâm thất phải"] < .45         # còn chừa chỗ để thấy thớ cơ
    assert max(share["Tâm nhĩ trái"], share["Tâm nhĩ phải"]) < .1


def test_outer_muscle_fibres_wind_as_a_left_handed_helix(built):
    """Nhìn từ ngoài vào, thớ cơ lớp ngoài đi từ đáy tim xuống mỏm và sang trái của người bệnh (Sengupta 2006)."""
    base = np.array([float(v) for v in re.search(r"vec3 base = v_at - vec3\(([^)]+)\)", SCENE).group(1).split(",")])
    around, along = (float(v) for v in re.search(r"vec2\(turn \* ([\d.]+) - down \* ([\d.]+), ", SCENE).groups())
    left = built["heart"]["Tâm thất trái"][0]
    apex = left[(left @ np.array([.55, -.62, .5])).argmax()]
    axle = (apex - base) / np.linalg.norm(apex - base)
    side = np.cross(axle, [.6, 0, .8])
    side /= np.linalg.norm(side)

    def streak(p):
        q = p - base
        return np.arctan2(q @ np.cross(side, axle), q @ side) * around - (q @ axle) * along

    middle = left[np.abs((left - base) @ axle - .45) < .1]
    front = middle[middle[:, 2].argmax()]
    out = front - base - ((front - base) @ axle) * axle
    radius, out = np.linalg.norm(out), out / np.linalg.norm(out)
    right = np.cross(-axle, out)                                       # bên phải của người đang nhìn vào, đáy tim ở trên: bên trái của người bệnh
    step = lambda degrees: abs(streak(front + .01 * (np.cos(np.radians(degrees)) * right + np.sin(np.radians(degrees)) * axle)) - streak(front))  # noqa: E731
    best = min(range(0, 180, 2), key=step)                             # hướng mà vân cơ không đổi, tính từ phương ngang
    assert .2 < radius < .6 and 45 < best < 75 and step(best) < .1 * step(180 - best)


def test_lung_arteries_grow_from_the_trunk_and_pass_between_their_neighbours(built):
    trunk = built["heart"]["Thân động mạch phổi"][0]
    for latin, points in built["lung"].items():
        rings = points.reshape(-1, 16, 3)
        axis, radius = rings.mean(1), np.linalg.norm(rings - rings.mean(1, keepdims=True), axis=2).mean(1)
        toward = 1 if latin.startswith("Left") else -1                                  # x dương là bên trái của người bệnh
        assert (axis[-1, 0] - axis[0, 0]) * toward > .25 and .015 < radius[-1] < .03 and np.all(np.diff(radius[8:]) < .001), latin
        if "," not in latin:
            assert gaps(axis[:1], trunk).max() < .14 and 1.8 < radius.max() * 20 < 2.6, latin                  # đường kính gốc, cm
        for name, others in built["near"]:
            hits = np.array([np.linalg.norm(np.array(others) - c, axis=1).min() - r for c, r in zip(axis, radius)])
            assert hits.min() > -.02, (latin, name)                                    # chạm nhau thì được, không xuyên qua nhau quá 2 mm
    assert built["lung"]["Left pulmonary artery"][:, 1].max() > built["lung"]["Right pulmonary artery"][:, 1].max()            # động mạch phổi trái vắt cao hơn


def test_only_the_trunk_of_the_left_anterior_descending_is_narrowed(built):
    points, narrow = built["heart"]["Nhánh gian thất trước"]
    seat, tight = np.array(built["seat"]), points[narrow > .97]
    appendage = built["heart"]["Tâm nhĩ trái"][0]
    assert points[:, 1].min() + .45 * np.ptp(points[:, 1]) < seat[1] < appendage[appendage[:, 2] > .4][:, 1].min()             # nửa trên của mạch, không bị tiểu nhĩ che
    assert np.linalg.norm(points[narrow > 0] - seat, axis=1).max() < .09 and 8 <= len(tight) < 40
    axis = np.linalg.svd(tight - tight.mean(0))[2][0]
    wall = np.linalg.norm((tight - seat) - ((tight - seat) @ axis)[:, None] * axis, axis=1).mean()
    squeeze = float(re.search(r"objectNormal \* ([\d.]+) \* uCoronary \* fat", SCENE).group(1))
    assert .55 < squeeze / wall < .85                                                  # hẹp nặng, chưa tắc hẳn
    assert all((built["heart"][name][1] == 0).all() for name in ("Động mạch vành phải", "Nhánh mũ", "Động mạch vành trái"))


def test_the_aorta_is_one_piece(built):
    assert len(built["seams"]) == 24 and all(a == b for a, b in built["seams"])
    assert "this.weld(this.artery.geometry, seams)" in SCENE


def test_the_fat_apron_hangs_inside_the_belly_in_front_of_everything(built):
    apron, skin = np.array(built["apron"]), np.array(built["skin"]).reshape(-1, 3)
    gut, pancreas = (np.array(built[key]).reshape(-1, 3) for key in ("gut", "pancreas"))
    assert apron[:, 1].max() < pancreas[:, 1].min() + .2 and 1 < np.ptp(apron[:, 1]) < 1.8
    for low in np.arange(-6.5, -5.2, .1):
        row, wall = (points[(np.abs(points[:, 1] - low) < .08) & (np.abs(points[:, 0]) < 1.2)] for points in (apron, skin))
        turn = lambda points: np.arctan2(points[:, 0], points[:, 2])  # noqa: E731
        for angle in np.arange(-.9, 1, .3):
            mine, outer = (np.hypot(points[:, 0], points[:, 2])[np.abs(turn(points) - angle) < .12] for points in (row, wall[wall[:, 2] > 0]))
            assert not len(mine) or not len(outer) or mine.max() < outer.min() - .02, (low, angle)                              # nằm trong thành bụng
    middle = apron[np.abs(apron[:, 0]) < .5]
    assert middle[:, 2].min() > gut[(gut[:, 1] < -5.2) & (np.abs(gut[:, 0]) < .5)][:, 2].max()                                    # trước động mạch chủ bụng
    assert "if (s.fat > .012 && !this.omentum)" in SCENE                                       # người không béo phì thì không phải dựng
