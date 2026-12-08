"""Sinh ``README.md`` từ metadata của Prediction Engine và các bảng trong ``reports/tables``.

README chỉ trình bày kết quả. Mọi con số của bản 2.0 đều đọc từ mô hình đã huấn luyện và các bảng phân tích, nên
chạy lại huấn luyện rồi chạy lại mô-đun này là README tự khớp - không con số nào gõ tay. Riêng các con số của bản
1.x (để đối chiếu) là hằng số lấy từ model card của bản đó.

    python -m stroke_advisor.showcase            # ghi README.md
    python -m stroke_advisor.showcase --tests 240
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from . import __version__, config
from .formatting import pct, vi_number
from .prediction_engine import BAND_HIGH, BAND_LABELS, BAND_LOW, BAND_MODERATE, PredictionEngine

README_PATH = config.PROJECT_ROOT / "README.md"
SCREENS_DIR = config.PROJECT_ROOT / "docs" / "anh"
REPO_URL = "https://github.com/giakhanh22102004abcd-cmyk/stroke-risk-explainer"
NOTION_URL = "https://www.notion.so/42dadf769ce0816cb68bf00b5a2d2890"
AUTHOR_URL = "https://github.com/giakhanh22102004abcd-cmyk"

# Bản 1.x (model card ngày 07/12/2026): bộ dữ liệu Kaggle, tập kiểm thử tách ngẫu nhiên 20%.
V1 = {"rows": 5109, "strokes": 249, "features": 10, "roc_auc": 0.833, "auc_pr": 0.229, "age_only_roc_auc": 0.835,
      "models": 7}

# Ảnh chụp giao diện (nếu có trong docs/anh) theo thứ tự xuất hiện: (tệp, tiêu đề).
SCREENS = [
    ("01_trang_gioi_thieu.png", "Trang giới thiệu"),
    ("02_dot_kham.png", "Một đợt khám: cả danh sách nằm trên thước ngưỡng, xếp sẵn thứ tự mời"),
    ("03_ho_so.png", "Một hồ sơ: vì sao con số cao, đối chiếu khuyến cáo, mô phỏng \"nếu... thì\""),
    ("04_phan_tich.png", "Phân tích đợt khám: đã mời đến đâu, việc nên làm tiếp"),
    ("05_tieu_chi.png", "Tiêu chí và bằng chứng: năm bước, hai ngưỡng, toàn bộ kết quả kiểm định"),
    ("06_phan_tich_ho_so.png", "Chụp ảnh bệnh án: có nguy cơ không, vì đang có gì, hồ sơ còn thiếu gì"),
    ("08_bieu_do_ho_so.png", "Cùng hồ sơ đó dưới dạng biểu đồ: con số từ đâu ra, so với người cùng lứa"),
    ("09_muc_con_thieu.png", "Hồ sơ còn thiếu gì: thử từng mục một, mục nào đủ sức đổi nhóm thì bổ sung trước"),
    ("07_phieu_kham.png", "Phiếu khám của bác sĩ: vì sao được mời, biểu đồ, ghi kết quả rồi sang người kế tiếp"),
]
BAND_NAMES = {"high": BAND_LABELS[BAND_HIGH], "moderate": BAND_LABELS[BAND_MODERATE], "low": BAND_LABELS[BAND_LOW]}


def _n(value: float, digits: int = 0) -> str:
    return vi_number(value, digits)


def _signed(value: float, digits: int = 3) -> str:
    return ("+" if value >= 0 else "−") + vi_number(abs(value), digits)


def _ci(block: dict[str, float], digits: int = 3) -> str:
    return (f"{vi_number(block['estimate'], digits)} (KTC 95%: {vi_number(block['ci_lower'], digits)}"
            f"–{vi_number(block['ci_upper'], digits)})")


def _figure(name: str, alt: str) -> str:
    return f"![{alt}](reports/figures/{name})"


def _baseline(rows: list[dict[str, Any]], population: str, key: str) -> dict[str, Any] | None:
    return next((row for row in rows if row["population"] == population and row["key"] == key), None)


def _populations(rows: list[dict[str, Any]]) -> list[str]:
    seen: list[str] = []
    for row in rows:
        if row["population"] not in seen:
            seen.append(row["population"])
    return seen


# --- Từng phần của README --------------------------------------------------------
def _hero(m: dict[str, Any], tests: int | None) -> list[str]:
    at = m["test_at_screening"]
    total = m["n_train"] + m["n_test"]
    tiles = [
        (_n(total), "hồ sơ sức khỏe thật<br>CDC BRFSS + EPA"),
        (vi_number(m["test"]["roc_auc"]["estimate"], 3), f"ROC-AUC trên năm {m['test_year']}<br>mô hình chưa từng thấy"),
        (pct(at["recall"], 0), f"số ca được đưa vào diện mời khám<br>khi mời {pct(at['flagged_share'], 0)} danh sách"),
    ]
    working = _baseline(m.get("baselines", []), "Tuổi lao động (18-64)", "model")
    by_age = _baseline(m.get("baselines", []), "Tuổi lao động (18-64)", "age_only")
    if working and by_age and by_age["found"]:
        tiles.append((f"×{vi_number(working['found'] / by_age['found'], 2)}",
                      "số ca tìm được ở tuổi lao động<br>so với xếp theo tuổi"))
    if tests:
        tiles.append((_n(tests), "bài kiểm thử tự động<br>đều qua"))
    return [
        '<div align="center">',
        "",
        f"# Stroke Risk Explainer {'.'.join(__version__.split('.')[:2])}",
        "",
        "**Xếp thứ tự mời khám đột quỵ cho doanh nghiệp: học từ hồ sơ thật, tính cả không khí nơi làm việc, "
        "và giải thích được từng người**",
        "",
        f"[Bài viết kỹ thuật đầy đủ trên Notion]({NOTION_URL}) · [Hồ sơ tác giả]({AUTHOR_URL}) · Vai trò: **Trưởng nhóm**",
        "",
        "| " + " | ".join(f"**{value}**" for value, _ in tiles) + " |",
        "|" + ":---:|" * len(tiles),
        "| " + " | ".join(label for _, label in tiles) + " |",
        "",
        "</div>",
        "",
    ]


def _pitch(m: dict[str, Any]) -> list[str]:
    at, hi = m["test_at_screening"], m["test_at_high"]
    return [
        "## Một danh sách nhân viên vào, một thứ tự mời khám ra",
        "",
        f"Doanh nghiệp tải lên tệp khám sức khỏe định kỳ. Vài giây sau, mỗi người có một điểm nguy cơ, một nhóm ưu "
        f"tiên và lời giải thích vì sao. Đo trên toàn bộ {_n(m['n_test'])} hồ sơ của năm {m['test_year']} - năm mô "
        f"hình không được nhìn thấy trong bất kỳ bước nào:",
        "",
        f"- Mời **{pct(at['flagged_share'], 0)}** danh sách (nhóm *{BAND_NAMES['high']}* và *{BAND_NAMES['moderate']}*) "
        f"là gặp **{pct(at['recall'], 0)}** số người từng đột quỵ.",
        f"- Riêng nhóm *{BAND_NAMES['high']}* chỉ chiếm **{pct(hi['flagged_share'], 0)}** danh sách nhưng chứa "
        f"**{pct(hi['recall'], 0)}** số ca.",
        f"- Hai ngưỡng chia nhóm được chốt trên dữ liệu 2019-2023 rồi giữ nguyên; sang {m['test_year']} độ nhạy vẫn "
        f"đứng ở {pct(at['recall'])} so với mục tiêu {pct(m['target_recall'], 0)}.",
        "",
    ]


def _then_and_now(m: dict[str, Any]) -> list[str]:
    total, strokes = m["n_train"] + m["n_test"], m["train_strokes"] + m["test_strokes"]
    count = sum(1 for row in m["comparison"])
    lines = [
        "## Từ bản 1.x đến bản 2.0",
        "",
        "| | Bản 1.x | Bản 2.0 |",
        "|---|---|---|",
        f"| Dữ liệu | {_n(V1['rows'])} hồ sơ, {_n(V1['strokes'])} ca (một tệp Kaggle không rõ nguồn) | "
        f"**{_n(total)} hồ sơ, {_n(strokes)} ca** - khảo sát CDC BRFSS 2019-{m['test_year']} ghép số đo không khí EPA |",
        f"| Yếu tố đầu vào | {V1['features']} | **{len(m['features'])}**, có 5 yếu tố môi trường của nơi sống và làm việc |",
        f"| Cách kiểm định | tách ngẫu nhiên 20% của cùng một tệp | kiểm định chéo theo **{m['n_areas_train']} vùng đô thị** "
        f"+ kiểm định ngoài trên **cả năm {m['test_year']}** |",
        f"| Mô hình đem so | {V1['models']} mô hình học máy | **{count} ứng viên**: boosting, học sâu (MLP, FT-Transformer), "
        "ghép mô hình |",
        "| Giao diện | Streamlit một người dùng | **Web nhiều người dùng**: đợt khám, phân quyền, nhật ký, API |",
    ]
    everyone_model = _baseline(m.get("baselines", []), "Tất cả người trưởng thành", "model")
    everyone_age = _baseline(m.get("baselines", []), "Tất cả người trưởng thành", "age_only")
    if everyone_model and everyone_age:
        lines.append(
            f"| So với chỉ xếp theo tuổi (ROC-AUC) | {vi_number(V1['roc_auc'], 3)} so với {vi_number(V1['age_only_roc_auc'], 3)}"
            f" - **không hơn** | {vi_number(everyone_model['roc_auc'], 3)} so với {vi_number(everyone_age['roc_auc'], 3)}"
            f" - **hơn {_signed(everyone_model['roc_auc'] - everyone_age['roc_auc']).lstrip('+')}** |")
    lines += [
        "",
        "> ROC-AUC của hai bản không so trực tiếp được: bản 1.x chấm trên cả trẻ em (tuổi tự nó đã tách gần hết), bản "
        "2.0 chỉ chấm người trưởng thành ở một năm khác hẳn. Thước đo công bằng là dòng cuối của bảng: mô hình hơn "
        "cách xếp theo tuổi bao nhiêu.",
        "",
    ]
    return lines


def _results(m: dict[str, Any]) -> list[str]:
    at, hi, cal = m["test_at_screening"], m["test_at_high"], m["test_calibration"]
    lines = [
        f"## Kết quả trên năm {m['test_year']}",
        "",
        "| Thước đo | Giá trị | Nghĩa là |",
        "|---|---|---|",
        f"| ROC-AUC | {_ci(m['test']['roc_auc'])} | Chọn ngẫu nhiên một người từng đột quỵ và một người chưa, mô hình "
        f"xếp đúng thứ tự {pct(m['test']['roc_auc']['estimate'], 0)} số lần |",
        f"| AUC-PR | {_ci(m['test']['auc_pr'])} | Gấp {vi_number(m['test']['auc_pr']['estimate'] / m['test_prevalence'], 1)} "
        f"lần mức ngẫu nhiên ({vi_number(m['test_prevalence'], 3)}) |",
        f"| Độ nhạy ở ngưỡng sàng lọc | {pct(at['recall'])} | {_n(at['tp'])}/{_n(at['tp'] + at['fn'])} ca nằm trong diện "
        "được mời |",
        f"| Tỉ lệ danh sách phải mời | {pct(at['flagged_share'])} | Bỏ qua được {pct(1 - at['flagged_share'], 0)} danh sách "
        f"mà chỉ sót {pct(1 - at['recall'], 0)} số ca |",
        f"| Nhóm {BAND_NAMES['high']} | {pct(hi['flagged_share'])} danh sách, {pct(hi['recall'])} số ca | Cứ 100 người trong nhóm "
        f"có khoảng {vi_number(hi['precision'] * 100, 0)} người từng đột quỵ |",
        f"| Hiệu chuẩn | quan sát/dự đoán {vi_number(cal['observed_expected'], 2)}, độ dốc {vi_number(cal['slope'], 2)} | "
        "Điểm số đọc được như một tỉ lệ, không chỉ là thứ hạng |",
        "",
        "| Nhóm | Tỉ lệ danh sách | Tỉ lệ người từng đột quỵ trong nhóm | Chiếm bao nhiêu số ca |",
        "|---|---|---|---|",
    ]
    for band in sorted(m["bands"], key=lambda row: -row["observed_rate"]):
        lines.append(f"| {BAND_NAMES.get(band['band'], band['band'])} | {pct(band['share_of_people'])} | "
                     f"{pct(band['observed_rate'])} | {pct(band['share_of_strokes'])} |")
    lines += ["", _figure("13_gains.png", "Đường tích lũy: mời bao nhiêu phần danh sách thì gặp bao nhiêu phần số ca"), "",
              _figure("10_calibration.png", "Hiệu chuẩn xác suất trên năm kiểm định ngoài"), ""]
    return lines


def _beats_age(m: dict[str, Any]) -> list[str]:
    rows = m.get("baselines") or []
    if not rows:
        return []
    lines = [
        "## Hơn hẳn cách xếp theo tuổi",
        "",
        "Điểm yếu lớn nhất của bản 1.x: mô hình không hơn gì việc xếp danh sách theo tuổi. Bản 2.0 đặt chính phép thử "
        "đó làm thước đo. Mỗi cách xếp được mời đúng bằng số người mà mô hình đưa vào diện sàng lọc, rồi đếm số ca tìm "
        f"được trên năm {m['test_year']}:",
        "",
        "| Nhóm người | Cách xếp | ROC-AUC | Số người được mời | Số ca tìm được |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| {row['population']} | {row['ranking']} | {vi_number(row['roc_auc'], 3)} | {_n(row['invited'])} | "
                     f"{_n(row['found'])}/{_n(row['strokes'])} ({pct(row['recall'])}) |")
    lines.append("")
    for population in _populations(rows):
        model, age = _baseline(rows, population, "model"), _baseline(rows, population, "age_only")
        if model and age:
            lines.append(
                f"- **{population}**: cùng mời {_n(model['invited'])} người, mô hình tìm thêm **{_n(model['found'] - age['found'])} "
                f"ca** ({_n(model['found'])} so với {_n(age['found'])}); ROC-AUC hơn "
                f"{_signed(age['model_minus_roc_auc'])} (KTC 95%: {_signed(age['model_minus_roc_auc_lower'])} đến "
                f"{_signed(age['model_minus_roc_auc_upper'])}).")
    lines += ["", "Ở tuổi lao động - đúng nhóm một doanh nghiệp quan tâm - tuổi gần như không còn phân biệt được ai, và "
              "đó là nơi mô hình tạo ra khác biệt lớn nhất.", ""]
    return lines


def _models(m: dict[str, Any]) -> list[str]:
    sel = m["selection"]
    lines = [
        f"## {len(m['comparison'])} ứng viên, một luật chọn công bố trước",
        "",
        "Mọi ứng viên được chấm bằng kiểm định chéo chia theo vùng đô thị: mỗi lượt chấm trên những vùng mô hình chưa "
        f"từng thấy. Cột {m['test_year']} chỉ để đối chiếu: luật chọn không đọc nó.",
        "",
        f"| Mô hình | Họ | AUC-PR (kiểm định chéo) | ROC-AUC (kiểm định chéo) | AUC-PR ({m['test_year']}) | ROC-AUC ({m['test_year']}) |",
        "|---|---|---|---|---|---|",
    ]
    families = {"linear": "tuyến tính", "tree": "cây (boosting)", "deep": "học sâu", "ensemble": "ghép mô hình"}
    for row in sorted(m["comparison"], key=lambda item: -item["cv_auc_pr_mean"]):
        name = f"**{row['model']}** ✓" if row["key"] == m["model_key"] else row["model"]
        lines.append(f"| {name} | {families.get(row['family'], row['family'])} | {vi_number(row['cv_auc_pr_mean'], 4)} ± "
                     f"{vi_number(row['cv_auc_pr_std'], 4)} | {vi_number(row['cv_roc_auc_mean'], 4)} | "
                     f"{vi_number(row['test_auc_pr'], 4)} | {vi_number(row['test_roc_auc'], 4)} |")
    lines += ["", f"**Mô hình triển khai: {m['model_label']}** - {sel['reason']}.", ""]
    if sel.get("challenger"):
        delta = sel["challenger_delta"]["auc_pr"]
        verdict = ("vượt ngưỡng 0,005 đã ấn định: còn dư địa cho bản sau" if sel["headroom"] else
                   "chưa tới ngưỡng 0,005 đã ấn định, nên không đáng đánh đổi lời giải thích TreeSHAP chính xác của họ cây")
        lines += [f"Đối chứng mạnh nhất ngoài họ cây là {sel['challenger_label']}: chênh {_signed(delta['delta'], 4)} AUC-PR "
                  f"(KTC 95%: {_signed(delta['ci_lower'], 4)} đến {_signed(delta['ci_upper'], 4)}) - {verdict}.", ""]
    if sel.get("refinement"):
        r = sel["refinement"]
        lines += [f"Sau khi chọn, mô hình còn được tinh chỉnh sâu thêm {r['trials']} phép thử Optuna: AUC-PR kiểm định chéo "
                  f"{vi_number(r['before'], 4)} → {vi_number(r['after'], 4)} "
                  f"({'nhận bộ tham số mới' if r['accepted'] else 'không cải thiện nên giữ bộ tham số cũ'}).", ""]
    lines += [_figure("07_model_comparison.png", "So sánh các mô hình bằng kiểm định chéo theo vùng"), ""]
    return lines


def _environment(m: dict[str, Any]) -> list[str]:
    evidence = m.get("environment_evidence")
    if not evidence:
        return []
    gain, ratios, response = evidence["predictive_gain"], evidence["odds_ratios"], evidence["model_response"]
    lines = [
        "## Yếu tố môi trường: thêm vào, đo thật, nói thật",
        "",
        "Mỗi hồ sơ được ghép với không khí của vùng đô thị nơi người đó sống: bụi mịn PM2.5, ozone, NO2, tỉ lệ ngày "
        "không khí xấu và nhiệt độ, lấy trung bình 3 năm trước năm khảo sát từ trạm đo của EPA. Ba câu hỏi, ba câu trả lời:",
        "",
        f"**1. Môi trường có làm mô hình xếp hạng tốt hơn không?** Chưa đo được. Thêm 5 biến môi trường làm AUC-PR năm "
        f"{m['test_year']} đổi {_signed(gain['test_delta_auc_pr'], 4)} (KTC 95%: {_signed(gain['test_delta_auc_pr_lower'], 4)} đến "
        f"{_signed(gain['test_delta_auc_pr_upper'], 4)}), tốt hơn ở {gain['cv_folds_better']}/{gain['cv_folds']} lượt kiểm định "
        "chéo. Số đo ở cấp cả vùng đô thị quá thô để phân biệt hai người sống cùng thành phố.",
        "",
        "**2. Môi trường có liên hệ với đột quỵ không?** Có, ở bụi mịn. Tỉ số chênh sau khi hiệu chỉnh tuổi, giới, "
        "bệnh nền, lối sống, học vấn và chủng tộc (sai số chuẩn theo cụm vùng đô thị):",
        "",
        f"| Yếu tố | Mức tăng xét | Tỉ số chênh 2019-2023 | Lặp lại trên {m['test_year']} | Kết luận |",
        "|---|---|---|---|---|",
    ]
    for item in ratios.values():
        verdict = "**tái lập được**" if item["replicated"] else "khoảng tin cậy chứa 1"
        lines.append(
            f"| {item['label']} | +{vi_number(item['iqr'], 1)} {item['unit']} | {vi_number(item['odds_ratio'], 3)} "
            f"({vi_number(item['ci_lower'], 3)}–{vi_number(item['ci_upper'], 3)}) | "
            f"{vi_number(item['replication_odds_ratio'], 3)} ({vi_number(item['replication_ci_lower'], 3)}–"
            f"{vi_number(item['replication_ci_upper'], 3)}) | {verdict} |")
    constrained = [name for name in ("pm25", "no2", "unhealthy_days") if name in m.get("monotone", [])]
    lines += [
        "",
        "**3. Mô hình có học ngược về ô nhiễm không?** "
        + (f"Không thể: {len(constrained)} biến ô nhiễm bị ràng buộc đơn điệu, nên khi không khí bẩn hơn điểm nguy cơ "
           "không bao giờ giảm. " if constrained else "Mô hình triển khai không ràng buộc hướng của biến môi trường. ")
        + "Đưa cả cộng đồng từ mức sạch (phân vị 10) lên mức bẩn (phân vị 90):",
        "",
        "| Yếu tố | Mức sạch → mức bẩn | Nguy cơ trung bình | Tỉ số |",
        "|---|---|---|---|",
    ]
    for name, item in response.items():
        if name == "joint":
            continue
        lines.append(f"| {item['label']} | {vi_number(item['low'], 1)} → {vi_number(item['high'], 1)} {item['unit']} | "
                     f"{pct(item['risk_low'], 2)} → {pct(item['risk_high'], 2)} | ×{vi_number(item['ratio'], 3)} |")
    if "joint" in response:
        joint = response["joint"]
        lines.append(f"| PM2.5 + NO2 + ngày không khí xấu cùng lúc | phân vị 10 → phân vị 90 | {pct(joint['risk_low'], 2)} → "
                     f"{pct(joint['risk_high'], 2)} | ×{vi_number(joint['ratio'], 3)} |")
    lines += [
        "",
        "Vậy môi trường vào sản phẩm với đúng vai của nó: một yếu tố bối cảnh có bằng chứng dịch tễ, được hiển thị và "
        "mô phỏng cho từng nơi làm việc, chứ không được quảng cáo là thứ làm mô hình chính xác hơn.",
        "",
        _figure("17_environment_odds_ratios.png", "Tỉ số chênh đã hiệu chỉnh của từng yếu tố môi trường"), "",
        _figure("18_environment_response.png", "Mô hình triển khai phản ứng thế nào khi từng yếu tố môi trường thay đổi"), "",
    ]
    return lines


def _explain() -> list[str]:
    return [
        "## Giải thích được từng người",
        "",
        "Điểm số nào cũng đi kèm lý do. Mỗi hồ sơ có phân rã TreeSHAP chính xác (tổng các đóng góp đúng bằng điểm), được "
        "đối chiếu từng yếu tố với khuyến cáo AHA/ASA 2024 trước khi hiển thị, và có mô phỏng \"nếu... thì\" cho những "
        "yếu tố thay đổi được. Biến bối cảnh như ozone hay nhiệt độ không bao giờ bị gọi là nguyên nhân.",
        "",
        _figure("19_shap_importance.png", "Tầm quan trọng toàn cục của 19 yếu tố theo SHAP"), "",
        _figure("21_local_explanation.png", "Giải thích cục bộ cho ba hồ sơ mẫu"), "",
    ]


def _web() -> list[str]:
    shots = [(name, title) for name, title in SCREENS if (SCREENS_DIR / name).exists()]
    lines = [
        "## Web cho doanh nghiệp",
        "",
        "Quy trình năm bước, mỗi bước có tiêu chí công khai: chuẩn bị tệp → tạo đợt khám kèm môi trường nơi làm việc → "
        "xếp ưu tiên theo hai ngưỡng đã chốt trước (một bộ cho người đang đi làm, một bộ cho mọi người trưởng thành, "
        "chọn theo từng đợt) → giải thích từng người → theo dõi mời khám và xuất danh sách. Một "
        "hình duy nhất đi xuyên mọi trang, **thước ngưỡng**: cả danh sách, từng người và từng phép thử \"nếu... thì\" "
        "đều nằm trên cùng một thanh có hai vạch ngưỡng. Có phân quyền, nhật ký truy vết, API, và toàn bộ dữ liệu sức "
        "khỏe ở lại trên máy chủ của doanh nghiệp.",
        "",
        "Bác sĩ có chỗ làm việc riêng, **Phòng khám**: danh sách người chờ theo đúng thứ tự mời, mỗi người một phiếu "
        "khám gói trong một màn hình, chọn kết quả bằng phím 1, 2, 3 rồi bấm một nút để sang người kế tiếp.",
        "",
        "Với một hồ sơ lẻ, bác sĩ **chụp ảnh bệnh án** là đủ. Phần mềm đọc ảnh thành hồ sơ, đặt từng mục cạnh đúng dòng "
        "chữ trong bệnh án để đối chiếu, rồi trả lời thẳng ba câu: **có nguy cơ không, vì đang có gì, hồ sơ còn thiếu "
        "gì**. Mục còn thiếu không chỉ được liệt kê: phần mềm thử từng mục một và nói mục nào đủ sức đổi nhóm của người "
        "này, kèm cách bổ sung. Những điều bệnh án ghi mà mô hình chưa dùng (số đo huyết áp, rung nhĩ, đường huyết...) "
        "được để riêng cho bác sĩ cân nhắc. Bên dưới là bốn biểu đồ: con số từ đâu ra (thác đóng góp cộng dồn đúng bằng "
        "con số), cao hay thấp so với người cùng giới cùng lứa tuổi, cùng hồ sơ ở các tuổi khác, và con số đổi thế nào "
        "nếu khác đi một yếu tố lối sống. Biểu đồ nào cũng kèm một câu nói rõ nó không nói điều gì.",
        "",
    ]
    for name, title in shots:
        lines += [f"**{title}**", "", f"![{title}](docs/anh/{name})", ""]
    return lines


def _rigor(m: dict[str, Any]) -> list[str]:
    lines = [
        "## Kiểm định khắt khe đến đâu",
        "",
        f"- **Năm {m['test_year']} bị khóa.** Không tham gia huấn luyện, tinh chỉnh, chọn mô hình hay chọn ngưỡng; chỉ mở "
        "ra để chấm mô hình đã chốt.",
        f"- **Chia theo vùng, không chia theo người.** Kiểm định chéo nhóm theo {m['n_areas_train']} vùng đô thị, vì biến "
        "môi trường giống nhau trong cả một vùng - chia ngẫu nhiên sẽ rò rỉ.",
        "- **Luật chọn viết trước.** Mô hình triển khai phải thuộc họ cây; trong bậc thang ràng buộc đơn điệu, mức chặt "
        "nhất không kém quá 0,001 AUC-PR được chọn; học sâu và ghép mô hình chỉ làm đối chứng.",
        "- **Khoảng tin cậy ở mọi con số.** Bootstrap cho từng thước đo, kèm khoảng tin cậy lấy mẫu lại theo vùng đô thị "
        "cho các thước đo chính của năm 2025; bootstrap theo cụm vùng cho các phép so sánh tập biến.",
        "- **Phân tích độ nhạy.** Bỏ nhóm biến môi trường, thêm các nhóm biến đã loại (kinh tế - xã hội, thuốc đang dùng, "
        "hệ quả của đột quỵ) để biết mỗi quyết định thiết kế tốn bao nhiêu điểm.",
        "- **Soi theo từng nhóm người.** Độ nhạy và hiệu chuẩn theo giới, nhóm tuổi, chủng tộc trên năm kiểm định ngoài; "
        "theo học vấn và tình trạng việc làm trong [tài liệu huấn luyện](docs/02_huan_luyen_va_kiem_dinh.md).",
        "",
        _figure("15_subgroups.png", "Kết quả theo từng nhóm người trên năm kiểm định ngoài"), "",
    ]
    return lines


def _limits(m: dict[str, Any]) -> list[str]:
    return [
        "## Giới hạn, nói thẳng",
        "",
        "- Điểm số là **xác suất một người thuộc nhóm từng đột quỵ** (tỉ lệ hiện mắc), không phải dự báo đột quỵ trong "
        "10 năm tới. Dùng để xếp thứ tự mời khám, không để chẩn đoán.",
        "- Dữ liệu là người trưởng thành ở Hoa Kỳ tự khai qua điện thoại. Trước khi dùng cho người lao động Việt Nam cần "
        "một đợt kiểm định tại chỗ; số đo môi trường ngoài khoảng dữ liệu huấn luyện được phần mềm cảnh báo.",
        "- Môi trường đo ở cấp vùng đô thị, không phải phơi nhiễm cá nhân.",
        f"- Khảo sát chỉ gặp được người còn sống sau đột quỵ: {_n(m['train_strokes'] + m['test_strokes'])} ca ở đây là "
        "những người sống sót và trả lời được phỏng vấn.",
        *_age_limit(m),
        *_workforce_limit(m),
        "",
    ]


def _table(name: str):
    """Bảng phân tích bổ sung trong ``reports/tables`` (None nếu chưa tính)."""
    import pandas as pd

    path = config.TABLES_DIR / name
    return pd.read_csv(path) if path.exists() else None


def _workforce_limit(m: dict[str, Any]) -> list[str]:
    """Giới hạn với người đang đi làm và độ lệch hiệu chuẩn theo chủng tộc, đọc từ các bảng năm 2025."""
    lines = []
    jobs, versus = _table("test_2025_by_employment.csv"), _table("test_2025_employed_vs_age.csv")
    if jobs is not None:
        rows = jobs.set_index("group")
        if "Đang đi làm (1-2)" in rows.index:
            row = rows.loc["Đang đi làm (1-2)"]
            line = (f"- Con số {pct(rows.iloc[0]['recall'], 0)} là trên mọi người trưởng thành, phần lớn ca đột quỵ nằm ở "
                    f"người đã nghỉ hưu hoặc không thể làm việc. Với người đang đi làm, cùng ngưỡng chỉ đưa "
                    f"{pct(row['recall'], 0)} số ca vào diện mời khám (mời {pct(row['invite_share'], 0)} danh sách), và "
                    f"điểm số cao hơn tỉ lệ thật khoảng {vi_number(1 / row['observed_expected'], 1)} lần.")
            if versus is not None and len(versus) > 1:
                young = versus.iloc[1]
                line += (f" Thứ tự mời vẫn có giá trị: ở người đi làm 18-64 tuổi, cùng số người mời, mô hình tìm "
                         f"{_n(young['found_model'])} ca so với {_n(young['found_age_only'])} ca của cách xếp theo tuổi.")
            employed = (m.get("threshold_sets") or {}).get("employed")
            if employed:
                mine = employed["test"]
                line += (f" Vì thế mỗi đợt khám chọn được bộ ngưỡng riêng cho người đang đi làm (mặc định cho đợt mới, "
                         f"mời từ {pct(employed['screening'])}): trên người đang đi làm năm {m['test_year']} bộ này tìm "
                         f"{pct(mine['recall'], 0)} số ca, đổi lại phải mời {pct(mine['invite_share'], 0)} danh sách và "
                         f"cứ khoảng {_n(round(1 / mine['precision']))} người được mời mới có 1 người từng đột quỵ.")
            lines.append(line)
    races = _table("test_2025_by_race.csv")
    if races is not None:
        high = races[races["observed_expected"] > 1.2].sort_values("observed_expected", ascending=False)
        if len(high):
            def short(name: str) -> str:            # "Da đen, không gốc Hispanic" -> "da đen" (giữ hoa tên riêng)
                head = name.split(",")[0]
                return head[0].lower() + head[1:]

            named = ", ".join(f"{short(row.group)} ({vi_number(row.observed_expected, 2)})"
                              for row in high.head(3).itertuples())
            lines.append(f"- Điểm số thấp hơn tỉ lệ thật ở một số nhóm chủng tộc (quan sát / kỳ vọng: {named}): "
                         "thứ tự xếp trong từng nhóm vẫn tốt, nhưng con số tuyệt đối của các nhóm này bị đánh giá thấp.")
    return lines


def _age_limit(m: dict[str, Any]) -> list[str]:
    """Giới hạn về hướng tuổi, lấy từ phép soi trong metadata (không có phép soi thì không viết gì)."""
    audit = m.get("age_audit") or {}
    if not audit.get("fell"):
        return []
    rung = next((step for step in m["selection"].get("ladder", []) if step["key"] == "lightgbm_age_env_monotone"), None)
    tried = (f" Bản ép điểm số tăng theo tuổi đã được thử và bị luật chọn loại vì kém {vi_number(rung['gap'], 4)} AUC-PR."
             if rung and not rung["within"] else "")
    return [
        f"- Ở hồ sơ có nhiều bệnh nền nặng, điểm số có thể không tăng theo tuổi: giữ nguyên hồ sơ và thêm {audit['step']} "
        f"tuổi thì {pct(audit['fell_share'])} hồ sơ năm {m['test_year']} có điểm giảm, nhưng chỉ {_n(audit['band_down'])} "
        f"trên {_n(audit['n'])} hồ sơ đổi nhóm.{tried}"]


def _sources() -> list[str]:
    return [
        "## Nguồn",
        "",
        "- CDC - SMART: BRFSS City and County Data, 2019, 2021, 2023, 2025.",
        "- US EPA - AirData (Air Quality System), 2016-2024.",
        "- Bushnell và cs. (2024). *Guideline for the Primary Prevention of Stroke*. Stroke 55:e344–e424.",
        "- Rajagopalan và cs. (2020). *Personal-Level Protective Actions Against Particulate Matter Air Pollution "
        "Exposure*. Circulation 142(23).",
        "- Yuan và cs. (2019). *Long-term exposure to PM2.5 and stroke: a systematic review and meta-analysis of cohort "
        "studies*. Environmental Research.",
        "- Ke và cs. (2017) LightGBM · Gorishniy và cs. (2021) FT-Transformer · Lundberg, Lee (2017) SHAP.",
        "",
        "Báo cáo chi tiết từng giai đoạn nằm trong [`reports/`](reports): khám phá dữ liệu, xử lý mất cân bằng, "
        "[model card](reports/model_card.md), [phân tích độ nhạy](reports/sensitivity_report.md), giải thích mô hình. "
        "Tài liệu kỹ thuật nằm trong [`docs/`](docs): [dữ liệu và đặc trưng](docs/01_du_lieu_va_dac_trung.md), "
        "[huấn luyện và kiểm định](docs/02_huan_luyen_va_kiem_dinh.md), [web và quy trình](docs/03_web_va_quy_trinh.md), "
        "[tài liệu tham khảo](docs/04_tai_lieu_tham_khao.md).",
        "",
    ]


def build(metadata: dict[str, Any], tests: int | None = None) -> str:
    parts = [_hero(metadata, tests), _pitch(metadata), _then_and_now(metadata), _results(metadata), _beats_age(metadata),
             _models(metadata), _environment(metadata), _explain(), _web(), _rigor(metadata), _limits(metadata), _sources()]
    return "\n".join(line for part in parts for line in part).rstrip() + "\n"


def run(tests: int | None = None, engine_path: Path | str | None = None) -> Path:
    engine = PredictionEngine.load(engine_path or config.ENGINE_PATH)
    README_PATH.write_text(build(engine.metadata, tests), encoding="utf-8")
    return README_PATH


if __name__ == "__main__":
    count = int(sys.argv[sys.argv.index("--tests") + 1]) if "--tests" in sys.argv else None
    print(f"Đã ghi {run(count)}")
