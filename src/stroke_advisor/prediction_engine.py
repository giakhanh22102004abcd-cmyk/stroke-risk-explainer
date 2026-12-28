"""Giai đoạn 1 - Prediction Engine: giao diện duy nhất giữa mô hình và phần còn lại.

Ứng dụng web, trợ lý LLM và các notebook chỉ làm việc với lớp
:class:`PredictionEngine`; không nơi nào khác gọi trực tiếp vào pipeline
scikit-learn. API chính:

    engine = PredictionEngine.load()
    engine.predict_proba(profile)   # xác suất đột quỵ (0..1)
    engine.predict(profile)         # 1 nếu vượt ngưỡng sàng lọc, ngược lại 0
    engine.explain(profile)         # đóng góp của từng yếu tố (SHAP)
    engine.assess(profile)          # xác suất + nhóm nguy cơ + vị trí so với quần thể
    engine.what_if(profile, {...})  # mô phỏng thay đổi một vài yếu tố
"""

from __future__ import annotations

import copy
import hashlib
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

import joblib
import numpy as np
import pandas as pd
import sklearn

from . import config, guidelines, support
from .formatting import pct, signed_pp, vi_number
from .schema import (
    FEATURES,
    GROUP_ENVIRONMENT,
    format_value,
    profiles_to_frame,
    validate_changes,
    validate_profile,
)

if TYPE_CHECKING:  # tránh import vòng; ExplanationEngine chỉ được nạp khi cần
    from .explanation_engine import Explanation, ExplanationEngine


class WrongModelFile(RuntimeError):
    """Tệp mô hình không đúng bản đã kiểm định: tải thiếu, hỏng, hoặc đã bị thay."""


def seal_of(path: Path) -> Path:
    """Dấu của tệp mô hình, nằm cạnh nó: mã SHA-256, viết theo khuôn mà lệnh ``sha256sum -c`` đọc được."""
    return path.with_name(f"{path.name}.sha256")


BAND_LOW, BAND_MODERATE, BAND_HIGH = "low", "moderate", "high"
BAND_LABELS = {BAND_LOW: "Thấp", BAND_MODERATE: "Cần lưu ý", BAND_HIGH: "Cao"}
BAND_ORDER = (BAND_LOW, BAND_MODERATE, BAND_HIGH)

# Bộ ngưỡng theo quần thể. Con số của một người không phụ thuộc quần thể; chỉ hai vạch chia nhóm đổi. "all": mọi
# người trưởng thành (bộ gốc, dùng khi chấm lẻ và ở phòng khám). "employed": người đang đi làm - quần thể của một
# đợt khám doanh nghiệp; họ khỏe hơn mặt bằng nên với bộ gốc chỉ khoảng một nửa số ca của họ vượt ngưỡng
# (training.threshold_sets).
POPULATION_ALL, POPULATION_EMPLOYED = "all", "employed"
POPULATION_LABELS = {POPULATION_ALL: "Mọi người trưởng thành", POPULATION_EMPLOYED: "Người đang đi làm"}

# Tiêu đề và lời dẫn "nên làm gì tiếp" cho từng nhóm - dùng chung cho giao diện và báo cáo.
BAND_GUIDANCE = {
    BAND_LOW: (
        "Chưa thuộc nhóm ưu tiên khám tầm soát",
        "Nguy cơ ước tính nằm dưới ngưỡng sàng lọc của mô hình, nên chưa ưu tiên mời khám chuyên sâu trong "
        "đợt này. Điều này không có nghĩa là không có nguy cơ: tăng huyết áp, hút thuốc, đái tháo đường vẫn "
        "cần được xử lý theo khuyến cáo, và vẫn khám sức khỏe định kỳ.",
    ),
    BAND_MODERATE: (
        "Nên trao đổi với bác sĩ trong lần khám tới",
        "Hồ sơ vượt ngưỡng sàng lọc của mô hình. Phần lớn người trong nhóm này không bị đột quỵ, nhưng đây "
        "là dịp tốt để kiểm tra huyết áp, đường huyết, mỡ máu và trao đổi về các yếu tố có thể thay đổi.",
    ),
    BAND_HIGH: (
        "Nên sắp xếp khám tầm soát sớm",
        "Hồ sơ thuộc nhóm nguy cơ cao nhất theo mô hình. Đây không phải chẩn đoán, nhưng bạn nên chủ động "
        "đặt lịch khám để được đánh giá tim mạch và các yếu tố nguy cơ một cách đầy đủ.",
    ),
}


