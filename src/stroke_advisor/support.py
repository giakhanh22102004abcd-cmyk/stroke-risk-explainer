"""Hồ sơ hiếm gặp: con số nguy cơ dựa trên quá ít người giống hồ sơ này trong dữ liệu đã học.

Kiểm tra "ngoài khoảng dữ liệu" (``out_of_training_range``) chỉ xét từng chỉ số riêng lẻ. Một hồ sơ có thể có mọi
chỉ số đều bình thường mà *tổ hợp* của chúng vẫn hiếm: một người 21 tuổi mang 6 bệnh nền. Trong dữ liệu phát triển
chỉ có 17 người 18-29 tuổi mang từ 6 bệnh nền trở lên, và 12 người trong số đó từng đột quỵ. Mô hình học đúng điều
đó nên cho những hồ sơ này nguy cơ rất cao, nhưng con số dựa trên vài chục câu trả lời khảo sát, nên phải đi kèm
lời cảnh báo thay vì đứng một mình ở đầu danh sách.

Cách làm: đếm số bệnh nền đã được chẩn đoán (8 bệnh hỏi trong hồ sơ), chia tuổi thành 7 nhóm, rồi đếm trong dữ liệu
phát triển có bao nhiêu người cùng nhóm tuổi và cùng số bệnh nền. Ô nào có ít hơn ``MIN_SUPPORT`` người thì hồ sơ
rơi vào ô đó là "hiếm gặp". Bảng đếm được tính lúc huấn luyện và lưu trong ``engine.metadata["support"]``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from .formatting import vi_number

# Ô có ít hơn chừng này người trong dữ liệu phát triển thì coi là hiếm gặp. Với 200 người, một tỉ lệ đột quỵ 10%
# có khoảng tin cậy 95% rộng khoảng ±4 điểm %; dưới mức đó con số của ô chủ yếu là nhiễu của vài câu trả lời.
MIN_SUPPORT = 200

# Tám bệnh nền hỏi trong hồ sơ. "Có" nghĩa là đã từng được chẩn đoán; tiền đái tháo đường và "Không rõ" không tính.
CONDITIONS = (
    "hypertension", "high_cholesterol", "diabetes", "heart_attack",
    "coronary_disease", "kidney_disease", "copd", "depression",
)
_YES_TEXT = ("high_cholesterol", "diabetes")   # hai biến này ghi "yes"/"no"/...; sáu biến còn lại ghi 0/1
# Năm chẩn đoán hay vắng nhất trong tệp của phòng nhân sự (khám sức khỏe định kỳ thường chỉ đo huyết áp, đường huyết).
DIAGNOSIS_COLUMNS = ("heart_attack", "coronary_disease", "kidney_disease", "copd", "depression")

# Nhóm tuổi (cận dưới, cận trên, nhãn). Dữ liệu gộp mọi người từ 80 tuổi trở lên thành 80.
AGE_BANDS = (
    (18, 29, "18–29"), (30, 39, "30–39"), (40, 49, "40–49"), (50, 59, "50–59"),
    (60, 69, "60–69"), (70, 79, "70–79"), (80, math.inf, "từ 80"),
)


def age_band(age: float) -> str:
    """Nhãn nhóm tuổi của một tuổi (tuổi dưới 18 xếp vào nhóm trẻ nhất)."""
    for _, upper, label in AGE_BANDS:
        if age <= upper:
            return label
    return AGE_BANDS[-1][2]


def condition_count(profile: Mapping[str, Any]) -> int:
    """Số bệnh nền đã được chẩn đoán trong một hồ sơ (0..8)."""
    return sum(
        (profile[name] == "yes") if name in _YES_TEXT else (int(profile[name]) == 1)
        for name in CONDITIONS
    )


def condition_counts(frame: pd.DataFrame) -> np.ndarray:
    """:func:`condition_count` cho mọi dòng của một DataFrame đúng lược đồ."""
    total = np.zeros(len(frame), dtype=int)
    for name in CONDITIONS:
        column = frame[name]
        total += (column.astype(object) == "yes").to_numpy() if name in _YES_TEXT else (column.to_numpy() == 1)
    return total


def support_table(frame: pd.DataFrame) -> dict[str, Any]:
    """Đếm số hồ sơ theo nhóm tuổi x số bệnh nền trên dữ liệu phát triển (``frame`` đúng lược đồ)."""
    counts = condition_counts(frame)
    bands = frame["age"].map(age_band).to_numpy()
    table = {label: [0] * (len(CONDITIONS) + 1) for *_, label in AGE_BANDS}
    for label, count in zip(bands, counts):
        table[label][int(count)] += 1
    return {"min_support": MIN_SUPPORT, "n": len(frame), "counts": table}


def support(profile: Mapping[str, Any], table: Mapping[str, Any] | None) -> int | None:
    """Số người trong dữ liệu phát triển cùng nhóm tuổi và cùng số bệnh nền với hồ sơ; ``None`` nếu chưa có bảng."""
    if not table:
        return None
    return int(table["counts"][age_band(float(profile["age"]))][condition_count(profile)])


def is_rare(profile: Mapping[str, Any], table: Mapping[str, Any] | None) -> bool:
    count = support(profile, table)
    return count is not None and count < table.get("min_support", MIN_SUPPORT)


def rare_note(profile: Mapping[str, Any], table: Mapping[str, Any] | None, short: bool = False) -> str | None:
    """Lời cảnh báo cho hồ sơ hiếm gặp, hoặc ``None`` nếu hồ sơ không hiếm (hay engine chưa có bảng đếm).

    ``short``: bản gọn cho cột ghi chú của bảng kết quả, nơi mỗi dòng chỉ có một ô chữ."""
    if not is_rare(profile, table):
        return None
    count, conditions = support(profile, table), condition_count(profile)
    band = age_band(float(profile["age"]))
    if short:
        return (f"Hồ sơ hiếm gặp: dữ liệu đã học chỉ có {vi_number(count, 0)} người tuổi {band} mang {conditions}/8 "
                "bệnh nền, con số kém tin cậy; kiểm tra lại các ô bệnh nền.")
    who = "không có ai" if count == 0 else f"chỉ có {vi_number(count, 0)} người"
    return (f"Hồ sơ hiếm gặp: trong {vi_number(table['n'], 0)} hồ sơ phần mềm đã học, {who} ở tuổi {band} có "
            f"{conditions}/8 bệnh nền như hồ sơ này, nên con số nguy cơ kém tin cậy. Nên kiểm tra lại các ô bệnh nền; "
            "nếu đúng như khai, người này cần được bác sĩ đánh giá trực tiếp thay vì dựa vào con số.")


# --- Tệp thiếu cột bệnh nền ----------------------------------------------------------------------------
def missing_columns_effect(predict, X: pd.DataFrame, y: np.ndarray, threshold: float) -> dict[str, Any]:
    """Độ nhạy tại ngưỡng sàng lọc khi một cột bệnh nền vắng mặt (coi như "Không" / "Không rõ" như khi đọc tệp).

    Dùng để báo cho người tải tệp biết thiếu cột thì phần mềm bỏ sót thêm bao nhiêu: tệp của phòng nhân sự thường
    chỉ có tuổi, giới tính, chiều cao, cân nặng. ``predict``: hàm DataFrame -> xác suất. Trả về
    ``{"full": ..., "each": {cột: ...}, "all": ...}`` (tỉ lệ 0..1).
    """
    from .schema import FEATURES

    positive = np.asarray(y) == 1

    def recall(frame: pd.DataFrame) -> float:
        return float((np.asarray(predict(frame)) >= threshold)[positive].mean())

    def without(names: tuple[str, ...]) -> pd.DataFrame:
        frame = X.copy()
        for name in names:
            frame[name] = FEATURES[name].blank if FEATURES[name].blank is not None else FEATURES[name].default
        return frame

    return {"full": recall(X), "each": {name: recall(without((name,))) for name in CONDITIONS},
            "diagnoses": recall(without(DIAGNOSIS_COLUMNS)), "all": recall(without(CONDITIONS)),
            "threshold": float(threshold), "n": int(len(X))}
