"""Tâm thất trái bổ dọc sau nhồi máu cơ tim: thành cơ, vết sẹo và cục máu đông phải đúng như số đo trên người thật."""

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

# Dựng đúng hình của cảnh từ lưới giải phẫu, rồi áp phép làm mỏng vết sẹo giống card đồ hoạ làm trên từng đỉnh.
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, smooth} = StrokeMechanismParts, scene = StrokeMechanism.Mechanism.prototype, {groups} = await unpack(STROKE_ANATOMY), shades = {uPlane: {value: new T.Vector4()}}, me = Object.assign(Object.create(scene), {T, u: new Proxy(shades, {get: (all, key) => all[key] || (all[key] = {value: 0})})});
  me.atrium = me.chamber(groups.heart); const heart = smooth(groups.heart, name => /^(Tâm thất|Tâm nhĩ trái|Thân động mạch phổi)/.test(name));
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(heart.position, 3)); g.setIndex(new T.BufferAttribute(heart.index, 1));
  me.heart = {geometry: g, userData: {parts: heart.parts}};
  me.apex = me.tip('heart', 'Tâm thất trái', [.55, -.62, .5]); me.sliced = me.ventricle(); const {mid, down, across, face} = me.cavity, {wall} = me.sliced.userData, [bowl, slab] = me.sliced.children;
  const spot = (angle, r) => mid.clone().addScaledVector(down, Math.cos(angle) * r).addScaledVector(across, Math.sin(angle) * r), {thin, near} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
  const gone = p => { const t = Math.min(1, Math.max(0, (p.distanceTo(me.apex) - .38) / (.2 - .38))); return t * t * (3 - 2 * t); };
  const rows = wall.map((hits, k) => { if (!hits) return null; const a = k / (wall.length - 1) * Math.PI * 2, inside = spot(a, hits[0]), dead = gone(inside); return {angle: a, healthy: hits[1] - hits[0], now: hits[1] - hits[0] - thin * dead, dead}; }).filter(Boolean);
  const bed = me.apex.clone().lerp(me.centre('heart', 'Tâm thất trái'), near), low = bed.clone().sub(mid), floor = wall[0][0] + thin * gone(spot(0, wall[0][0])), P = slab.geometry.attributes.position.array, off = [];
  for (let i = 0; i < P.length; i += 3) off.push(Math.abs(P[i] * face.x + P[i + 1] * face.y + P[i + 2] * face.z - face.dot(mid)));
  const label = me.scar(-.18), deep = bowl.geometry.attributes.deep.array;
  // Hồng cầu quẩn trong lòng thất: đo từng hạt ở nhiều thời điểm, xem còn cách mặt trong của thành và mặt cắt bao xa
  const swirl = new StrokeMechanismParts.Swirl(T, ...me.eddy), at = new T.Vector3(), M = new T.Matrix4(), blood = {gap: 9, front: -9};
  for (let time = 0; time < 24; time += .4) { swirl.step(time, 1, 1); for (let i = 0; i < swirl.group.count; i += 1) { swirl.group.getMatrixAt(i, M); at.setFromMatrixPosition(M).sub(mid); const x = at.dot(down), y = at.dot(across), hits = wall[Math.round((Math.atan2(y, x) / (Math.PI * 2) + 1) % 1 * (wall.length - 1))]; if (hits) blood.gap = Math.min(blood.gap, hits[0] - Math.hypot(x, y)); blood.front = Math.max(blood.front, at.dot(face)); } }
  process.stdout.write(JSON.stringify({blood, rows, share: rows.length / wall.length, clot: {down: low.dot(down), side: Math.hypot(low.dot(across), low.dot(face)), floor}, flat: Math.max(...off), label: {dead: gone(label), off: Math.abs(label.dot(face) - face.dot(mid))}, deep: [Math.min(...deep), Math.max(...deep)], bad: [...deep, ...P].filter(x => !Number.isFinite(x)).length}));
})();
"""


@pytest.fixture(scope="module")
def built() -> dict:
    numbers = {"thin": float(re.search(r"normalize\(position - heart\) \* (\.\d+) \* gone", SCENE).group(1)), "near": float(re.search(r"bed = this\.apex\.clone\(\)\.lerp\(chamber, (\.\d+)\)", SCENE).group(1))}
    files = ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in files)], input=json.dumps(numbers), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_the_cut_shows_a_whole_wall_of_real_thickness(built):
    """Mặt cắt chạy từ vách liên thất, qua mỏm, sang thành bên; chỗ hở chỉ là đáy tim, nơi có hai van. Thành lành dày khoảng 1 cm (1 đơn vị là 100 mm)."""
    healthy = np.array([row["healthy"] for row in built["rows"]]) * 100
    assert built["share"] > .65 and built["bad"] == 0 and built["flat"] < 1e-6
    assert 8 < np.median(healthy) < 12 and healthy.min() > 6 and healthy.max() < 12


def test_the_old_scar_is_as_thin_as_it_gets_in_patients(built):
    """Shah và cộng sự 2013: thành mỏng là từ 5,5 mm trở xuống, và chỗ có nhiều sẹo dày trung bình 4,1 mm. Nơi cơ còn sống thì không được mỏng theo."""
    dead = [row["now"] * 100 for row in built["rows"] if row["dead"] > .98]
    alive = [row["now"] * 100 for row in built["rows"] if row["dead"] < .02]
    assert len(dead) > 10 and 3 < min(dead) and max(dead) < 5.5 and abs(np.mean(dead) - 4.1) < .3
    assert len(alive) > 40 and min(alive) > 6


def test_the_clot_sits_on_the_scar_at_the_apex(built):
    """Jugdutt và Sivaram 1989: hơn 80% cục máu đông trong thất trái nằm ở mỏm. Trên hình, cục máu chạm vết sẹo chứ không lơ lửng."""
    clot = built["clot"]
    assert clot["down"] < clot["floor"] < clot["down"] + .075 * 1.42 and clot["side"] < .04


def test_the_scar_label_points_at_the_scar(built):
    assert built["label"]["dead"] > .9 and built["label"]["off"] < 1e-6
    assert "['Cơ tim đã chết: mỏng, không bóp', this.scar(-.18)" in SCENE


def test_the_slow_blood_stays_inside_the_cavity(built):
    """Hồng cầu bán kính 1,35 mm: không hạt nào lún vào thành cơ, kể cả lúc thành dày lên vì co bóp, và không hạt nào trôi ra trước mặt cắt."""
    assert built["blood"]["gap"] * 100 > 1.35 + 1.5 and built["blood"]["front"] < 0
