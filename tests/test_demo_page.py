"""Trang xem thử: mô hình trong trình duyệt phải cho đúng kết quả của bản Python, trang trong docs/ phải mới, và mỗi phần
của trang chỉ nói một ý, ít chữ."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser

import numpy as np
import pytest

from stroke_advisor import __version__, config, demo_page, doctor, goal, guidelines, mechanism
from stroke_advisor.prediction_engine import PredictionEngine
from stroke_advisor.schema import FEATURE_NAMES, FEATURES

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã của trang")
SIGN = {"increase": 1, "decrease": -1, None: 0}


def run_node(body: str, payload: dict) -> object:
    """Chạy một đoạn JavaScript với ``S`` là model.js và ``input`` là dữ liệu truyền vào; trả về giá trị của ``out``."""
    script = (f"const S = require({json.dumps(str(demo_page.PAGE_DIR / 'model.js'))}).StrokeModel;"
              "const input = JSON.parse(require('fs').readFileSync(0, 'utf8')); let out;" + body
              + "; process.stdout.write(JSON.stringify(out));")
    done = subprocess.run(["node", "-e", script], input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def records(frame) -> list[dict]:
    return [{name: demo_page._plain(row[name]) for name in FEATURE_NAMES} for row in frame.to_dict("records")]


# --- Mô hình trong trình duyệt -------------------------------------------------------------------------------------
@needs_node
def test_browser_model_scores_and_explains_like_python(engine, splits):
    frame = splits[1].sample(60, random_state=3)
    assert frame.isna().any().any()                     # có ô trống: trình duyệt phải điền trung vị như bản Python
    out = run_node("const m = new S.Model(input.model); out = {base: m.base, rows: input.rows.map(r => m.explain(r))}",
                   {"model": demo_page.export_model(engine), "rows": records(frame)})
    values, base = engine.explainer.shap_values(frame)
    risk = np.array([row["risk"] for row in out["rows"]])
    parts = np.array([[row["parts"][name] for name in FEATURE_NAMES] for row in out["rows"]])
    assert np.abs(risk - engine.predict_proba_frame(frame)).max() < 1e-12
    assert np.abs(parts - values).max() < 1e-6 and abs(out["base"] - base) < 1e-9
    assert np.abs(parts.sum(axis=1) + out["base"] - risk).max() < 1e-9      # các lý do cộng lại đúng bằng con số


@needs_node
def test_browser_caps_age_like_the_training_data(engine, splits):
    row = records(splits[1].head(1))[0]
    out = run_node("const m = new S.Model(input.model); out = [80, 95, 100].map(age => m.risk({...input.row, age}))",
                   {"model": demo_page.export_model(engine), "row": row})
    assert out[0] == out[1] == out[2]


@needs_node
def test_browser_uses_the_same_guideline_rules(engine, splits):
    """Cùng chiều khuyến cáo cho mọi lựa chọn và quanh mọi mốc số, và cùng quyết định nêu hay không nêu một lý do."""
    rng = np.random.default_rng(0)
    values = {}
    marks = (4.9, 5.0, 5.3, 9.0, 10.6, 18.4, 18.5, 24.9, 25.0, 30.0, 44.0, 45.0, 55.0)
    for name in FEATURE_NAMES:
        feature = FEATURES[name]
        values[name] = (list(feature.values) if feature.kind == "categorical"
                        else [None, *(v for v in marks if feature.minimum <= v <= feature.maximum),
                              *(round(float(v), 2) for v in rng.uniform(feature.minimum, feature.maximum, 40))])
    parts = [-0.02, -0.0019, 0.0, 0.0019, 0.02]
    out = run_node("out = {}; for (const [name, list] of Object.entries(input.values)) out[name] = list.map(v => "
                   "[S.expected(input.rules.features[name], v), ...input.parts.map(p => S.isReason(input.rules, name, v, p))])",
                   {"rules": demo_page.export_rules(), "values": values, "parts": parts})
    for name, items in values.items():
        for value, (direction, *shown) in zip(items, out[name]):
            assert direction == SIGN[guidelines.expected_direction(name, value)], (name, value)
            assert shown == [guidelines.shown_as_reason(name, value, part) for part in parts], (name, value)


@needs_node
def test_browser_places_a_person_in_the_list():
    """Người đứng đầu là 1, bằng điểm thì ở giữa, thấp nhất là cuối danh sách."""
    cutoffs = [9.0, 8.0, 8.0, 8.0, 5.0, 1.0]
    assert run_node("out = [10, 9, 8, 6, 1, 0].map(s => S.place(input, s))", cutoffs) == [1, 1, 3, 4, 6, 6]


@needs_node
def test_browser_gives_the_same_advice_as_the_guidelines(splits):
    """Trang bệnh nhân trong trình duyệt nêu đúng những việc mà guidelines.action_items nêu, cùng lời và cùng thứ tự."""
    rows = records(splits[1].sample(400, random_state=5))
    for row in rows:
        row.update(pm25=None, no2=None, unhealthy_days=None, bmi=None if row["bmi"] is None else round(row["bmi"], 1))      # trang không hỏi không khí
    rows += [{**rows[0], "bmi": bmi, "heart_attack": attack, "coronary_disease": 1} for bmi in (24.9, 25.0, 29.9, 30.0, 34.9) for attack in (0, 1)]
    rows += [{**rows[1], guidelines.AFIB: 1}, {**rows[1], guidelines.AFIB: 0}, {**rows[1], guidelines.AFIB: 1, guidelines.PRIOR: 1}]
    out = run_node("out = input.rows.map(row => S.actions(input.table, row))", {"table": demo_page.export_actions(), "rows": rows})
    assert out == [[list(item) for item in guidelines.action_items(row)] for row in rows]
    assert {state for row in out for _, state, _ in row} >= {"Đang hút thuốc", "BMI 30, béo phì (từ 30)", "BMI 25, thừa cân (25 đến dưới 30)", "Tiền đái tháo đường"}


# --- Khung trang -----------------------------------------------------------------------------------------------------
def test_template_never_ships_with_a_hole():
    assert demo_page.fill("a %%x%% b", {"x": "1"}) == "a 1 b"
    for parts in ({}, {"x": "1", "thua": "2"}):
        with pytest.raises(KeyError):
            demo_page.fill("a %%x%% b", parts)


@pytest.fixture(scope="module")
def real():
    engine = PredictionEngine.load()
    evidence = goal.load(engine)
    assert evidence is not None, "bằng chứng đang lưu không khớp với mô hình; chạy scripts/07_goal.py"
    return engine, evidence, demo_page.build(engine, evidence)


def test_published_page_is_up_to_date(real):
    assert demo_page.published(real[2]) == [], "chạy: python scripts/08_demo_page.py"


def test_github_pages_serves_docs_as_they_are():
    """Trang công khai chạy đúng dù có tệp ẩn ``docs/.nojekyll`` hay không: kéo thả tệp lên GitHub thì tệp ẩn bị bỏ qua,
    và khi đó Jekyll chạy trên ``docs/``. Nó bỏ các tên bắt đầu bằng ``. _ # ~``, xử lý tệp mở đầu bằng ``---``, và dừng
    hẳn khi gặp ngoặc Liquid sai trong tệp Markdown."""
    docs = config.PROJECT_ROOT / "docs"
    for path in sorted(docs.rglob("*")):
        name = path.relative_to(docs).as_posix()
        if name == ".nojekyll":
            continue
        assert not path.name.startswith((".", "_", "#", "~")), f"Jekyll bỏ qua docs/{name}"
        if path.suffix in {".html", ".md", ".js", ".css"}:
            text = path.read_text(encoding="utf-8")
            assert not text.startswith("---"), f"Jekyll xử lý docs/{name}"
            assert path.suffix != ".md" or not re.search(r"\{[{%]", text), f"có ngoặc Liquid trong docs/{name}"


def test_page_tells_the_goal_the_limits_and_the_failures(real):
    engine, evidence, page = real
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", "", page, flags=re.S))
    for item in goal.criteria(evidence):
        assert item.question in text and item.result in text
    assert goal.boundary(evidence) in text and all(line in text for line in goal.NOT_FOR)
    for phrase in ("nên mời ai trước", "Hoa Kỳ", "115", "không gửi đi đâu", "không thay chẩn đoán", "Chưa thử ở Việt Nam"):
        assert phrase in text, phrase
    for word in ("LightGBM", "SHAP", "tập kiểm thử", "quần thể tham chiếu"):         # trang cho người không chuyên
        assert word not in text, word
    for story in mechanism.STORIES.values():
        assert story.name in text


def test_the_patient_can_start_with_any_task_on_their_list(real):
    """Mỗi việc nên làm trên trang bệnh nhân đều có việc cụ thể cho tuần này, và trang có chỗ mở phiếu duyệt."""
    page = real[2]
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1))
    assert {row["name"] for row in data["actions"]} <= set(data["steps"]) == set(guidelines.FIRST_STEPS)
    assert all(step["do"] and step["source"] and step["url"].startswith("https://") for step in data["steps"].values())
    assert re.search(r'<section id="viec"[^>]* data-then>', page) and f'id="duyet" data-version="{__version__}" data-content="{doctor.content_id()}" hidden' in page and 'href="#duyet"' in page


def test_the_application_shows_the_same_page_without_inline_code(real):
    """Trang giới thiệu của ứng dụng là đúng trang này, chỉ khác chỗ nạp kiểu dáng và mã (CSP cấm mã nội tuyến)."""
    engine, evidence, page = real
    app_page = demo_page.app_page(engine, evidence, "9.9", webfonts=False)
    inline = [tag for tag in re.findall(r"<script\b[^>]*>", app_page) if "src=" not in tag and "application/json" not in tag]
    assert inline == [] and "%%" not in app_page and "fonts.g" not in app_page and 'href="/dang-nhap"' in app_page
    titles = lambda text: re.findall(r"<h[12][^>]*>(.*?)</h[12]>", text)  # noqa: E731
    assert titles(app_page) == titles(page) and len(titles(page)) >= 6


def test_page_is_self_contained_and_light(real):
    page = real[2]
    outside = [src for src in re.findall(r'(?:src|href)="(https?://[^"]+)"', page) if "fonts.g" not in src]
    loaded = re.findall(r'<(?:script|img|link)[^>]+(?:src|href)="(https?://[^"]+)"', page)
    assert all("fonts.g" in src for src in loaded), loaded              # mã và hình đều nằm trong docs/
    assert demo_page.REPO_URL in outside
    assert "%%" not in page and page.count("</script>") == page.count("<script")
    assert len(page.encode()) < 350_000
    payload = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1))
    assert len(payload["people"]) == demo_page.PEOPLE and len(payload["model"]["background"]) == 100
    assert len(payload["places"]) == goal.PLACES and payload["places"] == sorted(payload["places"], reverse=True)


# --- Mỗi phần một ý, ít chữ --------------------------------------------------------------------------------------------
class Outline(HTMLParser):
    """Chữ nhìn thấy ngay của từng phần: bỏ mã, kiểu dáng, hình vẽ và những gì đang gập lại (trừ dòng tiêu đề của nó)."""

    HIDDEN = ("script", "style", "svg", "noscript", "details")
    VOID = ("meta", "link", "input", "br", "img", "path", "circle", "rect", "g")

    def __init__(self) -> None:
        super().__init__()
        self.open: list[tuple[str, str]] = []
        self.parts: dict[str, dict[str, list[str]]] = {}

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.open.append((tag, dict(attrs).get("class") or ""))
        name = dict(attrs).get("id")
        if tag in ("section", "header", "footer") and name:
            self.parts[name] = {"all": [], "title": [], "one": []}

    def handle_endtag(self, tag):
        if tag not in self.VOID:
            while self.open and self.open.pop()[0] != tag:
                pass

    def handle_data(self, text):
        tags = [tag for tag, _ in self.open]
        if not text.strip() or not self.parts or not {"section", "header", "footer"} & set(tags):
            return
        if set(self.HIDDEN) & set(tags) and "summary" not in tags:
            return
        part = self.parts[list(self.parts)[-1]]
        part["all"].append(text)
        if {"h1", "h2"} & set(tags):
            part["title"].append(text)
        if any("one" in names.split() for _, names in self.open):
            part["one"].append(text)


def test_each_part_of_the_page_makes_one_point(real):
    outline = Outline()
    outline.feed(real[2])
    count = lambda texts: sum(any(c.isalnum() for c in word) for word in " ".join(texts).split())  # noqa: E731          # dấu + và − trên nút không phải là chữ
    # Trần số chữ viết sẵn trong trang của từng phần; độ dài từng câu kể của phần 3D được giữ trong tests/test_mechanism.py.
    most = {"dau-trang": 95, "danh-sach": 100, "ho-so": 78, "vi-sao": 70, "sua-duoc": 85, "tieu-chi": 125, "chay": 170,
            "benh-nhan": 30, "viec": 20, "dau-hieu": 137}                       # ba phần cuối là trang riêng của bệnh nhân; phần gọi 115 có bốn dấu hiệu, một dòng cho cơn đau đầu dữ dội, hai dòng nhắc (tự hết, ngủ dậy mới thấy) và ba dòng cho lúc chờ xe: lời dặn an toàn, không cắt cho vừa
    assert list(outline.parts) == list(most)
    for name, part in outline.parts.items():
        assert 1 <= count(part["title"]) <= 10, (name, part["title"])           # câu chốt ngắn, chỉ một câu cho mỗi phần
        assert count(part["one"]) <= 19, (name, part["one"])
        assert count(part["all"]) <= most[name], (name, count(part["all"]))


def test_form_choices_follow_the_guideline_direction():
    """Mỗi nút của biểu mẫu là một yếu tố có thật, bật lên là bất lợi, tắt đi thì không."""
    for name, (label, on, off) in demo_page.CHIPS.items():
        assert label == label.lower() and len(label.split()) <= 5
        if name in guidelines.OUTSIDE:              # hai điều mô hình không biết: có thì được khuyên khám, và không ảnh hưởng con số
            assert (on, off) == (1, 0) and name not in FEATURES and guidelines.action_items({name: on}) and not guidelines.action_items({name: off})
            continue
        assert guidelines.expected_direction(name, on) == "increase", name
        assert guidelines.expected_direction(name, off) != "increase", name
        if FEATURES[name].kind == "categorical":
            assert on in FEATURES[name].values and off in FEATURES[name].values
