"""Trang kể về dự án, dùng ở hai nơi: ``docs/index.html`` (một tệp, mở bằng trình duyệt là chạy) và trang giới thiệu của
ứng dụng web (``/``).

Trang trả lời đúng câu hỏi của dự án (``goal.QUESTION``), theo thứ tự người đọc sẽ hỏi: hơn bao nhiêu; ai được mời và bệnh
của họ dẫn tới đột quỵ ra sao (hình 3D); hồ sơ vừa nhập thì sao, và bệnh nhân đó thấy gì trên trang riêng; vì sao hơn; sửa
được gì; tin được không; dùng ra sao. Mỗi phần chỉ có một câu chốt, một dòng dẫn và một hình; số liệu đầy đủ và nguồn nằm trong
các mục gập lại.

Mô-đun này xuất mọi thứ trang cần từ mô hình và bằng chứng đi kèm (không cần dữ liệu gốc), rồi điền vào khung ``page.html``.
Kiểu dáng và mã của trang nằm ở ``web/static/page`` để ứng dụng phục vụ trực tiếp:

* ``page.css``, ``page.js``: hình thức và phần tương tác;
* ``model.js``: chấm điểm và tính đóng góp trong trình duyệt (bộ kiểm thử so với bản Python);
* ``pressure.css``, ``pressure.js``: sổ huyết áp bệnh nhân tự ghi, dùng chung với trang của bệnh nhân.

    python scripts/08_demo_page.py      # dựng lại docs/index.html (vài giây)

Không con số nào trong trang được gõ tay; ``stroke-advisor verify`` dựng lại trang và báo lỗi nếu tệp trong repo đã cũ.
"""

from __future__ import annotations

import base64
import html
import json
import math
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

import numpy as np

from .. import __version__, batch, config, content, doctor, goal, guidelines, home_pressure, mechanism, support
from ..formatting import pct, vi_number
from ..preprocessing import encoded_feature_groups
from ..schema import (
    BINARY_FEATURES,
    CAPPED,
    FEATURE_NAMES,
    FEATURES,
    NOMINAL_FEATURES,
    NUMERIC_FEATURES,
)

if TYPE_CHECKING:
    from ..prediction_engine import PredictionEngine

FRAME_PATH = Path(__file__).resolve().parent / "page.html"
STATIC_DIR = Path(__file__).resolve().parents[1] / "web" / "static"
PAGE_DIR = STATIC_DIR / "page"                  # page.css, page.js, model.js
MECHANISM_DIR = STATIC_DIR / "mechanism"        # hình 3D
OUTPUT_PATH = config.PROJECT_ROOT / "docs" / "index.html"
# GitHub Pages chỉ phục vụ thư mục docs/, nên hình 3D phải có một bản ở docs/3d. CSS của nó thì ghép thẳng vào trang.
PAGE_ASSETS = tuple(name for name in mechanism.ASSETS if name != "mechanism.css")
MECHANISM_URL = "/static/mechanism/"
_ENGINE = ("vessel.js", "mechanism.js", "player.js")
REPO_URL = "https://github.com/giakhanh22102004abcd-cmyk/stroke-risk-explainer"

PORTFOLIO_URL = "https://giakhanh22102004abcd-cmyk.github.io/"
PEOPLE, PEOPLE_SLOTS = 50, 10       # trùng đợt dùng thử của ứng dụng web (web/service.demo_upload)

PRIOR, AFIB = guidelines.OUTSIDE
CHIPS = {**content.CHIPS, AFIB: ("rung nhĩ", 1, 0), PRIOR: ("từng đột quỵ", 1, 0)}          # hai điều không phải đầu vào của mô hình, nhưng hồ sơ vẫn hỏi
# Mức bất lợi khác có thể gặp ở hồ sơ mẫu.
OTHER_NAMES = {("diabetes", "prediabetes"): "tiền đái tháo đường", ("smoking_status", "formerly smoked"): "từng hút thuốc"}
# Việc bác sĩ cần xem với từng yếu tố bất lợi, viết ngắn để ghép thành một dòng trên thẻ (đầy đủ, cùng thứ tự:
# guidelines.action_items).
TO_DO = {
    PRIOR: "đột quỵ lần trước", AFIB: "rung nhĩ",
    "hypertension": "huyết áp", "heart_attack": "tim mạch", "coronary_disease": "tim mạch", "diabetes": "đường huyết",
    "high_cholesterol": "mỡ máu", "kidney_disease": "thận", "copd": "phổi", "depression": "trầm cảm",
    "smoking_status": "thuốc lá", "heavy_drinking": "rượu bia", "physical_activity": "ít vận động", "bmi": "cân nặng",
}


