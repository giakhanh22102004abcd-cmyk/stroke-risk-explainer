"""Hình dáng trên hình 3D: lưới thô được là tròn và những mạch, đoạn ruột dựng thêm lúc chạy phải đúng cỡ, đúng chỗ, không rách."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest
from test_mechanism import SCENE

from stroke_advisor import config
from stroke_advisor.demo_page import MECHANISM_DIR

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, curve, settle, girth} = StrokeMechanismParts, scene = StrokeMechanism.Mechanism.prototype, {groups, lines, stop} = await unpack(STROKE_ANATOMY), body = (await unpack(STROKE_BODY)).groups;
  const rims = ({index, position}) => { const n = position.length / 3, seen = new Map(); for (let i = 0; i < index.length; i++) { const a = index[i], b = index[i % 3 === 2 ? i - 2 : i + 1], id = Math.min(a, b) * n + Math.max(a, b); seen.set(id, (seen.get(id) || 0) + 1); } return [...seen.values()].filter(v => v === 1).length; };
  const volume = ({index, position: p}) => { let sum = 0; for (let i = 0; i < index.length; i += 3) { const [a, b, c] = [index[i] * 3, index[i + 1] * 3, index[i + 2] * 3]; sum += p[a] * (p[b + 1] * p[c + 2] - p[b + 2] * p[c + 1]) - p[a + 1] * (p[b] * p[c + 2] - p[b + 2] * p[c]) + p[a + 2] * (p[b] * p[c + 1] - p[b + 1] * p[c]); } return sum / 6; };
  const rounded = Object.fromEntries(Object.entries({cortex: groups.cortex, liver: body.liver, artery: groups.artery, skin: body.skin}).map(([name, old]) => { const now = curve(old, .001, 2), kept = old.position.every((v, i) => v === now.position[i]);
    return [name, {kept, rims: [rims(old), rims(now)], volume: [volume(old), volume(now)], faces: [old.index.length / 3, now.index.length / 3], parts: [old.parts, now.parts].map(all => (all || []).map(part => part[0])), counted: now.parts ? now.parts.reduce((sum, part) => sum + part[1], 0) : now.index.length / 3, fields: Object.values(now.fields).every(all => all.length === now.position.length / 3)}]; }));
  const flat = settle(body.skin, StrokeMechanism.FACE, 6), box = p => [0, 1, 2].map(k => { let low = 9, high = -9; for (let i = k; i < p.length; i += 3) { low = Math.min(low, p[i]); high = Math.max(high, p[i]); } return [low, high]; });
  const gone = Array.from({length: flat.position.length / 3}, (_, i) => Math.hypot(...[0, 1, 2].map(k => flat.position[i * 3 + k] - body.skin.position[i * 3 + k])));
  const wide = girth(groups.artery), middle = name => { let from = 0; for (const [part, count] of groups.artery.parts) { if (part === name) { const all = [...groups.artery.index.slice(from * 3, (from + count) * 3)].map(v => wide[v]).sort((a, b) => a - b); return all[all.length >> 1]; } from += count; } };
  const widths = Object.fromEntries(['Động mạch chủ lên', 'Động mạch cảnh chung trái', 'Động mạch não giữa, đoạn M1 trái', 'Các động mạch đậu vân trái'].map(name => [name, middle(name)]));
  const count = groups.artery.index.length; scene.without(groups.artery, 'Các động mạch đậu vân trái');
  const points = lines.m1.p.map(p => new T.Vector3(...p)), way = new T.CatmullRomCurve3(points, false, 'centripetal'), long = way.getLength(), flow = s => lines.m1.f[0] + (lines.m1.f[lines.m1.f.length - 1] - lines.m1.f[0]) * s / long;
  const deep = {geometry: new T.BufferGeometry(), userData: {parts: groups.deep.parts}}; deep.geometry.setAttribute('position', new T.BufferAttribute(groups.deep.position, 3)); deep.geometry.setIndex(new T.BufferAttribute(groups.deep.index, 1));
  const me = Object.assign(Object.create(scene), {T, u: {}, deep, m1Track: {curve: way, flow}, stopAt: long * .6}), fan = me.fan().geometry, at = fan.attributes.position.array, own = [];
  for (let i = 0; i < at.length; i += 3) own.push([...at.slice(i, i + 3)]);
  const lentiform = []; me.eachVertex('deep', 'Nhân bèo trái', (x, y, z) => lentiform.push([x, y, z]));
  const colon = scene.colon.call({T}).geometry.attributes, row = (all, k) => Array.from({length: all.count}, (_, i) => [...all.array.slice(i * k, i * k + 3)]);
  process.stdout.write(JSON.stringify({rounded, flat: {gone, box: [box(body.skin.position), box(flat.position)], volume: [volume(body.skin), volume(flat)]}, widths, dropped: [count, groups.artery.index.length, groups.artery.parts.map(part => part[0])], fan: own, index: [...fan.index.array], m1: Array.from({length: 60}, (_, i) => way.getPointAt(i / 59).toArray()), lentiform,
    leak: me.leak.toArray(), colon: row(colon.position, 3), seen: Array.from({length: colon.color.count}, (_, i) => colon.color.array[i * 4 + 3]), skin: [...body.skin.position], liver: [...body.liver.position]}));
})();
"""


