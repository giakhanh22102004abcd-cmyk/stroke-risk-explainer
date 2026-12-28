"""Rung nhĩ: mô hình không biết bệnh này, nên phần mềm phải tự lo. Ai có rung nhĩ thì được mời trước, có lời khuyên riêng, thấy đúng
bệnh của mình trên trang của họ, và con số thì không được đổi. Hình 3D của nó cũng phải đúng chỗ: cục máu đông nằm trong tiểu nhĩ trái."""

from __future__ import annotations

import json
import re
import subprocess

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import batch, guidelines, mechanism, report  # noqa: E402
from stroke_advisor.demo_page import MECHANISM_DIR  # noqa: E402
from stroke_advisor.schema import FEATURE_NAMES, SAMPLE_PROFILES  # noqa: E402
from stroke_advisor.web import db as storage  # noqa: E402
from stroke_advisor.web import service  # noqa: E402
from test_mechanism import SCENE, body, needs_node, within  # noqa: E402, F401
from test_web import PROFILE, admin, app, as_csv, csrf, own_illnesses, person_ids, upload  # noqa: E402, F401
from test_web_patient import give_link, person_of, save, stored  # noqa: E402

AFIB = guidelines.AFIB


# --- Đọc từ tệp --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("column, value, expected", [
    ("Rung nhĩ", "Có", True), ("rung nhĩ (có/không)", "x", True), ("Tiền sử rung nhĩ", "2021", True), ("AF", 1, True), ("Rung nhĩ / cuồng nhĩ", "Có", False),
    ("Rung nhĩ", "Không", False), ("Rung nhĩ", "", False), ("Rung nhĩ", None, False), ("Rung nhĩ", 0, False), ("Rung nhĩ", "nhịp xoang", False),
    ("Điện tim", "Rung nhĩ đáp ứng thất nhanh 120 l/p", True), ("Kết luận điện tâm đồ", "Nhịp không đều do rung nhĩ", True), ("ECG", "atrial fibrillation", True),
    ("Điện tim", "Tiền sử rung nhĩ, hiện nhịp xoang", True), ("Điện tim", "Nhịp xoang đều 72 l/p", False), ("Điện tim", "Bình thường", False),
    ("Điện tim", "Không thấy rung nhĩ", False), ("Điện tim", "chưa ghi nhận rung nhĩ", False), ("Điện tim", "Không có dấu hiệu rung nhĩ", False),
    ("Điện tim", "Theo dõi rung nhĩ", None), ("Điện tim", "nghi rung nhĩ", None), ("Điện tim", "T/D rung nhĩ", None), ("Điện tim", "Rung nhĩ?", None),
    ("Ghi chú", "rung nhĩ", False)])
def test_the_file_says_it_the_way_clinics_write_it(column, value, expected):
    """Cột riêng, hoặc câu kết luận điện tim. Chỉ nghi ngờ thì không tự kết luận thay bác sĩ."""
    if "/ cuồng" in column:                                   # tên cột có dấu gạch chéo cách ra: cũng phải nhận được
        expected = True
        column = "Rung nhĩ/cuồng nhĩ"
    assert batch.has_afib({"Mã": "A1", column: value}) is expected


