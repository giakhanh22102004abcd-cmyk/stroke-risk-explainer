"""Tờ mang về: một trang A4 có hình 3D của chính bệnh nhân, cho ai không dùng điện thoại. In cho một người, hay một lần cho cả danh sách
được mời. Tờ giấy không được nói điều gì mà phiếu duyệt của bác sĩ chưa hỏi, và không được in nhầm bệnh của người khác."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import mechanism  # noqa: E402
from stroke_advisor.demo_page import FRAME_PATH, MECHANISM_DIR  # noqa: E402
from stroke_advisor.web import service  # noqa: E402

from test_web import admin, app, import_demo  # noqa: E402, F401
from test_web_patient import give_link, person_of, save  # noqa: E402
from test_web_slots import invited, set_slots  # noqa: E402

TAKE, STYLE = ((MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("take.js", "take.css"))
PATIENT = (FRAME_PATH.parents[1] / "web" / "templates" / "patient.html").read_text(encoding="utf-8")
SAMPLES = [["hypertension", *mechanism.MORE], ["atrial_fibrillation"], ["smoking", "copd"], ["diabetes", "hypertension", "smoking", "age", "high_cholesterol"],
           [key for key in mechanism.STORIES], ["atrial_fibrillation", "heart_attack", "hypertension"], ["prior_stroke", "hypertension"], ["prior_stroke"]]
FROM_HEART = {"atrial_fibrillation": "tieu-nhi", "heart_attack": "buong-tim"}


@pytest.fixture(scope="module")
def sheets() -> list[dict]:
    """Bản kê hình và câu chữ của từng người mẫu, do chính mã của tờ giấy lập ra."""
    if shutil.which("node") is None:
        pytest.skip("cần Node để chạy mã của tờ mang về")
    script = ("global.window = global; global.StrokeMechanismParts = {}; global.StrokeMechanism = {}; global.document = {};"
              "for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));"
              "const {data, people} = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              "process.stdout.write(JSON.stringify(people.map(keys => { const who = StrokeMechanism.cast(keys.map(key => [key, 1]), null, null, data);"
              " return {...StrokeTake.board(who.film, who.own, data.stories), key: who.key}; })));")
    done = subprocess.run(["node", "-e", script, str(MECHANISM_DIR / "player.js"), str(MECHANISM_DIR / "take.js")], capture_output=True, text=True, encoding="utf-8",
                          input=json.dumps({"data": mechanism.stories_data(), "people": SAMPLES}))
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


# --- Tờ giấy nói gì ----------------------------------------------------------------------------------------------------------
def test_the_sheet_shows_this_persons_own_illnesses(sheets):
    for keys, sheet in zip(SAMPLES, sheets):
        own = [key for key in keys if key not in mechanism.MORE]               # mạch nhỏ vỡ hay tắc là đường khác của tăng huyết áp, không phải một bệnh riêng
        assert [shot["scene"] for shot in sheet["now"]] == [FROM_HEART.get(key, key) if len(own) > 1 else key for key in own[:3]] and sheet["more"] == [mechanism.STORIES[key].name for key in own[3:]]
        assert [shot["title"] for shot in sheet["now"]] == [mechanism.STORIES[key].name for key in own[:3]]
        assert sheet["key"] == ("together" if len(own) > 1 else own[0])
        assert len(sheet["road"]) == 4 and [shot["title"] for shot in sheet["road"][1:]] == ["Cục máu đông", "Não", "Cơ thể"]
        assert sheet["road"][-1] == {"scene": "yeu-liet", "title": "Cơ thể", "say": mechanism.WEAK} and sheet["stop"]["pair"]
    assert [sheets[at]["road"][0]["title"] for at in (0, 1, 3)] == ["Mạch cổ", "Tiểu nhĩ", "Mạch cổ"]      # rung nhĩ một mình thì đi từ tim, không qua mạch cổ


def test_a_clot_from_the_heart_is_shown_even_when_there_are_other_illnesses(sheets):
    """Phim chung nhiều điều đi theo mảng xơ vữa ở cổ. Người rung nhĩ hay từng nhồi máu vẫn phải thấy trên giấy cục máu đông hình thành trong tim."""
    fibrillation, infarct, _ = sheets[5]["now"]
    assert fibrillation["say"] == mechanism.STORIES["atrial_fibrillation"].beats[1].say and "đông thành cục" in fibrillation["say"]
    assert infarct["say"] == " ".join(beat.say for beat in mechanism.STORIES["heart_attack"].beats[:2]) and "đông thành cục" in infarct["say"]
    assert sheets[1]["now"][0]["scene"] == "atrial_fibrillation" and sheets[1]["road"][0]["scene"] == "tieu-nhi"      # một mình rung nhĩ thì đoạn sau đã có cảnh đó


def test_someone_who_had_a_stroke_is_told_not_to_stop_the_pills(sheets):
    for sheet in (sheets[4], sheets[6], sheets[7]):
        assert (sheet["stop"]["scene"], sheet["stop"]["leave"], sheet["stop"]["pair"]) == ("lan-nua", "Tự ngưng thuốc", "Uống đều") and "Đừng tự ngưng" in sheet["stop"]["say"]
    assert [(shot["scene"], shot["title"]) for shot in sheets[7]["road"]] == [("cuc-mau", "Còn đó"), ("tac-mach", "Cục máu đông"), ("thieu-mau", "Não"), ("yeu-liet", "Cơ thể")]
    assert "leave" not in sheets[3]["stop"] and "shot.leave || data.leave" in TAKE                                   # bệnh khác: bên trái là "Để yên"
    assert "classList.add('is-least')" in TAKE and ".take.is-least" in STYLE


def test_every_sentence_was_already_on_the_patients_page(sheets):
    """Câu y khoa trên giấy là câu của phim và của trang bệnh nhân, tức là câu mà phiếu duyệt đã hỏi bác sĩ; mã của tờ giấy không tự viết thêm câu nào."""
    for keys, sheet in zip(SAMPLES, sheets):
        count, told = str(sum(key not in mechanism.MORE for key in keys)), set()
        for story in (*mechanism.STORIES.values(), mechanism.TOGETHER):
            told |= {text.replace("{n}", count) for beat in story.beats for text in (beat.say, beat.then) if text}
        told.add(" ".join(beat.say for beat in mechanism.STORIES["heart_attack"].beats[:2]))                              # hai câu liền nhau của cùng một phim
        assert {shot["say"] for shot in (*sheet["now"], *sheet["road"], sheet["stop"])} <= told
    sheet_only = TAKE[:TAKE.index("async function wall(")] + TAKE[TAKE.index("// Ảnh dọc để gửi người nhà"):]          # áp phích treo tường có bài kiểm riêng (test_wall_poster.py)
    fixed = [text for text in re.findall(r">([^<>${}`]*[a-zà-ỹ][.!?])<", sheet_only) if "Nhấn giữ" not in text]          # câu chỉ cách lưu ảnh không phải câu y khoa
    assert "Đừng tự thêm, đổi hay ngưng thuốc." in fixed and len(fixed) >= 2
    for text in fixed:
        assert text in PATIENT or text.replace("Tờ này", "Trang này") in PATIENT, text


def test_labels_asked_for_by_the_sheet_exist_in_the_scenes():
    scene = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
    wanted = re.findall(r"/\^([^/]+)/", re.search(r"const POINT = \{(.*?)\};", TAKE).group(1))
    assert len(wanted) >= 5 and all(f"['{text}" in scene for text in wanted), wanted


def test_one_page_each_and_the_emergency_box_always_stays():
    assert re.search(r"@page mang-ve \{ size: A4; margin: ([\d.]+)mm 12mm ([\d.]+)mm; \}", STYLE) and "break-after: page" in STYLE
    top, bottom = (float(n) for n in re.search(r"margin: ([\d.]+)mm 12mm ([\d.]+)mm", STYLE).groups())
    tall = float(re.search(r"TALLEST = (\d+) / 25\.4 \* 96", TAKE).group(1))
    assert tall <= 297 - top - bottom - 3                                       # đo vừa một trang, còn chừa vài mm cho máy in
    removed = re.findall(r"(\w+)(?:\.\w+)?\.remove\(\)", TAKE)
    assert set(removed) == {"old", "stage", "last", "box"} and "list = paper.querySelector('.take__act ul')" in TAKE      # chỉ bớt việc trong danh sách, không bớt phần gọi 115


def test_the_picture_for_the_family_says_what_to_do_and_not_who_it_is():
    """Ảnh gửi qua Zalo có thể đi xa: không ghi tên, tuổi. Người nhà là người gọi 115, nên ảnh luôn có bốn dấu hiệu và việc làm lúc chờ xe."""
    drawn = TAKE[TAKE.index("async function picture("):TAKE.index("async function show(")]
    assert "mine__who" not in drawn and "toLocaleDateString" not in drawn and "mine__who" in TAKE
    assert all(part in drawn for part in ("box.closest('section'), 'h2'", "box.querySelectorAll('b')", "page.querySelectorAll('.wait li')", "'is-dont') ? '✕' : '✓'"))
    assert "picked.length ? picked : tasks" in drawn and "text(li, 'em')" in drawn          # đã chọn một việc thì chỉ ghi việc đó, và lời dặn đi kèm việc
    assert min(int(size) for size in re.findall(r"inner(?: - \d+)?, (\d+)[,)]", drawn) if int(size) != 24) >= 33          # 33 trên bề ngang 1080: đọc được trên điện thoại mà không phải phóng to
    shown = TAKE[TAKE.index("async function show("):TAKE.index("root.StrokeTake = async")]
    assert "navigator.canShare(files)" in shown and "send.hidden = false" in shown and "download=" in shown and "Ảnh không ghi tên bạn" in shown


# --- In từ ứng dụng ----------------------------------------------------------------------------------------------------------
def test_staff_prints_for_one_patient_and_the_patient_can_too(admin, app):
    person = person_of(save(admin))
    assert f'href="/nguoi/{person}/trang-benh-nhan#in"' in admin.get(f"/nguoi/{person}").text
    page = admin.get(f"/nguoi/{person}/trang-benh-nhan").text
    assert page.count("data-take") == 2 and "data-print" not in page             # trên thanh của nhân viên, và ở cuối trang
    assert page.count("data-send") == 1 and page.index('class="wait"') < page.index("data-send") < page.rindex("data-take")          # ngay dưới phần gọi 115, cạnh nút in
    assert TestClient(app).get(give_link(admin, person)).text.count("data-take") == 1
    assert all(admin.get(f"/static/mechanism/{name}").status_code == 200 for name in ("take.js", "take.css"))
    healthy = person_of(save(admin, label="Phạm Thu An", code="", age="35", gender="Female", height="160", weight="52", co=[]))
    page = admin.get(f"/nguoi/{healthy}/trang-benh-nhan").text                   # chưa có điều gì để vẽ thì in trang như thường
    assert "data-take" not in page and "data-send" not in page and page.count("data-print") == 1


def test_the_whole_invited_list_is_printed_in_one_go(admin, app):
    url = import_demo(admin)
    set_slots(admin, url, "7")
    assert f'href="{url}/to-mang-ve"' in admin.get(url).text
    page = admin.get(url + "/to-mang-ve").text
    listed = [int(n) for n in re.findall(r'value="/nguoi/(\d+)/trang-benh-nhan" checked', page)]
    assert listed == invited(admin, url) and "Vẽ và in 7 tờ" in page and 'data-papers="/static/mechanism/"' in page
    first = admin.get(f"/nguoi/{listed[0]}/trang-benh-nhan").text                # mọi thứ tờ giấy lấy từ trang của từng người đều có ở đó
    assert all(part in first for part in ('class="mine__who"', 'class="m3__data"', "data-own=", "data-body=", 'class="signs"', 'class="invited"', 'class="tasks"'))
    assert re.search(r'<p class="invited"><span class="wrap">[^<.]+\. [^<.]+\.</span>', first)                      # hai câu: câu đầu thành tên việc, câu sau thành cách làm
    guest = TestClient(app).get(url + "/to-mang-ve", follow_redirects=False)
    assert guest.status_code == 303 and guest.headers["location"].startswith("/dang-nhap")


def test_a_long_list_is_split_without_losing_or_repeating_anyone(admin, monkeypatch):
    monkeypatch.setattr(service, "PER_PAGE", 4)
    url = import_demo(admin)
    set_slots(admin, url, "10")
    pages = [admin.get(f"{url}/to-mang-ve?trang={n}").text for n in (1, 2, 3)]
    listed = [int(n) for page in pages for n in re.findall(r'value="/nguoi/(\d+)/trang-benh-nhan" checked', page)]
    assert listed == invited(admin, url) and all(words in pages[0] for words in ("1 đến 4", "5 đến 8", "9 đến 10")) and "Vẽ và in 2 tờ" in pages[2]