@pytest.fixture(scope="module")
def shaped() -> dict:
    files = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in files)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@needs_node
def test_rounding_adds_points_but_moves_none_and_tears_nothing(shaped):
    for name, one in shaped["rounded"].items():
        assert one["kept"] and one["fields"] and one["rims"][0] == one["rims"][1], name                           # đỉnh cũ giữ chỗ, mép hở không thêm
        assert one["faces"][1] > one["faces"][0] * 1.05 and one["counted"] == one["faces"][1] and one["parts"][0] == one["parts"][1], name
        old, now = one["volume"]
        assert 0 <= now / old - 1 < (.12 if name in ("cortex", "artery") else .02), (name, old, now)                  # ống tám cạnh, hồi não thô thì cắt lẹm vào trong mặt cong: là tròn thì đầy thêm


@needs_node
def test_smoothing_the_skin_keeps_the_face_and_the_size(shaped):
    flat, gone, skin = shaped["flat"], np.array(shaped["flat"]["gone"]), np.array(shaped["skin"]).reshape(-1, 3)
    x, y, z = np.abs(skin[:, 0]), skin[:, 1], skin[:, 2]
    nose_and_mouth, ear, hand = (x < .3) & (y > -.9) & (y < .1) & (z > .75), (x > .72) & (y > -.5) & (y < .1), (x > 2) & (y < -6.3)
    assert min(nose_and_mouth.sum(), ear.sum(), hand.sum()) > 40 and gone[nose_and_mouth | ear | hand].max() == 0
    assert .002 < np.median(gone[y > .5]) < .03 and np.percentile(gone, 99) < .06                                     # đỉnh đầu nhích chừng 2 mm, chủ yếu là trượt dọc theo da; 1 đơn vị là 100 mm
    assert np.abs(np.array(flat["box"][1]) - np.array(flat["box"][0])).max() < .03
    assert abs(flat["volume"][1] / flat["volume"][0] - 1) < .01


@needs_node
def test_vessels_swell_by_their_own_size(shaped):
    """Máu ép thì mạch phồng theo bán kính của chính nó. Trước đây mọi mạch phồng như nhau nên mạch nhỏ trong não to thành khúc."""
    wide = shaped["widths"]
    assert .09 < wide["Động mạch chủ lên"] <= .13 and .025 < wide["Động mạch cảnh chung trái"] < .05 and .012 < wide["Động mạch não giữa, đoạn M1 trái"] < .026
    assert wide["Các động mạch đậu vân trái"] < .008
    assert re.search(r"\(uPress \+ uSupple \* .+?\) \* girth \* beatAt\(flow\)", SCENE)


