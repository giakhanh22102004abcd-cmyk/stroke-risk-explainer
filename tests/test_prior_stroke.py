"""Đã từng đột quỵ: nhóm được mời trước nhất. Trang của họ kể điều này đầu tiên, có việc để bắt đầu; hình có vết sẹo cũ, và không hứa quá."""
import json
import re

import pytest

from stroke_advisor import config, content, demo_page, guidelines, mechanism, report
from stroke_advisor.demo_page import MECHANISM_DIR
from stroke_advisor.schema import FEATURE_NAMES
from stroke_advisor.web import analysis, service

PRIOR, AFIB = guidelines.PRIOR, guidelines.AFIB
SCENE, FILM = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8"), mechanism.STORIES[PRIOR]
NOTES = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")


def scene(name: str) -> str:
    start = SCENE.index(f"{{key: '{name}'")
    return SCENE[start:SCENE.index("]]}", start)]


def labels(name: str) -> dict[str, float]:
    return {text: float(at) for text, at in re.findall(r"\['([^']+)', V\([^)]*\), '[lr]', '[^']+', ([\d.]+)(?:, [\d.]+)?\]", scene(name) + "]")}


def test_the_two_things_the_model_does_not_know_come_first():
    assert guidelines.OUTSIDE == (PRIOR, AFIB) and not set(guidelines.OUTSIDE) & set(FEATURE_NAMES) and list(service.AHEAD) == list(guidelines.OUTSIDE)
    both = {PRIOR: 1, AFIB: 1, "hypertension": 1}
    assert [key for key, _ in mechanism.present_stories({**dict.fromkeys(FEATURE_NAMES), **both})[:3]] == [PRIOR, AFIB, "hypertension"]
    assert [name for name, _, _ in guidelines.action_items(both)] == [PRIOR, AFIB, "hypertension"] and guidelines.action_items({PRIOR: 0}) == []
    assert PRIOR in demo_page.CHIPS and PRIOR not in content.CHIPS and analysis.ISSUES[0][0] == PRIOR


@pytest.mark.parametrize("source", [{PRIOR: 1, AFIB: 0}, {PRIOR: "1", AFIB: ""}, {PRIOR: True}])
def test_rows_and_forms_are_read_the_same_way(source):
    assert service.beyond(source) == {PRIOR: 1, AFIB: 0}
    assert service.beyond({PRIOR: "", AFIB: None}) == service.beyond(None) == {PRIOR: 0, AFIB: 0}


def test_the_film_is_honest_about_the_scar_and_the_chance():
    scar, again, brain, stop = FILM.beats
    assert "được một phần" in scar.say and "Vết của bạn có thể ở chỗ khác" in scar.note
    assert "11 người bị lại ngay năm đầu" in again.note and "19,8% sau 5 năm" in NOTES and "11,0% bị lại sau 1 năm" in NOTES
    assert "Đừng tự ngưng" in stop.say and (stop.leave, stop.pair) == ("Tự ngưng thuốc", "Uống đều") and not stop.note
    assert not re.search("aspirin|chống đông|statin", " ".join(f"{b.say} {b.then} {b.note}" for b in FILM.beats), re.I)          # tắc mạch và chảy máu dùng thuốc khác nhau: không nêu tên thuốc
    assert stop.proof.dots == 28 and round(100 * (1 - (307 / 3051) / (420 / 3054))) in (27, 28) and "28%" in stop.proof.exact
    part = NOTES[NOTES.index("### Đã từng đột quỵ"):]
    part = part[:part.index("\n### ", 5)]
    assert "không phải khả năng bị lại" in part and "không bốc thăm" in part and "mới đọc phần tóm tắt" in part and "307 trong 3.051" in part


def test_the_scar_is_drawn_where_the_dead_area_was():
    """Vết sẹo không to hơn vùng đã chết lúc đầu; chỗ chết đen rồi mới lõm xuống, xong mới tới vùng quanh đó; nhãn đi theo hình."""
    assert "scar: .28" in scene("prior_stroke") and "scar: .28, healed: 1" in scene("lan-nua") and "'scar', 'healed'" in SCENE
    healed, relearn = ([float(x) for x in re.search(rf"\b{name}: span\(t, ([\d.]+), ([\d.]+)\)", scene("prior_stroke")).groups()] for name in ("healed", "relearn"))
    said = labels("prior_stroke")
    assert said["Chỗ não đã chết"] < healed[0] < said["Giờ là vết sẹo, lõm xuống"] < healed[1] < relearn[0] <= said["Vùng quanh đó tập làm thay"]
    for name in ("thieu-mau", "yeu-liet"):
        assert "prior_stroke: {look: {scar: .28, healed: 1}}" in scene(name), name          # lần sau vẫn thấy vết cũ
    assert "marks.scar ? Object.fromEntries(['thieu-mau', 'yeu-liet']" in SCENE          # phim gộp cũng vậy
    dying = SCENE[SCENE.index("const dying = minutes"):][:240]
    low, high, minutes, power = (float(x) for x in re.search(r"mix\(([\d.]+), ([\d.]+), \(this\.shown / (\d+)\) \*\* ([\d.]+)\)", dying).groups())
    assert low + (high - low) * (60 / minutes) ** power == pytest.approx(.28, abs=.01)          # cỡ một ổ chết sau một giờ


def test_the_second_stroke_grows_around_the_old_scar():
    left = scene("lan-nua")
    start = [float(x) for x in re.findall(r"span\(t, ([\d.]+),", left)]
    assert start == sorted(start) and min(start) >= 3 and "dying(mix(60, 520" in left          # khung chia xong rồi mới có chuyện; vùng chết mới bắt đầu từ mép vết cũ
    assert min(labels("lan-nua").values()) > start[-1]


def test_the_quick_check_says_come_first():
    page = (config.PROJECT_ROOT / "src" / "stroke_advisor" / "web" / "templates" / "quick.html").read_text(encoding="utf-8")
    assert "{% if result['prior_stroke'] %}Đã từng đột quỵ: mời khám trước" in page


def test_the_report_and_the_public_page_know_it():
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8"), re.S).group(1))
    assert data["chips"][PRIOR] == [1, 0] and data["steps"][PRIOR]["do"] == guidelines.FIRST_STEPS[PRIOR].do and "115" in data["steps"][PRIOR]["careful"]
    assert "outside" in report.Report.__dataclass_fields__


def test_the_title_says_again_to_someone_who_already_had_one():
    root = config.PROJECT_ROOT / "src" / "stroke_advisor" / "web"
    assert "{% if person['prior_stroke'] %} lần nữa{% endif %}." in (root / "templates" / "patient.html").read_text(encoding="utf-8")
    assert (root / "static" / "page" / "page.js").read_text(encoding="utf-8").count("=== 'prior_stroke' ? ' lần nữa'") == 1
    assert (MECHANISM_DIR / "take.js").read_text(encoding="utf-8").count("đột quỵ${again(own)}") == 2          # tờ giấy và ảnh gửi người nhà
