"""Thứ trôi theo máu trên hình 3D phải nằm lọt trong lòng mạch: ở động mạch cảnh thì gọn, trong tim và động mạch chủ thì toả rộng, và luôn đi tới."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from test_mechanism import SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

# Dựng đúng con đường từ tâm thất trái lên não với bán kính lòng mạch lấy từ lưới giải phẫu, rồi đo từng hạt lệch khỏi giữa lòng mạch bao xa.
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, Trail} = StrokeMechanismParts, {lines} = await unpack(STROKE_ANATOMY), V = (...p) => new T.Vector3(...p), out = {};
  const wide = (p, room) => Object.assign(p, {room}), along = ({p, r}, part) => p.map((at, i) => wide(V(...at), r[i] * part)), aorta = along(lines.aorta, .72).slice(2, 14), neck = along(lines.cca, .62), real = [...lines.aorta.p.slice(2, 14).map((p, i) => [V(...p), lines.aorta.r[i + 2], 'aorta']), ...lines.cca.p.map((p, i) => [V(...p), lines.cca.r[i], 'neck'])];
  for (const [name, near] of [['close', .5], ['far', 1]]) for (const kind of ['blood', 'fat']) {
    const trail = new Trail(T, [...aorta, ...neck], kind, {value: null}); const m = new T.Matrix4(), at = V(), seen = {aorta: [], neck: []}; let back = 0, last = null;
    for (let t = 0; t < 6; t += .1) { trail.step(t, 1, 1, near); const now = [];
      trail.items.forEach((_, i) => { trail.motes.getMatrixAt(i, m); at.setFromMatrixPosition(m); let best = null, gap = Infinity; for (const spot of real) { const d = spot[0].distanceTo(at); if (d < gap) { gap = d; best = spot; } } now.push(m.elements[0]);
        let off = Infinity; for (let k = 0; k <= 400; k += 1) off = Math.min(off, trail.curve.getPointAt(k / 400, V()).distanceTo(at)); if (t < .05) seen[best[2]].push((off + m.elements[0]) / best[1]); }); }
    const places = trail.places; for (let k = 1; k < places.length; k += 1) if (places[k] < places[k - 1]) back += 1;
    out[`${kind} ${name}`] = {aorta: seen.aorta, neck: seen.neck, back, ends: [places[0], places[places.length - 1]]};
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


@pytest.fixture(scope="module")
def flow() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_close_up_the_blood_stays_inside_the_artery(flow):
    """Nhìn gần thì từng hồng cầu nằm trong lòng mạch, không như chuỗi hạt đeo ngoài. (Nhìn cả người thì hạt vẽ to hơn thật, vì nếu không sẽ không thấy.)"""
    for kind in ("blood", "fat"):
        for part in ("aorta", "neck"):                                        # vài hạt ở đúng chỗ động mạch cảnh tách khỏi quai động mạch chủ thì tính vào mạch nào cũng được
            stray = sorted(flow[f"{kind} close"][part])
            assert len(stray) > 20 and stray[int(len(stray) * .95)] < 1, (kind, part, stray[-5:])


def test_in_the_aorta_the_stream_is_a_stream_not_a_thread(flow):
    """Động mạch chủ rộng gấp ba động mạch cảnh: hạt phải toả ra quá nửa lòng mạch, chứ không xếp hàng một ở giữa."""
    spread = sorted(flow["blood close"]["aorta"])
    assert spread[int(len(spread) * .9)] > .6 and spread[len(spread) // 2] > .4


def test_everything_moves_forward_from_start_to_end(flow):
    assert all(run["back"] == 0 and run["ends"] == [0, 1] for run in flow.values())


def test_the_inflamed_airway_can_be_seen():
    """Câu "đường thở viêm và hẹp" phải thấy được: mặt phổi mở ra đúng chỗ che cây phế quản, và nhãn chỉ vào một phế quản nằm trong khoảng mở đó."""
    assert "vec3 through = v_at + ray * reach" in SCENE and re.search(r"organ\('copd'.*?swollen: 1\b", SCENE, re.S)
    left = [float(x) for x in re.search(r"v_at\.x > 0\. \? vec2\((\.\d+), (-\d\.\d+)\)", SCENE).groups()]
    assert "['Đường thở viêm và hẹp', at('airway', 'Phế quản thùy trên trái'" in SCENE and abs(left[0] - .63) < .15 and abs(left[1] + 2.72) < .4      # giữa phế quản thùy trên trái: (0,63; -2,72)
