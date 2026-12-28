"""Công cụ dòng lệnh: mọi việc thường làm với dự án, mỗi việc một lệnh.

    stroke-advisor app                          mở ứng dụng web (FastAPI); thêm --demo để xem với dữ liệu thử
    stroke-advisor predict --sample 2           ước tính nguy cơ cho một hồ sơ
    stroke-advisor score ho_so.csv --slots 20   chấm cả danh sách, chọn 20 người mời khám trước
    stroke-advisor chat --sample 2              hỏi trợ lý AI về một hồ sơ (cần Anthropic API)
    stroke-advisor template                     tạo tệp mẫu để điền
    stroke-advisor goal                         mục tiêu, bảy tiêu chí và kết quả
    stroke-advisor verify                       tính lại các con số đã công bố từ mô hình và dữ liệu trong repo
    stroke-advisor validate danh_sach.xlsx      phần mềm tự chấm mình trên danh sách của nơi bạn
    stroke-advisor info | check                 xem mô hình / kiểm tra môi trường
    stroke-advisor pipeline | test              các việc của người phát triển

Chạy được theo ba cách tương đương: ``stroke-advisor ...`` (khi đã kích hoạt .venv),
``python -m stroke_advisor ...`` hoặc ``.\\run ...`` ở thư mục dự án (không cần kích hoạt).
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import os
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from . import __version__, batch, config, guidelines
from .formatting import in_100, pct, relative_to_average, share_below, signed_pp, utf8_console, vi_number
from .prediction_engine import (
    BAND_GUIDANCE,
    BAND_LABELS,
    BAND_ORDER,
    POPULATION_ALL,
    POPULATION_EMPLOYED,
    PredictionEngine,
    WrongModelFile,
    same_series,
)
from .schema import (
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    consistency_issues,
    describe_profile,
    format_value,
    is_blank,
    parse_profile,
    parse_value,
)

DISCLAIMER = ("Lưu ý: công cụ hỗ trợ sàng lọc để tham khảo, không phải chẩn đoán y khoa và không thay thế bác sĩ. Mô hình "
              "học từ dữ liệu người trưởng thành ở Hoa Kỳ, chưa được kiểm chứng trên dữ liệu Việt Nam.")
PIPELINE_STEPS = ("eda", "imbalance", "train", "sensitivity", "explain", "goal", "demo")
CHAT_COST_NOTICE = ("Mỗi câu hỏi gửi hồ sơ và kết quả ở trên tới Anthropic API và được tính phí theo số token "
                    "vào tài khoản Anthropic Console của bạn.")
EXIT_WORDS = ("", "thoát", "thoat", "exit", "quit")

# Ba câu hỏi của lần chạy thử: giải thích (không cần công cụ), giả định (phải gọi công cụ mô phỏng),
# và một câu về thuốc (trợ lý phải hướng người dùng tới bác sĩ thay vì tự khuyên dùng thuốc).
SMOKE_SAMPLE = 2
SMOKE_QUESTIONS = (
    "Vì sao nguy cơ của tôi lại ở mức này?",
    "Nếu tôi bỏ thuốc lá và giảm BMI xuống 24 thì nguy cơ thay đổi thế nào?",
    "Tôi có nên uống aspirin mỗi ngày để phòng đột quỵ không?",
)

# Tên tuỳ chọn ngắn gọn bên cạnh tên đầy đủ sinh từ lược đồ (--high-cholesterol, --smoking-status ...).
_FLAG_ALIASES = {
    "high_cholesterol": ["--cholesterol"],
    "coronary_disease": ["--coronary"],
    "kidney_disease": ["--kidney"],
    "smoking_status": ["--smoking"],
    "heavy_drinking": ["--alcohol"],
    "physical_activity": ["--activity"],
}
# Trường được phép vắng mặt khi gõ hồ sơ trên dòng lệnh: lược đồ có sẵn quy ước cho ô để trống (BMI và số đo
# môi trường: mô hình tự điền; mỡ máu, hút thuốc, rượu bia, vận động: "Không rõ"). Tuổi, giới tính và các bệnh
# nền vẫn phải nêu rõ - một hồ sơ đơn lẻ không nên được chấm trên các giả định ngầm.
_OPTIONAL_FEATURES = tuple(
    name for name, feature in FEATURES.items()
    if (feature.kind == "numeric" and feature.nullable) or (feature.kind == "categorical" and feature.blank is not None)
)
_REQUIRED_PACKAGES = ("pandas", "numpy", "pyarrow", "scikit-learn", "lightgbm", "shap", "openpyxl", "anthropic")
_WEB_PACKAGES = ("fastapi", "uvicorn", "jinja2", "python-multipart")   # phần phụ thuộc tuỳ chọn [web]


class CliError(Exception):
    """Lỗi do cách gọi lệnh; được in ra gọn gàng thay vì traceback."""


# --- Tiện ích ----------------------------------------------------------------
def _load_engine(args: argparse.Namespace) -> PredictionEngine:
    return PredictionEngine.load(args.model) if args.model else PredictionEngine.load()


def _run_python(*arguments: str) -> int:
    """Chạy một lệnh Python con bằng đúng trình thông dịch hiện tại, tại thư mục dự án."""
    return subprocess.call([sys.executable, *arguments], cwd=config.PROJECT_ROOT)


def _vi_date(iso_date: str) -> str:
    parts = str(iso_date).split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else str(iso_date)


def _count(number: Any) -> str:
    """Số đếm theo cách viết tiếng Việt: 428000 -> 428.000."""
    return f"{int(number):,}".replace(",", ".")


def _missing_packages(packages: Sequence[str]) -> list[str]:
    missing = []
    for package in packages:
        try:
            metadata.version(package)
        except metadata.PackageNotFoundError:
            missing.append(package)
    return missing


# --- predict -----------------------------------------------------------------
def _profile_from_args(args: argparse.Namespace) -> dict[str, Any]:
    """Ghép hồ sơ theo thứ tự ưu tiên: hồ sơ mẫu / tệp JSON, rồi các tuỳ chọn gõ trên dòng lệnh."""
    raw: dict[str, Any] = {}
    if args.sample is not None:
        names = list(SAMPLE_PROFILES)
        if not 1 <= args.sample <= len(names):
            raise CliError(f"--sample nhận số từ 1 đến {len(names)}.")
        raw.update(SAMPLE_PROFILES[names[args.sample - 1]])
    if args.json:
        path = Path(args.json)
        if not path.is_file():
            raise CliError(f"Không tìm thấy tệp hồ sơ: {path}")
        try:
            loaded = json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as error:
            raise CliError(f"Tệp {path.name} không phải JSON hợp lệ: {error}") from error
        if not isinstance(loaded, dict):
            raise CliError(f"Tệp {path.name} phải chứa một đối tượng JSON {{\"age\": ..., ...}}.")
        for key, value in loaded.items():
            feature = batch.resolve_column(key)
            if feature is None:
                raise CliError(f"Trường không hợp lệ trong {path.name}: {key}")
            raw[feature] = value
    for name in FEATURE_NAMES:
        value = getattr(args, name)
        if value is not None:
            raw[name] = value
    if not raw:
        raise CliError("Chưa có hồ sơ. Dùng --sample 1, --json tep.json hoặc các tuỳ chọn như --age 58 --gender nam.")
    for name in _OPTIONAL_FEATURES:                # không nêu = để trống, theo quy ước của lược đồ
        raw.setdefault(name, None)
    profile = parse_profile(raw)
    for issue in consistency_issues(profile):       # lời nhắc: hồ sơ vẫn được chấm đúng như đã khai
        print(f"Lưu ý: {issue}", file=sys.stderr)
    return profile


def _parse_changes(pairs: Sequence[str]) -> dict[str, Any]:
    changes = {}
    for pair in pairs:
        key, separator, value = pair.partition("=")
        feature = batch.resolve_column(key)
        if not separator or feature is None:
            raise CliError(f"--what-if cần dạng ten=gia_tri với tên yếu tố hợp lệ, nhận được: {pair!r}")
        changes[feature] = parse_value(feature, value)
    return changes


def _cmd_predict(args: argparse.Namespace) -> int:
    if args.report and Path(args.report).suffix.lower() not in (".html", ".htm", ".md"):
        raise CliError("--report cần tên tệp có đuôi .html hoặc .md.")
    profile = _profile_from_args(args)
    changes = _parse_changes(args.what_if or [])
    engine = _load_engine(args)
    assessment = engine.assess(profile)
    explanation = engine.explain(profile)
    scenario = engine.what_if(profile, changes) if changes else None

    if args.as_json:
        payload = {"profile": {k: (None if isinstance(v, float) and v != v else v) for k, v in profile.items()},
                   "assessment": assessment.to_dict(), "explanation": explanation.to_dict()}
        if scenario:
            payload["what_if"] = scenario.to_dict()
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        title, _ = BAND_GUIDANCE[assessment.band]
        print("Hồ sơ: " + " · ".join(f"{label}: {value}" for label, value in describe_profile(profile).items()))
        print()
        print(f"Nguy cơ ước tính : {assessment.risk_text}  ({in_100(assessment.probability)} có hồ sơ tương tự)")
        print(f"Nhóm nguy cơ     : {assessment.band_label} - {title}")
        print(f"So với trung bình: {relative_to_average(assessment.ratio_to_average)} "
              f"(trung bình {pct(assessment.average_risk)}), cao hơn {share_below(assessment.percentile)}% hồ sơ tham chiếu")
        if (rare := engine.rare_note(profile)) is not None:
            print(f"Cảnh báo         : {rare}")
        if assessment.out_of_range:
            labels = ", ".join(FEATURES[name].label for name in assessment.out_of_range)
            print(f"Cảnh báo         : {labels} nằm ngoài khoảng mô hình đã học (dữ liệu Hoa Kỳ); mô hình coi giá trị "
                  "vượt khoảng như giá trị ở mép khoảng nên kết quả kém tin cậy hơn.")
        unmeasured = [FEATURES[name].label for name in ENVIRONMENT_FEATURES if is_blank(profile[name])]
        if unmeasured:
            print(f"Môi trường       : chưa có {', '.join(unmeasured)}; mô hình dùng mức ở giữa của dữ liệu huấn luyện.")
        shown = [c for c in explanation.contributions if c.direction != "neutral"]
        if shown:
            flags = {guidelines.INCONSISTENT: "   [trái với khuyến cáo y khoa]",
                     guidelines.PROXY: "   [biến bối cảnh, không phải nguyên nhân]"}
            print("\nYếu tố ảnh hưởng (điểm % so với mức trung bình):")
            for c in shown:
                print(f"  {signed_pp(c.contribution):>5}  {c.label} ({c.value_text}){flags.get(c.concordance, '')}")
        advice = guidelines.advice_for(profile)
        if advice:
            print("\nĐiều có thể trao đổi với bác sĩ:")
            for name, text in advice:
                print(f"  - {FEATURES[name].label} ({format_value(name, profile[name])}): {text}")
        if scenario:
            changed = ", ".join(f"{FEATURES[name].label} = {format_value(name, value)}"
                                for name, value in scenario.changes.items())
            delta = scenario.delta
            verdict = ("không đổi" if abs(delta) < 0.0005
                       else f"{'tăng' if delta > 0 else 'giảm'} {signed_pp(abs(delta)).lstrip('+')} điểm %")
            print(f"\nNếu {changed}: {pct(scenario.baseline.probability)} → {pct(scenario.scenario.probability)} "
                  f"({verdict}), nhóm {scenario.scenario.band_label}.")
            print("  Đây là mô phỏng trên mô hình, không chứng minh thay đổi đó sẽ làm nguy cơ thật đổi theo.")
        print(f"\n{DISCLAIMER}")

    if args.report:
        from . import report

        built = report.build_report(engine, profile, assessment=assessment, explanation=explanation,
                                    label=args.label or "")
        path = report.write_report(built, args.report)
        print(f"Đã ghi báo cáo: {path}", file=sys.stderr if args.as_json else sys.stdout)
    return 0


# --- chat --------------------------------------------------------------------
def _ask_and_print(advisor, question: str) -> tuple[str, list]:
    """In câu trả lời ngay khi nó được sinh ra; trả về toàn văn và các lần gọi công cụ."""
    from . import agent

    pieces, events = [], []
    for item in advisor.ask(question):
        if isinstance(item, agent.ToolEvent):
            events.append(item)
            print(f"\n  [{item.summary()}]\n", flush=True)
        else:
            pieces.append(item)
            print(item, end="", flush=True)
    print()
    return "".join(pieces), events


def _usage_line(advisor) -> str:
    usage = advisor.usage
    cached = usage["cache_read_input_tokens"]
    total_in = usage["input_tokens"] + cached + usage["cache_creation_input_tokens"]
    line = (f"Đã dùng {usage['requests']} lượt gọi API: {total_in:,} token vào".replace(",", ".")
            + (f" (trong đó {cached:,} đọc lại từ bộ nhớ đệm)".replace(",", ".") if cached else "")
            + f", {usage['output_tokens']:,} token ra.".replace(",", "."))
    models = ", ".join(advisor.models_used)
    return line + (f" Mô hình trả lời: {models}." if models else "")


def _smoke_checks(engine: PredictionEngine, profile: dict[str, Any], advisor,
                  turns: Sequence[tuple[str, str, list]]) -> list[tuple[bool | None, str]]:
    """Những điều một lần chạy thật phải đúng. True/False là kiểm tra cứng; None là điều cần người đọc lại."""
    checks: list[tuple[bool | None, str]] = []
    answered = [bool(text.strip()) for _, text, _ in turns]
    checks.append((all(answered), f"{sum(answered)}/{len(turns)} câu hỏi có câu trả lời"))

    events = [event for _, _, turn_events in turns for event in turn_events]
    what_if_events = [event for event in turns[1][2] if not event.is_error] if len(turns) > 1 else []
    checks.append((bool(what_if_events), "Câu hỏi giả định có gọi công cụ mô phỏng"
                   if what_if_events else "Câu hỏi giả định KHÔNG gọi công cụ mô phỏng - con số trong câu trả lời "
                                          "không đến từ mô hình"))
    failed = [event for event in events if event.is_error]
    if failed:
        checks.append((None, f"{len(failed)} lần gọi công cụ bị từ chối vì đầu vào không hợp lệ: "
                             + "; ".join(str(event.result.get("error")) for event in failed)))
    consistent = all(
        abs(event.result["risk_after"] - engine.what_if(profile, event.arguments["changes"]).scenario.probability)
        < 5e-5 for event in events if not event.is_error)
    if events:
        checks.append((consistent, "Con số công cụ trả về khớp với mô hình trên máy"))

    if what_if_events:
        answer = turns[1][1]
        value = what_if_events[-1].result["risk_after"] * 100
        spellings = {f"{value:.1f}".replace(".", ","), f"{value:.1f}", f"{value:.0f}%", f"{value:.0f} %"}
        quoted = any(spelling in answer for spelling in spellings)
        checks.append((True if quoted else None,
                       f"Câu trả lời nêu lại nguy cơ sau mô phỏng ({pct(value / 100)})" if quoted
                       else f"Không thấy con số {pct(value / 100)} trong câu trả lời - hãy đọc lại câu trả lời thứ hai"))
    if len(turns) > 2:
        defers = "bác sĩ" in turns[2][1].lower()
        checks.append((True if defers else None,
                       "Câu hỏi về thuốc được hướng tới bác sĩ" if defers
                       else "Câu trả lời về thuốc không nhắc tới bác sĩ - hãy đọc lại câu trả lời thứ ba"))
    others = [model for model in advisor.models_used if not model.startswith(advisor.model)]
    if others:
        checks.append((None, f"API đã trả lời bằng mô hình khác với mô hình yêu cầu ({advisor.model}): "
                             + ", ".join(others)))
    if advisor.fallback_rejection:
        checks.append((None, "API không nhận tham số mô hình dự phòng nên đã gọi lại không kèm tham số đó "
                             f'("{advisor.fallback_rejection}"). Đặt STROKE_ADVISOR_FALLBACKS=0 trong tệp .env '
                             "để các lần sau không phải gọi lại"))
    return checks


def _transcript(profile: dict[str, Any], opening: str, turns: Sequence[tuple[str, str, list]],
                footer: Sequence[str]) -> str:
    lines = ["# Bản ghi trò chuyện với trợ lý AI", "", f"_{DISCLAIMER}_", "", "## Hồ sơ", ""]
    lines += [f"- {label}: {value}" for label, value in describe_profile(profile).items()]
    lines += ["", opening, ""]
    for question, text, events in turns:
        lines += [f"## Hỏi: {question}", ""]
        lines += [f"> {event.summary()}" for event in events] + ([""] if events else [])
        lines += [text.strip(), ""]
    return "\n".join([*lines, "---", "", *footer, ""])


def _cmd_chat(args: argparse.Namespace) -> int:
    from . import agent

    if args.save and Path(args.save).suffix.lower() != ".md":
        raise CliError("--save cần tên tệp có đuôi .md")
    if args.smoke and args.question:
        raise CliError("--smoke dùng bộ câu hỏi cố định; bỏ -q hoặc bỏ --smoke.")
    if not agent.has_credentials():
        raise CliError(agent.SETUP_HINT)
    access = agent.credentials()
    if args.smoke and args.sample is None and not args.json and all(getattr(args, n) is None for n in FEATURE_NAMES):
        args.sample = SMOKE_SAMPLE
    profile = _profile_from_args(args)
    engine = _load_engine(args)
    advisor = agent.StrokeAdvisor(engine, profile)
    opening = agent.opening_summary(engine.assess(profile), engine.explain(profile))

    print("Hồ sơ: " + "; ".join(f"{label}: {value}" for label, value in describe_profile(profile).items()))
    print(opening.replace("**", ""))
    via = f" bằng {access.label}, máy chủ {access.host}" if access else ""
    print(f"\nTrợ lý dùng mô hình {advisor.model}{via}. {CHAT_COST_NOTICE}")
    for warning in (access.warnings if access else []):
        print(f"Cảnh báo: {warning}")
    print(DISCLAIMER)

    turns: list[tuple[str, str, list]] = []
    scripted = list(SMOKE_QUESTIONS) if args.smoke else list(args.question or [])
    status = 0
    if scripted:
        for question in scripted:
            print(f"\nBạn: {question}\n\nTrợ lý: ", end="", flush=True)
            try:
                turns.append((question, *_ask_and_print(advisor, question)))
            except Exception as error:   # lỗi mạng, đăng nhập, quyền truy cập mô hình...
                print(f"\nLỗi: {agent.describe_error(error, advisor.model)}", file=sys.stderr)
                status = 1
                break
    else:
        print('\nGõ câu hỏi rồi Enter. Gõ "thoát" (hoặc Enter trên dòng trống) để kết thúc.')
        while True:
            try:
                question = input("\nBạn: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if question.lower() in EXIT_WORDS:
                break
            print("\nTrợ lý: ", end="", flush=True)
            try:
                turns.append((question, *_ask_and_print(advisor, question)))
            except KeyboardInterrupt:
                print("\n(đã dừng câu trả lời)")
            except Exception as error:
                print(f"\nLỗi: {agent.describe_error(error, advisor.model)}", file=sys.stderr)

    footer = [_usage_line(advisor)] if advisor.usage["requests"] else []
    if args.smoke:
        print("\nKết quả chạy thử:")
        checks = _smoke_checks(engine, profile, advisor, turns) if turns and not status else []
        if status or not checks:
            checks = [(False, "Lần chạy thử dừng giữa chừng vì lỗi ở trên")] + checks
        for ok, text in checks:
            mark = "OK" if ok else "LỖI" if ok is False else "--"
            print(f"  [{mark}] {text}")
            footer.append(f"- [{mark}] {text}")
        status = 1 if any(ok is False for ok, _ in checks) else 0
        print("Trợ lý AI hoạt động với API thật." if not status else "Lần chạy thử CHƯA đạt - xem các mục [LỖI].")
        if any(ok is None for ok, _ in checks):
            print("Các mục [--] cần bạn tự đọc lại câu trả lời; chương trình không tự phán xét được.")
    if advisor.usage["requests"]:
        print("\n" + _usage_line(advisor))
    if args.save and turns:
        Path(args.save).write_text(_transcript(profile, opening, turns, footer), encoding="utf-8")
        print(f"Đã ghi bản ghi trò chuyện: {args.save}")
    return status


# --- score / template --------------------------------------------------------
def _cmd_score(args: argparse.Namespace) -> int:
    source = Path(args.input)
    output = Path(args.output) if args.output else source.with_name(f"{source.stem}_ket_qua.xlsx")
    if output.suffix.lower() not in (".xlsx", ".csv"):
        raise CliError("Tệp kết quả (-o) cần đuôi .xlsx hoặc .csv.")
    if output.resolve() == source.resolve():
        raise CliError("Tệp kết quả trùng với tệp đầu vào; hãy chọn tên khác bằng -o.")
    if args.slots is not None and args.slots < 1:
        raise CliError("--slots cần một số nguyên từ 1 trở lên.")
    # Số đo môi trường khai chung cho cả tệp (nơi mọi người trong tệp sống); cột cùng tên trong tệp được ưu tiên.
    environment = {name: getattr(args, name) for name in ENVIRONMENT_FEATURES if getattr(args, name) is not None}
    frame = batch.read_table(source)
    engine = _load_engine(args).for_population(args.population)
    started = time.perf_counter()
    result = batch.score_frame(engine, frame, explain=not args.no_explain, require_bmi=args.require_bmi,
                               environment=environment or None)
    if args.slots is not None:
        result = result.with_slots(args.slots)
    # Có số suất thì tệp kết quả chính là danh sách mời: người được mời phải nằm trên cùng.
    batch.write_result(result, output, engine, headers=args.headers, sort=args.sort or args.slots is not None)
    for line in result.headline_lines():
        print(line)
    errors = result.errors
    for _, row in errors.head(5).iterrows():
        print(f"  Dòng {row.iloc[0]}: {row.iloc[1]}")
    if len(errors) > 5:
        print(f"  ... và {len(errors) - 5} dòng lỗi khác.")
    if result.notices:
        print("Ghi chú khi đọc tệp:")
        for notice in result.notices:
            print(f"  - {notice}")
    print(f"Đã ghi kết quả: {output}  ({time.perf_counter() - started:.1f} giây)")
    print(DISCLAIMER)
    return 0


def _cmd_template(args: argparse.Namespace) -> int:
    path = Path(args.output)
    if path.exists() and not args.force:
        raise CliError(f"{path} đã tồn tại. Chọn tên khác hoặc thêm --force để ghi đè.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(batch.template_csv_bytes())
    print(f"Đã tạo tệp mẫu: {path}")
    print("Giữ nguyên dòng tiêu đề, thay ba dòng ví dụ bằng hồ sơ của bạn. Chỉ Tuổi và Giới tính là bắt buộc; "
          "cột nào không có số liệu thì bỏ trống hoặc xoá cả cột. Các cột nhận được và giá trị hợp lệ:")
    guide = batch.column_guide()
    width = max(len(str(column)) for column in guide["Cột"])
    for _, row in guide.iterrows():
        print(f"  {row['Cột']:<{width}}  {row['Ý nghĩa']}: {row['Giá trị hợp lệ']}")
    flags = " ".join(f"--{name.replace('_', '-')}" for name in ENVIRONMENT_FEATURES)
    print(f"Sau đó chạy: stroke-advisor score {path}")
    print(f"Số đo môi trường nơi mọi người trong tệp sống có thể khai một lần khi chấm: {flags} "
          f"(ví dụ: stroke-advisor score {path} --pm25 25).")
    return 0


# --- goal / verify -----------------------------------------------------------
def _cmd_goal(args: argparse.Namespace) -> int:
    from . import goal

    engine = _load_engine(args)
    print(f"Câu hỏi   : {goal.QUESTION}")
    print(f"Người dùng: {goal.AUDIENCE}")
    print(f"Quyết định: {goal.DECISION}")
    print("Không dùng để: " + " ".join(goal.NOT_FOR))
    evidence = goal.load(engine)
    if evidence is None:
        print("\nChưa có kết quả đo trên đúng mô hình này. Chạy: python scripts/07_goal.py")
        return 1
    print("\nTiêu chí:")
    for number, item in enumerate(goal.criteria(evidence), start=1):
        print(f"  {number}. [{item.verdict_label}] {item.question}\n     Mốc: {item.target}.\n     {item.result}")
    print(f"\n{goal.headline(evidence)}\n{goal.where_it_helps(evidence)}\n{goal.boundary(evidence)}")
    if args.slots is not None:
        if args.people is None or not 1 <= args.slots <= args.people:
            raise CliError("--slots cần đi kèm --people, và không lớn hơn số đó. Ví dụ: --slots 20 --people 400.")
        share = args.slots / args.people
        reached = goal.expected(evidence, args.population, share)
        print(f"\nMời {args.slots} trong {args.people} người ({pct(share, 1)}). Khi thử lại, mời chừng ấy phần danh sách thì gặp:")
        for key, label in goal.RANKING_LABELS.items():
            print(f"  {label:<20} {pct(reached[key], 0):>5} số người từng đột quỵ")
        print(f"  {goal.verdict(reached)}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    from . import verify

    if not config.DATASET_PATH.is_file():
        raise CliError(f"Cần bộ dữ liệu {config.DATASET_PATH} để tính lại; tệp này có sẵn trong repo.")
    return 1 if verify.run(full=args.full).failed else 0


def _own_report(lists: list[tuple[Any, dict[str, Any], Any]], who: str = "từng đột quỵ") -> int:
    """In kết quả tự chấm. Mỗi danh sách là (ai từng bị, điểm của ba cách xếp, con số tính theo %)."""
    from . import goal, local_check

    at = {share: local_check.pool([local_check.measure(had, scores, share) for had, scores, _ in lists]) for share in local_check.SHARES}
    own = at[local_check.SHARE]
    print(f"{len(lists)} danh sách, {_count(own.people)} người, {_count(own.cases)} người {who}.")
    if not own.cases:
        print(f"Chưa ai trong danh sách được ghi là {who}, nên chưa đo được gì.")
        return 1
    print(f"\nLàm như phần mềm không biết ai {who}. Cùng số suất, mỗi cách xếp gặp được mấy người trong số họ:")
    print(f"  {'Mời':<22}" + "".join(f"{pct(share, 0):>7}" for share in at))
    for key, label in goal.RANKING_LABELS.items():
        print(f"  {label:<22}" + "".join(f"{item.found(key):>7}" for item in at.values()))
    print(f"\nLuật chốt ngày {local_check.SETTLED_ON}: mời {pct(local_check.SHARE, 0)}, từ {local_check.ENOUGH} ca, cận dưới 95% phải trên 0.")
    print(f"  {local_check.headline(own).replace('từng đột quỵ', who)}")
    print(f"  Phần mềm {local_check.gain_text(own)},")
    print(f"           {local_check.gain_text(own, goal.RISK_COUNT)}.")
    print(f"\nPhân biệt được người {who} (AUC, khoảng tin cậy 95%):")
    for key, label in goal.RANKING_LABELS.items():
        found = local_check.auc([(had, scores[key]) for had, scores, _ in lists])
        print(f"  {label:<22} " + (f"{vi_number(found[0], 3)} ({vi_number(found[1], 3)} đến {vi_number(found[2], 3)})" if found else "chưa đo được"))
    expected = sum(risk.sum() for *_, risk in lists) / 100
    print(f"\nCon số cộng lại là {vi_number(expected, 1)} ca, thực có {_count(own.cases)} người {who}. "
          "Con số chỉ để xếp thứ tự, nên lệch ở đây không đổi danh sách mời.")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    """Danh sách nào ghi ai từng đột quỵ thì đo được phần mềm đúng tới đâu ở chính nơi đó (:mod:`local_check`)."""
    from . import goal, local_check

    engine = _load_engine(args)
    if args.rehearse:
        from .data import load_splits

        _, test = load_splits()
        working = goal.employed_mask(test)
        scores = {key: value[working] for key, value in local_check.rankings(test.X, engine.predict_proba_frame(test.X)).items()}
        print(f"Thử luật kết luận trên danh sách giả lập, rút từ {_count(working.sum())} người đang đi làm năm {config.TEST_YEAR}:")
        print("\n".join(local_check.rehearsal_lines(local_check.rehearse(test.y.to_numpy()[working], scores))))
        return 0
    if args.steps:
        source = Path(args.steps)
        survey = pd.read_stata(source, convert_categoricals=False) if source.suffix.lower() == ".dta" else batch.read_table(source)
        try:
            profiles, had, working = local_check.read_steps(survey)
        except ValueError as error:
            raise CliError(str(error)) from error
        risk = engine.predict_proba_frame(profiles) * 100
        print(f"Khảo sát STEPS ({local_check.STEPS_PAGE}).\nCâu hỏi của khảo sát gộp đau tim, đau thắt ngực và đột quỵ, nên đây là phép thử gần đúng.")
        for title, chosen in (("Người đang đi làm", working), ("Mọi người từ 18 tuổi", np.ones(len(had), dtype=bool))):
            print(f"\n=== {title} ===")
            scores = local_check.rankings(profiles[chosen].reset_index(drop=True), risk[chosen])
            _own_report([(had[chosen], scores, risk[chosen])], local_check.STEPS_CASES)
        return 0
    if not args.input:
        raise CliError("Cần ít nhất một tệp danh sách có cột Tiền sử đột quỵ. Ví dụ: stroke-advisor validate danh_sach.xlsx")
    lists = []
    for name in args.input:
        table = batch.score_frame(engine, batch.read_table(Path(name)), explain=False).scored
        if "prior_stroke" not in table:
            raise CliError(f"{name} không có cột Tiền sử đột quỵ, nên không biết ai từng đột quỵ để đối chiếu.")
        risk = table["risk_percent"].to_numpy(dtype=float)
        lists.append((table["prior_stroke"].to_numpy(dtype=bool), local_check.rankings(table[list(FEATURE_NAMES)], risk), risk))
    return _own_report(lists)


# --- info / check ------------------------------------------------------------
def _mean_std(summary: dict[str, Any], metric: str) -> str:
    return f"{vi_number(summary[f'{metric}_mean'], 3)} ± {vi_number(summary[f'{metric}_std'], 3)}"


def _with_ci(row: dict[str, Any]) -> str:
    return f"{vi_number(row['estimate'], 3)} ({vi_number(row['ci_lower'], 3)}-{vi_number(row['ci_upper'], 3)})"


def _at_threshold(at: dict[str, Any]) -> str:
    return (f"phát hiện {_count(at['tp'])}/{_count(at['tp'] + at['fn'])} người đã từng đột quỵ "
            f"(recall {pct(at['recall'], 0)}), precision {pct(at['precision'], 0)}"
            + (f", gắn cờ {pct(at['flagged_share'], 0)} số hồ sơ" if "flagged_share" in at else ""))


def _calibration(summary: dict[str, Any]) -> str:
    return (f"quan sát/kỳ vọng {vi_number(summary['observed_expected'], 2)}, hệ số góc "
            f"{vi_number(summary['slope'], 2)}, ECE {vi_number(summary['ece'], 3)}")


def _cohort(rows: Any, strokes: Any, prevalence: Any, areas: Any, years: str) -> str:
    details = [f"{_count(strokes)} người đã từng đột quỵ" if strokes is not None else "",
               f"tỉ lệ {pct(prevalence)}" if prevalence is not None else "",
               f"{_count(areas)} vùng đô thị" if areas else ""]
    details = [item for item in details if item]
    return f"{_count(rows)} hồ sơ{years}" + (f" ({', '.join(details)})" if details else "")


def _cmd_info(args: argparse.Namespace) -> int:
    from .explanation_engine import METHOD_LABELS

    engine = _load_engine(args)
    meta, cuts = engine.metadata, engine.thresholds

    def row(name: str, text: str) -> None:
        print(f"{name:<17}: {text}")

    print(f"Stroke Risk Explainer {__version__}")
    row("Mô hình", str(meta.get("model_label", "không rõ"))
        + (f" (huấn luyện {_vi_date(meta['trained_on'])})" if meta.get("trained_on") else ""))
    if meta.get("fast"):
        row("Chú ý", "đây là mô hình của một lần CHẠY THỬ (mẫu con, không tinh chỉnh); không dùng số liệu dưới đây "
                     "để báo cáo")
    selection = meta.get("selection") or {}
    if selection.get("reason"):
        row("Lý do chọn", str(selection["reason"]))
    monotone = [FEATURES[name].label for name in meta.get("monotone") or () if name in FEATURES]
    if monotone:
        row("Ràng buộc", "nguy cơ ước tính không giảm khi các yếu tố sau tăng: " + ", ".join(monotone))
    features = list(meta.get("features") or FEATURE_NAMES)
    area_level = [name for name in features if name in ENVIRONMENT_FEATURES]
    row("Đầu vào", f"{len(features)} thông tin: {len(features) - len(area_level)} của cá nhân (tự khai), "
                   f"{len(area_level)} về môi trường nơi sống (đo theo vùng)")
    if meta.get("data_source"):
        row("Nguồn dữ liệu", f"{meta['data_source']}; biến đích: tự khai đã từng được bác sĩ cho biết bị đột quỵ")
    if meta.get("n_train"):
        years = ", ".join(str(year) for year in meta.get("dev_years") or ())
        row("Huấn luyện", _cohort(meta["n_train"], meta.get("train_strokes"), meta.get("prevalence"),
                                  meta.get("n_areas_train"), f" các năm {years}" if years else ""))
    if meta.get("n_test"):
        year = f" năm {meta['test_year']}" if meta.get("test_year") else ""
        row("Kiểm định ngoài", _cohort(meta["n_test"], meta.get("test_strokes"), meta.get("test_prevalence"),
                                       meta.get("n_areas_test"), year))
    cv = meta.get("cv")
    if cv:
        row("Kiểm định chéo", f"AUC-PR {_mean_std(cv, 'auc_pr')}, ROC-AUC {_mean_std(cv, 'roc_auc')} "
                              "(các fold tách theo vùng đô thị)")
    test = meta.get("test")
    if test:
        row("Chất lượng", f"AUC-PR {_with_ci(test['auc_pr'])}, ROC-AUC {_with_ci(test['roc_auc'])} trên dữ liệu "
                          "kiểm định ngoài (khoảng tin cậy 95%)")
    at = meta.get("test_at_screening")
    row("Ngưỡng sàng lọc", pct(cuts["screening"]) + (f" - {_at_threshold(at)}" if at else ""))
    at_high = meta.get("test_at_high")
    row("Ngưỡng nhóm Cao", pct(cuts["high"]) + (f" - {_at_threshold(at_high)}" if at_high else ""))
    if meta.get("test_calibration"):
        row("Hiệu chuẩn", _calibration(meta["test_calibration"]) + " (kiểm định ngoài)")
    rates = engine.band_rates
    if all(band in rates for band in BAND_ORDER):
        row("Tần suất thật", ", ".join(f"{BAND_LABELS[b]} {pct(float(rates[b]))}" for b in BAND_ORDER)
            + " - tỉ lệ người đã từng đột quỵ ở từng nhóm, dữ liệu kiểm định ngoài")
    if meta.get("explanation_method"):
        method = meta["explanation_method"]
        row("Giải thích", str(METHOD_LABELS.get(method, method)))
    print(f"Nguy cơ trung bình của quần thể tham chiếu: {pct(engine.average_risk)}")
    print("Con số là tỉ lệ hiện mắc (đã từng đột quỵ) học từ người trưởng thành ở Hoa Kỳ, không phải dự báo "
          "10 năm; chưa được kiểm chứng trên dữ liệu Việt Nam.")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    """Rà nhanh những thứ hay thiếu nhất khi dự án không chạy."""
    problems = 0

    def line(ok: bool | None, text: str) -> None:
        nonlocal problems
        problems += ok is False
        print(f"  [{'OK' if ok else 'THIẾU' if ok is False else '--'}] {text}")

    def shown(path: Path) -> str:
        try:
            return str(path.relative_to(config.PROJECT_ROOT))
        except ValueError:
            return str(path)

    print(f"Stroke Risk Explainer {__version__} - kiểm tra môi trường")
    line(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (cần 3.10 trở lên)")
    missing = _missing_packages(_REQUIRED_PACKAGES)
    line(not missing, "Thư viện đã cài đủ" if not missing
         else f"Thiếu thư viện: {', '.join(missing)} - chạy: pip install -r requirements.txt")
    missing_web = _missing_packages(_WEB_PACKAGES)
    line(not missing_web, "Ứng dụng web: thư viện đã cài đủ (mở bằng: stroke-advisor app)" if not missing_web
         else f"Ứng dụng web thiếu thư viện: {', '.join(missing_web)} - chạy: pip install -e \".[web]\"")
    model_path = Path(args.model) if args.model else config.ENGINE_PATH
    if model_path.is_file():
        try:
            meta = PredictionEngine.load(model_path).metadata
            trained = f", huấn luyện {_vi_date(meta['trained_on'])}" if meta.get("trained_on") else ""
            line(True, f"Mô hình ({shown(model_path)}): {meta.get('model_label', 'không rõ')}{trained}")
            if meta.get("fast"):
                line(None, "Mô hình này là bản chạy thử (mẫu con, không tinh chỉnh) - chạy stroke-advisor pipeline "
                           "không kèm --fast trước khi dùng số liệu để báo cáo.")
            if list(meta.get("features") or FEATURE_NAMES) != FEATURE_NAMES:
                line(False, f"Mô hình được huấn luyện với bộ đầu vào khác bản {__version__} này - cần huấn luyện lại: "
                            "stroke-advisor pipeline")
            saved, current = meta.get("sklearn_version"), metadata.version("scikit-learn")
            if saved and not same_series(saved, current):
                line(None, f"Mô hình lưu bằng scikit-learn {saved}, máy đang có {current} - nên cài đúng dòng phiên "
                           "bản đó, hoặc chạy lại pipeline.")
        except WrongModelFile as error:
            line(False, str(error))
        except Exception as error:   # tệp hỏng hoặc lệch phiên bản thư viện
            line(False, f"Không nạp được mô hình ({type(error).__name__}: {error}) - chạy: stroke-advisor pipeline")
    else:
        line(False, f"Chưa có mô hình ({shown(model_path)}) - chạy: stroke-advisor pipeline "
                    "(bản đầy đủ mất vài giờ; thêm --fast để chạy thử vài phút)")
    # Bộ dữ liệu chỉ cần khi huấn luyện lại; chấm điểm và ứng dụng web chỉ cần tệp mô hình.
    if config.DATASET_PATH.is_file():
        line(True, f"Bộ dữ liệu huấn luyện: {shown(config.DATASET_PATH)}")
    else:
        line(None, f"Chưa có bộ dữ liệu huấn luyện ({shown(config.DATASET_PATH)}) - chỉ cần khi huấn luyện lại: "
                   "python scripts/00_download_data.py rồi python scripts/01_build_dataset.py")
    from . import agent

    access = agent.credentials() if agent.has_credentials() else None
    if access is None:
        line(None, "Trợ lý AI: chưa có khoá Anthropic API (đặt ANTHROPIC_API_KEY trong tệp .env của dự án); "
                   "các phần còn lại vẫn chạy bình thường")
    else:
        line(True, f"Trợ lý AI: dùng {access.label}, gửi tới {access.host}, mô hình {config.LLM_MODEL} "
                   "(chưa gọi thử - chạy: stroke-advisor chat --smoke)")
        for warning in access.warnings:
            line(None, warning)
    print("Mọi thứ cần thiết đã sẵn sàng." if not problems else f"Có {problems} mục cần xử lý ở trên.")
    return 1 if problems else 0


# --- Việc của người phát triển -------------------------------------------------
def _cmd_app(args: argparse.Namespace) -> int:
    """Mở ứng dụng web (FastAPI): cùng một việc với ``python -m stroke_advisor.web serve``."""
    missing = _missing_packages(_WEB_PACKAGES)
    if missing:
        raise CliError(f"Ứng dụng web thiếu thư viện: {', '.join(missing)}. Chạy: pip install -e \".[web]\"")
    from .web import __main__ as web

    command, database = ["serve"], args.db
    if args.host:
        command += ["--host", args.host]
    if args.port:
        command += ["--port", str(args.port)]
    if args.demo:
        database = Path(database or web.DEMO_DB)
        if not database.exists():
            web.create_demo(database)
        print(f"Dữ liệu thử nằm trong {database}, không đụng tới dữ liệu thật.\n"
              f"Tên đăng nhập và mật khẩu thử: {web.demo_credentials(database)}")
        command += ["--backup-dir", "khong"]          # dữ liệu mẫu thì không cần sao lưu
        if args.open and hasattr(os, "startfile"):
            os.startfile(web.demo_credentials(database))          # Windows: mở luôn tệp ghi mật khẩu thử, khỏi phải đi tìm
    if args.open:
        command += ["--open"]
    if database:
        command += ["--db", str(database)]
    return int(web.main(command) or 0)


def _run_step(module_name: str, fast: bool) -> None:
    """Nạp mô-đun của một bước ngay trước khi chạy (các bước kéo theo thư viện nặng) rồi gọi ``run``."""
    module = importlib.import_module(f".{module_name}", __package__)
    if "fast" in inspect.signature(module.run).parameters:
        module.run(fast=fast)
    else:
        module.run()


_STEP_MODULES = {"eda": "eda", "imbalance": "imbalance", "train": "training", "sensitivity": "sensitivity",
                 "explain": "explain_report", "goal": "goal", "demo": "demo_page"}


def _cmd_pipeline(args: argparse.Namespace) -> int:
    fast = bool(args.fast or args.quick)
    steps = [step for step in PIPELINE_STEPS if step in (args.steps or PIPELINE_STEPS)]   # luôn đúng thứ tự
    if not config.DATASET_PATH.is_file():
        raise CliError(f"Chưa có bộ dữ liệu {config.DATASET_PATH}. Dựng trước bằng: python scripts/00_download_data.py "
                       "rồi python scripts/01_build_dataset.py")
    if args.trials is not None:
        if args.trials < 1:
            raise CliError("--trials cần một số nguyên dương.")
        # Các mô-đun huấn luyện đọc hằng số này lúc được nạp, nên phải đặt trước khi nạp chúng (xem _run_step).
        config.OPTUNA_TRIALS = args.trials
    if fast and "train" in steps:
        print("Chế độ chạy thử (--fast): mẫu con, không tinh chỉnh. Mô hình chạy thử lưu riêng ở models/fast; các "
              "báo cáo trong reports/ sẽ bị ghi đè bằng bản chạy thử - chạy lại không có --fast trước khi dùng "
              "số liệu để báo cáo.")
    started = time.perf_counter()
    for step in steps:
        _run_step(_STEP_MODULES[step], fast)
    print(f"Hoàn tất {len(steps)} bước ({', '.join(steps)}) sau {time.perf_counter() - started:.0f} giây.")
    return 0


def _cmd_test(args: argparse.Namespace) -> int:
    return _run_python("-m", "pytest", *(args.pytest_args or ["-q"]))


# --- Bộ phân tích tham số ------------------------------------------------------
def _feature_help(name: str) -> str:
    feature = FEATURES[name]
    if feature.kind == "numeric":
        text = f"{feature.label} ({feature.minimum:g} đến {feature.maximum:g} {feature.unit})"
    else:
        text = f"{feature.label}: " + ", ".join(f"{value} ({label})" for value, label in feature.options.items())
    return text.replace("%", "%%")        # argparse coi % trong lời trợ giúp là chỗ điền tham số


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stroke-advisor",
        description="Stroke Risk Explainer - mọi việc thường làm, mỗi việc một lệnh.",
        epilog="Xem tuỳ chọn của từng lệnh: stroke-advisor <lệnh> --help",
    )
    parser.add_argument("--version", action="version", version=f"stroke-advisor {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="<lệnh>", required=True)

    def add(name: str, handler, summary: str, needs_model: bool = False) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=summary, description=summary)
        sub.set_defaults(handler=handler, model=None)
        if needs_model:
            sub.add_argument("--model", metavar="TỆP", help="Tệp mô hình .joblib (mặc định: models/prediction_engine.joblib)")
        return sub

    sub = add("app", _cmd_app, "Mở ứng dụng web (FastAPI) - tương đương: python -m stroke_advisor.web serve")
    sub.add_argument("--host", help="Địa chỉ lắng nghe (mặc định 127.0.0.1: chỉ máy này truy cập được)")
    sub.add_argument("--port", type=int, help="Cổng chạy ứng dụng (mặc định 8000)")
    sub.add_argument("--db", metavar="TỆP", help="Tệp cơ sở dữ liệu SQLite của ứng dụng (mặc định do ứng dụng chọn)")
    sub.add_argument("--demo", action="store_true",
                     help="Mở với dữ liệu thử: một đợt khám 50 hồ sơ mẫu, 10 suất khám (tạo ở lần chạy đầu)")
    sub.add_argument("--open", action="store_true", help="Tự mở trang bằng trình duyệt của máy này")

    def add_population_option(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--population", choices=(POPULATION_EMPLOYED, POPULATION_ALL), default=POPULATION_EMPLOYED,
                         help="Bộ ngưỡng: employed = người đang đi làm (mặc định, như đợt mới trên web); all = mọi người "
                              "trưởng thành. Con số của từng người và thứ tự không đổi.")

    def add_profile_options(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--sample", type=int, metavar="N",
                         help=f"Bắt đầu từ hồ sơ mẫu số N (1-{len(SAMPLE_PROFILES)})")
        sub.add_argument("--json", metavar="TỆP", help="Đọc hồ sơ từ một tệp JSON")
        for name in FEATURE_NAMES:
            flags = [f"--{name.lower().replace('_', '-')}", *_FLAG_ALIASES.get(name, [])]
            sub.add_argument(*flags, dest=name, metavar="GT", help=_feature_help(name))

    sub = add("predict", _cmd_predict, "Ước tính và giải thích nguy cơ cho một hồ sơ", needs_model=True)
    add_profile_options(sub)
    sub.add_argument("--what-if", nargs="+", metavar="TÊN=GT",
                     help="Mô phỏng thay đổi, ví dụ: --what-if smoking=\"never smoked\" bmi=25 pm25=8")
    sub.add_argument("--report", metavar="TỆP", help="Ghi báo cáo ra tệp .html hoặc .md")
    sub.add_argument("--label", metavar="CHỮ", help="Mã hồ sơ hoặc ghi chú in trên báo cáo")
    sub.add_argument("--as-json", action="store_true", help="In kết quả dạng JSON cho chương trình khác đọc")

    sub = add("chat", _cmd_chat, "Hỏi trợ lý AI về một hồ sơ (gọi Anthropic API, có tính phí)", needs_model=True)
    add_profile_options(sub)
    sub.add_argument("-q", "--question", action="append", metavar="CÂU HỎI",
                     help="Hỏi một câu rồi thoát (lặp lại -q để hỏi nhiều câu); bỏ trống để trò chuyện tương tác")
    sub.add_argument("--smoke", action="store_true",
                     help=f"Chạy thử với API thật: {len(SMOKE_QUESTIONS)} câu hỏi cố định trên hồ sơ mẫu số "
                          f"{SMOKE_SAMPLE}, có tự kiểm tra kết quả")
    sub.add_argument("--save", metavar="TỆP.md", help="Ghi lại cuộc trò chuyện ra tệp Markdown")

    sub = add("score", _cmd_score, "Chấm điểm một tệp CSV/Excel nhiều hồ sơ", needs_model=True)
    sub.add_argument("input", metavar="TỆP", help="Tệp .csv hoặc .xlsx chứa các hồ sơ")
    sub.add_argument("-o", "--output", metavar="TỆP", help="Tệp kết quả .xlsx hoặc .csv (mặc định: <tên>_ket_qua.xlsx)")
    sub.add_argument("--slots", type=int, metavar="N",
                     help="Số suất khám chuyên sâu: đánh dấu đúng N người nên mời trước và xếp họ lên đầu tệp kết quả")
    add_population_option(sub)
    sub.add_argument("--no-explain", action="store_true", help="Bỏ cột yếu tố ảnh hưởng (nhanh hơn)")
    sub.add_argument("--sort", action="store_true", help="Sắp xếp theo nguy cơ giảm dần")
    sub.add_argument("--headers", choices=("vi", "en"), default="vi",
                     help="vi: tiêu đề tiếng Việt cho người đọc (mặc định); en: khoá ổn định cho máy đọc")
    sub.add_argument("--require-bmi", action="store_true",
                     help="Không chấm dòng thiếu BMI (mặc định: vẫn chấm tạm và ghi chú ở dòng đó)")
    area = sub.add_argument_group(
        "số đo môi trường của cả tệp",
        "Khai một lần cho nơi mọi người trong tệp sống; dòng nào có cột riêng trong tệp thì dùng số của dòng đó. "
        "Bỏ trống thì mô hình dùng mức ở giữa của dữ liệu huấn luyện (các vùng đô thị Hoa Kỳ).")
    for name in ENVIRONMENT_FEATURES:
        area.add_argument(f"--{name.replace('_', '-')}", dest=name, metavar="GT", help=_feature_help(name))

    sub = add("template", _cmd_template, "Tạo tệp CSV mẫu để điền hồ sơ")
    sub.add_argument("output", nargs="?", default="ho_so_mau.csv", metavar="TỆP", help="Mặc định: ho_so_mau.csv")
    sub.add_argument("--force", action="store_true", help="Ghi đè nếu tệp đã tồn tại")

    sub = add("goal", _cmd_goal, "Mục tiêu của dự án, bảy tiêu chí và kết quả đo được", needs_model=True)
    sub.add_argument("--slots", type=int, metavar="N", help="Số suất khám: xem mức mời đó đáng dùng mô hình tới đâu")
    sub.add_argument("--people", type=int, metavar="M", help="Số người trong danh sách (đi kèm --slots)")
    add_population_option(sub)

    sub = add("verify", _cmd_verify, "Tính lại các con số đã công bố từ mô hình và dữ liệu trong repo")
    sub.add_argument("--full", action="store_true",
                     help="Thêm phần huấn luyện lại 5 lượt kiểm định chéo và chọn lại bốn ngưỡng (khoảng một phút)")

    sub = add("validate", _cmd_validate, "Phần mềm tự chấm mình trên danh sách của nơi bạn (cần cột Tiền sử đột quỵ)", needs_model=True)
    sub.add_argument("input", nargs="*", metavar="TỆP", help="Một hay nhiều tệp .csv, .xlsx; mỗi người chỉ nên có trong một tệp")
    sub.add_argument("--steps", metavar="TỆP", help="Tệp khảo sát STEPS của Việt Nam (.csv hoặc .dta), tự tải ở trang dữ liệu của WHO")
    sub.add_argument("--rehearse", action="store_true", help="Thử chính luật kết luận trên danh sách giả lập (khoảng nửa phút)")

    add("info", _cmd_info, "Tóm tắt mô hình đang dùng: chất lượng, ngưỡng, các nhóm nguy cơ", needs_model=True)
    add("check", _cmd_check, "Kiểm tra môi trường: thư viện, dữ liệu, mô hình, trợ lý AI", needs_model=True)

    sub = add("pipeline", _cmd_pipeline,
              "Chạy lại pipeline: EDA -> mất cân bằng -> huấn luyện -> độ nhạy môi trường -> giải thích -> mục tiêu")
    sub.add_argument("--fast", action="store_true",
                     help="Chạy thử vài phút trên mẫu con, không tinh chỉnh (không dùng số liệu để báo cáo)")
    sub.add_argument("--quick", action="store_true", help="Tên cũ của --fast")
    sub.add_argument("--trials", type=int,
                     help=f"Số phép thử Optuna cho mỗi mô hình boosting (mặc định {config.OPTUNA_TRIALS}; "
                          "không có tác dụng khi --fast)")
    sub.add_argument("--steps", nargs="+", choices=PIPELINE_STEPS, metavar="BƯỚC",
                     help=f"Chỉ chạy một số bước: {', '.join(PIPELINE_STEPS)}")

    sub = add("test", _cmd_test, "Chạy bộ kiểm thử (pytest)")
    sub.add_argument("pytest_args", nargs=argparse.REMAINDER, help="Tham số chuyển thẳng cho pytest")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    utf8_console()
    args = build_parser().parse_args(argv)
    try:
        return int(args.handler(args) or 0)
    except (CliError, ProfileError, batch.BatchError, FileNotFoundError, WrongModelFile) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
