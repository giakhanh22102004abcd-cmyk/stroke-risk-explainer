"""Hình 3D "bệnh dẫn tới đột quỵ thế nào": chữ, cảnh và lưới giải phẫu phải khớp nhau, nguồn phải ghi đủ, và những điều một
người học y sẽ kiểm tra đầu tiên (bên trái hay phải, cơ quan nào cao hơn, cỡ động mạch, vùng não bị hỏng) phải đúng."""

from __future__ import annotations

import base64
import gzip
import html
import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from stroke_advisor import config, content, guidelines, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR
from stroke_advisor.schema import FEATURE_NAMES, SAMPLE_PROFILES

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
SCENES = set(re.findall(r"(?:\{key: |organ\()'([a-z_-]+)'", SCENE))
words = lambda text: len(text.split())  # noqa: E731
ALL = {**mechanism.STORIES, "together": mechanism.TOGETHER}                       # kể cả phim gộp của người có nhiều điều
EVERY = {**ALL, **mechanism.EXTRAS}                                       # và ba phim cho mọi người (tests/test_rescue.py, tests/test_passing.py, tests/test_balance.py)
MANY = "Nhiều điều cùng lúc"                                                     # tên của phim gộp trong docs/04


def unpack(name: str, key: str) -> dict:
    """Đọc ngược tệp lưới như vessel.js: {lớp: {p: đỉnh, f: tam giác, parts: {tên: tam giác}, fields: {...}}}, kèm phần mô tả."""
    text = (MECHANISM_DIR / name).read_text(encoding="utf-8")
    packed = json.loads(text.removeprefix(f"window.{key}=").removesuffix(";\n"))
    raw, at, layers = np.frombuffer(gzip.decompress(base64.b64decode(packed["data"])), dtype=np.uint8).astype(np.int64), 0, {}
    for layer, info in packed["meta"]["groups"].items():
        v, t, step = info["v"], info["t"], info["size"] / (2 ** info["bits"] - 1)
        p = np.empty((v, 3))
        for axis in range(3):
            code = raw[at:at + v] << 8 | raw[at + v:at + 2 * v]
            p[:, axis], at = info["lo"][axis] + np.cumsum((code >> 1) ^ -(code & 1)) * step, at + 2 * v
        a, b, c = (raw[at + k * t * 3:at + (k + 1) * t * 3] for k in range(3))
        back, index, top, at = a << 16 | b << 8 | c, np.empty(t * 3, dtype=np.int64), 0, at + t * 9
        for i, step_back in enumerate(back.tolist()):
            index[i] = top - step_back
            top += index[i] == top
        assert index.min() == 0 and index.max() == v - 1 and top == v, layer
        fields = {}
        for field, scale in info["fields"]:
            fields[field], at = np.cumsum(raw[at:at + v]) % 256 / 255 * scale, at + v
        faces, start, parts, pro = index.reshape(-1, 3), 0, {}, {}
        for title, count, english in info.get("parts", []):
            parts.setdefault(title, []).append(faces[start:start + count])
            pro.setdefault(title, []).append(english)
            start += count
        assert start == (t if "parts" in info and info["parts"] else 0), layer
        if info.get("mirror"):                                              # chỉ lưu nửa trái, nửa phải là ảnh gương
            other = np.flatnonzero(p[:, 0] > 0)
            twin = np.arange(v)
            twin[other] = v + np.arange(len(other))
            p, faces = np.vstack([p, p[other] * [-1, 1, 1]]), np.vstack([faces, twin[faces][:, [0, 2, 1]]])
        layers[layer] = {"p": p, "f": faces, "fields": fields, "parts": {k: np.concatenate(x) for k, x in parts.items()}, "pro": pro}
    assert at == len(raw)
    return {"layers": layers, "lines": packed["meta"]["lines"]}


@pytest.fixture(scope="module")
def body() -> dict:
    head, trunk = unpack("anatomy.js", "STROKE_ANATOMY"), unpack("body.js", "STROKE_BODY")
    return {"layers": {**head["layers"], **trunk["layers"]}, "lines": {**head["lines"], **trunk["lines"]}}


@pytest.fixture(scope="module")
def middle(body):
    """Tâm của một bộ phận: x về bên trái cơ thể, y lên trên, z ra trước; 1 đơn vị là 10 cm."""
    return lambda layer, title: body["layers"][layer]["p"][body["layers"][layer]["parts"][title].ravel()].mean(axis=0)


def within(points: np.ndarray, p: np.ndarray, f: np.ndarray) -> np.ndarray:
    """Điểm nào nằm trong lưới (đỉnh p, tam giác f), đếm bằng số vòng quấn của lưới quanh điểm."""
    a, b, c = (p[f[:, k]][None] - points[:, None] for k in range(3))
    x, y, z = (np.linalg.norm(side, axis=2) for side in (a, b, c))
    dot = lambda u, v: np.einsum("ijk,ijk->ij", u, v)  # noqa: E731
    return np.abs(2 * np.arctan2(dot(a, np.cross(b, c)), x * y * z + dot(a, b) * z + dot(b, c) * x + dot(c, a) * y).sum(axis=1)) > 2 * np.pi


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã dựng hình")


# --- Chữ và câu chuyện của từng bệnh -----------------------------------------------------------------------------------
def test_every_story_is_told_by_scenes_that_exist():
    for key, story in mechanism.STORIES.items():
        assert 4 <= len(story.beats) <= 5, key
        for beat in story.beats:
            assert set(beat.scenes.split()) <= SCENES, (key, beat.scenes)
        assert story.beats[-1].title == "Cách chặn", key          # câu chuyện nào cũng kết thúc ở việc làm được
        assert key in SCENES or key in mechanism.MORE, key       # bấm vào bệnh nào là bay tới đúng cơ quan của bệnh đó


def test_a_still_picture_shows_the_sick_organ():
    """Phiếu duyệt và máy đã tắt chuyển động chỉ vẽ một khung hình: khung đó dừng khi cơ quan bị bệnh còn ở giữa hình, máy quay chưa lên cổ."""
    organs = SCENE[SCENE.index("const organ = "):SCENE.index("key: 'hop-luu'")]
    rest, leaves = (float(value) for value in re.search(r"const organ = .*?rest: ([\d.]+), keys: \[\[0, near\], \[([\d.]+), rise\]\]", organs).groups())
    assert 2.5 < rest < leaves
    own = [scene for scene in re.split(r"\n        (?=organ\(|\{key: )", organs)[1:] if "keys: [[" in scene]
    assert len(own) == organs.count("keys: [[") - 1 >= 4
    for scene in own:
        path = scene[scene.index("keys: [["):]
        path = path[:path.index("]]")]
        last = float(re.findall(r"\], \[([\d.]+),", path)[-1])                                          # lúc máy quay rời cơ quan để lên cổ
        assert 2.5 < float(re.search(r"rest: ([\d.]+)", scene).group(1)) < last, scene[:60]


