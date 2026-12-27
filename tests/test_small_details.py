"""Những chi tiết nhỏ nhìn sát mới thấy sai: nếp gấp như vết nứt trên tụy, hồng cầu xếp hàng đều tăm tắp sau cục máu đông."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from test_mechanism import SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, settle, Cells} = StrokeMechanismParts, {groups} = await unpack(STROKE_BODY), {rounds, count} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
  // Thể tích, và số cạnh mà hai mặt kề nhau gập quá 90 độ
  const look = ({position: P, index: I}) => {
    const at = v => new T.Vector3(P[v * 3], P[v * 3 + 1], P[v * 3 + 2]), sides = [], edges = new Map(); let volume = 0;
    for (let t = 0; t < I.length; t += 3) { const [a, b, c] = [at(I[t]), at(I[t + 1]), at(I[t + 2])], n = b.clone().sub(a).cross(c.clone().sub(a)); volume += a.dot(n) / 6; sides.push(n.normalize()); for (let k = 0; k < 3; k += 1) { const pair = [I[t + k], I[t + (k + 1) % 3]].sort((x, y) => x - y).join(); edges.set(pair, [...(edges.get(pair) || []), t / 3]); } }
    return {volume: Math.abs(volume) * 1000, folds: [...edges.values()].filter(two => two.length === 2 && sides[two[0]].dot(sides[two[1]]) < 0).length};
  };
  // Một đoạn mạch thẳng dài 1, bị tắc ở .6 khi máu đang chảy
  const vessel = {from: 0, to: 1, outer: () => .02, wall: () => .004, bore: () => ({radius: .016}), inside: (v, s) => v.set(s, 0, 0)}, cells = new Cells(T, vessel, count, .003, 23), crowd = () => { const all = cells.cells.map(cell => cell.s).sort((a, b) => a - b); return Math.max(...all.map(s => all.filter(x => Math.abs(x - s) < .0005).length)); };
  for (let t = 0; t < 60; t += 1) cells.step(.033, .2);
  const jammed = []; for (let t = 0; t < 90; t += 1) { cells.step(.033, .2, .6); jammed.push(crowd()); }
  process.stdout.write(JSON.stringify({before: look(groups.pancreas), after: look(settle(groups.pancreas, () => 0, rounds)), crowd: Math.max(...jammed.slice(0, 20)), past: cells.cells.filter(cell => cell.s > .6).length}));
})();
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    numbers = {"rounds": int(re.search(r"settle\(groups\.pancreas, \(\) => 0, (\d+)\)", SCENE).group(1)), "count": int(re.search(r"this\.queue = new Cells\(T, this\.middle, (\d+),", SCENE).group(1))}
    files = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in files)], input=json.dumps(numbers), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_the_pancreas_has_no_crack_and_keeps_its_size(seen):
    assert seen["before"]["folds"] > 40 and seen["after"]["folds"] < 10
    assert abs(seen["after"]["volume"] / seen["before"]["volume"] - 1) < .03


def test_red_cells_do_not_line_up_behind_a_clot(seen):
    """Trước đây lúc mạch vừa tắc, mọi hạt ở quá chỗ tắc nhảy về cùng một điểm đầu đoạn mạch rồi trôi đi thành từng hàng."""
    assert seen["crowd"] < 8 and seen["past"] == 0