@dataclass(frozen=True)
class RiskAssessment:
    probability: float          # nguy cơ ước tính (0..1)
    band: str                   # low | moderate | high
    band_label: str             # nhãn tiếng Việt của nhóm
    flagged: bool               # vượt ngưỡng sàng lọc hay không
    percentile: float           # % hồ sơ tham chiếu có nguy cơ thấp hơn
    average_risk: float         # nguy cơ trung bình của quần thể tham chiếu
    ratio_to_average: float     # gấp bao nhiêu lần mức trung bình
    band_observed_rate: float   # tần suất đột quỵ thật trong nhóm này trên tập kiểm thử
    out_of_range: tuple[str, ...] = ()  # các yếu tố nằm ngoài khoảng dữ liệu huấn luyện
    support: int | None = None          # số người cùng nhóm tuổi, cùng số bệnh nền trong dữ liệu phát triển
    rare_profile: bool = False          # support dưới ngưỡng: con số dựa trên quá ít người (xem support.py)
    shown_percent: float = float("nan")  # con số hiển thị (%, 1 chữ số thập phân), xem shown_percent()

    @property
    def risk_text(self) -> str:
        """Nguy cơ dạng chữ để hiển thị, không bao giờ mâu thuẫn với nhóm nguy cơ (xem :func:`shown_percent`)."""
        return pct(self.shown_percent / 100) if np.isfinite(self.shown_percent) else pct(self.probability)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Các loại lưu ý đi kèm một kịch bản what-if (xem WhatIfResult.cautions).
CAUTION_UNCHANGED = "unchanged"                  # giá trị kịch bản trùng với hồ sơ
CAUTION_UNREACHABLE = "unreachable"              # bước chuyển không thể xảy ra ngoài đời
CAUTION_OUT_OF_RANGE = "out_of_range"            # ngoài khoảng dữ liệu huấn luyện
CAUTION_AGAINST_GUIDELINE = "against_guideline"  # mô hình đi ngược khuyến cáo y khoa
CAUTION_NO_RESPONSE = "no_response"              # mô hình không phản ứng dù y văn có kỳ vọng

# Với biến số, chỉ nói "mô hình không phản ứng" khi bước thay đổi đủ lớn để đáng kỳ vọng một khác biệt.
_MEANINGFUL_STEP = {"age": 3, "bmi": 3, "pm25": 2, "no2": 4, "unhealthy_days": 5}
# Bệnh nền được ghi theo "đã từng được chẩn đoán": mô hình không biểu diễn được trạng thái "đã kiểm soát tốt".
_DIAGNOSES = ("hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression")


@dataclass(frozen=True)
class Caution:
    """Một điều người đọc cần biết để không hiểu sai kết quả mô phỏng."""

    kind: str
    feature: str
    text: str


def _same_value(left: Any, right: Any) -> bool:
    def missing(value: Any) -> bool:
        return isinstance(value, float) and np.isnan(value)

    return (missing(left) and missing(right)) or left == right