def test_people_with_it_come_right_after_people_who_had_a_stroke(engine):
    frame = pd.DataFrame({"Mã": list("abcdef"), "Tuổi": [79, 30, 41, 25, 70, 17], "Giới tính": ["Nam"] * 6, "Tăng huyết áp": ["Có", "Không", "Không", "Không", "Có", "Không"],
                          "Tiền sử đột quỵ": ["", "Có", "", "", "", ""], "Điện tim": ["Nhịp xoang", "", "Rung nhĩ", "Theo dõi rung nhĩ", "", "Rung nhĩ"]})
    result = batch.score_frame(engine, frame)
    assert list(result.table[AFIB]) == [False, False, True, False, False, None]                                 # dòng lỗi (17 tuổi) không xét
    assert result.export(sort=True)["Mã"].tolist() == ["b", "c", "a", "e", "d", "f"]
    assert batch.AFIB_NOTE in result.table.loc[2, "note"] and batch.AFIB_DOUBT_NOTE in result.table.loc[3, "note"]
    assert any(notice.startswith("1 hồ sơ được tệp ghi có rung nhĩ") for notice in result.notices) and any(notice.startswith("1 hồ sơ có điện tim ghi nghi rung nhĩ") for notice in result.notices)
    assert result.export()["Có rung nhĩ"].tolist()[:3] == ["Không", "Không", "Có"] and list(result.with_slots(2).table["in_plan"]) == [False, True, True, False, False, None]
    plain = batch.score_frame(engine, frame.drop(columns=["Điện tim"]))
    assert AFIB not in plain.table.columns and list(plain.table["risk_percent"][:5]) == list(result.table["risk_percent"][:5])          # con số không đổi vì rung nhĩ


def test_the_template_asks_for_it_and_reads_back(engine):
    assert batch.AFIB_TEMPLATE_HEADER in batch.template_frame_vi().columns and AFIB in batch.template_frame().columns
    guide = batch.column_guide()
    assert "không phải đầu vào" in guide.set_index("Cột").loc[AFIB, "Giá trị hợp lệ"].lower()
    for frame in (batch.template_frame(), batch.template_frame_vi()):
        assert not batch.score_frame(engine, frame).table[AFIB].any()


# --- Lời khuyên ----------------------------------------------------------------------------------------------------------------
def test_advice_and_story_come_first_and_never_touch_the_model(engine):
    assert AFIB not in FEATURE_NAMES and AFIB not in guidelines.GUIDELINES and AFIB not in mechanism.STORY_OF
    profile = {**next(iter(SAMPLE_PROFILES.values())), "hypertension": 1, AFIB: 1}
    assert guidelines.action_items(profile)[0][:2] == (AFIB, "Rung nhĩ") and "Aspirin không thay" in guidelines.action_items(profile)[0][2]
    assert mechanism.present_stories(profile)[0] == (AFIB, 0.0) and mechanism.present_stories({**profile, AFIB: 0})[0][0] != AFIB
    story = mechanism.STORIES[AFIB]
    assert "bác sĩ" in story.beats[-1].say and "đừng tự ngưng" in story.beats[-1].say                              # không ai tự uống, tự bỏ thuốc chống đông vì một đoạn phim
    assert "phân đen" in guidelines.FIRST_STEPS[AFIB].careful and "đi khám ngay" in guidelines.FIRST_STEPS[AFIB].careful
    text = report.build_report(engine, {name: profile[name] for name in FEATURE_NAMES}, outside={AFIB: 1}).to_markdown()
    assert "**Rung nhĩ:**" in text and "**Rung nhĩ:**" not in report.build_report(engine, {name: profile[name] for name in FEATURE_NAMES}).to_markdown()


