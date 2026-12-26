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

from stroke_advisor import config, content, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR
from stroke_advisor.schema import FEATURE_NAMES, SAMPLE_PROFILES

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
SCENES = set(re.findall(r"(?:\{key: |organ\()'([a-z_-]+)'", SCENE))
words = lambda text: len(text.split())  # noqa: E731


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


# --- Chữ và câu chuyện của từng bệnh -----------------------------------------------------------------------------------
def test_every_story_is_told_by_scenes_that_exist():
    for key, story in mechanism.STORIES.items():
        assert 4 <= len(story.beats) <= 5, key
        for beat in story.beats:
            assert set(beat.scenes.split()) <= SCENES, (key, beat.scenes)
        assert story.beats[-1].title == "Cách chặn", key          # câu chuyện nào cũng kết thúc ở việc làm được
        assert key in SCENES or key == "bleeding", key           # bấm vào bệnh nào là bay tới đúng cơ quan của bệnh đó


def test_every_caption_is_one_short_line():
    for key, story in mechanism.STORIES.items():
        assert words(story.name) <= 6, key
        for beat in story.beats:
            assert words(beat.title) <= 4 and words(beat.say) <= 19 and beat.say.count(". ") <= 1, (key, beat.say)
            assert words(beat.note) <= 12, (key, beat.note)
    assert words(mechanism.START) <= 19 and words(mechanism.START_ONE) <= 19


def test_every_model_input_has_a_story_or_an_honest_none():
    assert set(mechanism.STORY_OF) == set(FEATURE_NAMES)
    assert {name for name, key in mechanism.STORY_OF.items() if key is None} == {"gender", "ozone", "temperature"}
    for name, key in mechanism.STORY_OF.items():
        assert key is None or name in mechanism.STORIES[key].inputs, name


def test_every_story_names_its_medical_source():
    used = {name for story in mechanism.STORIES.values() for name in story.sources}
    assert all(story.sources for story in mechanism.STORIES.values()) and used == set(mechanism.SOURCES)
    text = mechanism.sources_html()
    for what, cite, url in (*mechanism.SOURCES.values(), *mechanism.COMMON_SOURCES):
        assert url.startswith("https://") and url in text and html.escape(cite) in text and html.escape(what) in text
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
    assert [key for key, _ in found] == ["diabetes", "hypertension", "age", "air", "bleeding"]
    assert dict(found)["air"] == pytest.approx(.003)                 # hai số đo không khí gộp thành một câu chuyện
    assert mechanism.present_stories({**profile, "hypertension": 0}, parts)[-1][0] != "bleeding"
    assert mechanism.present_stories(profile)[0][0] == "hypertension"         # không có phần góp thì theo thứ tự chung


def test_section_carries_only_known_stories_and_escapes():
    text = mechanism.section_html('/x"y/', [("hypertension", .5), ("khong_co", 1.0)])
    assert 'data-assets="/x&quot;y/"' in text
    assert json.loads(html.unescape(re.search(r'data-own="([^"]*)"', text).group(1))) == [["hypertension", .5]]
    data = json.loads(re.search(r'class="m3__data">(.*?)</script>', text, re.S).group(1))
    assert set(data["stories"]) == set(mechanism.STORIES) and data["of"]["age"] == "age"
    assert text.count("data-disease=") == len(mechanism.STORIES) and "gọi 115 ngay" in text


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
        weights = [weight for key, weight in own if key != "bleeding"]
        assert weights == sorted(weights, reverse=True) and all(key in mechanism.STORIES for key, _ in own)
        seen |= {key for key, _ in own}
    assert "hypertension" in seen


from test_web import admin, app  # noqa: E402, F401  (fixture dùng chung với test_web)
