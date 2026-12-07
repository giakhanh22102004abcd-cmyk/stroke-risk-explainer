"""Công cụ dòng lệnh: mọi việc thường làm với dự án, mỗi việc một lệnh.

    stroke-advisor app                          mở ứng dụng web
    stroke-advisor predict --sample 2           ước tính nguy cơ cho một hồ sơ
    stroke-advisor score ho_so.csv              chấm điểm cả một tệp nhiều hồ sơ
    stroke-advisor chat --sample 2              hỏi trợ lý AI về một hồ sơ (cần Anthropic API)
    stroke-advisor template                     tạo tệp mẫu để điền
    stroke-advisor info | check                 xem mô hình / kiểm tra môi trường
    stroke-advisor pipeline | test | notebooks  các việc của người phát triển

Chạy được theo ba cách tương đương: ``stroke-advisor ...`` (khi đã kích hoạt .venv),
``python -m stroke_advisor ...`` hoặc ``.\\run ...`` ở thư mục dự án (không cần kích hoạt).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path
from typing import Any, Sequence

from . import __version__, batch, config, guidelines
from .formatting import in_100, pct, relative_to_average, share_below, signed_pp
from .prediction_engine import BAND_GUIDANCE, BAND_LABELS, BAND_ORDER, PredictionEngine
from .schema import (
    FEATURE_NAMES,
    FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    consistency_issues,
    describe_profile,
    format_value,
    parse_profile,
    parse_value,
)

DISCLAIMER = "Lưu ý: công cụ học thuật để tham khảo, không phải chẩn đoán y khoa và không thay thế bác sĩ."
QUICK_TRIALS = 5
PIPELINE_STEPS = ("eda", "imbalance", "train", "explain")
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

# Tên tuỳ chọn ngắn gọn bên cạnh tên đầy đủ sinh từ lược đồ (--avg-glucose-level ...).
_FLAG_ALIASES = {
    "avg_glucose_level": ["--glucose"],
    "smoking_status": ["--smoking"],
    "Residence_type": ["--residence"],
    "ever_married": ["--married"],
    "work_type": ["--work"],
}
_REQUIRED_PACKAGES = ("pandas", "numpy", "scikit-learn", "lightgbm", "shap", "streamlit", "plotly", "openpyxl",
                      "anthropic")


class CliError(Exception):
    """Lỗi do cách gọi lệnh; được in ra gọn gàng thay vì traceback."""


# --- Tiện ích ----------------------------------------------------------------
def _utf8_console() -> None:
    """In được tiếng Việt cả khi đầu ra bị chuyển hướng sang tệp trên Windows."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def _load_engine(args: argparse.Namespace) -> PredictionEngine:
    return PredictionEngine.load(args.model) if args.model else PredictionEngine.load()


def _run_python(*arguments: str) -> int:
    """Chạy một lệnh Python con bằng đúng trình thông dịch hiện tại, tại thư mục dự án."""
    return subprocess.call([sys.executable, *arguments], cwd=config.PROJECT_ROOT)


def _vi_date(iso_date: str) -> str:
    parts = str(iso_date).split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else str(iso_date)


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
    raw.setdefault("bmi", None)                    # hai trường được phép bỏ trống
    raw.setdefault("smoking_status", None)
    profile = parse_profile(raw)
    issues = consistency_issues(profile)
    if issues:
        raise ProfileError(" ".join(issues))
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
        print(f"Nguy cơ ước tính : {pct(assessment.probability)}  ({in_100(assessment.probability)} có hồ sơ tương tự)")
        print(f"Nhóm nguy cơ     : {assessment.band_label} - {title}")
        print(f"So với trung bình: {relative_to_average(assessment.ratio_to_average)} "
              f"(trung bình {pct(assessment.average_risk)}), cao hơn {share_below(assessment.percentile)}% hồ sơ tham chiếu")
        if assessment.out_of_range:
            labels = ", ".join(FEATURES[name].label.lower() for name in assessment.out_of_range)
            print(f"Cảnh báo         : giá trị {labels} nằm ngoài khoảng mô hình đã gặp; kết quả kém tin cậy hơn.")
        shown = [c for c in explanation.contributions if c.direction != "neutral"]
        if shown:
            print("\nYếu tố ảnh hưởng (điểm % so với mức trung bình):")
            for c in shown:
                flag = "   [trái với khuyến cáo y khoa]" if c.concordance == guidelines.INCONSISTENT else ""
                print(f"  {signed_pp(c.contribution):>5}  {c.label} ({c.value_text}){flag}")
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
    frame = batch.read_table(source)
    engine = _load_engine(args)
    started = time.perf_counter()
    result = batch.score_frame(engine, frame, explain=not args.no_explain)
    batch.write_result(result, output, engine, headers=args.headers, sort=args.sort)
    for line in result.summary_lines():
        print(line)
    errors = result.errors
    for _, row in errors.head(5).iterrows():
        print(f"  Dòng {row.iloc[0]}: {row.iloc[1]}")
    if len(errors) > 5:
        print(f"  ... và {len(errors) - 5} dòng lỗi khác.")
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
    print("Giữ nguyên dòng tiêu đề, thay ba dòng ví dụ bằng hồ sơ của bạn. Các cột và giá trị hợp lệ:")
    for _, row in batch.column_guide().iterrows():
        print(f"  {row['Cột']:<18} {row['Ý nghĩa']}: {row['Giá trị hợp lệ']}")
    print(f"Sau đó chạy: stroke-advisor score {path}")
    return 0