# --- Xuất mô hình --------------------------------------------------------------------------------------------------
def _pack(values, dtype: str) -> str:
    return base64.b64encode(np.asarray(values, dtype=dtype).tobytes()).decode("ascii")


def _plain(value: Any) -> Any:
    """Giá trị trong DataFrame -> kiểu JSON; ô trống thành null."""
    if isinstance(value, (float, np.floating)):
        return None if math.isnan(value) else float(value)
    return int(value) if isinstance(value, (int, np.integer)) else value


def _short(value: Any) -> Any:
    """Số lưu ở độ chính xác đơn thì ghi dạng ngắn nhất (21.8 thay cho 21.799999237060547): model.js làm tròn lại bằng Math.fround là ra đúng số cũ."""
    value = _plain(value)
    return float(str(np.float32(value))) if isinstance(value, float) and float(np.float32(value)) == value else value


def _trees(booster) -> dict[str, Any]:
    """Các cây của LightGBM dạng mảng phẳng. Con của một nút: số không âm là nút tách, số âm là lá (~chỉ số)."""
    dump = booster.dump_model()
    if dump["num_tree_per_iteration"] != 1 or dump.get("average_output"):
        raise ValueError("Trang xem thử chỉ xuất được LightGBM boosting một đầu ra.")
    splits, feature, cuts, left, right, leaves = [], [], [], [], [], []
    for tree in dump["tree_info"]:
        nodes: dict[int, dict] = {}
        values: dict[int, float] = {}

        def visit(node: dict) -> int:
            if "split_index" not in node:
                index = int(node.get("leaf_index", 0))
                values[index] = float(node["leaf_value"])
                return ~index
            if node["decision_type"] != "<=" or node["missing_type"] != "None":
                raise ValueError("Trang xem thử chưa hỗ trợ nút tách theo danh mục hoặc giá trị thiếu.")
            nodes[node["split_index"]] = {"feature": node["split_feature"], "cut": float(node["threshold"]),
                                          "left": visit(node["left_child"]), "right": visit(node["right_child"])}
            return int(node["split_index"])

        visit(tree["tree_structure"])
        splits.append(len(nodes))
        for index in range(len(nodes)):
            node = nodes[index]
            feature.append(node["feature"])
            cuts.append(node["cut"])
            left.append(node["left"])
            right.append(node["right"])
        leaves += [values[index] for index in range(len(nodes) + 1)]
    table = sorted(set(cuts))
    where = {cut: index for index, cut in enumerate(table)}
    return {"count": len(splits), "splits": splits, "feature": _pack(feature, "u1"),
            "cut": _pack([where[cut] for cut in cuts], "<u2"), "left": _pack(left, "i1"), "right": _pack(right, "i1"),
            "cuts": _pack(table, "<f8"), "leaf": _pack(leaves, "<f8")}


def export_model(engine: "PredictionEngine") -> dict[str, Any]:
    """Cây, tham số mã hoá và 100 hồ sơ nền của SHAP: đủ để trình duyệt chấm điểm và giải thích như bản Python."""
    if engine.calibrator is not None:
        raise ValueError("Trang xem thử chưa hỗ trợ mô hình có bước hiệu chuẩn.")
    preprocess = engine.pipeline.named_steps["preprocess"]
    numeric = preprocess.named_transformers_["numeric"]
    medians, scaler = numeric.named_steps["impute"].statistics_, numeric.named_steps["scale"]
    options = [None] * (len(NUMERIC_FEATURES) + len(BINARY_FEATURES))
    encoder = preprocess.named_transformers_["nominal"]
    dropped = encoder.drop_idx_ if encoder.drop_idx_ is not None else [None] * len(NOMINAL_FEATURES)
    for values, drop in zip(encoder.categories_, dropped):
        options += [value for index, value in enumerate(values) if index != drop]
    owners = encoded_feature_groups(preprocess)
    background = engine.explainer._shap_background()
    return {
        "features": FEATURE_NAMES,
        "scaling": {name: [float(medians[i]), float(scaler.mean_[i]), float(scaler.scale_[i]), CAPPED.get(name)]
                    for i, name in enumerate(NUMERIC_FEATURES)},
        "columns": [[FEATURE_NAMES.index(name), option] for name, option in zip(owners, options, strict=True)],
        "trees": _trees(engine.pipeline.named_steps["clf"].booster_),
        "background": [[_short(row[name]) for name in FEATURE_NAMES] for row in background.to_dict("records")],
    }