def test_every_caption_is_one_short_line():
    for key, story in EVERY.items():
        assert words(story.name) <= 6, key
        for beat in story.beats:
            assert words(beat.title) <= 4 and words(beat.say) <= 19 and beat.say.count(". ") <= 1, (key, beat.say)
            assert words(beat.note) <= 12 and words(beat.then) <= 12, (key, beat.note, beat.then)
    assert all(words(line) <= 19 for line in (mechanism.START, mechanism.START_ONE, mechanism.START_MANY))


def test_every_story_ends_with_one_honest_number():
    """"Cách chặn" nói chặn được bao nhiêu. Số trên hình phải tính lại được từ con số gốc, và chỉ thử nghiệm điều trị mới được nói "tránh được"."""
    observed = {"jeong", "lee", "interstroke", "kulshreshtha"}                # người ta tự chọn, không phải được chia ngẫu nhiên
    def of_100(exact: str) -> float:
        if found := re.search(r"Đột quỵ ([\d,]+)% so với ([\d,]+)%", exact):
            low, high = (float(x.replace(",", ".")) for x in found.groups())
            return 100 * (1 - low / high)
        kind, value = re.search(r"(Giảm |PAR |RR )([\d,]+)", exact).groups()
        value = float(value.replace(",", "."))
        return 100 * (1 - value) if kind == "RR " else value

    document = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    for key, story in ALL.items():
        proof = story.beats[-1].proof
        assert proof and words(proof.say) <= 19 and proof.source in story.sources and all(beat.proof is None for beat in story.beats[:-1]), key
        assert ("tránh được" in proof.say) == (proof.dots is not None and proof.source not in observed), key
        if proof.dots is not None:
            assert re.search(rf"\b{proof.dots}\b", proof.say) and round(of_100(re.sub("a?HR", "RR", proof.exact))) == proof.dots, (key, proof.exact)
        assert f"| {MANY if key == 'together' else story.name} | {proof.say} | {proof.exact} |" in document, key
    for key in ("copd", "depression"):                                       # chưa có bằng chứng thì phải nói là chưa có
        assert "chưa" in mechanism.STORIES[key].beats[-1].proof.say and mechanism.STORIES[key].beats[-1].proof.dots is None
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert "Array.from({length: 100}" in player and "i < count" in player and 'class="m3__proof" hidden' in mechanism.section_html("/a/")


def test_every_story_shows_what_the_dead_area_did():
    """Não trái hỏng thì nửa người bên phải yếu: đoạn "Não" của mọi câu chuyện cho thấy điều đó, đúng bên."""
    for key, story in ALL.items():
        brain = [beat for beat in story.beats if "yeu-liet" in beat.scenes.split()]
        assert len(brain) == 1 and brain[0].title == "Não" and brain[0].scenes.split()[-1] == "yeu-liet", key
        assert brain[0].then == mechanism.WEAK and "trái" in mechanism.WEAK and "bên phải" in mechanism.WEAK and brain[0].note == mechanism.CALL, key
    scene = SCENE[SCENE.index("{key: 'yeu-liet'"):SCENE.index("{key: 'chan-lai'")]
    for label in ("Vỏ vận động trái đã hỏng", "Khối máu chặn đường thần kinh", "Miệng méo: khoé phải trễ xuống", "Tay phải rơi xuống"):
        assert label in scene
    parts = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
    assert "uCut.value = side < 0 && cut > block ? cut : -1" in parts and "up = side < 0. ? uLift.x : uLift.y" in parts          # x < 0 là bên phải cơ thể
    assert "uLift.value.set(s.liftR, s.liftL)" in SCENE and re.search(r"liftR: 1 - ease\(span\(t, 7, 8\.5\)\)", scene)


def test_the_last_scene_puts_both_futures_side_by_side():
    """Đoạn "Cách chặn" chia đôi khung hình. Hai bên phải bắt đầu giống hệt nhau, và chỉ bên để yên mới xấu đi."""
    for key, story in ALL.items():
        assert [bool(beat.pair) for beat in story.beats] == [False] * (len(story.beats) - 1) + [True] and words(story.beats[-1].pair) <= 4, key
        assert "tránh được" not in story.beats[-1].pair, key
    split = {key: SCENE[SCENE.index(f"{{key: '{key}'"):SCENE.index(f"{{key: '{after}'")] for key, after in (("chan-lai", "dong-mau-it"), ("dong-mau-it", "gan-mo"), ("gan-mo", "co-chay"), ("tim-khoe", "noi-yen"), ("noi-yen", "chong-dong"), ("chong-dong", "nhi-yen"), ("nhi-yen", "mach-yen"), ("mach-yen", "kham-pha"), ("co-chay", "tim-khoe"), ("lan-nua", "lay-cuc-mau"))}
    assert {scene for story in ALL.values() for scene in story.beats[-1].scenes.split()} == set(split) and all("pair: {w:" in text for text in split.values())
    assert "play: t => ({grow: mix(.4, .45," in split["chan-lai"] and "look: t => ({grow: mix(.4, 1," in split["chan-lai"]
    for text in split.values():                                                                                  # mỗi thứ xấu đi đều bắt đầu sau khi khung đã chia xong (3 giây)
        assert all(float(start) >= 3 for start in re.findall(r"(?:grow: mix\(.4, 1, |crack: |thrombus: |pool: |pocket: |clotted: |bleed: .62 \* |squeeze: |sweet: mix\(.8, [\d.]+, |grip: mix\(5, 14, |load: mix\(1, .61, |stuck: (?:.34 \* )?|embolus: t < [\d.]+ \? -1 : mix\(.17, 1, ease\(|front: 4.2 \* |pen: .93 \* |core: |woven: (?:.26 \* |.12 \* )?)span\(t, ([\d.]+)", text)), text
    data = mechanism.stories_data()
    assert data["leave"] == mechanism.LEFT_ALONE and all(story["beats"][-1]["pair"] for story in data["stories"].values())
    assert "this.split = left ? span(t, 1.8, 3) : 0" in SCENE and "for (const side of split ? [0, 1] : [1])" in SCENE


