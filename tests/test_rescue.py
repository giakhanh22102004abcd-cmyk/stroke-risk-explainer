"""Phim "Gọi 115 sớm cứu được gì" và ba dòng cho lúc chờ xe: câu chữ khớp với nghiên cứu, dụng cụ lấy cục máu đúng cỡ thật và không đâm qua thành mạch,
hai nửa khung cuối bắt đầu giống hệt nhau, và phiếu của bác sĩ hỏi đủ mọi câu."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from test_mechanism import SCENE, SCENES, words

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

READ = {name: (MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("player.js", "review.js", "take.js")}


def scene(key: str) -> str:
    return SCENE[SCENE.index(f"{{key: '{key}'"):].split("\n        {key: '")[0]


def test_the_number_is_the_one_in_the_trials():
    """Emberson và cộng sự 2014 (đọc bản đầy đủ): dùng thuốc trong 3 giờ thêm 10 điểm phần trăm người gần như lành hẳn, từ 3 đến 4,5 giờ chỉ còn 5."""
    signs, hospital, brain = mechanism.RESCUE.beats
    pairs = [[float(x.replace(",", ".")) for x in pair] for pair in re.findall(r"([\d,]+)% so với ([\d,]+)%", brain.proof.exact)]
    assert len(pairs) == 3 and [round(with_drug - without) for with_drug, without in pairs[:2]] == [10, 5]
    assert "thêm 10 trong 100 người" in brain.proof.say and "còn 5" in brain.proof.say and "4,5 giờ" in brain.proof.say
    assert "tử vong" in brain.proof.exact and pairs[2][0] > pairs[2][1]                                   # lợi đi kèm hại: con số cho bác sĩ phải nói cả chảy máu não
    assert "115" in signs.say and "chụp phim trước" in hospital.note and "4,5 giờ" in hospital.note        # chưa chụp phim thì chưa biết tắc hay vỡ mạch
    assert all(set(beat.scenes.split()) <= SCENES for beat in mechanism.RESCUE.beats) and [bool(beat.pair) for beat in mechanism.RESCUE.beats] == [False, False, True]


def test_the_two_brains_start_the_same():
    """Khung chia đôi: cùng một vùng tím, cùng một ổ chết; chỉ sau khi khung chia xong (3 giây) mới khác nhau."""
    text = scene("song-lai")
    right, left = text.split("pair: {")
    assert mechanism.RESCUE.beats[-1].leave == "Đến muộn" and mechanism.RESCUE.beats[-1].pair == "Đến sớm"
    assert "pen: .93 * (1 - span(t, " in right and "pen: .93," in left and "core: dying(60)" in right and "core: dying(mix(60, " in left
    starts = [float(x) for x in re.findall(r"(?:span\(t, |t < )([\d.]+)", text)]
    assert len(starts) >= 4 and min(starts) >= 3
    assert "it.leave || data.leave" in READ["player.js"] and ".leave || data.leave" in READ["review.js"]


def test_blood_only_returns_once_the_clot_is_out():
    text, out = scene("lay-cuc-mau"), float(re.search(r"const OUT = ([\d.]+);", SCENE).group(1))
    began, long = (float(x) for x in re.search(r"rescue: clamp\(\(t - ([\d.]+)\) / ([\d.]+)\)", text).groups())
    back, seconds = float(re.search(r"back: [\d.]+ \* span\(t, ([\d.]+)", text).group(1)), float(re.search(r"seconds: ([\d.]+)", text).group(1))
    gone = began + out * long                                                                             # giây mà cục máu ra khỏi đoạn mạch đang nhìn
    assert gone < back < seconds and float(re.search(r"\['Máu chảy lại', .*?, 'Reperfusion', ([\d.]+)\]", text).group(1)) > gone
    rest = float(re.search(r"rest: ([\d.]+)", text).group(1))                                             # hình đứng yên của phiếu duyệt: lưới đang ôm cục máu
    assert .50 <= (rest - began) / long <= .56 and "smoothstep(uBack - .5, uBack, v_flow - uStop" in SCENE


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy phần 3D")
def test_the_device_is_life_size_and_stays_inside_the_artery():
    """Bộ Y tế 2024: lưới lấy huyết khối rộng 4 đến 6 mm, dài 20 đến 40 mm. Trong mạch, lưới nở bằng lòng mạch, không thanh nào đâm qua thành; chưa rút ống thì chưa thấy lưới."""
    script = """
    global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
    (async () => {
      const T = THREE, {unpack, cloudTexture, OpenVessel} = StrokeMechanismParts, {track, Mechanism} = StrokeMechanism, {lines: {ica, m1}, stop} = await unpack(STROKE_ANATOMY), one = value => ({value});
      const join = key => [...ica[key].slice(-3, -1), ...m1[key]], way = track(T, join('p'), join('r'), join('f')); let at = 0; while (way.flow(at) < stop) at += .002;
      const live = Object.fromEntries(['uTime', 'uBeat', 'uPress', 'uHarm', 'uHard'].map(name => [name, one(0)]));
      const middle = new OpenVessel(T, {curve: way.curve, from: Math.max(.02, at - .17), to: at + .11, outer: s => way.radius(s) * 1.05, wall: () => .0042, view: [.1, -.35, 1], half: 1.5, flow: way.flow, cloud: one(cloudTexture(T)), live});
      const device = Mechanism.prototype.snare.call({T, middle}), [net, pipe] = device.children, m = new T.Matrix4(), v = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), axis = [];
      for (let s = middle.from; s <= middle.to; s += .0005) axis.push([s, middle.inside(new T.Vector3(), s, 0, 0)]);
      const look = (tip, sheath, open, bare) => { device.step(tip, sheath, open, bare); const seen = [];
        for (const [mesh, name] of [[net, 'net'], [pipe, 'pipe']]) for (let i = 0; i < mesh.count; i += 1) { mesh.getMatrixAt(i, m); if (Math.hypot(...m.elements.slice(0, 3)) < 1e-6) continue; m.decompose(v, q, size);
          let best = [0, 9]; for (const [s, p] of axis) { const d = p.distanceTo(v); if (d < best[1]) best = [s, d]; } seen.push([name, best[0] - at, best[1] / middle.bore(best[0]).radius, size.x]); } return seen; };
      process.stdout.write(JSON.stringify({open: look(at + .075, at - .135, 1, true), shut: look(at + .075, at + .079, 0, false), room: middle.bore(at).radius}));
    })();"""
    done = subprocess.run(["node", "-e", script, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout)
    rods = [(s, part) for kind, s, part, thick in seen["open"] if kind == "net" and thick < .0012]
    assert len(rods) > 250 and max(part for _, part in rods) < 1                                            # không thanh nào chạm tới, hay đâm qua, thành mạch
    assert 20 * .9 <= 100 * (max(s for s, _ in rods) - min(s for s, _ in rods)) <= 40                          # 1 đơn vị của cảnh là 100 mm
    assert min(part for s, part in rods if -.04 < s < .06) > .85 and min(s for s, _ in rods) < -.02 < .02 < max(s for s, _ in rods)          # nở sát thành, phủ hết cục máu
    assert not [kind for kind, *_ in seen["shut"] if kind == "net"]                                         # còn trong ống thì chưa thấy lưới
    tube = max(thick for kind, _, _, thick in seen["shut"] if kind == "pipe")
    assert .3 <= 100 * tube <= .5 and tube < seen["room"] / 2                                               # ống thông nhỏ: đường kính ngoài chừng 0,8 mm


def test_everyone_can_open_the_film():
    """Không thuộc bệnh nào, nên phim có mặt ở mọi trang có phần 3D, kể cả người chưa có điều gì, và được mời xem sau phim của bệnh cuối cùng."""
    assert "rescue" not in mechanism.STORIES
    for present in ([], [("hypertension", .5)]):
        assert mechanism.section_html("/a/", present).count('data-disease="rescue"') == 1 == mechanism.section_html("/a/", present).count('data-disease="passing"')
    data = mechanism.stories_data()
    assert data["extra"]["rescue"]["name"] == mechanism.RESCUE.name and data["extra"]["rescue"]["beats"][-1]["leave"] == "Đến muộn"
    assert 'data-film="rescue"' in mechanism.signs_html() and "event.target.closest('[data-film]')" in READ["player.js"] and "rest.length ? rest[0][0] : more[more.indexOf(disease) + 1]" in READ["player.js"] and [*mechanism.EXTRAS] == ["rescue", "map", "passing", "waking", "balance", "headache"]


def test_what_to_do_while_waiting_is_short_and_reaches_paper_and_the_doctor():
    """Ba dòng, mỗi dòng một việc: trên trang, trên tờ mang về, và thành một ô riêng trong phiếu của bác sĩ. Không dòng nào khuyên cho uống thuốc."""
    page = mechanism.signs_html()
    assert len(mechanism.WAITING) == 3 and all(words(line) <= 14 and line in page for _, line in mechanism.WAITING)
    dont = next(line for do, line in mechanism.WAITING if not do)
    assert all(text in dont for text in ("Không cho ăn", "uống thuốc", "Không chích máu")) and "xe máy" in mechanism.WAITING[-1][1] and "nằm nghiêng" in mechanism.WAITING[0][1]
    assert "page.querySelector('.wait ul')" in READ["take.js"] and "document.querySelectorAll('.wait li')" in READ["review.js"]
    assert "bachmai" in mechanism.RESCUE.sources and "Bạch Mai" in mechanism.SOURCES["bachmai"][1]
    document = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    assert f"| {mechanism.RESCUE.name} | {mechanism.RESCUE.beats[-1].proof.say} | {mechanism.RESCUE.beats[-1].proof.exact} |" in document and "Cureus 2024;16:e73361" in document


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy phần 3D")
def test_a_phone_shows_three_labels_at_a_time_not_three_in_all():
    """Màn hình hẹp chỉ đủ chỗ cho ba nhãn một lúc. Nhãn hiện sau khi nhãn trước đã tắt thì vẫn phải có mặt: "Máu chảy lại" là nhãn thứ tư của cảnh."""
    script = """
    global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
    const el = () => ({append() {}, setAttribute() {}}); global.document = {createElement: el, createElementNS: el};
    const count = (width, items) => { const me = {width, left: null, host: {querySelector: el}}; StrokeMechanism.Mechanism.prototype.setLabels.call(me, items); return me.labels.length; };
    const turns = [['a', 0, 'r', '', .8, 3.6], ['b', 0, 'l', '', 1.6, 7.4], ['c', 0, 'r', '', 5.4, 7.6], ['d', 0, 'r', '', 10.2]], still = 'abcde'.split('').map(text => [text, 0, 'l']);
    process.stdout.write(JSON.stringify([count(390, turns), count(390, still), count(1200, still)]));"""
    done = subprocess.run(["node", "-e", script, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout) == [4, 3, 5]