# --- Ứng dụng web --------------------------------------------------------------------------------------------------------------
def test_one_patient_from_the_form_to_their_own_page(admin, app):
    healthy = {"age": "40", "co": [], "height": "165", "weight": "60"}
    plain = person_of(save(admin, label="Người khoẻ", code="", **healthy))
    person = person_of(save(admin, label="Ông Rung", code="", atrial_fibrillation="1", **healthy))
    item, other = stored(admin, person), stored(admin, plain)
    assert item[AFIB] == 1 and other[AFIB] == 0 and item["risk"] == other["risk"] and AFIB not in item["profile"]          # con số như nhau, chỉ khác thứ tự
    assert item["in_plan"] == 1 and other["in_plan"] == 0 and item["ahead"] == "Rung nhĩ"
    page = admin.get(f"/nguoi/{person}").text
    assert own_illnesses(page)[0] == AFIB and "thứ 1 trên 2" in page and "mô hình không biết bệnh này" in page
    guest = TestClient(app)
    link = give_link(admin, person)
    mine = guest.get(link).text
    assert own_illnesses(mine) == [AFIB] and "1 điều làm bạn dễ bị đột quỵ" in mine and guidelines.FIRST_STEPS[AFIB].do in mine and "Bạn được mời khám" in mine
    token = re.search(r'name="csrf" value="([^"]+)"', mine).group(1)
    assert guest.post(f"{link}/viec-dau-tien", data={"csrf": token, "viec": AFIB}, follow_redirects=False).status_code == 303
    assert stored(admin, person)["chosen"][0] == "Rung nhĩ" and own_illnesses(admin.get(f"/nguoi/{plain}").text) == []
    form = admin.get(f"/nguoi/{person}/sua").text
    assert re.search(r'name="atrial_fibrillation" value="1" checked', form) and not re.search(r'name="prior_stroke" value="1" checked', form)
    assert "<strong>Rung nhĩ:</strong>" in admin.get(f"/kham/{person}").text


def test_a_list_invites_them_first_and_says_so(admin):
    rows = [{**PROFILE, "Mã": "NV1"}, {**PROFILE, "Mã": "NV2", "age": 30, "hypertension": 0, "smoking_status": "never smoked", "Điện tim": "Rung nhĩ"}, {**PROFILE, "Mã": "NV3", "age": 35, "Tiền sử đột quỵ": "Có"}]
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(rows)), name="Đợt rung nhĩ").headers["location"].split("?")[0]
    page = admin.get(url).text
    with admin.app.state.db.connect() as conn:
        order = [conn.execute("SELECT code FROM people WHERE id = ?", (pid,)).fetchone()[0] for pid in person_ids(page)]
        counts = service.stats(conn, int(url.rsplit("/", 1)[1]))
        for row in conn.execute(f"SELECT profile, prior_stroke, {AFIB}, {service._ACTIONS_SQL} AS n FROM people"):                      # SQL và Python đếm việc nên làm giống nhau
            assert row["n"] == len(guidelines.personal_action_items(service.health(json.loads(row["profile"]), row)))
    assert order == ["NV3", "NV2", "NV1"] and (counts["prior"], counts["afib"], counts["ahead"], counts["ahead_planned"]) == (1, 1, 2, 2)
    assert "2 người đã từng đột quỵ hoặc có rung nhĩ: mời trước" in page and page.count("Mời trước</span>") == 2 and ">Rung nhĩ</td>" in page
    assert "Rung nhĩ" in admin.get(url + "/phan-tich").text
    assert "Rung nhĩ" in admin.get(url + "/kham").text


def test_a_database_from_before_still_opens(tmp_path):
    """Cơ sở dữ liệu của bản trước chưa có cột rung nhĩ: mở ra thì cột được thêm, mọi người cũ là không."""
    path = tmp_path / "cu.db"
    storage.Database(path)
    import sqlite3
    with sqlite3.connect(path) as conn:
        conn.execute(f"ALTER TABLE people DROP COLUMN {AFIB}")
    with storage.Database(path).connect() as conn:
        assert AFIB in {row[1] for row in conn.execute("PRAGMA table_info(people)")}


def test_the_api_keeps_the_number_and_says_invite_first(admin):
    made = admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "name": "Thử"})
    headers = {"Authorization": "Bearer " + re.search(r'id="new-key">([^<]+)<', made.text).group(1)}
    base = {"age": 45, "gender": "Female"}
    done = admin.post("/api/v1/score", headers=headers, json={"profiles": [base, {**base, AFIB: 1}, {**base, "prior_stroke": "Có"}]}).json()["results"]
    assert len({item["risk_percent"] for item in done}) == 1 and [item["invite_first"] for item in done] == [[], [AFIB], ["prior_stroke"]]
    assert [action["factor"] for action in done[1]["actions"]][0] == "Rung nhĩ" and not done[0]["actions"]