def test_every_model_input_has_a_story_or_an_honest_none():
    assert set(mechanism.STORY_OF) == set(FEATURE_NAMES)
    assert {name for name, key in mechanism.STORY_OF.items() if key is None} == {"gender", "ozone", "temperature"}
    for name, key in mechanism.STORY_OF.items():
        assert key is None or name in mechanism.STORIES[key].inputs, name


def test_every_story_names_its_medical_source():
    used = {name for story in EVERY.values() for name in story.sources}
    assert all(story.sources for story in EVERY.values()) and used == set(mechanism.SOURCES)
    text, told = mechanism.sources_html(), json.loads(mechanism.stories_json())
    listed = [*told["sources"].values(), *told["common"]]                                     # player.js dựng danh sách từ đây khi có người mở "Nguồn y khoa"
    for what, cite, url in (*mechanism.SOURCES.values(), *mechanism.COMMON_SOURCES):
        assert url.startswith("https://") and [cite, url.removeprefix("https://doi.org/"), what] in listed
    assert "<ul data-sources>" in text and "[...Object.values(data.sources), ...data.common]" in (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    notice = (MECHANISM_DIR / "GIAY-PHEP.md").read_text(encoding="utf-8")
    for phrase in ("Z-Anatomy", "BodyParts3D", "CC BY-SA 4.0", "MIT"):
        assert phrase in notice
    assert "Z-Anatomy" in text and "CC BY-SA 4.0" in text and "không phải ảnh chụp cơ thể bạn" in text
    assert "giấy phép MIT" in (MECHANISM_DIR / "three.slim.min.js").read_text(encoding="utf-8")[:300]


def test_the_reference_list_has_every_source():
    """docs/04 liệt kê đúng những nguồn mà hình 3D và trang giới thiệu dẫn ra."""
    document = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    for what, cite, url in (*mechanism.SOURCES.values(), *mechanism.COMMON_SOURCES, *content.STROKE_FACTS):
        assert f"[{cite}]({url}) | {what.rstrip('.')}." in document, cite


def test_doubtful_mechanisms_are_worded_as_doubtful():
    """Y văn chưa chắc về cơ chế của phổi tắc nghẽn mạn và trầm cảm, nên câu chữ phải nói "có thể"."""
    for key in ("copd", "depression"):
        assert any("có thể" in beat.say for beat in mechanism.STORIES[key].beats), key


def test_a_person_gets_their_own_stories_strongest_first():
    profile = {**next(iter(SAMPLE_PROFILES.values())), "age": 60, "hypertension": 1, "smoking_status": "never smoked", "diabetes": "yes",
               "high_cholesterol": "Unknown", "kidney_disease": 0, "bmi": 27.0, "pm25": 12.0, "no2": 25.0, "physical_activity": "yes",
               "heart_attack": 0, "coronary_disease": 0, "copd": 0, "depression": 0, "heavy_drinking": "no", "unhealthy_days": None}
    parts = {"age": .01, "hypertension": .02, "diabetes": .05, "pm25": .001, "no2": .002}
    found = mechanism.present_stories(profile, parts)
    assert [key for key, _ in found] == ["diabetes", "hypertension", "age", "air", *mechanism.MORE]
    assert dict(found)["air"] == pytest.approx(.003)                 # hai số đo không khí gộp thành một câu chuyện
    assert [key for key, _ in mechanism.present_stories({**profile, "hypertension": 0}, parts) if key in mechanism.MORE] == ["intracranial"]          # đái tháo đường cũng gắn với hẹp mạch trong sọ
    assert not {key for key, _ in mechanism.present_stories({**profile, "hypertension": 0, "diabetes": "no"}, parts)} & set(mechanism.MORE)
    assert mechanism.present_stories(profile)[0][0] == "hypertension"         # không có phần góp thì theo thứ tự chung
    static = MECHANISM_DIR.parent                                             # trang xem thử và trình phát phải cùng luật với Python
    page, player = ((static / name).read_text(encoding="utf-8") for name in ("page/page.js", "mechanism/player.js"))
    for key, causes in mechanism.MORE.items():
        rule = next(line for line in page.splitlines() if f"['{key}', 0]" in line)
        assert set(re.findall(r"'(\w+)' in weight", rule)) == set(causes), key
        assert f'[data-disease="{key}"]' in (static / "patient.css").read_text(encoding="utf-8"), key                # in ra giấy thì chỉ còn tên bệnh
    assert all(f"/^({'|'.join(mechanism.MORE)})$/" in text for text in (page, player))


@needs_node
def test_beats_shared_by_many_stories_are_written_once():
    """Trang nhẹ bớt, nhưng mở ra phải đúng như viết đầy đủ."""
    text = mechanism.stories_json().replace("<\\/", "</")
    packed, script = json.loads(text), ("global.window = global; const root = global; root.StrokeMechanismParts = {}; root.StrokeMechanism = {}; global.document = {};"
                                        "require('vm').runInThisContext(require('fs').readFileSync(process.argv[1], 'utf8'));"
                                        "process.stdout.write(JSON.stringify(root.StrokeMechanism.read(require('fs').readFileSync(0, 'utf8'))));")
    done = subprocess.run(["node", "-e", script, str(MECHANISM_DIR / "player.js")], capture_output=True, text=True, encoding="utf-8", input=text)
    assert done.returncode == 0, done.stderr[-2000:]
    opened, again = json.loads(done.stdout), packed["again"]
    assert {key: value for key, value in opened.items() if key != "again"} == mechanism.stories_data()
    assert len(again) >= 2 and all(sum(index in film["beats"] for film in (*packed["stories"].values(), packed["together"], *packed["extra"].values())) > 1 for index in range(len(again)))
    assert len(text) < .85 * len(json.dumps(mechanism.stories_data(), ensure_ascii=False, separators=(",", ":")))


def test_section_carries_only_known_stories_and_escapes():
    text = mechanism.section_html('/x"y/', [("hypertension", .5), ("khong_co", 1.0)])
    assert 'data-assets="/x&quot;y/"' in text
    assert json.loads(html.unescape(re.search(r'data-own="([^"]*)"', text).group(1))) == [["hypertension", .5]]
    data = json.loads(re.search(r'class="m3__data">(.*?)</script>', text, re.S).group(1))
    assert set(data["stories"]) == set(mechanism.STORIES) and data["of"]["age"] == "age"
    assert text.count("data-disease=") == len(mechanism.STORIES) + len(mechanism.EXTRAS) and "gọi 115 ngay" in text


# --- Phim gộp của người có từ hai điều trở lên ------------------------------------------------------------------------------
@needs_node
def test_a_person_with_many_illnesses_gets_one_film():
    """Một phim đi qua đúng những điều của người đó, theo đúng thứ tự, rồi mới tới đoạn chung; một điều thì không cần gộp."""
    data = mechanism.stories_data()
    people = [["diabetes"], ["smoking", "copd"], ["age", "heart_attack", "bmi", "hypertension", "air"], ["prior_stroke", "hypertension"], [key for key in mechanism.STORIES if key not in mechanism.MORE]]
    script = ("global.window = global; const root = global; root.StrokeMechanismParts = {}; root.StrokeMechanism = {}; global.document = {};"
              "require('vm').runInThisContext(require('fs').readFileSync(process.argv[1], 'utf8'));"
              "const {data, people} = JSON.parse(require('fs').readFileSync(0, 'utf8')), {stories, together} = data;"
              "process.stdout.write(JSON.stringify(people.map(keys => root.StrokeMechanism.compose(keys.map(key => ({key, organ: stories[key].organ, text: stories[key].name})), together, stories))));")
    done = subprocess.run(["node", "-e", script, str(MECHANISM_DIR / "player.js")], capture_output=True, text=True, encoding="utf-8", input=json.dumps({"data": data, "people": people}))
    assert done.returncode == 0, done.stderr[-2000:]
    films = json.loads(done.stdout)
    assert films[0] is None
    for keys, film in zip(people[1:], films[1:]):
        body, *shared = film["beats"]
        assert body["scenes"] == keys and body["says"] == [mechanism.STORIES[key].beats[0].say for key in keys] and body["names"] == [mechanism.STORIES[key].name for key in keys]
        assert film["name"] == f"cả {len(keys)} điều" and "{n}" not in json.dumps(film)
        again = mechanism.STORIES[guidelines.PRIOR] if guidelines.PRIOR in keys else None                      # đã từng đột quỵ: đoạn chung viết cho người chưa bị, nên dùng lời và con số của chính câu chuyện đó
        assert shared[0]["say"].startswith(again.beats[1].say if again else f"Cả {len(keys)} điều gặp nhau ở động mạch cổ") and (shared[0]["note"] == mechanism.EARLY) == (again is None)
        assert (shared[-1]["proof"]["dots"], shared[-1]["scenes"]) == ((28, ["lan-nua"]) if again else (48, ["chan-lai"])) and (set(again.sources) <= set(film["sources"]) if again else film["sources"] == data["together"]["sources"])
        assert [beat["title"] for beat in shared] == ["Mạch cổ", "Cục máu đông", "Não", "Cách chặn"] and all(set(beat["scenes"]) <= SCENES for beat in shared)
    assert data["together"]["beats"][0]["say"] == ""                                                            # dữ liệu gốc không bị sửa theo người xem trước


def test_every_illness_has_a_place_in_the_film():
    """Bệnh nào cũng phải có cảnh cơ quan riêng (origin) để phim gộp đi qua, và thứ nào trôi trong máu cũng phải được gọi tên kèm màu."""
    for key in mechanism.STORIES:
        assert key in mechanism.MORE or f"organ('{key}'," in SCENE or re.search(rf"\{{key: '{key}', [^\n]*origin: \[", SCENE), key
    named = set(re.findall(r"(\w+): '", re.search(r"const NAMED = \{(.*?)\};", SCENE).group(1)))
    carried = {kind for kinds in re.findall(r"agents: \[([^\]]+)\]", SCENE) for kind in re.findall(r"'(\w+)'", kinds)}
    assert carried and carried <= named, carried - named


def test_everything_that_meets_goes_up_the_left_carotid():
    """Câu "gặp nhau ở động mạch cổ" phải đúng với hình: đường nào có mặt ở cảnh gặp nhau cũng đi qua tim, động mạch chủ, động mạch cảnh trái rồi lên não."""
    assert re.search(r"const toBrain = \[left, valve, [^;]*lines\.aorta\b[^;]*lines\.cca\b[^;]*lines\.ica\b[^;]*lines\.m1\b", SCENE)
    assert re.search(r"const fromLiver = \[[^;]*\.\.\.toBrain\];", SCENE)
    routes = SCENE[SCENE.index("this.routes = {"):SCENE.index("};", SCENE.index("this.routes = {"))]
    ends = {name: end for name, end in re.findall(r"(\w+): (?:\[[^\n]*?)?(toBrain|fromLiver)\b\]?,", routes)}
    trails = "".join(re.findall(r"trails: \[((?:\['[^\]]+\](?:, )?)+)\]", SCENE))
    used = {route for route in re.findall(r"\['([\w-]+)'", trails) if not re.match("air|stress|swirl|pocket", route)}
    assert used and used <= set(ends), used - set(ends)
    assert "filter(([route]) => !/^(air|stress)/.test(route))" in SCENE                                         # khói trong khí quản, tín hiệu của não: không phải thứ trôi trong máu


def test_a_phone_without_3d_can_still_read_everything():
    """Máy không có 3D thì mỗi lần bấm nút là sang câu kế tiếp, kể cả câu thứ hai của một đoạn."""
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert "const stepwise = () => still.matches || host.classList.contains('is-flat') ||" in player and "else if (stepwise()) next();" in player


# --- Lưới giải phẫu -------------------------------------------------------------------------------------------------------
def test_mesh_files_are_complete_and_light(body):
    assert {"skin", "skull", "cortex", "stem", "deep", "artery", "heart", "lung", "airway", "liver", "pancreas", "kidney", "vein", "belly"} <= set(body["layers"])
    assert (MECHANISM_DIR / "anatomy.js").stat().st_size < 1_600_000 and (MECHANISM_DIR / "body.js").stat().st_size < 450_000


def test_every_part_has_a_vietnamese_and_a_professional_name(body):
    for layer, item in body["layers"].items():
        for title, names in item["pro"].items():
            assert title.strip() == title and all(re.fullmatch(r"[A-Z][A-Za-z0-9 ,()'+.-]+", name) for name in names), (layer, title, names)
    assert not [t for t in body["layers"]["cortex"]["parts"] if "phải" in t and ("Broca" in t or "Wernicke" in t)]     # vùng nói ở bán cầu trái


def test_scene_only_names_parts_that_exist(body):
    named = re.findall(r"(?:\bat|this\.tip)\('(\w+)', '([^']+)'", SCENE)
    assert len(named) > 25
    for layer, part in named:
        assert part in body["layers"][layer]["parts"], (layer, part)


def test_organs_lie_where_they_should(middle):
    x, y, z = 0, 1, 2
    assert middle("liver", "Gan")[x] < 0 < middle("heart", "Tâm thất trái")[x]                              # gan bên phải, mỏm tim bên trái
    assert middle("liver", "Túi mật")[x] < 0 and middle("pancreas", "Tụy")[x] > middle("liver", "Gan")[x]
    assert middle("kidney", "Thận phải")[y] < middle("kidney", "Thận trái")[y]                             # gan đẩy thận phải xuống thấp hơn
    for one in ("trái", "phải"):
        assert middle("kidney", f"Tuyến thượng thận {one}")[y] > middle("kidney", f"Thận {one}")[y] + .3         # thượng thận nằm trên thận
        assert (middle("kidney", f"Thận {one}")[x] > 0) == (one == "trái")
    assert middle("vein", "Tĩnh mạch chủ dưới")[x] < middle("belly", "Động mạch chủ bụng")[x]                  # tĩnh mạch chủ dưới ở bên phải động mạch chủ
    assert middle("heart", "Tâm thất phải")[z] > middle("heart", "Tâm nhĩ trái")[z]                             # thất phải ở trước, nhĩ trái ở sau
    assert middle("heart", "Tâm nhĩ phải")[x] < middle("heart", "Tâm nhĩ trái")[x]
    assert middle("cortex", "Hồi trước trung tâm (vỏ vận động), trái")[z] > middle("cortex", "Hồi sau trung tâm (vỏ cảm giác), trái")[z]
    assert middle("cortex", "Hồi trán dưới, phần tam giác (vùng Broca), trái")[z] > middle("cortex", "Hồi thái dương trên (có vùng Wernicke), trái")[z]
    assert middle("stem", "Trung não")[y] > middle("stem", "Cầu não")[y] > middle("stem", "Hành não")[y]


def test_lungs_have_three_lobes_right_two_left(body, middle):
    lobes = [name for name in body["layers"]["lung"]["parts"]]
    assert sum("phải" in name for name in lobes) == 3 and sum("trái" in name for name in lobes) == 2
    assert all((middle("lung", name)[0] > 0) == ("trái" in name) for name in lobes)
    span = lambda name: np.ptp(body["layers"]["airway"]["p"][body["layers"]["airway"]["parts"][name].ravel()][:, 1:], axis=0).max()  # noqa: E731
    assert span("Phế quản chính trái") > span("Phế quản chính phải")                                          # phế quản chính trái dài hơn


def test_sizes_are_those_of_an_adult(body):
    """Khoảng rộng của người lớn khoẻ mạnh; động mạch cảnh theo Krejza và cộng sự 2006 (cảnh chung 6,1-6,5 mm, cảnh trong 4,7-5,1 mm)."""
    def volume(layer: str, *titles: str) -> float:
        p, f = body["layers"][layer]["p"], np.concatenate([body["layers"][layer]["parts"][title] for title in titles])
        return abs(np.einsum("ij,ij->", p[f[:, 0]], np.cross(p[f[:, 1]], p[f[:, 2]])) / 6) * 1000        # ml

    width, height, depth = np.ptp(body["layers"]["cortex"]["p"], axis=0) * 10                               # cm
    assert 12.5 < width < 15 and 9 < height < 13 and 15.5 < depth < 19
    assert 1200 < volume("liver", "Gan") < 1900 and 80 < volume("kidney", "Thận trái") < 220
    for one in ("trái", "phải"):
        p = body["layers"]["kidney"]["p"][np.unique(body["layers"]["kidney"]["parts"][f"Thận {one}"])]
        assert 9 < np.ptp((p - p.mean(axis=0)) @ np.linalg.svd(p - p.mean(axis=0), full_matrices=False)[2][0]) * 10 < 12.5         # cm, theo trục dài
    left, right = volume("lung", "Thùy trên phổi trái", "Thùy dưới phổi trái"), volume("lung", *(f"Thùy {x} phổi phải" for x in ("trên", "giữa", "dưới")))
    assert 1000 < left < right < 3500                                                                          # phổi phải lớn hơn
    diameter = {name: float(np.median(body["lines"][name]["r"])) * 200 for name in ("aorta", "cca", "ica", "m1", "eca")}          # mm
    assert 20 < diameter["aorta"] < 32 and 5.5 < diameter["cca"] < 7.5 and 3.8 < diameter["ica"] < 5.5 and 2.2 < diameter["m1"] < 3.9
    assert diameter["cca"] > diameter["ica"] > diameter["m1"] and diameter["eca"] < diameter["cca"]


def test_blood_path_from_neck_to_brain_is_continuous(body):
    """Cảnh chung nối cảnh trong, cảnh trong nối động mạch não giữa, và máu chảy đúng chiều."""
    lines = body["lines"]
    for low, high in (("cca", "ica"), ("ica", "m1")):
        assert np.linalg.norm(np.subtract(lines[low]["p"][-1], lines[high]["p"][0])) < 0.08                  # dưới 8 mm
        assert lines[low]["f"][-1] <= lines[high]["f"][0] + 0.05
    assert all((np.diff(lines[name]["f"]) >= 0).all() for name in ("aorta", "cca", "ica", "m1", "eca"))


def test_what_comes_from_the_gut_takes_the_portal_vein(body):
    """Đường và rượu ngấm từ ruột (không phải từ tụy, từ gan): tĩnh mạch mạc treo tràng trên, tĩnh mạch cửa, gan, rồi mới về tim."""
    def points(layer: str, title: str) -> np.ndarray:
        return body["layers"][layer]["p"][np.unique(body["layers"][layer]["parts"][title])]

    assert set(re.findall(r"\['([\w-]+)', '(?:sugar|alcohol)',", SCENE)) == {"gut"}
    assert re.search(r"const gut = \[\.\.\.this\.spine\('vein', 'Tĩnh mạch mạc treo tràng trên'.*lines\.portal", SCENE)
    assert re.search(r"gut: \[\.\.\.gut, \.\.\.fromLiver\], belly: .*gut\.filter.*\.\.\.fromLiver\]", SCENE)
    vein, artery, portal, liver = (points("vein", "Tĩnh mạch mạc treo tràng trên"), points("belly", "Động mạch mạc treo tràng trên"),
                                   points("vein", "Tĩnh mạch cửa"), points("liver", "Gan"))
    for low in (-5.7, -5.4, -5.1):                                                                              # tĩnh mạch nằm bên phải động mạch cùng tên
        level = lambda p: p[(p[:, 1] > low) & (p[:, 1] < low + .15), 0].mean()  # noqa: B023, E731
        assert level(vein) < level(artery), low
    nearest = lambda a, b: np.linalg.norm(a[:, None] - b[None], axis=2).min()  # noqa: E731
    assert nearest(vein, portal) < .05 and nearest(portal[portal[:, 1] > -4.1], liver) < .15                    # nối liền nhau rồi vào gan


def test_blood_spreads_inside_the_liver_and_the_lung(body):
    """Qua gan và phổi, hạt toả ra như vào mao mạch: chỗ toả phải nằm gọn trong chính cơ quan đó."""
    def inside(points: np.ndarray, layer: str, *titles: str) -> np.ndarray:
        return within(points, body["layers"][layer]["p"], np.concatenate([body["layers"][layer]["parts"][title] for title in titles]))

    where = {name: [float(v) for v in re.search(rf"\b{name} = V\(([^)]*)\)", SCENE).group(1).split(",")] for name in ("liver", "lung")}
    reach = dict(re.findall(r"new T\.Vector4\(\.\.\.(\w+), ([.\d]+)\)", SCENE))
    spread = np.random.default_rng(0).random((160, 3)) - .5
    for name, titles in (("liver", ["Gan"]), ("lung", ["Thùy trên phổi trái", "Thùy dưới phổi trái"])):
        wide = 20 * float(reach[name]) * .058                                                                  # như Trail.step trong vessel.js
        assert .5 < wide < 1 and inside(where[name] + spread * wide, name, *titles).mean() > .97, name


def test_the_dead_area_is_the_left_middle_cerebral_territory(body):
    """Tắc động mạch não giữa trái: khoảng một nửa bán cầu trái, đúng những hồi não do nó nuôi, và không chạm bán cầu phải."""
    layer = body["layers"]["cortex"]
    p, f, harm = layer["p"], layer["f"], layer["fields"]["harm"]
    area = lambda faces: np.linalg.norm(np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]), axis=1)  # noqa: E731
    hit = lambda faces: float(area(faces)[harm[faces].mean(axis=1) > .1].sum() / area(faces).sum())  # noqa: E731
    left = p[f].mean(axis=1)[:, 0] > 0
    assert .45 < hit(f[left]) < .65 and hit(f[~left]) == 0
    share = {title: hit(faces) for title, faces in layer["parts"].items() if "trái" in title}
    for title in ("Hồi trước trung tâm (vỏ vận động), trái", "Hồi trán dưới, phần tam giác (vùng Broca), trái", "Hồi thái dương trên (có vùng Wernicke), trái",
                  "Hồi trán giữa trái", "Rãnh trán giữa trái", "Hồi trên viền trái", "Hồi góc trái", "Hồi thái dương giữa trái"):
        assert share[title] > .8, title
    for title in ("Cực chẩm trái", "Rãnh cựa trái", "Hồi chêm trái", "Hồi lưỡi trái", "Tiểu thùy cạnh trung tâm trái", "Hồi trước chêm trái",
                  "Hồi trán trên trái", "Hồi thẳng trái"):                                                # não sau và não trước nuôi
        assert share[title] < .15, title