@needs_node
def test_the_deep_arteries_match_what_anatomists_measured(shaped):
    """Động mạch đậu vân: 3 đến 18 nhánh, trung bình 9 (Marinković 1985, J Neurosurg); đường kính 0,08 đến 0,84 mm (Marinković 1985, Stroke)."""
    before, after, parts = shaped["dropped"]
    assert after < before and "Các động mạch đậu vân trái" not in parts
    points, index = np.array(shaped["fan"]), np.array(shaped["index"]).reshape(-1, 3)
    owner = np.arange(len(points))
    while True:                                                                                                       # gom thành từng ống liền
        low = owner[index].min(axis=1)
        fresh = owner.copy()
        for k in range(3):
            np.minimum.at(fresh, index[:, k], low)
        if (fresh == owner).all():
            break
        owner = fresh
    tubes = [points[owner == one] for one in np.unique(owner)]
    m1, low, high = np.array(shaped["m1"]), np.array(shaped["lentiform"]).min(0), np.array(shaped["lentiform"]).max(0)
    start = [tube[:7].mean(0) for tube in tubes]
    stems = [tube for tube, first in zip(tubes, start) if np.linalg.norm(m1 - first, axis=1).min() < .006]
    assert len(stems) == 9 and len(tubes) > 20
    for tube in tubes:
        rings = tube.reshape(-1, 7, 3)
        across = 2 * np.linalg.norm(rings - rings.mean(axis=1, keepdims=True), axis=2).mean(axis=1) * 100
        assert .08 < across.min() and across.max() < .85 and across[-1] < across[0]                                   # milimét, nhỏ dần về ngọn
    tips = np.array([tube[-7:].mean(0) for tube in stems])
    assert (tips[:, 0] > low[0] - .03).all() and (tips[:, 0] < high[0] + .03).all() and (tips[:, 2] > low[2]).all() and (tips[:, 2] < high[2]).all()
    assert (tips[:, 1] > low[1] + .4 * (high[1] - low[1])).all() and (tips[:, 1] > high[1]).sum() == 6                 # sáu nhánh ngoài vượt qua nhân bèo, ba nhánh trong thì dừng ở giữa
    assert ((np.array(shaped["leak"]) > low - .02) & (np.array(shaped["leak"]) < high + .02)).all()                    # chỗ vỡ nằm trong nhân bèo


@needs_node
def test_the_transverse_colon_hangs_between_its_two_flexures(shaped):
    """Góc lách cao hơn góc gan, ở giữa võng xuống; cả đoạn ruột nằm trong thành bụng, dưới gan."""
    colon, seen = np.array(shaped["colon"]), np.array(shaped["seen"])
    colon = colon[seen > .5]
    rings = np.array(shaped["colon"]).reshape(-1, 43, 3)[:, :-1]
    across = 2 * np.linalg.norm(rings - rings.mean(axis=1, keepdims=True), axis=2).mean(axis=1) * 100
    assert 28 < across.min() and across.max() < 45                                                                    # milimét, có bướu nên chỗ to chỗ nhỏ
    top = lambda low, high: rings.mean(axis=1)[(rings.mean(axis=1)[:, 0] > low) & (rings.mean(axis=1)[:, 0] < high)][:, 1].max()  # noqa: E731
    assert top(.8, 1.2) > top(-1.2, -.8) + .2 > top(-.2, .2) + .2
    skin, liver = (np.array(shaped[key]).reshape(-1, 3) for key in ("skin", "liver"))
    for low in np.arange(-5.9, -4.7, .15):
        wall, mine = (points[(np.abs(points[:, 1] - low) < .09) & (np.abs(points[:, 0]) < 1.65)] for points in (skin, colon))
        for angle in np.arange(-1.5, 1.6, .25):
            turn = lambda points: np.arctan2(points[:, 0], points[:, 2])  # noqa: E731
            inner, outer = (np.hypot(points[:, 0], points[:, 2])[np.abs(turn(points) - angle) < .12] for points in (mine, wall))
            assert not len(inner) or not len(outer) or inner.max() < outer.max() - .02, (round(low, 2), round(angle, 2))
    right = liver[(liver[:, 0] < -.6)]
    assert colon[colon[:, 0] < -.6][:, 1].max() < right[:, 1].min() + .12


def test_no_method_is_overwritten_by_a_value_of_the_scene():
    """``this.x = ...`` trùng tên một hàm của cảnh thì hàm biến mất, và cả khung 3D tắt lúc mở trang."""
    body = SCENE[SCENE.index("class Mechanism {"):]
    methods = set(re.findall(r"^    (?:async |static )?(\w+)\([^)]*\) \{", body, flags=re.M)) - {"constructor"}
    assert len(methods) > 40
    assert not methods & set(re.findall(r"this\.(\w+) = ", body))


def test_the_reference_list_names_the_measurements():
    text = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    assert "10.3171/jns.1985.63.2.0266" in text and "10.1161/01.str.16.6.1022" in text