def export_rules() -> dict[str, Any]:
    """Luật khuyến cáo của ``guidelines`` dạng bảng, suy ra bằng cách hỏi chính hàm Python nên không thể lệch nhau."""
    sign = {"increase": 1, "decrease": -1, None: 0}
    features: dict[str, Any] = {}
    for name in FEATURE_NAMES:
        feature, guide = FEATURES[name], guidelines.GUIDELINES[name]
        rule: dict[str, Any] = {"context": name in guidelines.PROXY_FEATURES, "strict": name in guidelines.CLINICAL_FEATURES,
                                "why": guide.summary, "source": guide.source, "url": guide.url}
        if feature.kind == "categorical":
            rule["options"] = {str(value): sign[guidelines.expected_direction(name, value)] for value in feature.values}
        else:       # các mốc của khuyến cáo đều tròn tới một chữ số thập phân
            steps, last = [], None
            for tenth in range(round(feature.minimum * 10), round(feature.maximum * 10) + 1):
                direction = sign[guidelines.expected_direction(name, tenth / 10)]
                if direction != last:
                    steps.append([tenth / 10, direction])
                    last = direction
            rule["steps"] = steps
        features[name] = rule
    return {"negligible": guidelines.NEGLIGIBLE, "features": features}


def export_actions() -> list[dict[str, Any]]:
    """Việc nên làm theo khuyến cáo dạng bảng cho trang của bệnh nhân, suy ra bằng cách hỏi chính ``guidelines.action_items``."""
    table = []
    for name in TO_DO:
        listed = name in guidelines.OUTSIDE or FEATURES[name].kind == "categorical"
        values = (0, 1) if name in guidelines.OUTSIDE else FEATURES[name].values if listed else (25, 30)          # hai mốc BMI của WHO
        said = {value: items[0] for value in values if (items := guidelines.action_items({name: value}))}
        row: dict[str, Any] = {"name": name, "advice": next(iter(said.values()))[2]}
        if listed:
            row["options"] = {str(value): state for value, (_, state, _) in said.items()}
        else:
            row["steps"] = [[value, state.split(", ", 1)[1]] for value, (_, state, _) in said.items()]
        if name == "coronary_disease":              # nhồi máu cơ tim là một thể của bệnh mạch vành, chỉ nêu một lần
            row["unless"] = "heart_attack"
        table.append(row)
    return table


def export_people(engine: "PredictionEngine") -> list[list[Any]]:
    """Danh sách mẫu, trùng đợt dùng thử của ứng dụng web: hồ sơ khảo sát 18-65 tuổi, không tên, bỏ hồ sơ hiếm gặp. Mỗi người
    một dãy giá trị theo thứ tự của ``FEATURE_NAMES``."""
    people = []
    for row in batch.demo_frame(engine, PEOPLE, working_age=True).to_dict("records"):
        profile = {name: _plain(row[name]) if name in row else None for name in FEATURE_NAMES}
        people.append(list({**profile, "age": int(profile["age"]), "bmi": round(profile["bmi"], 1)}.values()))
    return people


def _field(name: str) -> dict[str, Any]:
    feature = FEATURES[name]
    if feature.kind == "numeric":
        return {"label": feature.label, "unit": feature.unit, "decimals": feature.decimals}
    return {"label": feature.label, "options": {str(value): text for value, text in feature.options.items()}}