def test_the_movement_path_crosses_in_the_medulla(body):
    """Não phải điều khiển tay trái (và ngược lại): đường vận động rời vỏ vận động phải, bắt chéo một lần ở phần thấp của hành não, xuống tuỷ cổ bên trái.
    Đường tới mặt bắt chéo sớm hơn, ở cầu não, rồi theo dây mặt tới khoé miệng trái."""
    lines = {name: np.array(body["lines"][name]) for name in ("drive", "median", "ulnar", "radial", "smile", "spine")}
    points = lambda layer, title: body["layers"][layer]["p"][np.unique(body["layers"][layer]["parts"][title])]  # noqa: E731
    motor, medulla, pons = points("cortex", "Hồi trước trung tâm (vỏ vận động), phải"), points("stem", "Hành não"), points("stem", "Cầu não")
    for name in ("drive", "smile"):
        path = lines[name]
        assert path[0, 0] < 0 and np.linalg.norm(motor - path[0], axis=1).min() < .15, name                     # bắt đầu ở vỏ vận động bên phải
        side = path[:, 0] >= 0
        assert not side[0] and side[-1] and (np.diff(side.astype(int)) != 0).sum() == 1, name                   # qua đường giữa đúng một lần
    cross = lambda path: path[np.argmax(path[:, 0] >= 0), 1]  # noqa: E731
    assert medulla[:, 1].min() - .05 < cross(lines["drive"]) < medulla[:, 1].mean()
    assert pons[:, 1].min() < cross(lines["smile"]) < pons[:, 1].max() and cross(lines["smile"]) > cross(lines["drive"]) + .2
    assert lines["smile"][-1, 2] > .7 and .15 < lines["smile"][-1, 0] < .4                                     # khoé miệng: phía trước, bên trái
    for name in ("median", "ulnar", "radial"):
        assert (lines[name][:, 0] > 0).all() and np.linalg.norm(lines["drive"] - lines[name][0], axis=1).min() < .3, name       # nối tiếp tuỷ cổ cùng bên
        assert np.linalg.norm(np.diff(lines[name], axis=0), axis=1).max() < .6, name                          # không đứt quãng
    assert np.abs(lines["spine"][:, 0]).max() < .05 and -5.9 < lines["spine"][:, 1].min() < -4.9               # tuỷ sống dừng ở ngang thắt lưng, không xuống hết ống sống