@dataclass(frozen=True)
class WhatIfResult:
    changes: dict[str, Any]
    baseline: RiskAssessment
    scenario: RiskAssessment
    scenario_profile: dict[str, Any] = field(repr=False, default_factory=dict)
    baseline_profile: dict[str, Any] = field(repr=False, default_factory=dict)
    # Chênh lệch nguy cơ khi *chỉ riêng* từng yếu tố thay đổi - cần để đối chiếu từng bước với khuyến cáo.
    effects: dict[str, float] = field(default_factory=dict)

    @property
    def delta(self) -> float:
        return self.scenario.probability - self.baseline.probability

    @property
    def cautions(self) -> list[Caution]:
        """Những chỗ kịch bản dễ bị hiểu sai: ngoài khoảng dữ liệu, trái khuyến cáo, không thể xảy ra..."""
        found: list[Caution] = []
        for name, new in self.changes.items():
            if name not in self.baseline_profile:
                continue
            old, label = self.baseline_profile[name], FEATURES[name].label
            step = f"{label} từ {format_value(name, old)} sang {format_value(name, new)}"
            if _same_value(old, new):
                found.append(Caution(CAUTION_UNCHANGED, name,
                                     f"{label} trong kịch bản trùng với hồ sơ hiện tại ({format_value(name, new)}) "
                                     "nên không tạo ra khác biệt."))
                continue
            if name == "smoking_status" and new == "never smoked" and old in ("smokes", "formerly smoked"):
                found.append(Caution(CAUTION_UNREACHABLE, name,
                                     'Người đang hoặc đã từng hút thuốc không thể trở thành "Chưa bao giờ hút"; '
                                     'việc bỏ thuốc lá tương ứng với kịch bản "Đã bỏ thuốc".'))
            elif name == "age" and new < old:
                found.append(Caution(CAUTION_UNREACHABLE, name,
                                     "Tuổi không thể giảm; kịch bản này chỉ để so sánh với một người trẻ hơn."))
            elif name in _DIAGNOSES and int(new) < int(old):
                found.append(Caution(CAUTION_UNREACHABLE, name,
                                     f'"Không" nghĩa là chưa từng được chẩn đoán {label.lower()}; mô hình không biểu '
                                     "diễn được trường hợp bệnh đã được điều trị và kiểm soát tốt."))
            elif name == "diabetes" and old == "yes" and new != "yes":
                found.append(Caution(CAUTION_UNREACHABLE, name,
                                     "Đái tháo đường đã được chẩn đoán thì không trở lại trạng thái chưa từng mắc; "
                                     "kịch bản này chỉ để so sánh với một người không mắc bệnh."))
            effect = self.effects.get(name)
            if effect is None:
                continue
            verdict = guidelines.change_check(name, old, new, effect)
            benefit = guidelines.expected_change(name, old, new) == "decrease"
            if verdict == guidelines.INCONSISTENT:
                found.append(Caution(
                    CAUTION_AGAINST_GUIDELINE, name,
                    f"Riêng việc đổi {step} làm nguy cơ do mô hình ước tính "
                    f"{'tăng' if effect > 0 else 'giảm'} {vi_number(abs(effect) * 100, 1)} điểm %, ngược với khuyến "
                    "cáo y khoa. Đây là đặc thù của bộ dữ liệu huấn luyện, không phải bằng chứng rằng thay đổi này "
                    f"{'có hại' if benefit else 'có lợi'}."))
            elif verdict == guidelines.NEGLIGIBLE_EFFECT and self._is_meaningful_step(name, old, new):
                found.append(Caution(
                    CAUTION_NO_RESPONSE, name,
                    f"Mô hình gần như không phản ứng khi đổi {step}, dù theo khuyến cáo y khoa "
                    f"thay đổi này {'làm giảm' if benefit else 'làm tăng'} nguy cơ đột quỵ. Đây là giới hạn của mô "
                    "hình, không phải kết luận y khoa."))
        for name in self.scenario.out_of_range:
            feature = FEATURES[name]
            limits = "–".join(vi_number(bound, feature.decimals) for bound in (feature.train_min, feature.train_max))
            value = self.scenario_profile.get(name, self.baseline_profile.get(name))
            found.append(Caution(
                CAUTION_OUT_OF_RANGE, name,
                f"{feature.label}: {format_value(name, value)} nằm ngoài khoảng dữ liệu mô hình đã học "
                f"({limits} {feature.unit}); ở vùng này ước tính kém tin cậy và mô hình có thể không phản ứng với "
                "thay đổi." + (" Mô hình học từ các vùng đô thị Hoa Kỳ, nơi không khí sạch hơn nhiều thành phố châu Á."
                               if feature.group == GROUP_ENVIRONMENT else "")))
        return found

    @staticmethod
    def _is_meaningful_step(name: str, old: Any, new: Any) -> bool:
        return name not in _MEANINGFUL_STEP or abs(new - old) >= _MEANINGFUL_STEP[name]

    def to_dict(self) -> dict[str, Any]:
        return {
            "changes": {
                FEATURES[name].label: format_value(name, value) for name, value in self.changes.items()
            },
            "risk_before": round(self.baseline.probability, 4),
            "risk_after": round(self.scenario.probability, 4),
            "risk_before_text": self.baseline.risk_text,
            "risk_after_text": self.scenario.risk_text,
            "change_in_percentage_points": round(self.delta * 100, 2),
            "change_text": f"{signed_pp(self.delta)} điểm %",
            "band_before": self.baseline.band_label,
            "band_after": self.scenario.band_label,
            "cautions": [caution.text for caution in self.cautions],
        }