# --- info / check ------------------------------------------------------------
def _cmd_info(args: argparse.Namespace) -> int:
    engine = _load_engine(args)
    meta, cuts = engine.metadata, engine.thresholds
    print(f"Stroke Risk Explainer {__version__}")
    print(f"Mô hình          : {meta.get('model_label', 'không rõ')}"
          + (f" (huấn luyện {_vi_date(meta['trained_on'])})" if meta.get("trained_on") else ""))
    if meta.get("n_train"):
        print(f"Dữ liệu          : {meta['n_train']} hồ sơ huấn luyện, {meta.get('n_test', '?')} hồ sơ kiểm thử, "
              f"tỉ lệ đột quỵ {pct(meta.get('prevalence', float('nan')))}")
    test = meta.get("test")
    if test:
        print(f"Chất lượng       : AUC-PR {test['auc_pr']['estimate']:.3f} "
              f"({test['auc_pr']['ci_lower']:.3f}-{test['auc_pr']['ci_upper']:.3f}), "
              f"ROC-AUC {test['roc_auc']['estimate']:.3f} trên tập kiểm thử")
    at = meta.get("test_at_screening")
    if at:
        print(f"Ngưỡng sàng lọc  : {pct(cuts['screening'])} - phát hiện {at['tp']}/{at['tp'] + at['fn']} ca "
              f"(recall {pct(at['recall'], 0)}), precision {pct(at['precision'], 0)}")
    else:
        print(f"Ngưỡng sàng lọc  : {pct(cuts['screening'])}")
    print(f"Ngưỡng nhóm Cao  : {pct(cuts['high'])}")
    rates = engine.band_rates
    if all(band in rates for band in BAND_ORDER):
        print("Tần suất thật    : " + ", ".join(f"{BAND_LABELS[b]} {pct(float(rates[b]))}" for b in BAND_ORDER)
              + " (tập kiểm thử)")
    print(f"Nguy cơ trung bình của quần thể tham chiếu: {pct(engine.average_risk)}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    """Rà nhanh những thứ hay thiếu nhất khi dự án không chạy."""
    problems = 0

    def line(ok: bool | None, text: str) -> None:
        nonlocal problems
        problems += ok is False
        print(f"  [{'OK' if ok else 'THIẾU' if ok is False else '--'}] {text}")

    print(f"Stroke Risk Explainer {__version__} - kiểm tra môi trường")
    line(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (cần 3.10 trở lên)")
    missing = []
    for package in _REQUIRED_PACKAGES:
        try:
            metadata.version(package)
        except metadata.PackageNotFoundError:
            missing.append(package)
    line(not missing, "Thư viện đã cài đủ" if not missing
         else f"Thiếu thư viện: {', '.join(missing)} - chạy: pip install -r requirements.txt")
    line(config.RAW_DATA_PATH.is_file(), f"Dữ liệu gốc: {config.RAW_DATA_PATH.relative_to(config.PROJECT_ROOT)}")
    model_path = Path(args.model) if args.model else config.ENGINE_PATH
    if model_path.is_file():
        try:
            meta = PredictionEngine.load(model_path).metadata
            trained = f", huấn luyện {_vi_date(meta['trained_on'])}" if meta.get("trained_on") else ""
            line(True, f"Mô hình: {meta.get('model_label', 'không rõ')}{trained}")
            saved, current = meta.get("sklearn_version"), metadata.version("scikit-learn")
            if saved and saved != current:
                line(None, f"Mô hình lưu bằng scikit-learn {saved}, máy đang có {current} - nên chạy lại pipeline.")
        except Exception as error:   # tệp hỏng hoặc lệch phiên bản thư viện
            line(False, f"Không nạp được mô hình ({type(error).__name__}: {error}) - chạy: stroke-advisor pipeline")
    else:
        line(False, "Chưa có mô hình - chạy: stroke-advisor pipeline (khoảng 4 phút)")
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
    command = ["-m", "streamlit", "run", str(config.PROJECT_ROOT / "app.py")]
    if args.port:
        command += ["--server.port", str(args.port)]
    return _run_python(*command)


def _cmd_pipeline(args: argparse.Namespace) -> int:
    from . import eda, explain_report, imbalance, training

    trials = QUICK_TRIALS if args.quick else args.trials
    steps = [step for step in PIPELINE_STEPS if step in (args.steps or PIPELINE_STEPS)]   # luôn đúng thứ tự
    runners = {
        "eda": eda.run,
        "imbalance": imbalance.run,
        "train": lambda: training.run(n_trials=trials),
        "explain": explain_report.run,
    }
    if args.quick and "train" in steps:
        print(f"Chế độ nhanh: {QUICK_TRIALS} phép thử Optuna. Mô hình và báo cáo sẽ bị ghi đè bằng bản tinh "
              "chỉnh sơ sài hơn - chạy lại không có --quick trước khi dùng số liệu để báo cáo.")
    started = time.perf_counter()
    for step in steps:
        runners[step]()
    print(f"Hoàn tất {len(steps)} bước ({', '.join(steps)}) sau {time.perf_counter() - started:.0f} giây.")
    return 0


def _cmd_test(args: argparse.Namespace) -> int:
    return _run_python("-m", "pytest", *(args.pytest_args or ["-q"]))


def _cmd_notebooks(args: argparse.Namespace) -> int:
    return _run_python(str(config.PROJECT_ROOT / "scripts" / "build_notebooks.py"))


# --- Bộ phân tích tham số ------------------------------------------------------
def _feature_help(name: str) -> str:
    feature = FEATURES[name]
    if feature.kind == "numeric":
        return f"{feature.label} ({feature.minimum:g}-{feature.maximum:g} {feature.unit})"
    return f"{feature.label}: " + ", ".join(f"{value} ({label})" for value, label in feature.options.items())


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

    sub = add("app", _cmd_app, "Mở ứng dụng web Streamlit")
    sub.add_argument("--port", type=int, help="Cổng chạy ứng dụng (mặc định của Streamlit: 8501)")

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
                     help="Mô phỏng thay đổi, ví dụ: --what-if smoking=\"never smoked\" bmi=25")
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
    sub.add_argument("--no-explain", action="store_true", help="Bỏ cột yếu tố ảnh hưởng (nhanh hơn)")
    sub.add_argument("--sort", action="store_true", help="Sắp xếp theo nguy cơ giảm dần")
    sub.add_argument("--headers", choices=("vi", "en"), default="vi",
                     help="vi: tiêu đề tiếng Việt cho người đọc (mặc định); en: khoá ổn định cho máy đọc")

    sub = add("template", _cmd_template, "Tạo tệp CSV mẫu để điền hồ sơ")
    sub.add_argument("output", nargs="?", default="ho_so_mau.csv", metavar="TỆP", help="Mặc định: ho_so_mau.csv")
    sub.add_argument("--force", action="store_true", help="Ghi đè nếu tệp đã tồn tại")

    add("info", _cmd_info, "Tóm tắt mô hình đang dùng: chất lượng, ngưỡng, các nhóm nguy cơ", needs_model=True)
    add("check", _cmd_check, "Kiểm tra môi trường: thư viện, dữ liệu, mô hình, trợ lý AI", needs_model=True)

    sub = add("pipeline", _cmd_pipeline, "Chạy lại pipeline: EDA -> mất cân bằng -> huấn luyện -> giải thích")
    sub.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS,
                     help=f"Số phép thử Optuna cho mỗi mô hình boosting (mặc định {config.OPTUNA_TRIALS})")
    sub.add_argument("--quick", action="store_true", help=f"Chạy thử nhanh với {QUICK_TRIALS} phép thử Optuna")
    sub.add_argument("--steps", nargs="+", choices=PIPELINE_STEPS, metavar="BƯỚC",
                     help=f"Chỉ chạy một số bước: {', '.join(PIPELINE_STEPS)}")

    sub = add("test", _cmd_test, "Chạy bộ kiểm thử (pytest)")
    sub.add_argument("pytest_args", nargs=argparse.REMAINDER, help="Tham số chuyển thẳng cho pytest")

    add("notebooks", _cmd_notebooks, "Dựng lại và chạy ba notebook trình bày")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _utf8_console()
    args = build_parser().parse_args(argv)
    try:
        return int(args.handler(args) or 0)
    except (CliError, ProfileError, batch.BatchError, FileNotFoundError) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
