"""Giai đoạn 2 - Explanation Engine: SHAP (chính), LIME và Anchor (đối chứng).

Thiết kế xoay quanh một yêu cầu: lời giải thích phải *khớp với con số hiển thị*.

* Đóng góp SHAP được tính trong **không gian xác suất**, nên
  ``nguy cơ dự đoán = mức nền + tổng các đóng góp`` (kiểm tra bằng unit test).
* Các cột one-hot được **cộng gộp về đặc trưng gốc**, người dùng thấy
  "Hút thuốc" chứ không thấy ``smoking_status_smokes``.
* Mỗi đóng góp đi kèm kết quả **đối chiếu khuyến cáo y khoa** (``guidelines.py``).
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Mapping

import numpy as np
import pandas as pd

from . import config, guidelines
from .formatting import pct, signed_pp
from .preprocessing import encoded_feature_groups
from .schema import (
    FEATURE_NAMES,
    FEATURES,
    NUMERIC_FEATURES,
    ORDINAL_CATEGORICAL_INDICES,
    ORDINAL_CATEGORICAL_NAMES,
    format_value,
    from_ordinal,
    profiles_to_frame,
    to_ordinal,
    validate_profile,
)

if TYPE_CHECKING:
    from .prediction_engine import PredictionEngine

TREE_SHAP = "tree_shap"
PERMUTATION_SHAP = "permutation_shap"
SHAP_ROWS = 100   # số hồ sơ nền tối đa cho SHAP (mỗi hồ sơ nền làm phép giải thích chậm thêm tương ứng)
# Thư viện shap tính xong cả lượt gọi mới nhả khoá của Python, nên một lượt gọi cho 6.000 người làm mọi trang khác của ứng dụng
# đứng yên 40 giây. Vì vậy tính từng phần nhỏ; danh sách dài thì chia thêm cho nhiều tiến trình.
PART, MANY, WORKERS = 4, 800, 6
METHOD_LABELS = {
    TREE_SHAP: "TreeSHAP (can thiệp, không gian xác suất)",
    PERMUTATION_SHAP: "SHAP hoán vị (model-agnostic)",
}


@dataclass(frozen=True)
class Contribution:
    feature: str
    label: str
    value: Any
    value_text: str
    contribution: float       # thay đổi nguy cơ (đơn vị xác suất) do yếu tố này
    direction: str            # increase | decrease | neutral
    concordance: str          # xem guidelines.STATUS_LABELS
    modifiable: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "feature": self.feature,
            "label": self.label,
            "value": self.value_text,
            "contribution": round(self.contribution, 4),
            "contribution_percentage_points": round(self.contribution * 100, 2),
            "direction": self.direction,
            "guideline_check": guidelines.STATUS_LABELS[self.concordance],
            "modifiable": self.modifiable,
        }


@dataclass(frozen=True)
class Explanation:
    probability: float
    base_value: float                     # nguy cơ trung bình của nhóm tham chiếu
    contributions: tuple[Contribution, ...]  # sắp theo |đóng góp| giảm dần
    method: str

    @property
    def increasing(self) -> list[Contribution]:
        return [c for c in self.contributions if c.direction == "increase"]

    @property
    def decreasing(self) -> list[Contribution]:
        return [c for c in self.contributions if c.direction == "decrease"]

    @property
    def reasons_up(self) -> list[Contribution]:
        """Yếu tố làm tăng nguy cơ nêu được cho người dùng (xem ``guidelines.shown_as_reason``)."""
        return [c for c in self.increasing if guidelines.shown_as_reason(c.feature, c.value, c.contribution)]

    @property
    def reasons_down(self) -> list[Contribution]:
        """Yếu tố làm giảm nguy cơ nêu được cho người dùng (xem ``guidelines.shown_as_reason``)."""
        return [c for c in self.decreasing if guidelines.shown_as_reason(c.feature, c.value, c.contribution)]

    def to_dict(self) -> dict[str, Any]:
        """Đầu ra có cấu trúc cho trợ lý LLM: {feature, contribution, direction, ...}."""
        return {
            "predicted_risk": round(self.probability, 4),
            "reference_average_risk": round(self.base_value, 4),
            "method": METHOD_LABELS[self.method],
            "contributions": [c.to_dict() for c in self.contributions],
        }

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "Yếu tố": [c.label for c in self.contributions],
                "Giá trị": [c.value_text for c in self.contributions],
                "Tác động (điểm %)": [signed_pp(c.contribution, 2) for c in self.contributions],
                "Hướng": [
                    {"increase": "Tăng nguy cơ", "decrease": "Giảm nguy cơ", "neutral": "Không đáng kể"}[
                        c.direction
                    ]
                    for c in self.contributions
                ],
                "Đối chiếu khuyến cáo": [
                    guidelines.STATUS_LABELS[c.concordance] for c in self.contributions
                ],
            }
        )


def _tree_shap(explainer: Any, encoded: np.ndarray) -> np.ndarray:
    """Giá trị SHAP của lớp dương (mẫu × cột đã mã hoá), mỗi lượt gọi ``PART`` dòng để các luồng khác còn chạy được."""
    parts = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for start in range(0, len(encoded), PART):
            raw = explainer.shap_values(encoded[start:start + PART], check_additivity=False)
            # Tuỳ bản của shap: một mảng cho mỗi lớp; hoặc (mẫu, cột, lớp); hoặc chỉ lớp dương.
            parts.append(raw[1] if isinstance(raw, list) else raw[:, :, 1] if np.ndim(raw) == 3 else raw)
    return np.vstack(parts)


def _shared_tree_shap(explainer: Any, encoded: np.ndarray) -> np.ndarray:
    """Như :func:`_tree_shap`, chia cho các nhân của máy khi danh sách dài. Máy không mở thêm tiến trình được thì tính tại chỗ."""
    workers = min(os.cpu_count() or 1, WORKERS)
    if len(encoded) >= MANY and workers > 1:
        try:
            from joblib import Parallel, delayed
            return np.vstack(Parallel(n_jobs=workers, max_nbytes=None)(
                delayed(_tree_shap)(explainer, part) for part in np.array_split(encoded, workers * 4)))
        except Exception:  # noqa: BLE001 - thiếu bộ nhớ, bị chặn mở tiến trình...: chậm hơn nhưng kết quả y hệt
            pass
    return _tree_shap(explainer, encoded)


class ExplanationEngine:
    """Sinh lời giải thích cục bộ cho các dự đoán của một :class:`PredictionEngine`."""

    def __init__(self, engine: "PredictionEngine") -> None:
        self.engine = engine
        self._preprocess = engine.pipeline.named_steps["preprocess"]
        self._clf = engine.pipeline.named_steps["clf"]
        self._groups = np.array(encoded_feature_groups(self._preprocess))
        self._background = engine.background.reset_index(drop=True)
        # LIME và Anchor không nhận giá trị thiếu: điền trung vị của hồ sơ nền cho các biến số được phép bỏ trống.
        self._fills = {name: float(self._background[name].median()) for name in NUMERIC_FEATURES}
        self._tree_explainer = None
        self._permutation_explainer = None
        self._lime = None
        self._anchor = None
        self.method = self._select_method()

    # --- SHAP ----------------------------------------------------------------
    def _shap_background(self) -> pd.DataFrame:
        """Tối đa ``SHAP_ROWS`` hồ sơ nền cho SHAP, chọn sao cho vẫn đại diện cho cả mẫu nền.

        Thư viện shap tự rút ngẫu nhiên 100 hồ sơ khi nhận nhiều hơn; với 300 hồ sơ nền trải theo nguy cơ, 100 hồ sơ
        ngẫu nhiên đó có nguy cơ trung bình 4,2% trong khi cả mẫu nền là 3,8%, nên mức nền của lời giải thích lệch
        khỏi "nguy cơ trung bình" hiện trên màn hình và mọi đóng góp bị dịch theo. Dùng đủ 300 hồ sơ thì chậm gấp ba.
        Cách chọn: xếp hồ sơ nền theo nguy cơ, chia thành ``SHAP_ROWS`` nhóm liền nhau, mỗi nhóm lấy hồ sơ có nguy cơ
        gần trung bình của nhóm nhất; rồi đổi hồ sơ được chọn ở những nhóm trải rộng nhất (nhóm nguy cơ cao, phân bố
        lệch) cho đến khi nguy cơ trung bình của 100 hồ sơ khớp cả mẫu nền.
        """
        background = self._background
        if len(background) <= SHAP_ROWS:
            return background
        proba = self.engine.predict_proba_frame(background)
        groups = np.array_split(np.argsort(proba, kind="stable"), SHAP_ROWS)
        picks = [group[np.argmin(np.abs(proba[group] - proba[group].mean()))] for group in groups]
        gap = proba.mean() * SHAP_ROWS - proba[picks].sum()        # tổng nguy cơ còn thiếu so với cả mẫu nền
        for index in sorted(range(SHAP_ROWS), key=lambda i: np.ptp(proba[groups[i]]), reverse=True):
            best = min(groups[index], key=lambda row: abs(gap - (proba[row] - proba[picks[index]])))
            gap -= proba[best] - proba[picks[index]]
            picks[index] = best
        return background.iloc[sorted(picks)].reset_index(drop=True)

    def _select_method(self) -> str:
        """Dùng TreeSHAP khi có thể; nếu không thì SHAP hoán vị trên hàm xác suất cuối."""
        if self.engine.calibrator is not None:
            return PERMUTATION_SHAP  # xác suất hiển thị đã qua hiệu chuẩn -> giải thích hàm cuối
        try:
            import shap

            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                explainer = shap.TreeExplainer(
                    self._clf,
                    data=self._preprocess.transform(self._shap_background()),
                    model_output="probability",
                    feature_perturbation="interventional",
                )
                probe = self._background.iloc[:3]
                values, base = self._tree_values(explainer, probe)
            gap = np.abs(values.sum(axis=1) + base - self.engine.predict_proba_frame(probe)).max()
            if gap > 1e-3:
                return PERMUTATION_SHAP
            self._tree_explainer = explainer
            return TREE_SHAP
        except Exception:  # mô hình không được TreeExplainer hỗ trợ (ví dụ AdaBoost)
            return PERMUTATION_SHAP

    def _tree_values(self, explainer, frame: pd.DataFrame) -> tuple[np.ndarray, float]:
        """Giá trị SHAP của lớp dương, đã cộng gộp theo đặc trưng gốc."""
        raw, base = _shared_tree_shap(explainer, np.asarray(self._preprocess.transform(frame))), np.ravel(explainer.expected_value)[-1]
        grouped = np.column_stack([raw[:, self._groups == name].sum(axis=1) for name in FEATURE_NAMES])
        return grouped, float(base)

    def _permutation_values(self, frame: pd.DataFrame) -> tuple[np.ndarray, float]:
        import shap

        if self._permutation_explainer is None:
            masker = shap.maskers.Independent(to_ordinal(self._shap_background()), max_samples=SHAP_ROWS)
            self._permutation_explainer = shap.PermutationExplainer(
                self._predict_ordinal, masker, seed=config.RANDOM_STATE
            )
        result = self._permutation_explainer(to_ordinal(frame), silent=True)
        return np.asarray(result.values), float(np.ravel(result.base_values)[0])

    def _predict_ordinal(self, matrix: np.ndarray) -> np.ndarray:
        return self.engine.predict_proba_frame(from_ordinal(matrix))

    def shap_values(self, frame: pd.DataFrame) -> tuple[np.ndarray, float]:
        """Ma trận đóng góp (mẫu × đặc trưng gốc) và mức nền, đơn vị xác suất."""
        if self.method == TREE_SHAP:
            return self._tree_values(self._tree_explainer, frame)
        return self._permutation_values(frame)

    def explain(self, instance: Mapping[str, Any]) -> Explanation:
        profile = validate_profile(instance)
        frame = profiles_to_frame(profile)
        values, base = self.shap_values(frame)
        contributions = []
        for name, value in zip(FEATURE_NAMES, values[0]):
            value = float(value)
            status = guidelines.concordance(name, profile[name], value)
            direction = (
                "neutral" if status == guidelines.NEGLIGIBLE_EFFECT
                else "increase" if value > 0 else "decrease"
            )
            contributions.append(
                Contribution(
                    feature=name,
                    label=FEATURES[name].label,
                    value=profile[name],
                    value_text=format_value(name, profile[name]),
                    contribution=value,
                    direction=direction,
                    concordance=status,
                    modifiable=FEATURES[name].modifiable,
                )
            )
        contributions.sort(key=lambda c: abs(c.contribution), reverse=True)
        return Explanation(
            probability=float(self.engine.predict_proba_frame(frame)[0]),
            base_value=base,
            contributions=tuple(contributions),
            method=self.method,
        )

    # --- LIME ----------------------------------------------------------------
    def _ordinal_background(self) -> np.ndarray:
        """Dữ liệu nền dạng số cho LIME/Anchor (giá trị thiếu được điền trung vị)."""
        return to_ordinal(self._background.fillna(self._fills))

    def _ordinal_instance(self, instance: Mapping[str, Any]) -> np.ndarray:
        frame = profiles_to_frame(instance).fillna(self._fills)
        return to_ordinal(frame)[0]

    def lime(self, instance: Mapping[str, Any], num_features: int = 6) -> pd.DataFrame:
        """Giải thích cục bộ bằng LIME: mô hình tuyến tính xấp xỉ quanh hồ sơ này."""
        from lime.lime_tabular import LimeTabularExplainer

        if self._lime is None:
            self._lime = LimeTabularExplainer(
                self._ordinal_background(),
                feature_names=[FEATURES[name].label for name in FEATURE_NAMES],
                categorical_features=ORDINAL_CATEGORICAL_INDICES,
                categorical_names=ORDINAL_CATEGORICAL_NAMES,
                class_names=["Không đột quỵ", "Đột quỵ"],
                discretize_continuous=True,
                random_state=config.RANDOM_STATE,
            )

        def predict(matrix: np.ndarray) -> np.ndarray:
            positive = self._predict_ordinal(matrix)
            return np.column_stack([1 - positive, positive])

        result = self._lime.explain_instance(
            self._ordinal_instance(instance), predict, num_features=num_features, num_samples=2000
        )
        return pd.DataFrame(result.as_list(label=1), columns=["Điều kiện", "Trọng số LIME"])

    # --- Anchor --------------------------------------------------------------
    def anchor(self, instance: Mapping[str, Any], precision: float = 0.9) -> dict[str, Any]:
        """Luật "neo" (Anchor): điều kiện đủ để mô hình giữ nguyên quyết định sàng lọc.

        Ví dụ: "NẾU tuổi > 67 VÀ có tăng huyết áp THÌ mô hình xếp vào nhóm cần lưu
        ý trong ≥ 90% trường hợp tương tự".
        """
        from anchor import anchor_tabular

        threshold = self.engine.thresholds["screening"]

        def predict(matrix: np.ndarray) -> np.ndarray:
            return (self._predict_ordinal(matrix) >= threshold).astype(int)

        if self._anchor is None:
            self._anchor = anchor_tabular.AnchorTabularExplainer(
                class_names=["Dưới ngưỡng sàng lọc", "Từ ngưỡng sàng lọc trở lên"],
                feature_names=[FEATURES[name].label for name in FEATURE_NAMES],
                train_data=self._ordinal_background(),
                categorical_names=ORDINAL_CATEGORICAL_NAMES,
            )
        row = self._ordinal_instance(instance)
        np.random.seed(config.RANDOM_STATE)  # anchor-exp dùng bộ sinh số ngẫu nhiên toàn cục
        result = self._anchor.explain_instance(row, predict, threshold=precision)
        decision = int(predict(row.reshape(1, -1))[0])
        return {
            "rule": list(result.names()),
            "decision": self._anchor.class_names[decision],
            "precision": float(result.precision()),
            "coverage": float(result.coverage()),
        }


def plain_language(explanation: Explanation, top_k: int = 3) -> list[str]:
    """Vài câu tiếng Việt tóm tắt lời giải thích (không cần LLM).

    Chỉ nêu yếu tố đi đúng hướng khuyến cáo y khoa; bảng đóng góp đầy đủ vẫn có trong ``to_frame``.
    """
    lines = []
    up = explanation.reasons_up[:top_k]
    down = explanation.reasons_down[:top_k]
    if up:
        parts = ", ".join(f"{c.label.lower()} ({c.value_text}, {signed_pp(c.contribution)} điểm %)" for c in up)
        lines.append(f"Yếu tố làm **tăng** nguy cơ nhiều nhất: {parts}.")
    if down:
        parts = ", ".join(f"{c.label.lower()} ({c.value_text}, {signed_pp(c.contribution)} điểm %)" for c in down)
        lines.append(f"Yếu tố làm **giảm** nguy cơ nhiều nhất: {parts}.")
    lines.append(
        f"Cộng tất cả các tác động vào mức trung bình của nhóm tham chiếu ({pct(explanation.base_value)}) "
        f"sẽ ra đúng nguy cơ ước tính {pct(explanation.probability)}."
    )
    return lines