BUILDS = [(female, bmi) for female in (False, True) for bmi in (16, 18.5, 22.5, 27, 33, 45)]


@pytest.fixture(scope="module")
def figures(body):
    """Lớp da của từng dáng người, do chính hàm figure trong vessel.js nắn: {(nữ, BMI): đỉnh}."""
    script = ("global.window = global; require('vm').runInThisContext(require('fs').readFileSync(process.argv[1], 'utf8'));"
              "const {skin, builds} = JSON.parse(require('fs').readFileSync(0, 'utf8')), {figure} = window.StrokeMechanismParts;"
              "process.stdout.write(JSON.stringify(builds.map(([female, bmi]) => { const bend = figure({female, bmi}); return skin.map(p => bend(...p)); })));")
    done = subprocess.run(["node", "-e", script, str(MECHANISM_DIR / "vessel.js")], capture_output=True, text=True, encoding="utf-8",
                          input=json.dumps({"skin": body["layers"]["skin"]["p"].round(5).tolist(), "builds": BUILDS}))
    assert done.returncode == 0, done.stderr[-2000:]
    return {build: np.array(points) for build, points in zip(BUILDS, json.loads(done.stdout))}


def trunk(body) -> np.ndarray:
    """Đỉnh thuộc thân người, bỏ hai cánh tay."""
    x, y = np.abs(body["layers"]["skin"]["p"][:, 0]), body["layers"]["skin"]["p"][:, 1]
    return x < np.interp(y, (-7.4, -7, -6, -5, -3.8, -3), (2.02, 1.95, 1.76, 1.6, 1.62, 1.6))


