"""Quy ước trực quan hoá dùng chung cho báo cáo (matplotlib) và ứng dụng (Plotly).

Màu không được chọn theo cảm tính: mỗi màu làm đúng một nhiệm vụ.

* Định danh (2 lớp)   xanh ``SERIES[0]`` = không đột quỵ, cam ``SERIES[1]`` = đột quỵ
* Độ lớn              một sắc xanh duy nhất
* Phân cực            xanh <-> đỏ, điểm giữa là xám trung tính
* Trạng thái          thang cố định tốt/cảnh báo/nghiêm trọng, luôn đi kèm nhãn chữ

Hai cặp màu định danh và phân cực đã được kiểm tra tách biệt cho người mù màu
(deuteranopia/protanopia) và độ tương phản.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch, Rectangle

# --- Bảng màu ----------------------------------------------------------------
SURFACE = "#ffffff"
PAGE = "#f9f9f9"
INK = "#191919"            # chữ chính
INK_MUTED = "#666666"      # chữ phụ: trục, chú giải
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
DEEMPHASIS = "#c2c2c2"     # các chuỗi làm nền khi cần nhấn mạnh một chuỗi

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
NO_STROKE, STROKE = SERIES[0], SERIES[1]
ACCENT = SERIES[0]
# Ba cách xếp hạng của mục tiêu (goal.py): mô hình là chuỗi chính, hai cách đơn giản lùi lại. Cùng màu với ứng dụng web.
GOAL_MODEL, GOAL_COUNT, GOAL_AGE = "#06525c", "#a85d00", "#5f6f73"

SEQUENTIAL_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIVERGING_NEG, DIVERGING_MID, DIVERGING_POS = "#257de0", "#efefef", "#ec4647"

STATUS = {"good": "#0aac23", "warning": "#fbb315", "serious": "#f18a59", "critical": "#dc3c3d"}

DIVERGING_CMAP = LinearSegmentedColormap.from_list(
    "blue_gray_red", [DIVERGING_NEG, DIVERGING_MID, DIVERGING_POS]
)
SEQUENTIAL_CMAP = LinearSegmentedColormap.from_list("blue_ramp", ["#eef5fe"] + SEQUENTIAL_BLUE)

BAR_THICKNESS_PX = 20      # thanh mảnh, không lấp đầy ô
DPI = 150


FONTS = ("Segoe UI", "Inter", "DejaVu Sans")      # phông đầu tiên có trên máy; cả ba đều đủ dấu tiếng Việt


def _installed_fonts() -> list[str]:
    import logging

    from matplotlib import font_manager

    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)   # phông dự phòng thiếu cỡ đậm: không cần báo
    present = {font.name for font in font_manager.fontManager.ttflist}
    return [name for name in FONTS if name in present] or ["sans-serif"]


def apply_style() -> None:
    """Thiết lập matplotlib: lưới mảnh và chìm, chữ dùng mực trung tính, không viền thừa."""
    plt.rcParams.update(
        {
            "figure.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "figure.dpi": DPI,
            "savefig.dpi": DPI,
            "font.family": _installed_fonts(),
            "font.size": 10,
            "text.color": INK,
            "axes.titlesize": 11,
            "axes.titleweight": "semibold",
            "axes.titlelocation": "left",
            "axes.titlepad": 10,
            "axes.labelcolor": INK_MUTED,
            "axes.labelsize": 9.5,
            "axes.edgecolor": AXIS,
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": GRID,
            "grid.linewidth": 0.7,
            "grid.linestyle": "-",
            "xtick.color": INK_MUTED,
            "ytick.color": INK_MUTED,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "lines.linewidth": 2,
            "lines.solid_capstyle": "round",
            "lines.solid_joinstyle": "round",
            "legend.frameon": False,
            "legend.fontsize": 9,
        }
    )


def bar_height(ax, n_slots: int | None = None, pixels: int = BAR_THICKNESS_PX, horizontal: bool = True) -> float:
    """Độ dày thanh (theo đơn vị dữ liệu) tương ứng với ``pixels`` điểm ảnh."""
    fig = ax.figure
    bbox = ax.get_window_extent(renderer=fig.canvas.get_renderer())
    span_px = bbox.height if horizontal else bbox.width
    limits = ax.get_ylim() if horizontal else ax.get_xlim()
    span_data = abs(limits[1] - limits[0]) or 1.0
    return min(0.8, pixels * span_data / span_px)


def round_bar_ends(ax, bars, radius_px: float = 4, horizontal: bool = True) -> None:
    """Bo tròn đầu mang dữ liệu của thanh (4px), giữ vuông ở phía đường gốc.

    Gọi sau khi đã chốt giới hạn trục và kích thước hình.
    """
    fig = ax.figure
    fig.canvas.draw()
    origin, unit = ax.transData.transform([(0, 0), (1, 1)])
    px_x, px_y = abs(unit[0] - origin[0]), abs(unit[1] - origin[1])
    for bar in list(bars):
        x, y, w, h = bar.get_x(), bar.get_y(), bar.get_width(), bar.get_height()
        color, zorder = bar.get_facecolor(), bar.get_zorder()
        bar.remove()
        if horizontal:
            r = radius_px / px_x
            left = min(x, x + w)
            start = left - r if w >= 0 else left
            patch = FancyBboxPatch(
                (start, y), abs(w) + r, h,
                boxstyle=f"round,pad=0,rounding_size={r}", mutation_aspect=px_x / px_y,
                facecolor=color, edgecolor="none", linewidth=0, zorder=zorder,
            )
            clip = Rectangle((left, y), abs(w), h, transform=ax.transData)
        else:
            r = radius_px / px_y
            bottom = min(y, y + h)
            start = bottom - r if h >= 0 else bottom
            patch = FancyBboxPatch(
                (x, start), w, abs(h) + r,
                boxstyle=f"round,pad=0,rounding_size={radius_px / px_x}", mutation_aspect=px_x / px_y,
                facecolor=color, edgecolor="none", linewidth=0, zorder=zorder,
            )
            clip = Rectangle((x, bottom), w, abs(h), transform=ax.transData)
        ax.add_patch(patch)
        patch.set_clip_path(clip)


def comma_ticks(ax, digits: int = 1, axis: str = "both") -> None:
    """Hiển thị số trên trục với dấu phẩy thập phân theo quy ước tiếng Việt."""
    from matplotlib.ticker import FuncFormatter

    formatter = FuncFormatter(lambda value, _: f"{value:.{digits}f}".replace(".", ","))
    if axis in ("x", "both"):
        ax.xaxis.set_major_formatter(formatter)
    if axis in ("y", "both"):
        ax.yaxis.set_major_formatter(formatter)


def label_box() -> dict:
    """Nền trắng mỏng sau nhãn số, để đường tham chiếu không cắt ngang chữ."""
    return dict(facecolor=SURFACE, edgecolor="none", pad=1.2)


def save(fig, path: Path | str) -> Path:
    """Lưu hình và đóng lại để giải phóng bộ nhớ."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    return path