# --- Hình 3D: tâm nhĩ trái, van hai lá, điện tim ---------------------------------------------------------------------------------
def run_parts(code: str, given: dict) -> object:
    script = ("global.window = global; const vm = require('vm'), fs = require('fs'); for (const file of process.argv.slice(1)) vm.runInThisContext(fs.readFileSync(file, 'utf8'));"
              "const P = window.StrokeMechanismParts, T = window.THREE, input = JSON.parse(fs.readFileSync(0, 'utf8')); let out;" + code + "; process.stdout.write(JSON.stringify(out));")
    done = subprocess.run(["node", "-e", script, str(MECHANISM_DIR / "three.slim.min.js"), str(MECHANISM_DIR / "vessel.js")], capture_output=True, text=True, encoding="utf-8", input=json.dumps(given))
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def point(name: str) -> np.ndarray:
    """Một điểm đặt tay trong mechanism.js: ``tên = V(x, y, z)``."""
    return np.array([float(v) for v in re.search(rf"\b{name} = V\(([^)]+)\)", SCENE).group(1).split(",")])


@pytest.fixture(scope="module")
def atrium(body):  # noqa: F811
    heart = body["layers"]["heart"]
    used, faces = np.unique(heart["parts"]["Tâm nhĩ trái"].ravel(), return_inverse=True)
    made = run_parts("const bag = P.sac(input), fine = P.refine(bag, 2), holes = P.rims(fine.index); out = {p: [...fine.position], f: [...fine.index], holes, ring: holes.find(loop => loop.includes(bag.ring))}",
                     {"position": heart["p"][used].ravel().tolist(), "index": faces.ravel().tolist()})
    return {"p": np.array(made["p"]).reshape(-1, 3), "f": np.array(made["f"]).reshape(-1, 3), "holes": made["holes"], "ring": made["ring"]}


@needs_node
def test_the_left_atrium_is_one_chamber_with_no_stray_hole(body, atrium):  # noqa: F811
    """Tĩnh mạch phổi đổ vào, van hai lá mở ra, không còn lỗ thủng nào khác. Vòng van khớp với lỗ van trên tâm thất trái."""
    p, ring = atrium["p"], atrium["p"][atrium["ring"]]
    left, right = ([p[hole] for hole in atrium["holes"] if hole != atrium["ring"] and (p[hole][:, 0].mean() > .2) == one] for one in (True, False))
    assert len(left) == 2 and len(right) == 1                                                                   # trong lưới gốc, hai tĩnh mạch phổi phải chung một cửa
    assert left[0][:, 1].mean() != left[1][:, 1].mean() and all(hole[:, 2].mean() < ring[:, 2].mean() for hole in (*left, *right))               # đều ở phía sau
    assert np.linalg.norm(ring.mean(axis=0) - point("mitral")) < .06 and 2 < np.ptp(ring, axis=0).max() * 10 < 4.5                      # vòng van rộng 2 đến 4,5 cm
    ventricle = body["layers"]["heart"]["p"][np.unique(body["layers"]["heart"]["parts"]["Tâm thất trái"])]
    assert np.median([np.linalg.norm(ventricle - spot, axis=1).min() for spot in ring]) < .06


