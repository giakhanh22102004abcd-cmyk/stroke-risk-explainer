"""Động mạch giãn ra theo mỗi nhịp tim: người trẻ giãn nhiều, người già giãn ít, đúng như đo được trên người thật."""

from __future__ import annotations

import math
import re

from test_mechanism import SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
AGE = SCENE[SCENE.index("{key: 'age', seconds"):SCENE.index("organ('air', ")]


def number(pattern: str, text: str) -> float:
    return float(re.search(pattern, text).group(1))


def peak() -> float:
    """Đỉnh của một nhịp, tính lại đúng công thức mà card đồ hoạ dùng."""
    top, fall, rise = map(float, re.search(r"return ([\d.]+) \* exp\(-w \* ([\d.]+)\) \* smoothstep\(0\., ([\d.]+), w\)", VESSEL).groups())
    step = lambda x: min(1, x / rise) ** 2 * (3 - 2 * min(1, x / rise))
    return max(top * math.exp(-w / 1000 * fall) * step(w / 1000) for w in range(1000))


def test_the_ageing_aorta_stretches_as_much_as_it_does_in_people():
    """Redheuil và cộng sự 2010, tiết diện động mạch chủ lên giãn mỗi nhịp: tuổi 20-29 là 33% (độ lệch chuẩn 10), tuổi 60-69 là 9% (độ lệch chuẩn 4)."""
    press, supple = number(r"look: body\(.*?press: (\.\d+)", AGE), number(r"supple: (\.\d+) \* \(1 - old\)", AGE)
    young, old = (100 * ((1 + stretch * peak()) ** 2 - 1) for stretch in (press + supple, press))
    assert abs(young - 33) < 5 and abs(old - 9) < 2
    assert "(uPress + uSupple * smoothstep(.05, .10, girth)) * girth * beatAt(flow)" in SCENE


def test_the_still_picture_shows_the_old_artery():
    """Khung đứng yên trên phiếu của bác sĩ dừng sau khi mạch đã cứng hẳn và trước khi máy quay lùi ra."""
    rest, (start, end), leave = number(r"rest: ([\d.]+)", AGE), re.search(r"old = span\(t, ([\d.]+), ([\d.]+)\)", AGE).groups(), number(r"\}\], \[([\d.]+), \{x", AGE)
    assert float(start) < float(end) < rest < leave


def test_a_stiff_neck_artery_moves_less_than_a_healthy_one():
    """Ghi "thành mạch cứng" mà mạch lại phồng mạnh hơn bình thường thì hình nói ngược với chữ."""
    keep, gain = map(float, re.search(r"swell = uPress \* \(1\. - (\.\d+) \* min\(1\., uHard \* ([\d.]+)\)\) \* beatAt", VESSEL).groups())
    calm = number(r"breath: 1, press: (\.\d+)", SCENE)
    for key in ("kidney_disease", "age"):
        look = re.search(rf"\n\s+{key}: \{{look: \{{(.*?)\}}", SCENE).group(1)
        press, hard = number(r"press: (\.\d+)", look), number(r"hard: (\.?\d+)", look)
        assert press * (1 - keep * min(1, hard * gain)) < calm