def payload(engine: "PredictionEngine", evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Toàn bộ dữ liệu nhúng trong trang."""
    block = evidence["populations"][goal.EMPLOYED]
    return {
        "start": {"share": goal.SHOWN_SHARE, "slots": PEOPLE_SLOTS},
        "goal": {"strokes": block["strokes"], "curve": block["curve"]},
        "places": block["places"],
        "people": export_people(engine),
        "fields": {name: _field(name) for name in FEATURE_NAMES},
        "chips": {name: [on, off] for name, (_, on, off) in CHIPS.items()},
        "names": {f"{name}:{value}": text for (name, value), text in
                  [*(((name, on), text) for name, (text, on, _) in CHIPS.items()), *OTHER_NAMES.items()]},
        "todo": TO_DO,
        "actions": export_actions(),
        "steps": {name: {"do": step.do, "careful": step.careful, "source": step.source, "url": step.url} for name, step in guidelines.FIRST_STEPS.items()},
        "pressure": {"words": home_pressure.WORDS, "sources": home_pressure.SOURCES},
        "rules": export_rules(),
        "support": _support(engine.support_table),
        "model": export_model(engine),
    }


def _support(table: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Bảng đếm số hồ sơ giống nhau, để báo khi một hồ sơ hiếm gặp; mô hình cũ không kèm bảng này thì không báo."""
    if not table:
        return None
    return {"below": table["min_support"], "bands": [upper if math.isfinite(upper) else None for _, upper, _ in support.AGE_BANDS],
            "counts": list(table["counts"].values()), "conditions": list(support.CONDITIONS)}


# --- Phần chữ dựng sẵn trong HTML -----------------------------------------------------------------------------------
_e = html.escape


# Dấu của ba kết luận: đạt, chưa đạt, chưa đo.
_MARKS = {goal.MET: "M14 25.5l7 7L35 17", goal.MISSED: "M17 17l14 14M31 17L17 31", goal.OPEN: "M18.5 19.5a5.5 5.5 0 1 1 7.6 5.1c-1.4.6-2.1 1.5-2.1 3v.9M24 33.2v.1"}


def scorecard(evidence: Mapping[str, Any], here: str = "") -> str:
    """Bảy tiêu chí để nhìn lướt: dấu, tên gọn, một con số. Đạt đứng trước, rồi chưa đạt, rồi chưa đo."""
    rows = []
    for item in goal.by_verdict(goal.criteria(evidence, here)):
        dashed = ' stroke-dasharray="5 5"' if item.verdict == goal.OPEN else ""
        rows.append(f'<li class="is-{item.verdict}"><svg viewBox="0 0 48 48" role="img" aria-label="{item.verdict_label}">'
                    f'<g fill="none" stroke="currentColor"><circle cx="24" cy="24" r="21.5" stroke-width="3"{dashed}/>'
                    f'<path d="{_MARKS[item.verdict]}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></g></svg>'
                    f"<b>{_e(item.short)}</b><small>{_e(item.glance)}</small></li>")
    return "".join(rows)


def _criteria(evidence: Mapping[str, Any]) -> str:
    return "\n".join(f'<li class="is-{item.verdict}"><b>{item.verdict_label}</b><span>{_e(item.question)}</span><p>{_e(item.result)}</p></li>'
                     for item in goal.criteria(evidence))


def _numbers(evidence: Mapping[str, Any]) -> str:
    """Bảng số của hình đầu trang, kèm khoảng tin cậy và phép lặp lại trên ba năm trước."""
    def cell(item: Mapping[str, Any], key: str) -> str:
        low, high = item[key]["ci"]
        return (f'<td>{pct(item[key]["recall"])}<small>{vi_number(low * 100, 1)} đến {vi_number(high * 100, 1)}</small>'
                "</td>")

    head = "".join(f"<th scope=col>{label}</th>" for label in goal.RANKING_LABELS.values())
    rows = []
    for title, block in ((f"Năm {evidence['test_year']}", evidence["populations"][goal.EMPLOYED]),
                         ("Ba năm 2019, 2021, 2023", evidence["replication"][goal.EMPLOYED])):
        rows.append(f"<tr><th colspan=4 scope=colgroup>{title}: {vi_number(block['n'], 0)} người, "
                    f"{vi_number(block['strokes'], 0)} người từng đột quỵ</th></tr>")
        for share in (0.05, 0.10, 0.20, 0.30):
            item = goal._at(block["points"], share)
            rows.append(f"<tr><th scope=row>Mời {pct(share, 0)}</th>"
                        + "".join(cell(item, key) for key in goal.RANKING_LABELS) + "</tr>")
    return f"<table><thead><tr><th scope=col>Mức mời</th>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def _chips() -> str:
    return "".join(f'<label><input type="checkbox" id="f-{name}"><span>{_e(text[0].upper() + text[1:])}</span></label>'
                   for name, (text, _, _) in CHIPS.items())


_NAMES = {goal.MODEL: "Phần mềm này", goal.RISK_COUNT: "Đếm yếu tố nguy cơ", goal.AGE_ONLY: "Xếp theo tuổi"}


def _ages(evidence: Mapping[str, Any]) -> str:
    """Mỗi chấm là một người từng đột quỵ được tìm ra, đặt đúng tuổi của họ; ba hàng cho ba cách xếp."""
    found, ages = evidence["populations"][goal.EMPLOYED]["found_ages"], goal.AGES
    rows, said = [], []
    for key, name in _NAMES.items():
        young = sum(count for age, count in zip(ages, found[key]) if age < goal.YOUNGER)
        columns = "".join(f'<span style="--k:{k}"{" class=young" if age < goal.YOUNGER else ""}>{"<i></i>" * count}</span>'
                          for k, (age, count) in enumerate(zip(ages, found[key])))
        empty = "" if young else f"<em>Không có ai dưới {goal.youngest_found(evidence, key)} tuổi</em>"
        rows.append(f'<div class="ages__row{" is-ours" if key == goal.MODEL else ""}"><p class="ages__say"><b>{vi_number(young, 0)}</b>'
                    f'<span>{name}</span><small>người dưới {goal.YOUNGER}</small></p><div class="ages__plot">{columns}{empty}</div></div>')
        said.append(f"{name}: {vi_number(young, 0)} người dưới {goal.YOUNGER} tuổi trong {vi_number(sum(found[key]), 0)} người")
    wide = len(ages) + 4                     # cột cuối gồm mọi người từ 80 tuổi nên rộng gấp năm
    ticks = "".join(f'<span style="--at:{(age - ages[0] + 0.5) / wide * 100:.1f}">{age}</span>' for age in range(20, 80, 10))
    return (f'<div class="ages" data-draw role="img" aria-label="{_e(". ".join(said))}">{"".join(rows)}'
            f'<div class="ages__axis" aria-hidden="true">{ticks}<span>80+</span></div></div>')


def _icon(path: str) -> str:
    return (f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{path}" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def _factors() -> str:
    """Mười yếu tố thay đổi được, dài ngắn theo phần nguy cơ gắn với chúng; yếu tố phần mềm chưa xét vẽ nét đứt."""
    top = max(item.share for item in content.STROKE_FACTORS)
    rows = []
    for k, item in enumerate(content.STROKE_FACTORS):
        kind = "is-top" if item.share == top else "" if item.features else "is-unseen"
        rows.append(f'<li class="{kind}" style="--w:{item.share / top * 100:.1f};--k:{k}">{_icon(item.icon)}<span>{_e(item.label)}'
                    f'{"" if item.features else " (chưa xét)"}</span><u></u><data>{pct(item.share / 100, 0)}</data></li>')
    return f'<ul class="fix" data-draw>{"".join(rows)}</ul>'


# Hạ huyết áp tâm thu 10 mmHg: nguy cơ còn 0,73 lần (content.STROKE_FACTS), tức cứ 100 ca thì bớt khoảng 27.
_AVOIDED = 27


def _gain() -> str:
    people = "".join(f'<i{" class=on" if k < _AVOIDED else ""}></i>' for k in range(100))
    return (f'<p class="big">Hạ huyết áp 10 mmHg: cứ 100 ca đột quỵ, tránh được khoảng <b>{_AVOIDED}</b>.</p>'
            f'<div class="heads" role="img" aria-label="{_AVOIDED} trong 100 người">{people}</div>')


def _facts() -> str:
    return "<ul>" + "".join(f'<li>{_e(what)} <a href="{url}">{_e(cite)}</a></li>' for what, cite, url in content.STROKE_FACTS) + "</ul>"


# Ba bước dùng phần mềm, mỗi bước một hình nhỏ dựng bằng chữ và khối màu của chính ứng dụng.
_STEPS = (
    ("Tải danh sách sau khám",
     "<table><tr><th>Mã</th><th>Tuổi</th><th>Giới</th><th>Huyết áp</th></tr><tr><td>NV001</td><td>42</td><td>Nữ</td><td>Cao</td></tr>"
     "<tr><td>NV002</td><td>35</td><td>Nam</td><td>Bình thường</td></tr><tr><td>NV003</td><td>58</td><td>Nam</td><td>Cao</td></tr>"
     "<tr><td>NV004</td><td>29</td><td>Nữ</td><td>Bình thường</td></tr></table>"),
    ("Nhập số suất khám", '<p class="slotbox"><span>Có bao nhiêu suất?</span><b>50</b><u></u></p>'),
    ("Mời từ trên xuống, kèm lý do",
     '<ul><li><i>1</i><span>NV003<small>Tăng huyết áp, hút thuốc</small></span><u style="--w:92"></u></li>'
     '<li><i>2</i><span>NV001<small>Bệnh thận, tăng huyết áp</small></span><u style="--w:64"></u></li>'
     '<li class="cut">Hết suất</li><li class="off"><i>3</i><span>NV002<small>Không có gì nổi bật</small></span><u style="--w:20"></u></li></ul>'),
)


def _steps() -> str:
    return "".join(f'<li><figure aria-hidden="true">{figure}</figure><h3><i>{n}</i>{_e(title)}</h3></li>'
                   for n, (title, figure) in enumerate(_STEPS, start=1))


def _questions(engine: "PredictionEngine", evidence: Mapping[str, Any]) -> str:
    """Điều phòng nhân sự và bác sĩ hay hỏi trước khi dùng; câu trả lời gập lại."""
    third = evidence["at_screening"][goal.EMPLOYED]
    items = (
        ("Kết quả có phải chẩn đoán không?",
         "Không. Con số chỉ để xếp thứ tự mời khám; bác sĩ mới là người kết luận."),
        ("Không được mời thì có an toàn không?",
         "Chưa chắc. Hết suất không có nghĩa là an toàn: ai có yếu tố nguy cơ vẫn cần xử lý theo khuyến cáo. Khi thử lại, mời tới "
         f"{pct(third['share'], 0)} danh sách thì phần mềm vẫn sót {pct(1 - third[goal.MODEL]['recall'], 0)} số người từng đột quỵ."),
        ("Chưa biết có bao nhiêu suất thì sao?",
         f"Để trống. Phần mềm sẽ mời mọi người vượt ngưỡng, khoảng {pct(third['share'], 0)} danh sách khi thử trên người đang đi làm."),
        ("Cần chuẩn bị gì?",
         "Một tệp Excel, mỗi người một dòng. Chỉ tuổi và giới tính là bắt buộc; có thêm bệnh nền và lối sống thì thứ tự sát hơn."),
        ("Dữ liệu sức khỏe có bị gửi đi không?",
         "Không, ứng dụng chạy trên máy của công ty. Riêng việc đọc ảnh bệnh án cần một dịch vụ bên ngoài, và chỉ hoạt động khi "
         "quản trị tự đặt khoá."),
        ("Phần mềm học từ đâu?",
         f"Từ {vi_number(engine.metadata['n_train'], 0)} hồ sơ khảo sát sức khỏe của CDC Hoa Kỳ, ghép với số đo không khí của EPA. "
         "Chưa có dữ liệu người Việt."),
    )
    return "".join(f"<details><summary>{_e(ask)}</summary><p>{_e(answer)}</p></details>" for ask, answer in items)


def fill(template: str, parts: Mapping[str, str]) -> str:
    """Điền các chỗ ``%%tên%%``. Thiếu hoặc thừa một phần đều là lỗi, để trang không bao giờ ra đời với chỗ trống."""
    wanted = set(re.findall(r"%%([a-z_]+)%%", template))
    if wanted != set(parts):
        raise KeyError(f"Khung trang và nội dung lệch nhau: {sorted(wanted ^ set(parts))}")
    return re.sub(r"%%([a-z_]+)%%", lambda match: parts[match.group(1)], template)


def _source(name: str) -> str:
    """Mã nguồn để ghép vào trang; bỏ những dòng chỉ có chú thích và khoảng trắng đầu dòng cho nhẹ, vì bản đầy đủ đã nằm trong repo."""
    text = re.sub(r"(?ms)^[ \t]*/\*(?:(?!\*/).)*\*/[ \t]*\n", "", (STATIC_DIR / name).read_text(encoding="utf-8"))
    if name.endswith(".css"):          # bỏ nốt chú thích cuối dòng và khoảng trắng quanh dấu ngoặc, dấu chấm phẩy; chữ trong ngoặc kép giữ nguyên
        return re.sub(r"""("[^"\n]*"|'[^'\n]*')|/\*.*?\*/|\s*([{};])\s*""", lambda it: it[1] or it[2] or "", text, flags=re.S).strip()
    return re.sub(r"(?m)^[ \t]+", "", re.sub(r"(?m)^[ \t]*//.*\n", "", text) if name.endswith(".js") else text).strip()


def _parts(engine: "PredictionEngine", evidence: Mapping[str, Any]) -> dict[str, str]:
    """Những phần giống nhau ở cả hai nơi dùng trang."""
    block, items = evidence["populations"][goal.EMPLOYED], goal.criteria(evidence)
    seen = sum(bool(item.features) for item in content.STROKE_FACTORS)
    return {
        "data": json.dumps(payload(engine, evidence), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"),
        "repo": REPO_URL,
        "mechanism_sources": mechanism.sources_html(),
        "signs": mechanism.signs_html(),
        "n": vi_number(block["n"], 0),
        "strokes": vi_number(block["strokes"], 0),
        "year": str(evidence["test_year"]),
        "n_train": vi_number(engine.metadata["n_train"], 0),
        "boundary": _e(goal.boundary(evidence)),
        "where": _e(goal.where_it_helps(evidence)),
        "not_for": "".join(f"<li>{_e(text)}</li>" for text in goal.NOT_FOR),
        "met": str(sum(item.verdict == goal.MET for item in items)),
        "total": str(len(items)),
        "score": scorecard(evidence),
        "criteria": _criteria(evidence),
        "numbers": _numbers(evidence),
        "ages": _ages(evidence),
        "factors": _factors(),
        "seen": f"{seen} yếu tố" if seen < len(content.STROKE_FACTORS) else "cả mười",
        "gain": _gain(),
        "facts": _facts(),
        "steps": _steps(),
        "questions": _questions(engine, evidence),
        "chips": _chips(),
        "people": vi_number(PEOPLE, 0),
        "people_slots": vi_number(PEOPLE_SLOTS, 0),
        "version": __version__,
        "content": doctor.content_id(),
        "reviewed": _e(mechanism.reviewed_text() or UNREVIEWED),
    }


# Ứng dụng thay câu này bằng tên bác sĩ khi nơi khám đã có người duyệt (web/app.py, hàm landing).
UNREVIEWED = "Chưa bác sĩ nào duyệt."
# Chỗ trống trong cột bệnh của khối 3D: page.js điền tên người, thứ tự được mời và cách tính.
_WHO, _CALC = '<div id="who" aria-live="polite"></div>', '<div id="calc"></div>'
_FONTS = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Geist:wght@400..600&display=swap&subset=vietnamese">"""
_SEARCH = ("Trang tiếng Việt của Stroke Risk Explainer: suất khám đột quỵ có hạn thì nên mời ai trước. Mỗi phần một câu chốt và một hình: "
           "một trăm hình người so ba cách xếp danh sách; cơ thể 3D trên nền tối (tim đập, phổi thở, máu chảy), bấm một người rồi một bệnh "
           "để theo dòng máu từ cơ quan bị bệnh lên não; ô nhập thử một hồ sơ, rồi mở trang riêng mà bệnh nhân sẽ thấy (bệnh của họ trên "
           "cơ thể 3D, một việc để bắt đầu trong tuần, bốn dấu hiệu gọi 115); phiếu để bác sĩ duyệt từng câu, từng hình; biểu đồ chấm theo tuổi; mười yếu tố nguy cơ sửa được; "
           "bảy tiêu chí; ba bước dùng. Nền xanh teal và trắng, điểm nhấn màu cam.")
_ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' "
         "fill='%2306525c'/%3E%3Cpath d='M8 9h16M8 16h11M8 23h6' stroke='%23f7f9f8' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E")


def build(engine: "PredictionEngine", evidence: Mapping[str, Any]) -> str:
    """Nội dung đầy đủ của ``docs/index.html``: mọi thứ nằm trong một tệp, trừ hình 3D ở ``docs/3d``."""
    links = " · ".join(f'<a href="{url}">{name}</a>' for name, url in (("Portfolio", PORTFOLIO_URL), ("Mã nguồn", REPO_URL)))
    return fill(FRAME_PATH.read_text(encoding="utf-8").strip(), {
        **_parts(engine, evidence),
        "head": f'''<meta name="claude:search" content="{_e(_SEARCH)}">
<link rel="icon" href="{_ICON}">
{_FONTS}
<style>
{_source("page/page.css")}
{_source("mechanism/mechanism.css")}
{_source("patient.css")}
{_source("page/pressure.css")}
</style>''',
        "door": f'<a class="door" href="{REPO_URL}">Mã nguồn</a>',
        "mechanism": mechanism.section_html("3d/", head=_WHO, foot=_CALC, lobby=True),
        "cta": f'<a class="btn" href="{REPO_URL}#chạy-cả-ứng-dụng">Xem cách cài</a>',
        "links": links,
        "scripts": "\n".join([
            f"<script>\n{_source('goal.js')}\n</script>", f"<script>\n{_source('page/model.js')}\n</script>",
            *(f'<script src="3d/{name}"></script>' for name in _ENGINE),
            f"<script>\n{_source('page/pressure.js')}\n</script>", f"<script>\n{_source('page/page.js')}\n</script>"]),
    }) + "\n"


def app_page(engine: "PredictionEngine", evidence: Mapping[str, Any], version: str, webfonts: bool = True) -> str:
    """Trang giới thiệu của ứng dụng: cùng nội dung, nhưng kiểu dáng và mã nạp từ ``/static`` (CSP cấm mã nội tuyến)."""
    def script(path: str) -> str:
        return f'<script src="/static/{path}?v={version}"></script>'

    styles = "".join(f'<link rel="stylesheet" href="/static/{path}?v={version}">\n' for path in ("page/page.css", "mechanism/mechanism.css", "patient.css", "page/pressure.css"))
    return fill(FRAME_PATH.read_text(encoding="utf-8").strip(), {
        **_parts(engine, evidence),
        "head": f'<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">\n{_FONTS if webfonts else ""}\n{styles}',
        "door": '<a class="door" href="/dang-nhap">Mở ứng dụng</a>',
        "mechanism": mechanism.section_html(MECHANISM_URL, head=_WHO, foot=_CALC, lobby=True),
        "cta": '<a class="btn" href="/dang-nhap">Mở ứng dụng</a>',
        "links": f'<a href="{REPO_URL}">Mã nguồn</a> · Phiên bản {_e(version)}',
        "scripts": "\n".join(script(path) for path in ("goal.js", "page/model.js", *(f"mechanism/{name}" for name in _ENGINE), "page/pressure.js", "page/page.js")),
    }) + "\n"


def published(html_text: str, folder: Path = OUTPUT_PATH.parent) -> list[str]:
    """Những tệp trong docs/ đã lệch so với mã nguồn (rỗng là khớp hết)."""
    page = folder / OUTPUT_PATH.name
    stale = [] if page.is_file() and page.read_text(encoding="utf-8") == html_text else [f"docs/{page.name}"]
    for name in PAGE_ASSETS:
        copy = folder / "3d" / name
        if not copy.is_file() or copy.read_bytes() != (MECHANISM_DIR / name).read_bytes():
            stale.append(f"docs/3d/{name}")
    return stale


def run(fast: bool = False, path: Path | str = OUTPUT_PATH) -> Path | None:
    """Dựng lại trang. Bước cuối của ``pipeline``; chạy thử (``fast``) thì bỏ qua, vì trang công bố dùng mô hình thật."""
    if fast:
        print("Chạy thử: giữ nguyên trang xem thử docs/index.html.")
        return None
    from ..prediction_engine import PredictionEngine

    engine = PredictionEngine.load()
    evidence = goal.load(engine)
    if evidence is None:
        raise SystemExit("Chưa có bằng chứng khớp với mô hình đang dùng; hãy chạy scripts/07_goal.py trước.")
    path = Path(path)
    path.write_text(build(engine, evidence), encoding="utf-8")
    (path.parent / "3d").mkdir(exist_ok=True)
    for name in PAGE_ASSETS:
        shutil.copyfile(MECHANISM_DIR / name, path.parent / "3d" / name)
    (path.parent / ".nojekyll").touch()      # GitHub Pages phục vụ nguyên tệp, không chạy Jekyll trên docs/
    return path