@needs_node
def test_body_shape_follows_sex_and_bmi(body, figures):
    """Bệnh nhân phải nhận ra mình: BMI trung bình giữ nguyên lưới gốc, càng nặng cân bụng càng to, và nữ có vai, eo hẹp hơn, hông rộng hơn."""
    skin, inside = body["layers"]["skin"]["p"], trunk(body)
    assert np.abs(figures[False, 22.5] - skin).max() < 1e-4

    def size(build, y, axis=0):
        near = inside & (np.abs(skin[:, 1] - y) < .13)
        return figures[build][near, axis].max()

    for female in (False, True):
        waist, belly = ([size((female, bmi), -5.2, axis) for bmi in (16, 18.5, 22.5, 27, 33, 45)] for axis in (0, 2))
        assert waist == sorted(waist) and belly == sorted(belly) and belly[-1] > 1.4 * belly[2]
    him, her = (False, 22.5), (True, 22.5)
    assert size(her, -5) < .9 * size(him, -5) and size(her, -7.2) > size(him, -7.2) and size(her, -3.5, 2) > size(him, -3.5, 2) * 1.05
    assert figures[her][:, 0].max() < figures[him][:, 0].max()


@needs_node
def test_organs_stay_inside_the_skin_in_every_build(body, figures):
    """Nắn da mà để tim, phổi, gan, thận lòi ra ngoài thì người học y thấy ngay: ở mọi độ cao và mọi hướng, da phải ở ngoài nội tạng."""
    skin, inside = body["layers"]["skin"]["p"], trunk(body)
    polar = lambda p: (np.floor(p[:, 1] / .25).astype(int), np.floor(np.degrees(np.arctan2(p[:, 0], p[:, 2])) / 15).astype(int), np.hypot(p[:, 0], p[:, 2]))  # noqa: E731
    organs = np.vstack([body["layers"][name]["p"] for name in ("lung", "heart", "liver", "pancreas", "kidney", "belly", "airway")])
    organs = organs[(organs[:, 1] < -2.5) & (organs[:, 1] > -6)]
    far: dict[tuple[int, int], float] = {}
    for level, side, radius in zip(*polar(organs)):
        far[level, side] = max(far.get((level, side), 0), radius)
    for build, points in figures.items():
        wall: dict[tuple[int, int], float] = {}
        for level, side, radius in zip(*polar(points[inside & (skin[:, 1] < -2.2)])):
            wall[level, side] = min(wall.get((level, side), 9), radius)
        both = [(wall[spot] - far[spot], spot) for spot in far if spot in wall]
        assert len(both) > 200 and min(both)[0] > .02, (build, min(both))