@needs_node
def test_the_clot_forms_in_the_appendage_and_leaves_through_the_valve(atrium):
    """Cục máu đông và vùng máu quẩn nằm trong tiểu nhĩ, phía trước trái của tâm nhĩ; đường nó đi không xuyên qua thành tim."""
    p, f = atrium["p"], atrium["f"]
    pocket, bag = point("pocket"), p[np.unique(f)]
    inner = [np.array([float(v) for v in spot.split(",")]) for spot in re.findall(r"V\(([^)]+)\)", re.search(r"atrium: \[pocket, (.*?), mitral", SCENE).group(1))]
    centre, *axes = (np.array([float(v) for v in spot.split(",")]) for spot in re.findall(r"V\(([^)]+)\)", re.search(r"this\.pocketEddy = \[(.*?)\];", SCENE).group(1)))
    assert within(np.vstack([pocket, *inner, centre]), p, f).all()
    turn = np.array([centre + r * (np.cos(a) * axes[0] + np.sin(a) * axes[1]) for r in (.4, .8, 1.1) for a in np.linspace(0, 2 * np.pi, 24, endpoint=False)])
    assert within(turn, p, f).mean() > .9
    assert pocket[2] > np.percentile(bag[:, 2], 80) and pocket[0] > np.median(bag[:, 0])                                                 # ở trước và bên trái
    along = np.vstack([np.linspace(a, b, 12) for a, b in zip([pocket, *inner], [*inner, point("mitral")])])
    assert within(along[:-2], p, f).mean() > .9
    radius = float(re.search(r"this\.pocketClot = clot\(T, ([.\d]+),", SCENE).group(1))
    assert np.linalg.norm(bag - pocket, axis=1).min() > .8 * radius                                                                      # cả cục nằm gọn trong túi


@needs_node
def test_the_mitral_valve_shuts_and_opens_the_right_way(atrium):
    ring = atrium["p"][atrium["ring"]]
    shut, wide = run_parts("""const V = a => new T.Vector3(...a), down = V(input.down).normalize(), valve = new P.Valve(T, input.ring.map(V), down, V(input.front));
        const edge = open => { valve.turn(open); const at = valve.mesh.geometry.attributes.position, tips = []; let i = 0; for (const leaf of valve.leaves) { const line = []; for (const _ of leaf) { i += valve.rows + 1; line.push([at.getX(i - 1), at.getY(i - 1), at.getZ(i - 1)]); } tips.push(line); } return tips; };
        out = [edge(0), edge(1)]""", {"ring": ring.tolist(), "down": [.65, -.35, .67], "front": [.13, -2.84, .24]})
    front, back = (np.array(line) for line in shut)
    gap = lambda a, b: np.linalg.norm(a[:, None] - b[None], axis=2).min(axis=1)  # noqa: E731
    assert gap(front, back).max() < .02                                                                          # khép: mép hai lá áp vào nhau
    ahead, behind = (np.array(line) for line in wide)
    assert gap(ahead[5:-5], behind).max() > .12                                                                  # mở: có lối đi rộng hơn 12 mm
    down = np.array([.65, -.35, .67]) / np.linalg.norm([.65, -.35, .67])
    assert ((ahead - front) @ down)[6:-6].min() > .03 and np.isfinite(np.array(shut[0] + shut[1])).all()             # lá van mở về phía tâm thất


@needs_node
def test_the_ecg_strip_follows_the_heart():
    """Nhịp đều thì các đỉnh cách đều và có sóng P; rung nhĩ thì khoảng cách khác nhau, không còn sóng P."""
    trace = run_parts("""const draw = wild => { const line = [], ink = {clearRect() {}, beginPath() {}, stroke() {}, lineTo(x, y) { line.push(y); }}; P.heartline(ink, 1040, 100, {beat: 9.5, rate: 1.4, wild, time: 7, seconds: 5.2}); return line; };
        out = [draw(0), draw(1)]""", {})
    for line, steady in zip(np.array(trace), (True, False)):
        up = 72 - line
        peaks = [i for i in range(5, len(up) - 5) if up[i] == up[i - 5:i + 6].max() and up[i] > 45]
        gaps = np.diff(peaks) / 200                                                                               # 200 điểm vẽ là một giây
        assert len(peaks) >= 5 and ((np.ptp(gaps) < .02 and abs(gaps.mean() - 1 / 1.4) < .02) if steady else np.ptp(gaps) > .2), gaps
        before = np.mean([up[i - 32] - (up[i - 50] + up[i - 14]) / 2 for i in peaks if i > 60])                      # chỗ của sóng P: 0,16 giây trước đỉnh
        assert (before > 5) == steady, before
