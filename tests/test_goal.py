"""Mục tiêu của dự án: đường sức khám đếm đúng, bằng chứng chỉ dùng với đúng mô hình, và mọi nơi kể cùng một con số."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from stroke_advisor import cli, config, data, goal, verify
from stroke_advisor.prediction_engine import PredictionEngine

from conftest import SAMPLE_PATH

GOAL_JS = Path(goal.__file__).parent / "web" / "static" / "goal.js"


@pytest.fixture(scope="session")
def sample_splits():
    return data.load_splits(SAMPLE_PATH)


@pytest.fixture(scope="session")
def evidence(engine_with_sets, sample_splits):
    """Bằng chứng dựng thật trên mẫu nhỏ: đủ mọi phần, chỉ ít lần rút lại."""
    dev, test = sample_splits
    return goal.build(engine_with_sets, dev, test, engine_with_sets.predict_proba_frame(dev.X), rounds=20,
                      log=lambda message: None)


# --- Đường sức khám --------------------------------------------------------------------------
def test_capacity_curve_counts_cases_from_the_top_of_the_list():
    y = np.zeros(200, dtype=int)
    y[[0, 1, 50, 199]] = 1
    score = np.arange(200, 0, -1)                       # người thứ 0 được mời trước, người thứ 199 cuối cùng
    curve = goal.capacity_curve(y, score)
    assert (curve[0], curve[24], curve[25], curve[98], curve[99]) == (2, 2, 3, 3, 4)
    assert len(curve) == 100 and (np.diff(curve) >= 0).all()
    assert goal.invited_count(0.001, 50) == 1 and goal.invited_count(1.0, 50) == 50     # không bao giờ mời 0 người


def test_every_ranking_gets_the_same_number_of_slots():
    rng = np.random.default_rng(0)
    y = (rng.random(4000) < 0.05).astype(int)
    scores = {goal.MODEL: y + rng.random(4000) * 0.5, goal.RISK_COUNT: rng.random(4000), goal.AGE_ONLY: -y.astype(float)}
    groups = rng.integers(0, 20, 4000)
    (point,) = goal.capacity_points(y, scores, groups, (0.10,), rounds=60)
    assert point["invited"] == 400
    assert point[goal.MODEL]["recall"] == 1.0 and point[goal.AGE_ONLY]["found"] == 0       # xếp đúng hết, xếp ngược hết
    assert point[goal.RISK_COUNT]["recall"] == pytest.approx(0.10, abs=0.06)                # xếp ngẫu nhiên
    low, high = point[goal.RISK_COUNT]["ci"]
    assert low <= point[goal.RISK_COUNT]["recall"] <= high
    assert point[goal.AGE_ONLY]["gain"] == 1.0 and "gain" not in point[goal.MODEL]


def test_younger_block_counts_the_same_invitations(evidence, sample_splits, engine_with_sets):
    """Phần "dưới 60 tuổi" đếm trên đúng những người được mời chung, không phải mời riêng trong nhóm trẻ."""
    _, test = sample_splits
    working = goal.employed_mask(test)
    y, age = test.y.to_numpy()[working], test.X["age"].to_numpy()[working]
    proba = engine_with_sets.predict_proba_frame(test.X)[working]
    point = goal.younger_point(evidence, 0.10)
    top = np.argsort(-proba, kind="stable")[:point["invited"]]
    assert point[goal.MODEL]["found"] == int(y[top][age[top] < goal.YOUNGER].sum())
    assert point["invited"] == goal.point(evidence, 0.10)["invited"]
    assert goal.point(evidence, 0.10)[goal.MODEL]["found"] == int(y[top].sum())


def test_expected_reach_interpolates_between_whole_percents(evidence):
    block = evidence["populations"][goal.EMPLOYED]
    curve = block["curve"][goal.MODEL]
    assert goal.expected(evidence, goal.EMPLOYED, 0.0)[goal.MODEL] == 0.0
    assert goal.expected(evidence, goal.EMPLOYED, 1.0)[goal.MODEL] == 1.0
    assert goal.expected(evidence, goal.EMPLOYED, 0.10)[goal.MODEL] == pytest.approx(curve[9] / block["strokes"])
    assert goal.expected(evidence, goal.EMPLOYED, 0.105)[goal.MODEL] == pytest.approx(
        (curve[9] + curve[10]) / 2 / block["strokes"])
    assert goal.expected(evidence, "khong-co", 0.10) == goal.expected(evidence, goal.EVERYONE, 0.10)


@pytest.mark.parametrize("found, words", [
    ((0.33, 0.25, 0.17), "đáng dùng"),                  # hơn 8 điểm
    ((0.03, 0.02, 0.01), "đáng dùng"),                  # hơn 1 điểm nhưng gấp rưỡi: mời rất ít thì điểm luôn nhỏ
    ((0.73, 0.70, 0.58), "còn hơn"),
    ((0.79, 0.78, 0.67), "một bảng tính cũng gần đủ"),
    ((0.98, 0.97, 0.96), "xếp cách nào cũng gần như nhau"),
])
def test_verdict_says_when_a_spreadsheet_is_enough(found, words):
    assert words in goal.verdict(dict(zip(goal.RANKING_LABELS, found)))
    assert goal.verdict(dict.fromkeys(goal.RANKING_LABELS, 0.0)) == ""


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node.js để chạy phần JavaScript")
def test_browser_code_reads_the_curve_exactly_like_python(evidence):
    shares = [0.0, 0.004, 0.01, 0.05, 0.123, 0.2, 0.3, 0.37, 0.4, 0.555, 0.7, 0.9, 1.0]
    block = evidence["populations"][goal.EMPLOYED]
    curves = {key: [found / block["strokes"] for found in block["curve"][key]] for key in goal.RANKING_LABELS}
    script = ("const g = require(process.argv[1]).StrokeGoal; const d = JSON.parse(process.argv[2]);"
              "console.log(JSON.stringify(d.shares.map(s => { const f = {};"
              "for (const k in d.curves) f[k] = g.reach(d.curves[k], s); return [f, g.verdict(d.rules, f)]; })));")
    payload = json.dumps({"shares": shares, "curves": curves, "rules": goal.VERDICTS})
    output = subprocess.run(["node", "-e", script, str(GOAL_JS), payload], capture_output=True, text=True, check=True,
                            encoding="utf-8").stdout
    for share, (found, text) in zip(shares, json.loads(output)):
        expected = goal.expected(evidence, goal.EMPLOYED, share)
        assert found == pytest.approx(expected) and text == goal.verdict(expected), share


# --- Bằng chứng đi với đúng một mô hình -------------------------------------------------------------
def test_evidence_is_ignored_when_it_was_measured_on_another_model(engine_with_sets, evidence, tmp_path):
    path = goal.save(evidence, tmp_path / "bang_chung.json")
    assert goal.load(engine_with_sets, path) == json.loads(json.dumps(evidence))
    assert goal.load(engine_with_sets, tmp_path / "khong_co.json") is None

    retrained = {**evidence, "model": {**evidence["model"], "screening": evidence["model"]["screening"] * 1.01}}
    assert goal.load(engine_with_sets, goal.save(retrained, tmp_path / "khac.json")) is None
    assert goal.load(engine_with_sets, goal.save({**evidence, "schema": 0}, tmp_path / "cu.json")) is None
    (tmp_path / "hong.json").write_text("{", encoding="utf-8")
    assert goal.load(engine_with_sets, tmp_path / "hong.json") is None


def test_criteria_follow_the_measurements(evidence):
    items = {item.key: item for item in goal.criteria(evidence)}
    assert list(items) == ["beats_age", "beats_count", "recall_target", "additive", "guideline", "vietnam", "future"]
    assert items["additive"].verdict == goal.MET and items["guideline"].verdict == goal.MET
    assert items["vietnam"].verdict == items["future"].verdict == goal.OPEN          # chưa có dữ liệu thì không tự nhận là đạt

    changed = json.loads(json.dumps(evidence))
    changed["at_screening"][goal.EMPLOYED][goal.MODEL]["recall"] = 0.75
    changed["explanations"]["reasons_against"] = 2
    for point in changed["populations"][goal.EMPLOYED]["points"]:
        point[goal.AGE_ONLY]["gain_ci"] = [0.02, 0.05]
        point[goal.RISK_COUNT]["gain_ci"] = [0.02, 0.05]
    verdicts = {item.key: item.verdict for item in goal.criteria(changed)}
    assert verdicts["beats_age"] == verdicts["beats_count"] == goal.MET
    assert verdicts["recall_target"] == verdicts["guideline"] == goal.MISSED
    goal.point(changed, 0.20)[goal.RISK_COUNT]["gain_ci"] = [-0.01, 0.03]     # một mức không chắc hơn là không đạt
    assert {item.key: item.verdict for item in goal.criteria(changed)}["beats_count"] == goal.MISSED


# --- README, báo cáo và lệnh kiểm chứng ----------------------------------------------------------------
def test_readme_blocks_are_rebuilt_in_place(evidence):
    first, *others = goal.README_BLOCKS
    text = (f"Đầu\n<!-- {first}:bat-dau -->\nsố cũ\n<!-- {first}:ket-thuc -->\nGiữa\n"
            + "\n".join(f"<!-- {name}:bat-dau --><!-- {name}:ket-thuc -->" for name in others) + "\nCuối\n")
    built = goal.sync_markdown(text, evidence)
    assert all(build(evidence) in built for build in goal.README_BLOCKS.values())
    assert built.startswith("Đầu\n") and "\nGiữa\n" in built and built.endswith("\nCuối\n") and "số cũ" not in built
    assert goal.sync_markdown(built, evidence) == built
    assert goal.missing_blocks(built) == [] and goal.missing_blocks("trống") == list(goal.README_BLOCKS)


def test_scorecard_is_short_and_puts_what_is_met_first(evidence):
    items = goal.criteria(evidence)
    title, _, _, _, *rows = goal.scorecard_markdown(evidence).splitlines()
    assert title.startswith(f"## Đạt {sum(item.verdict == goal.MET for item in items)} trên {len(items)} ") and len(rows) == len(items)
    labels = [row.split("**")[1] for row in rows]
    assert labels == sorted(labels, key=list(goal.VERDICT_LABELS.values()).index)
    assert all(item.short and item.glance and len(f"{item.short} {item.glance}".split()) <= 14 for item in items)


def test_one_place_may_add_what_it_measured_but_never_the_verdict(evidence):
    """Nơi đang dùng tự đo được gì thì ô "Đúng với người Việt Nam" nói thêm, nhưng một nơi chưa đủ để đổi kết luận cho cả nước."""
    from stroke_advisor import demo_page

    before, after = (next(item for item in goal.criteria(evidence, here) if item.key == "vietnam") for here in ("", "ở đây hơn xếp theo tuổi"))
    assert (before.glance, after.glance) == ("chưa có dữ liệu", "ở đây hơn xếp theo tuổi") and before.verdict == after.verdict == goal.OPEN
    assert "ở đây hơn xếp theo tuổi" in demo_page.scorecard(evidence, "ở đây hơn xếp theo tuổi")


def test_readme_says_one_thing_in_each_section():
    """Ngoài phần gập lại, mỗi mục của README chỉ có một câu chốt làm tiêu đề, một hình hoặc một bảng nhỏ, và vài chữ."""
    text = (config.PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    shown = [part for row in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)|<(?:img src|source [^>]*srcset)=\"([^\"]+)\"", text) for part in row if part and "://" not in part]
    assert len(shown) >= 12 and all((config.PROJECT_ROOT / name).is_file() for name in shown), shown
    assert text.count("<picture>") == text.count("prefers-reduced-motion: reduce")              # hình động thì luôn kèm hình đứng yên cho người đã tắt chuyển động
    text = re.sub(r"<details>.*?</details>|<!--.*?-->|```.*?```|<picture>.*?</picture>", "", text, flags=re.S)
    text = re.sub(r"\[?!\[[^\]]*\]\([^)]*\)(\]\([^)]*\))?|\]\([^)]*\)", "", text)              # hình, và địa chỉ của liên kết
    first, *sections = re.split(r"^## ", text, flags=re.M)
    assert len(first.split()) <= 110 and len(sections) >= 8
    for section in sections:
        title, _, body = section.partition("\n")
        prose = [line for line in body.splitlines() if not line.startswith(("|", "---"))]
        words = " ".join(prose).split()
        assert len(title.split()) <= 11 and len(words) <= 40, (title, len(words))


def test_every_link_inside_the_readme_lands_on_a_heading():
    """Bảng ở đầu README là mục lục. Đổi tên một mục mà quên đổi trong bảng thì bấm vào không đi đâu cả."""
    for name in ("README.md", "README.en.md"):
        text = re.sub(r"```.*?```", "", (config.PROJECT_ROOT / name).read_text(encoding="utf-8"), flags=re.S)
        slugs = {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in re.findall(r"^#+ (.+)$", text, flags=re.M)}
        assert set(re.findall(r"\]\(#([^)]+)\)", text)) <= slugs, name
    guide = (config.PROJECT_ROOT / "README.md").read_text(encoding="utf-8").split("\n## ")[1]
    assert guide.count("](#") == 4 and guide.startswith("Mời đúng người")


def test_english_page_says_the_same_and_stays_short(evidence, tmp_path):
    """README.en.md: cùng con số và cùng hình với bản tiếng Việt, mỗi mục một câu chốt, không có dòng nào gõ tay con số kết quả."""
    text = goal.ENGLISH_PATH.read_text(encoding="utf-8")
    assert goal.missing_blocks(text, goal.ENGLISH_BLOCKS) == [] and "README.en.md" in goal.README_PATH.read_text(encoding="utf-8")
    numbers = lambda sentence: re.findall(r"\d+", sentence)  # noqa: E731
    assert numbers(goal.in_short_english(evidence)) == numbers(goal.in_short(evidence)) and set(goal.ENGLISH_LABELS) == set(goal.RANKING_LABELS)
    assert "suất" not in text and goal.sync_markdown(text, evidence, goal.ENGLISH_BLOCKS).count(goal.in_short_english(evidence)) == 1
    shown = [part for row in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)|(?:src|srcset)=\"([^\"]+)\"", text) for part in row if part]
    assert len(shown) >= 4 and all((config.PROJECT_ROOT / name).is_file() for name in shown), shown
    figure = goal.draw_hundred_english(evidence, tmp_path / "hundred.svg").read_text(encoding="utf-8")
    counts = [round(goal.point(evidence, 0.05)[key]["recall"] * 100) for key in goal.ENGLISH_LABELS]
    assert re.findall(r'font-size="126"[^>]*>(\d+)<', figure) == [str(count) for count in counts]
    drawn = [round(float(wide) / 19.4) for wide in re.findall(r'<rect width="([\d.]+)" height="37" fill="url\(#(?:hot|soft)\)"', figure)]
    assert [sum(drawn[k:k + 2]) for k in (0, 2, 4)] == counts and figure.count("url(#empty)") == 6              # mỗi cách hai hàng người, tô đúng số tìm ra
    prose = re.sub(r"<!--.*?-->|```.*?```|<picture>.*?</picture>|\[?!\[[^\]]*\]\([^)]*\)(\]\([^)]*\))?|\]\([^)]*\)", "", text, flags=re.S)
    first, *sections = re.split(r"^## ", prose, flags=re.M)
    assert len(first.split()) <= 80 and 4 <= len(sections) <= 6
    for section in sections:
        title, _, body = section.partition("\n")
        words = " ".join(line for line in body.splitlines() if not line.startswith(("|", "---"))).split()
        assert len(title.split()) <= 9 and len(words) <= 45, (title, len(words))


def test_every_place_names_the_same_version():
    """Bản mới mà quên đổi một chỗ thì người đọc không biết mình đang xem bản nào."""
    from stroke_advisor import __version__

    root = Path(goal.__file__).parents[2]
    assert f'version = "{__version__}"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert f"Phiên bản {__version__.rsplit('.', 1)[0]} ·" in (root / "README.md").read_text(encoding="utf-8")
    assert f"Version {__version__.rsplit('.', 1)[0]}" in goal.ENGLISH_PATH.read_text(encoding="utf-8")


def test_report_and_table_are_written_from_the_evidence(evidence, tmp_path):
    report = goal.write_report(evidence, tmp_path / "bao_cao.md").read_text(encoding="utf-8")
    assert goal.QUESTION in report and goal.headline(evidence) in report and goal.boundary(evidence) in report
    assert goal.where_it_helps(evidence) in report and "Chưa đo" in report
    import pandas as pd

    table = pd.read_csv(goal.write_table(evidence, tmp_path / "bang.csv"))
    assert len(table) == 6 * len(goal.SHARES) and set(table["period"]) == {"2025", "2019-2023 ngoài fold"}
    row = table[(table["cases_among"] == goal.EMPLOYED) & (table["share"] == 0.05) & (table["period"] == "2025")].iloc[0]
    assert row["model_found"] == goal.point(evidence, 0.05)[goal.MODEL]["found"]


def test_picture_of_a_hundred_people_colours_what_each_ranking_finds(evidence, tmp_path, monkeypatch):
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_hex

    drawn = {}
    monkeypatch.setattr(plt, "close", lambda fig: drawn.setdefault("fig", fig))
    path = goal.plot_hundred(evidence, tmp_path / "tram_nguoi.png")
    monkeypatch.undo()
    assert path.stat().st_size > 10_000
    axis, five = drawn["fig"].axes[0], goal.point(evidence, 0.05)
    for group, key in zip(axis.collections, goal.RANKING_LABELS, strict=True):
        found = round(five[key]["recall"] * 100)
        colours = [to_hex(colour) for colour in group.get_facecolors()]
        assert len(colours) == 200 and colours.count(colours[0]) == 2 * (found or 100), key      # mỗi người gồm đầu và thân
        assert str(found) in [text.get_text() for text in axis.texts]
    plt.close(drawn["fig"])


def test_verify_counts_a_mismatch_as_a_failure(evidence, tmp_path):
    lines: list[str] = []
    report = verify.Report(lines.append)
    report.same_count("Số người", 10, 10)
    report.same_count("Số ca", 9, 10)
    report.close("AUC-PR", 0.16, 0.17, 0.001)
    assert report.done == 3 and len(report.failed) == 2
    assert "[KHỚP] Số người: 10" in lines[0] and "[LỆCH] Số ca: 9, đã công bố 10" in lines[1]

    readme = tmp_path / "README.md"
    readme.write_text("<!-- suat-kham:bat-dau -->\nsố gõ tay\n<!-- suat-kham:ket-thuc -->\n", encoding="utf-8")
    report = verify.Report(lines.append)
    verify._documents(report, evidence, readme)
    assert len(report.failed) == 2                    # thiếu các khối khác, và bảng suất khám lệch với bằng chứng


PACKAGED = config.ENGINE_PATH.is_file() and config.DATASET_PATH.is_file() and config.GOAL_EVIDENCE_PATH.is_file()


@pytest.mark.skipif(not PACKAGED, reason="cần mô hình và bộ dữ liệu đi kèm repo")
def test_published_numbers_can_be_recomputed(capsys):
    """Mô hình, dữ liệu, bằng chứng và README đi kèm repo khớp với nhau (chính là lệnh ``stroke-advisor verify``)."""
    assert cli.main(["verify"]) == 0, capsys.readouterr().out
    assert "LỆCH" not in capsys.readouterr().out
    assert cli.main(["goal", "--slots", "20", "--people", "400"]) == 0
    printed = capsys.readouterr().out
    assert goal.QUESTION in printed and "[Chưa đạt]" in printed and "Mời 20 trong 400 người" in printed
    assert cli.main(["goal", "--slots", "20"]) == 2


@pytest.mark.skipif(not PACKAGED, reason="cần mô hình và bộ dữ liệu đi kèm repo")
def test_packaged_evidence_belongs_to_the_packaged_model():
    engine = PredictionEngine.load()
    evidence = goal.load(engine)
    assert evidence is not None, "models/goal_evidence.json không khớp mô hình: chạy python scripts/07_goal.py"
    assert goal.load(engine.for_population(goal.EMPLOYED)) is None        # phải đọc bằng engine gốc, không phải bản theo quần thể
    working = evidence["at_screening"][goal.EMPLOYED]
    assert working["threshold"] == engine.for_population(goal.EMPLOYED).thresholds["screening"]