@needs_node
def test_nerves_stay_inside_the_arm_when_it_is_raised(body):
    """Giơ tay lên thì da và dây thần kinh phải quay cùng nhau: ở mọi dáng người, tay buông hay tay giơ, dây không được lòi ra ngoài cánh tay."""
    parts = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
    joint = re.search(r"const JOINT = \{shoulder: \[([^\]]+)\], elbow: \[([^\]]+)\], spread: ([.\d]+), bend: ([.\d]+)\}", parts).groups()
    joints, spread, bend = np.array([[float(v) for v in x.split(",")] for x in joint[:2]]), float(joint[2]), float(joint[3])
    script = ("global.window = global; require('vm').runInThisContext(require('fs').readFileSync(process.argv[1], 'utf8'));"
              "const {points, builds} = JSON.parse(require('fs').readFileSync(0, 'utf8')), {figure, limbOf} = window.StrokeMechanismParts;"
              "process.stdout.write(JSON.stringify([points.map(p => limbOf(p[0], p[1])), builds.map(([female, bmi]) => { const bend = figure({female, bmi}); return points.map(p => bend(...p)); })]));")
    skin, faces = body["layers"]["skin"]["p"], body["layers"]["skin"]["f"]
    nerve = np.vstack([np.array(body["lines"][name]) for name in ("median", "ulnar", "radial")])
    nerve = nerve[nerve[:, 0] > 1.9]
    keep = skin[:, 0] > .9                                                                                     # một bên là đủ: bên kia là ảnh gương
    faces = faces[keep[faces].all(axis=1)]
    done = subprocess.run(["node", "-e", script, str(MECHANISM_DIR / "vessel.js")], capture_output=True, text=True, encoding="utf-8",
                          input=json.dumps({"points": np.vstack([skin, nerve, joints]).tolist(), "builds": BUILDS}))
    assert done.returncode == 0, done.stderr[-2000:]
    share, bent = (np.array(x) for x in json.loads(done.stdout))

    def raised(rows: slice, points: np.ndarray, up: float) -> np.ndarray:                                     # như hàm raise trong vessel.js
        out, (shoulder, elbow) = points[rows].copy(), points[-2:, :2]
        for centre, angle in ((elbow, up * bend * share[rows, 1]), (shoulder, up * spread * share[rows, 0])):
            x, y = (out[:, :2] - centre).T
            out[:, 0], out[:, 1] = centre[0] + np.cos(angle) * x - np.sin(angle) * y, centre[1] + np.sin(angle) * x + np.cos(angle) * y
        return out

    arm, wire = slice(0, len(skin)), slice(len(skin), len(skin) + len(nerve))
    for build, points in zip(BUILDS, bent):
        for up in (0, .5, 1):
            assert within(raised(wire, points, up), raised(arm, points, up), faces).mean() > .98, (build, up)
        assert raised(wire, points, 1)[:, 1].max() > -3 > raised(wire, points, 0)[:, 1].max(), build          # giơ lên thì bàn tay cao ngang vai