class PredictionEngine:
    """Đóng gói pipeline đã huấn luyện cùng mọi thứ cần để phục vụ một dự đoán."""

    def __init__(
        self,
        pipeline,
        metadata: dict[str, Any],
        thresholds: dict[str, float],
        background: pd.DataFrame,
        reference_proba: np.ndarray,
        band_rates: dict[str, float],
        calibrator=None,
    ) -> None:
        self.pipeline = pipeline
        self.metadata = metadata
        self.thresholds = thresholds            # {"screening": ..., "high": ...}
        self.background = background            # hồ sơ nền cho SHAP / LIME / Anchor
        self.reference_proba = np.sort(np.asarray(reference_proba, dtype=float))
        self.band_rates = band_rates
        self.calibrator = calibrator            # hiệu chuẩn Platt (chỉ khi chiến lược làm méo xác suất)
        self.population = POPULATION_ALL        # bộ ngưỡng đang dùng (xem for_population)
        self._base: "PredictionEngine | None" = None   # engine gốc của một bản theo quần thể
        self._explainer: "ExplanationEngine | None" = None

    # --- Dự đoán -------------------------------------------------------------
    def predict_proba_frame(self, frame: pd.DataFrame) -> np.ndarray:
        """Xác suất đột quỵ cho một DataFrame đã đúng lược đồ."""
        proba = self.pipeline.predict_proba(frame)[:, 1]
        if self.calibrator is not None:
            proba = self.calibrator.predict_proba(_logit(proba).reshape(-1, 1))[:, 1]
        return proba

    def predict_proba(self, instance: Mapping[str, Any]) -> float:
        """Xác suất đột quỵ của một hồ sơ (đã kiểm tra hợp lệ)."""
        return float(self.predict_proba_frame(profiles_to_frame(instance))[0])

    def predict(self, instance: Mapping[str, Any]) -> int:
        """Quyết định sàng lọc: 1 nếu nguy cơ >= ngưỡng sàng lọc."""
        return int(self.predict_proba(instance) >= self.thresholds["screening"])

    # --- Diễn giải kết quả ---------------------------------------------------
    def risk_band(self, probability: float) -> str:
        if probability >= self.thresholds["high"]:
            return BAND_HIGH
        if probability >= self.thresholds["screening"]:
            return BAND_MODERATE
        return BAND_LOW

    def percentile(self, probability: float) -> float:
        """Tỉ lệ % hồ sơ trong quần thể tham chiếu có nguy cơ thấp hơn giá trị này."""
        rank = np.searchsorted(self.reference_proba, probability, side="left")
        return float(rank / len(self.reference_proba) * 100)

    @property
    def average_risk(self) -> float:
        return float(self.reference_proba.mean())

    def assess(self, instance: Mapping[str, Any]) -> RiskAssessment:
        profile = validate_profile(instance)
        probability = self.predict_proba(profile)
        band = self.risk_band(probability)
        return RiskAssessment(
            probability=probability,
            band=band,
            band_label=BAND_LABELS[band],
            flagged=probability >= self.thresholds["screening"],
            percentile=self.percentile(probability),
            average_risk=self.average_risk,
            ratio_to_average=probability / self.average_risk,
            band_observed_rate=float(self.band_rates.get(band, float("nan"))),
            out_of_range=tuple(out_of_training_range(profile)),
            support=support.support(profile, self.support_table),
            rare_profile=support.is_rare(profile, self.support_table),
            shown_percent=shown_percent(probability, self.thresholds),
        )

    def risk_text(self, probability: float) -> str:
        """Chữ hiển thị cho một xác suất bất kỳ (ví dụ một kịch bản), nhất quán với nhóm nguy cơ."""
        return pct(shown_percent(probability, self.thresholds) / 100)

    @property
    def support_table(self) -> dict[str, Any] | None:
        """Bảng đếm nhóm tuổi x số bệnh nền trên dữ liệu phát triển (``None`` với engine lưu trước khi có bảng)."""
        return self.metadata.get("support")

    def rare_note(self, instance: Mapping[str, Any]) -> str | None:
        """Lời cảnh báo khi hồ sơ hiếm gặp trong dữ liệu đã học, hoặc ``None``."""
        return support.rare_note(instance, self.support_table)

    # --- Bộ ngưỡng theo quần thể ------------------------------------------------
    @property
    def threshold_sets(self) -> dict[str, Any]:
        """Các bộ ngưỡng lưu trong engine (rỗng với engine lưu trước khi có bộ ngưỡng theo quần thể)."""
        return self.metadata.get("threshold_sets") or {}

    def populations(self) -> list[str]:
        """Các quần thể chọn được, bộ gốc đứng đầu."""
        return [POPULATION_ALL, *[key for key in self.threshold_sets if key != POPULATION_ALL]]

    def for_population(self, population: str | None) -> "PredictionEngine":
        """Engine dùng bộ ngưỡng của một quần thể; quần thể không có trong engine (hay để trống) thì dùng bộ gốc.

        Bản trả về dùng chung mô hình, dữ liệu nền và bộ giải thích với engine gốc (đóng góp SHAP không phụ thuộc
        ngưỡng); chỉ ngưỡng, nhóm nguy cơ và tỉ lệ thật của từng nhóm đổi theo quần thể.
        """
        base = self._base or self
        chosen = base.threshold_sets.get(population) if population else None
        if population in (None, "", POPULATION_ALL) or chosen is None:
            return base
        if population == self.population:
            return self
        view = copy.copy(base)
        view.thresholds = {"screening": float(chosen["screening"]), "high": float(chosen["high"])}
        view.band_rates = dict((chosen.get("test") or {}).get("band_rates") or base.band_rates)
        view.population = population
        view._base = base
        view._explainer = base.explainer
        return view

    @property
    def population_label(self) -> str:
        return POPULATION_LABELS.get(self.population, self.population)

    # --- Giải thích và mô phỏng ----------------------------------------------
    @property
    def explainer(self) -> "ExplanationEngine":
        if self._explainer is None:
            from .explanation_engine import ExplanationEngine

            self._explainer = ExplanationEngine(self)
        return self._explainer

    def explain(self, instance: Mapping[str, Any]) -> "Explanation":
        """Đóng góp của từng yếu tố vào nguy cơ dự đoán (SHAP, đơn vị xác suất)."""
        return self.explainer.explain(instance)

    def what_if(self, instance: Mapping[str, Any], changes: Mapping[str, Any]) -> WhatIfResult:
        """Dự đoán lại sau khi thay đổi một vài yếu tố.

        Đây là *mô phỏng trên mô hình*: nó cho biết mô hình sẽ dự đoán gì cho một
        người có hồ sơ khác đi, không chứng minh rằng thay đổi lối sống sẽ làm
        giảm nguy cơ đúng bấy nhiêu (tương quan không phải nhân quả).
        """
        profile = validate_profile(instance)
        changes = validate_changes(changes)
        scenario = validate_profile({**profile, **changes})
        baseline, outcome = self.assess(profile), self.assess(scenario)
        moved = [name for name, value in changes.items() if not _same_value(profile[name], value)]
        if len(moved) == 1:
            effects = {moved[0]: outcome.probability - baseline.probability}
        elif moved:  # nhiều yếu tố cùng đổi: tính riêng tác động của từng yếu tố
            alone = self.predict_proba_frame(profiles_to_frame([{**profile, name: changes[name]} for name in moved]))
            effects = {name: float(value) - baseline.probability for name, value in zip(moved, alone)}
        else:
            effects = {}
        return WhatIfResult(
            changes=dict(changes),
            baseline=baseline,
            scenario=outcome,
            scenario_profile=scenario,
            baseline_profile=profile,
            effects=effects,
        )

    # --- Lưu / nạp -----------------------------------------------------------
    def save(self, path: Path | str = config.ENGINE_PATH) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "pipeline": self.pipeline,
                "metadata": self.metadata,
                "thresholds": self.thresholds,
                "background": self.background,
                "reference_proba": self.reference_proba,
                "band_rates": self.band_rates,
                "calibrator": self.calibrator,
            },
            path,
            compress=3,
        )
        seal_of(path).write_text(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n", encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path | str = config.ENGINE_PATH) -> "PredictionEngine":
        path = Path(path)
        if not path.exists():
            if not (config.PROJECT_ROOT / "pyproject.toml").exists():          # pip install không có -e: mã nằm một nơi, mô hình nằm trong thư mục dự án
                raise FileNotFoundError('Không thấy mô hình, vì phần mềm được cài tách khỏi thư mục dự án. Vào thư mục vừa tải về rồi chạy: pip install -e ".[web]"')
            raise FileNotFoundError(
                f"Chưa có mô hình tại {path}. Hãy chạy: python scripts/run_pipeline.py"
            )
        # Tệp joblib chạy được mã khi mở, nên so dấu trước rồi mới mở. Tệp không có dấu là mô hình lưu bằng bản cũ hơn 2.67.
        seal = seal_of(path)
        if seal.exists() and seal.read_text(encoding="utf-8").split()[:1] != [hashlib.sha256(path.read_bytes()).hexdigest()]:
            raise WrongModelFile(f"Tệp mô hình {path.name} không khớp mã SHA-256 đi kèm: tải thiếu, hỏng, hoặc đã bị thay. "
                                 "Tải lại từ GitHub, hoặc huấn luyện lại: stroke-advisor pipeline")
        from sklearn.exceptions import InconsistentVersionWarning

        # scikit-learn cảnh báo cho từng bước của pipeline, kể cả khi chỉ khác bản vá (1.5.0 với 1.5.2). Gộp lại một
        # câu, và chỉ nói khi khác dòng phiên bản: trong cùng dòng, ``stroke-advisor verify`` cho kết quả không đổi.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", InconsistentVersionWarning)
            engine = cls(**joblib.load(path))
        saved = str(engine.metadata.get("sklearn_version") or "")
        if saved and not same_series(saved, sklearn.__version__):
            warnings.warn(f"Mô hình lưu bằng scikit-learn {saved}, máy đang có {sklearn.__version__}: kết quả có thể "
                          "khác. Cài đúng dòng phiên bản đó, hoặc huấn luyện lại.", RuntimeWarning, stacklevel=2)
        return engine


def same_series(first: str, second: str) -> bool:
    """1.5.0 và 1.5.2 cùng dòng; 1.5 và 1.6 thì không."""
    return first.split(".")[:2] == second.split(".")[:2]


def _logit(proba: np.ndarray) -> np.ndarray:
    clipped = np.clip(proba, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1 - clipped))