@needs_node
def test_meshes_mended_at_run_time_stay_true_to_the_anatomy():
    """Lúc dựng cảnh, xương cổ được làm mịn và nhịp đập được nối liền giữa các đoạn động mạch chủ: không mảnh nào đổi tên, đổi chỗ hay đổi cỡ."""
    script = ("global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));"
              "(async () => { const {unpack, smooth} = StrokeMechanismParts, {skull, artery} = (await unpack(STROKE_ANATOMY)).groups;"
              "const boxes = ({position, index, parts}) => { let from = 0; return parts.map(([name, count]) => { const lo = [9, 9, 9], hi = [-9, -9, -9];"
              " for (let i = from * 3; i < (from + count) * 3; i++) for (let k = 0; k < 3; k++) { const v = position[index[i] * 3 + k]; lo[k] = Math.min(lo[k], v); hi[k] = Math.max(hi[k], v); } from += count; return [name, count, lo, hi]; }); };"
              "const fine = smooth(skull, name => /^(Đốt sống cổ|Xương móng)/.test(name));"
              "const own = name => { let from = 0; for (const [part, count] of artery.parts) { if (part === name) return [...new Set(artery.index.slice(from * 3, (from + count) * 3))]; from += count; } };"
              "const miss = (a, b) => { const all = []; for (const v of own(a)) for (const w of own(b)) if (Math.hypot(...[0, 1, 2].map(k => artery.position[v * 3 + k] - artery.position[w * 3 + k])) < .07) all.push(artery.fields.flow[w] - artery.fields.flow[v]); return all.reduce((x, y) => x + y, 0) / all.length; };"
              "const joints = () => [['Động mạch chủ lên', 'Cung động mạch chủ'], ['Cung động mạch chủ', 'Động mạch chủ ngực']].map(pair => Math.abs(miss(...pair))), before = joints();"
              "StrokeMechanism.Mechanism.prototype.joinAorta(artery);"
              "process.stdout.write(JSON.stringify({old: boxes(skull), now: boxes(fine), shades: [fine.fields.ao.length, fine.position.length / 3], before, after: joints()})); })();")
    done = subprocess.run(["node", "-e", script, *(str(MECHANISM_DIR / name) for name in ("anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    out = json.loads(done.stdout)
    assert [row[0] for row in out["now"]] == [row[0] for row in out["old"]] and out["shades"][0] == out["shades"][1]
    for (name, count, low, high), (_, finer, low2, high2) in zip(out["old"], out["now"]):
        smoothed = name.startswith(("Đốt sống cổ", "Xương móng"))
        assert finer == count * (4 if smoothed else 1), name
        size = np.array(high) - low
        assert np.abs(np.array(low2) - low).max() < .06 * size.max() and np.abs(np.array(high2) - high).max() < .06 * size.max(), name
        assert smoothed or (low, high) == (low2, high2), name
    assert min(out["before"]) > .3 and max(out["after"]) < .1                                                       # đơn vị quãng đường; một nhịp dài khoảng 3,3 đơn vị


@needs_node
def test_a_second_scene_on_the_same_page_starts_from_clean_anatomy():
    """Trang xem thử có hai khung 3D: khối cho bệnh nhân và phiếu duyệt cho bác sĩ. Khung dựng trước nắn lại chỗ chia đôi của động mạch cảnh;
    khung dựng sau mà nhận đường đã nắn thì nhãn "Động mạch cảnh ngoài" trên phiếu duyệt chỉ vào chỗ trống."""
    script = ("global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));"
              "(async () => { const {unpack, smooth} = StrokeMechanismParts, was = JSON.stringify(STROKE_ANATOMY.meta), first = await unpack(STROKE_ANATOMY);"
              "StrokeMechanism.Mechanism.prototype.spreadFork(first.groups.artery, first.lines.eca); StrokeMechanism.Mechanism.prototype.joinAorta(first.groups.artery); smooth(first.groups.skull, () => true);"
              "const second = await unpack(STROKE_ANATOMY); process.stdout.write(JSON.stringify({same: JSON.stringify(STROKE_ANATOMY.meta) === was, moved: JSON.stringify(first.lines.eca.p) !== JSON.stringify(second.lines.eca.p), shared: first.lines.eca === second.lines.eca})); })();")
    done = subprocess.run(["node", "-e", script, *(str(MECHANISM_DIR / name) for name in ("anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout) == {"same": True, "moved": True, "shared": False}


def test_a_person_sees_their_own_build():
    assert mechanism.build_of({"gender": "Female", "bmi": 31.24}) == {"female": True, "bmi": 31.2}
    assert mechanism.build_of({"gender": "Male", "bmi": float("nan")}) == {"female": False, "bmi": None}
    assert mechanism.build_of({"gender": None, "bmi": None}) is None and mechanism.build_of({}) is None
    page = mechanism.section_html("/a/", [("bmi", 1.0)], build={"female": True, "bmi": 31.2})
    assert json.loads(html.unescape(re.search(r'data-body="([^"]*)"', page).group(1))) == {"female": True, "bmi": 31.2}
    assert 'data-body="null"' in mechanism.section_html("/a/")


def test_reading_aloud_never_leaves_the_device():
    """Lời kể nói rõ bệnh của người xem, nên chỉ được đọc bằng giọng chạy ngay trên máy; máy không có giọng đó thì không hiện nút."""
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert re.search(r"getVoices\(\)\.find\(it => /\^vi/i\.test\(it\.lang\) && it\.localService\)", player) and "listen.hidden = !voice" in player
    assert player.count("synth.speak(") == 1 and re.search(r'class="m3__voice"[^>]* hidden>', mechanism.section_html("/a/"))


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để kiểm cú pháp")
def test_scripts_parse():
    for name in ("vessel.js", "mechanism.js", "player.js", "three.slim.min.js"):
        done = subprocess.run(["node", "--check", str(MECHANISM_DIR / name)], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr[-500:]


# --- Ứng dụng web -----------------------------------------------------------------------------------------------------------
def test_mechanism_page_is_open_and_has_no_inline_script(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as client:
        page = client.get("/co-che")
        assert page.status_code == 200
        assert all(html.escape(story.name) in page.text for story in mechanism.STORIES.values())
        inline = [tag for tag in re.findall(r"<script\b[^>]*>", page.text) if "src=" not in tag and "application/json" not in tag]
        assert inline == []                                                                                  # CSP cấm mã nội tuyến
        for name in mechanism.ASSETS:
            assert client.get(f"/static/mechanism/{name}").status_code == 200, name


def test_person_page_opens_the_figure_with_their_own_illnesses(admin):
    from test_web import import_demo, person_ids

    url = import_demo(admin)
    seen = set()
    for person in person_ids(admin.get(url).text)[:6]:
        own = json.loads(html.unescape(re.search(r'data-own="([^"]*)"', admin.get(f"/nguoi/{person}").text).group(1)))
        weights = [weight for key, weight in own if key not in mechanism.MORE]
        assert weights == sorted(weights, reverse=True) and all(key in mechanism.STORIES for key, _ in own)
        seen |= {key for key, _ in own}
    assert "hypertension" in seen


from test_web import admin, app  # noqa: E402, F401  (fixture dùng chung với test_web)