def shown_percent(probability: float, thresholds: Mapping[str, float]) -> float:
    """Nguy cơ (%) làm tròn 1 chữ số thập phân để hiển thị, sao cho con số không vượt ngưỡng mà nhóm không vượt.

    Ngưỡng sàng lọc 3,486% hiện thành "3,5%"; một người 3,47% làm tròn thường cũng thành "3,5%" nhưng lại ở nhóm
    Thấp, người đọc thấy hai con số bằng nhau mà kết luận khác nhau. Khi đó con số hiện ra được hạ xuống mức ngay
    dưới ngưỡng (3,4%). Nhóm nguy cơ luôn xét trên xác suất gốc; chỉ chữ hiển thị đổi, lệch tối đa 0,1 điểm %.
    """
    value = round(float(probability) * 100, 1)
    for cut in thresholds.values():
        edge = round(float(cut) * 100, 1)
        if probability < cut and value >= edge:
            value = round(edge - 0.1, 1)
    return value


def out_of_training_range(profile: Mapping[str, Any]) -> list[str]:
    """Các biến số có giá trị nằm ngoài khoảng mô hình đã thấy khi huấn luyện."""
    flagged = []
    for name, feature in FEATURES.items():
        if feature.kind != "numeric":
            continue
        value = profile[name]
        if isinstance(value, float) and np.isnan(value):
            continue
        if not feature.train_min <= value <= feature.train_max:
            flagged.append(name)
    return flagged
