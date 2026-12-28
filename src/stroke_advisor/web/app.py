"""FastAPI: trang HTML cho bộ phận y tế, nhân sự và API JSON để nối với phần mềm khác.

Chạy:  python -m stroke_advisor.web serve        (xem ``__main__.py``)
"""

from __future__ import annotations

import asyncio
import gzip
import hmac
import html
import json
import math
import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, create_model
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartParser

from .. import __version__, batch, ceiling, config, content, demo_page, doctor, goal, guidelines, home_pressure, local_check, mechanism, record_reader, report
from ..formatting import pct, share_below, so, vi_number
from ..prediction_engine import BAND_LABELS, BAND_LOW, POPULATION_LABELS, PredictionEngine, WrongModelFile
from ..schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, FEATURES, GROUPS, SAMPLE_PROFILES, features_in_group
from . import db as storage
from . import access, charts, company, follow, pressure, privacy, real_list, security, service, tables

HERE = Path(__file__).resolve().parent
SESSION_COOKIE, CSRF_COOKIE = "sa_session", "sa_csrf"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
AUDIT_PER_PAGE = 100
PHOTO_PAGES_PER_HOUR = 40         # số ảnh bệnh án một người được gửi đọc mỗi giờ (mỗi lần đọc là một lần gọi tính phí)
PHOTO_READS_AT_ONCE = 2           # số lần đọc ảnh chạy cùng lúc trên máy chủ (mỗi lần giữ vài ảnh trong bộ nhớ)
API_PROFILES_PER_MINUTE = 5000    # số hồ sơ một khoá API được chấm mỗi phút

# Tệp tải lên được giữ trong bộ nhớ thay vì ghi tạm ra đĩa (mặc định của Starlette với phần lớn hơn 1 MB): ảnh bệnh
# án không bao giờ nằm trên đĩa máy chủ, kể cả khi máy tắt đột ngột. Kích thước đã bị chặn trước bởi BodyLimit.
MultiPartParser.spool_max_size = record_reader.MAX_IMAGE_BYTES + 1024 * 1024


class PackedFiles(StaticFiles):
    """Tệp tĩnh. Mã, kiểu chữ và lưới 3D được nén gzip một lần rồi giữ trong bộ nhớ, nên điện thoại mở hình 3D tải ít hơn khoảng 40%.

    Chỉ nén tệp tĩnh. Trang HTML mang mã bảo vệ biểu mẫu, nén chung với chữ do người khác gõ vào thì mã đó có thể bị dò ra (BREACH).
    Đường dẫn có ``?v=`` đổi theo phiên bản nên trình duyệt được giữ lâu dài; đường dẫn không có thì phải hỏi lại máy chủ mỗi
    lần, để lưới 3D của bản cũ không bao giờ ghép với mã của bản mới.
    """

    KINDS = {".js", ".css", ".svg", ".md"}

    def __init__(self, **options: Any) -> None:
        super().__init__(**options)
        self._packed: dict[tuple[str, float, int], bytes] = {}

    def _pack(self, path: str, modified: float, size: int) -> bytes:
        key = (path, modified, size)
        if key not in self._packed:
            self._packed[key] = gzip.compress(Path(path).read_bytes(), 6, mtime=0)
        return self._packed[key]

    async def get_response(self, path: str, scope: Any) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code not in (200, 304):
            return response
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if b"v=" in scope.get("query_string", b"") else "no-cache"
        if Path(path).suffix not in self.KINDS:
            return response
        response.headers["Vary"] = "Accept-Encoding"
        asked = Headers(scope=scope)
        if not isinstance(response, FileResponse) or scope["method"] != "GET" or "range" in asked or "gzip" not in asked.get("accept-encoding", ""):
            return response
        about = Path(response.path).stat()
        packed = Response(await run_in_threadpool(self._pack, str(response.path), about.st_mtime, about.st_size), media_type=response.media_type)
        for name in ("Cache-Control", "Vary", "Last-Modified"):
            packed.headers[name] = response.headers[name]
        packed.headers["Content-Encoding"] = "gzip"
        packed.headers["ETag"] = "W/" + response.headers["ETag"]                   # cùng nội dung, khác cách gửi
        return packed


def body_limit(path: str) -> int:
    """Kích thước thân yêu cầu lớn nhất (byte) cho từng loại đường dẫn."""
    if path == "/dot-kham/moi" or path.endswith("/thay-tep"):
        return MAX_UPLOAD_BYTES + 1024 * 1024
    if path == "/cham-nhanh/anh":
        return record_reader.MAX_IMAGES * record_reader.MAX_IMAGE_BYTES + 1024 * 1024
    if path.startswith("/api/"):
        return 4 * 1024 * 1024        # 1.000 hồ sơ JSON chỉ cỡ 1 MB
    return 256 * 1024                 # biểu mẫu thường: đăng nhập, phiếu khám, chấm một người

_CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
MECHANISM_ASSETS = "/static/mechanism/"
_REPORT_CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:"

NOTICES = {
    "da-luu": "Đã lưu.",
    "cap-nhat": "Đã cập nhật trạng thái.",
    "da-ghi-duyet": "Đã ghi kết quả của bác sĩ.",
    "da-doi-cau": "Đã đổi. Trang của bệnh nhân dùng câu mới từ bây giờ.",
    "da-giu-cau": "Đã ghi: bác sĩ đồng ý giữ câu cũ.",
    "da-bo-duyet": "Đã bỏ lần duyệt đó. Câu sửa theo lần đó cũng trở về câu gốc.",
    "mat-khau": "Đã đổi mật khẩu.",
    "doi-mat-khau": "Đây là lần đăng nhập đầu tiên hoặc mật khẩu vừa được đặt lại: hãy đổi mật khẩu để tiếp tục.",
    "da-xoa": "Đã xoá đợt khám và toàn bộ dữ liệu của đợt đó.",
    "da-thay-tep": "Đã chấm lại đợt khám bằng tệp đã sửa.",
    "suat-kham": "Đã lập lại danh sách mời khám.", "tinh-tuoi": "Đã xếp lại danh sách.",
    "da-ghi-moi": "Đã ghi \"Đã mời khám\" cho mọi người trong diện mời chưa được liên hệ.",
    "thu-hoi": "Đã thu hồi khoá API.",
    "da-dang-xuat": "Đã đăng xuất.",
    "da-ghi-kham": "Đã ghi kết quả khám.",
    "kham-xong": "Đã ghi kết quả khám. Không còn ai chờ khám trong đợt này.",
    "da-bo-qua": "Đã ghi là không đến khám.",
    "da-nhap": "Đã lưu bệnh nhân. Bấm từng bệnh để xem trên cơ thể, hoặc mở trang riêng cho họ.",
    "da-dong-trang": "Đã đóng trang riêng của bệnh nhân. Đường dẫn cũ không mở được nữa.",
    "da-sua": "Đã sửa hồ sơ. Trang riêng của bệnh nhân cũng đổi theo.",
    "da-xoa-nguoi": "Đã xoá bệnh nhân. Trang riêng của họ không mở được nữa.",
    "da-hoi": "Đã ghi câu trả lời.",
    "da-tra-loi": "Đã ghi là đã trả lời họ.",
    "da-xu-ly": "Đã xong yêu cầu của bệnh nhân.",
    "da-dong-y": "Đã ghi nhận sự đồng ý.",
    "da-dat-quyen": "Đã lưu ai xem được đợt này và hạn giữ hồ sơ.",
    "da-xoa-het-han": "Đã xoá các hồ sơ hết hạn.",
}

_CODE = TypeAdapter(int)         # mã đợt, mã người trên đường dẫn

AUDIT_LABELS = {
    "dang_nhap": "Đăng nhập", "dang_nhap_sai": "Đăng nhập sai", "dang_xuat": "Đăng xuất",
    "tao_dot_kham": "Tạo đợt khám", "xem_dot_kham": "Xem đợt khám", "xem_phan_tich": "Xem phân tích đợt khám", "xem_trang_cong_ty": "Xem trang gửi công ty", "xem_nguoi": "Xem hồ sơ một người",
    "xem_danh_sach_kham": "Xem danh sách khám", "xem_phieu_kham": "Xem phiếu khám",
    "ghi_ket_qua_kham": "Ghi kết quả khám",
    "cap_nhat_trang_thai": "Cập nhật trạng thái", "tai_ve": "Tải tệp kết quả", "xoa_dot_kham": "Xoá đợt khám",
    "thay_tep": "Thay tệp đợt khám", "suat_kham": "Đặt số suất khám", "tinh_tuoi": "Đổi cách xếp thứ tự",
    "cham_mot_nguoi": "Phân tích một hồ sơ", "doc_anh_benh_an": "Đọc ảnh bệnh án",
    "nhap_benh_nhan": "Nhập một bệnh nhân", "sua_benh_nhan": "Sửa hồ sơ bệnh nhân", "xoa_benh_nhan": "Xoá hồ sơ bệnh nhân",
    "tao_trang_benh_nhan": "Mở trang riêng cho bệnh nhân",
    "dong_trang_benh_nhan": "Đóng trang riêng của bệnh nhân", "benh_nhan_mo_trang": "Bệnh nhân mở trang của mình", "benh_nhan_chon_viec": "Bệnh nhân chọn việc làm trước",
    "benh_nhan_nho_lai": "Bệnh nhân trả lời câu hỏi sau phim", "do_phim": "Đo xem phim có giúp không",
    "hoi_tham": "Hỏi thăm bệnh nhân", "xem_hoi_tham": "Xem danh sách hỏi thăm", "benh_nhan_tra_loi": "Bệnh nhân báo về việc đã chọn",
    "ghi_huyet_ap": "Ghi huyết áp đo ở nhà",
    "xin_ve_ho_so": "Bệnh nhân xin về hồ sơ của mình", "xu_ly_yeu_cau": "Xử lý yêu cầu về hồ sơ", "ghi_dong_y": "Ghi nhận sự đồng ý",
    "ghi_duyet": "Ghi kết quả bác sĩ duyệt", "sua_cau": "Xử lý câu bác sĩ muốn sửa", "bo_duyet": "Bỏ một lần bác sĩ duyệt",
    "sao_luu": "Tải bản sao lưu", "phuc_hoi": "Phục hồi từ bản sao lưu",
    "quyen_va_han": "Đổi người xem được, hạn giữ",
    "bao_cao": "Mở báo cáo in được", "tao_tai_khoan": "Tạo tài khoản",
    "khoa_tai_khoan": "Khoá tài khoản", "mo_khoa_tai_khoan": "Mở khoá tài khoản",
    "dat_lai_mat_khau": "Đặt lại mật khẩu", "doi_mat_khau": "Đổi mật khẩu", "tao_khoa_api": "Tạo khoá API",
    "thu_hoi_khoa_api": "Thu hồi khoá API", "api_cham": "API: chấm hồ sơ", "api_doc": "API: đọc đợt khám",
    "api_cap_nhat": "API: cập nhật trạng thái",
}


@dataclass(frozen=True)
class Settings:
    database: Path
    secure_cookies: bool = False   # cookie luôn đòi HTTPS; để tắt thì chỉ đòi khi người dùng đang vào bằng HTTPS
    webfonts: bool = True          # tắt khi máy chủ không ra được Internet: trang dùng phông hệ thống
    backups: Path | None = None    # nơi để bản sao lưu hằng ngày; None là chưa bật (lệnh serve tự bật)

    @classmethod
    def from_env(cls) -> "Settings":
        flag = lambda name, default: config.setting(name, default).strip().lower() not in ("0", "false", "no", "off")  # noqa: E731
        return cls(
            database=Path(config.setting("STROKE_WEB_DB", str(config.PROJECT_ROOT / "instance" / "stroke_web.db"))),
            secure_cookies=flag("STROKE_WEB_SECURE_COOKIES", "0"),
            webfonts=flag("STROKE_WEB_WEBFONTS", "1"),
            backups=Path(folder) if (folder := config.setting("STROKE_WEB_BACKUPS", "")) else None,
        )


class LoginRequired(Exception):
    pass


class PasswordChangeRequired(Exception):
    pass


class Forbidden(Exception):
    pass


# --- Mô hình API -------------------------------------------------------------------
_EXAMPLE = {"id": "NV0042", **SAMPLE_PROFILES["Nam 58 tuổi, tăng huyết áp, đang hút thuốc"]}
_MINIMAL_EXAMPLE = {"id": "NV0043", "age": 45, "gender": "Female"}   # chỉ hai trường bắt buộc


def only_here(url: str) -> bool:
    """Đường dẫn chỉ mở được trên chính máy đang chạy ứng dụng, gửi cho ai cũng không vào được."""
    return urlsplit(url).hostname in ("127.0.0.1", "localhost", "::1", "testserver")


def qr_code(url: str) -> str:
    """Mã QR của một đường dẫn, dạng SVG đặt thẳng vào trang. Rỗng khi điện thoại quét cũng không tới được, hoặc khi chưa cài
    segno."""
    if only_here(url):
        return ""
    try:
        import segno
    except ImportError:
        return ""
    # omitsize: để viewBox thay cho cỡ cố định, nếu không thì đổi cỡ bằng CSS sẽ cắt mất một phần mã. Viền 4 ô theo chuẩn.
    return segno.make(url, error="m").svg_inline(border=4, omitsize=True, dark="#063c44", light="#ffffff")


def field_doc(name: str) -> str:
    """Mô tả một trường của hồ sơ cho tài liệu API, sinh từ lược đồ: ý nghĩa, giá trị hợp lệ, bỏ trống thì sao."""
    feature = FEATURES[name]
    if feature.kind == "numeric":
        text = f"{feature.label} ({feature.unit}), từ {feature.minimum:g} đến {feature.maximum:g}"
        blank = "bỏ trống thì phần mềm dùng mức ở giữa của dữ liệu đã học"
    else:
        text = feature.label + ": " + "; ".join(f"{value!r} = {label}" for value, label in feature.options.items())
        blank = (f"bỏ trống = {feature.options[feature.blank]}" if feature.blank is not None
                 else f"bỏ trống được coi là {feature.options[feature.default]}")
    if name in service.REQUIRED_FIELDS:
        return f"BẮT BUỘC. {text}."
    return f"{text}. Không bắt buộc: {blank}."


# Hồ sơ gửi lên API: đủ các trường của lược đồ, chỉ tuổi và giới tính là bắt buộc. Kiểu để mở (Any) vì API nhận cả
# cách ghi của tệp mẫu ("Nam", "Có", "28,5"); việc kiểm tra từng giá trị do lược đồ làm, lỗi trả riêng từng hồ sơ.
Profile = create_model(
    "Profile",
    __config__=ConfigDict(extra="allow"),
    id=(Any, Field(None, description="Mã tuỳ ý để đối chiếu; được trả lại nguyên vẹn.")),
    **{name: (Any, Field(None, description=field_doc(name))) for name in FEATURE_NAMES},
    **{name: (Any, Field(None, description=f"{label}: 1 = Có. Không phải đầu vào của mô hình, không làm đổi con số; có thì được mời trước."))
       for name, label in service.AHEAD.items()},
)
Environment = create_model(
    "Environment",
    __config__=ConfigDict(extra="forbid"),
    **{name: (float | None, Field(None, description=field_doc(name))) for name in ENVIRONMENT_FEATURES},
)


class ScoreRequest(BaseModel):
    profiles: list[Profile] = Field(
        ..., description=f"Mỗi phần tử một người: {len(FEATURE_NAMES)} trường như tệp mẫu, chỉ 'age' và 'gender' là "
                         "bắt buộc; thêm 'id' tuỳ ý để đối chiếu.",
        examples=[[_EXAMPLE, _MINIMAL_EXAMPLE]])
    environment: Environment | None = Field(
        None, description="Số đo môi trường của địa bàn, dùng cho những hồ sơ không có số riêng. Mọi trường đều tuỳ chọn.")
    explain: bool = Field(True, description="Kèm các yếu tố làm tăng, giảm nguy cơ nhiều nhất.")
    population: str = Field(
        "all", description="Bộ ngưỡng chia nhóm và đánh dấu mời khám: " + "; ".join(
            f"'{key}' = {label}" for key, label in POPULATION_LABELS.items())
        + ". Con số nguy cơ không đổi, chỉ hai vạch chia nhóm đổi. Mặc định 'all', như trang Chấm nhanh.")


class StatusUpdate(BaseModel):
    status: str = Field(..., description="Một trong: " + ", ".join(service.STATUS_LABELS))
    note: str | None = Field(None, description="Ghi chú theo dõi (thay ghi chú cũ).")
    outcome: str | None = Field(None, description="Kết quả khám chuyên sâu: " + ", ".join(service.OUTCOME_LABELS)
                                + '; chuỗi rỗng để xoá. Có kết quả thì trạng thái thành da_kham.')


def create_app(settings: Settings | None = None, engine: PredictionEngine | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    database = storage.Database(settings.database)
    throttle = security.LoginThrottle()                              # theo tên đăng nhập
    ip_throttle = security.LoginThrottle(limit=security.IP_LIMIT)    # theo địa chỉ IP, ngưỡng cao hơn
    photo_quota = security.RateLimit(PHOTO_PAGES_PER_HOUR, 3600.0)
    api_quota = security.RateLimit(API_PROFILES_PER_MINUTE, 60.0)
    photo_slots = asyncio.Semaphore(PHOTO_READS_AT_ONCE)
    engine_lock = threading.Lock()
    state: dict[str, Any] = {"engine": engine, "own": {}}

    app = FastAPI(title="Stroke Risk Explainer - API sàng lọc cho doanh nghiệp", version=__version__,
                  docs_url=None, redoc_url=None, openapi_url="/api/v1/openapi.json")
    app.state.db, app.state.settings = database, settings
    # Đọc ảnh bệnh án gọi một dịch vụ ngoài: để ở app.state cho kiểm thử thay bằng bản giả, không gọi mạng.
    app.state.read_record, app.state.reader_status = record_reader.read_record, record_reader.status
    app.mount("/static", PackedFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")

    # --- Dùng chung ---------------------------------------------------------------
    def get_engine() -> PredictionEngine:
        with engine_lock:
            if state["engine"] is None:
                try:
                    state["engine"] = PredictionEngine.load()
                except FileNotFoundError as error:
                    raise HTTPException(503, "Chưa có mô hình trên máy chủ. Chạy: python scripts/run_pipeline.py") from error
                except WrongModelFile as error:
                    raise HTTPException(503, str(error)) from error
            return state["engine"]

    def goal_evidence() -> dict[str, Any] | None:
        """Bằng chứng của mục tiêu, chỉ khi nó được đo trên đúng mô hình đang chạy; không có thì các trang không nêu."""
        engine = get_engine()
        with engine_lock:
            if "goal" not in state:
                state["goal"] = goal.load(engine)
            return state["goal"]

    def young_note(engine: PredictionEngine, age: float | None = None) -> str:
        """Cảnh báo nhóm Thấp ở người trẻ, bằng số đo trên đúng quần thể của bộ ngưỡng đang dùng khi có."""
        at = ((goal_evidence() or {}).get("at_screening") or {}).get(engine.population) or {}
        among = "người đang đi làm" if engine.population == goal.EMPLOYED else ""
        return content.young_low_note(engine.metadata, age, at.get("by_age"), among)

    def goal_view(here: str = "") -> dict[str, Any]:
        """Mục tiêu viết sẵn cho trang Tiêu chí. Phần kết quả vắng mặt khi chưa có bằng chứng. ``here``: nơi này tự đo được gì."""
        evidence = goal_evidence()
        view: dict[str, Any] = {"question": goal.QUESTION, "audience": goal.AUDIENCE, "decision": goal.DECISION,
                                "not_for": goal.NOT_FOR, "criteria": [], "headline": "", "where": "", "boundary": "",
                                "chart": None}
        if evidence:
            rows = goal.criteria(evidence, here)
            view.update(criteria=rows, met=sum(item.verdict == goal.MET for item in rows),
                        score=Markup(demo_page.scorecard(evidence, here)), headline=goal.headline(evidence),
                        where=goal.where_it_helps(evidence), boundary=goal.boundary(evidence),
                        chart=charts.capacity(evidence))
        return view

    def client_ip(request: Request) -> str:
        return request.client.host if request.client else ""

    def log(request: Request, user: Any, action: str, detail: str = "") -> None:
        database.log(user, action, detail, client_ip(request))

    def current_user(request: Request) -> Any:
        token = request.cookies.get(SESSION_COOKIE)
        return database.session_user(token) if token else None

    def require_user(request: Request) -> Any:
        user = current_user(request)
        if user is None:
            raise LoginRequired()
        request.state.user = user
        if user["must_change_password"] and request.url.path not in ("/tai-khoan", "/tai-khoan/mat-khau", "/dang-xuat"):
            raise PasswordChangeRequired()
        gate(request, user)
        return user

    def gate(request: Request, user: Any) -> None:
        """Cửa duy nhất vào một đợt khám. Đường dẫn nào có mã đợt hay mã người cũng qua đây, kể cả đường dẫn thêm sau này; ai không được
        giao đợt đó thì như thể đợt không có."""
        found = {}
        for name in ("campaign_id", "person_id"):
            try:            # đọc mã đúng như FastAPI đọc cho trang: "5.0" hay "+5" cũng là 5, nên không lách qua cửa được
                found[name] = _CODE.validate_python(request.path_params[name])
            except (KeyError, ValidationError):
                continue    # không có mã, hoặc không phải một số: trang tự từ chối
        if found:
            with database.connect() as conn:
                if not access.may_open(conn, user, **found):
                    raise HTTPException(404, "Không tìm thấy.")

    def require_admin(user: Any = Depends(require_user)) -> Any:
        if user["role"] != storage.ROLE_ADMIN:
            raise Forbidden()
        return user

    def check_csrf(request: Request, token: str) -> None:
        expected = request.cookies.get(CSRF_COOKIE, "")
        if not expected or not hmac.compare_digest(expected, token or ""):
            raise HTTPException(400, "Biểu mẫu đã hết hạn. Hãy tải lại trang rồi gửi lại.")

    def render(request: Request, name: str, status_code: int = 200, amended: bool = True, **context: Any) -> HTMLResponse:
        """``amended``: thay những câu bác sĩ đã sửa vào trang (doctor.amend)."""
        notice = NOTICES.get(request.query_params.get("tb", ""), "")
        results = database.reviews()
        holding = doctor.approval(results)
        context.update(reviewed=doctor.said_by(holding) or mechanism.reviewed_text(), checked=bool(holding or mechanism.REVIEWS))
        context.setdefault("user", getattr(request.state, "user", None) or current_user(request))
        if context["user"] is not None:                 # con số cạnh "Hỏi thăm" trên thanh của mọi trang
            with database.connect() as conn:
                context["asks"] = follow.waiting(conn, context["user"]) + privacy.count(conn, context["user"])
        context.update(request=request, csrf=request.state.csrf, notice=notice, settings=settings)
        page = templates.TemplateResponse(request, name, context, status_code=status_code)
        changes = doctor.swaps(results) if amended else {}
        return HTMLResponse(doctor.amend(bytes(page.body).decode("utf-8"), changes), status_code) if changes else page

    def redirect(url: str) -> RedirectResponse:
        return RedirectResponse(url, status_code=303)

    def api_user(request: Request) -> Any:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith("bearer "):
            raise HTTPException(401, "Thiếu khoá API: gửi kèm tiêu đề 'Authorization: Bearer <khoá>'.")
        user = database.api_key_user(header[7:].strip())
        if user is None:
            raise HTTPException(401, "Khoá API không hợp lệ hoặc đã bị thu hồi.")
        if user["must_change_password"]:
            raise HTTPException(403, "Tài khoản đang phải đổi mật khẩu (ví dụ vừa được quản trị đặt lại): đăng "
                                     "nhập trang web, đổi mật khẩu rồi tạo khoá API mới.")
        gate(request, user)
        return user

    templates.env.filters["json_vi"] = lambda value, indent=None: json.dumps(value, ensure_ascii=False, indent=indent)
    templates.env.globals.update(
        version=__version__, band_labels=BAND_LABELS, status_labels=service.STATUS_LABELS, outcome_labels=service.OUTCOME_LABELS,
        role_labels=storage.ROLE_LABELS, audit_labels=AUDIT_LABELS, pct=pct, vi_number=vi_number,
        local_text=storage.local_text, time_frame_note=report.PLAIN_NOTES[0], sources=content.SOURCES,
        score_meaning=service.SCORE_MEANING, data_origin=service.DATA_ORIGIN, n_features=len(FEATURE_NAMES),
        required_fields=service.REQUIRED_FIELDS, context_features=guidelines.PROXY_FEATURES,
        ruler=service.ruler_position, ruler_screening=service.RULER_SCREENING, ruler_high=service.RULER_HIGH,
        invite_note=service.invite_note, demo_slots=service.DEMO_SLOTS, demo_file=service.DEMO_FILE, answers=follow.ANSWERS, phone_text=follow.phone_text,
    )
    templates.env.filters["input_value"] = service.input_value
    templates.env.filters["so"] = so
    templates.env.filters["phone_tables"] = tables.label_cells

    def mechanism_parts(present: Any = (), profile: Any = None, lobby: bool = False) -> dict[str, Any]:
        """Khối 3D và phần nguồn y khoa của nó. ``present``: bệnh của một người (:func:`service.illnesses`), để trống là mọi bệnh.
        ``profile``: hồ sơ của người đó, để vẽ dáng người theo giới tính và BMI."""
        build = mechanism.build_of(profile) if profile else None
        return {"mechanism_html": Markup(mechanism.section_html(MECHANISM_ASSETS, present, build=build, lobby=lobby)),
                "mechanism_sources": Markup(mechanism.sources_html())}

    def field_groups() -> list[tuple[str, list[Any]]]:
        """(tên nhóm, các trường của nhóm) theo lược đồ: biểu mẫu nhập hồ sơ dựng từ đây, không viết cứng trường nào."""
        return [(group, features_in_group(group)) for group in GROUPS]

    def environment_fields() -> list[Any]:
        """Các số đo môi trường (đều tuỳ chọn) cho biểu mẫu khai chung của đợt khám."""
        return [FEATURES[name] for name in ENVIRONMENT_FEATURES]

    # --- Bảo mật cho mọi phản hồi -------------------------------------------------------
    def only_https(request: Request) -> bool:
        """Vào bằng HTTPS thì cookie cũng chỉ đi qua HTTPS. Sau reverse proxy, máy chủ biết điều này nhờ ``X-Forwarded-Proto`` từ proxy đã khai."""
        return settings.secure_cookies or request.url.scheme == "https"

    def rotate_csrf(request: Request, response: Response) -> None:
        """Mã CSRF mới khi đăng nhập và đăng xuất: một mã bị lộ hoặc bị cài sẵn trước đó không còn dùng được."""
        response.set_cookie(CSRF_COOKIE, security.new_token(), httponly=True, samesite="strict", secure=only_https(request))

    @app.middleware("http")
    async def protect(request: Request, call_next: Any) -> Response:
        request.state.csrf = request.cookies.get(CSRF_COOKIE) or security.new_token()
        response = await call_next(request)
        # Đặt lại khi chưa có hoặc rỗng (ô rỗng làm mọi biểu mẫu bị từ chối mãi), trừ khi đường dẫn đã đặt mã mới.
        rotated = any(header.startswith(f"{CSRF_COOKIE}=") for header in response.headers.getlist("set-cookie"))
        if not request.cookies.get(CSRF_COOKIE) and not rotated:
            response.set_cookie(CSRF_COOKIE, request.state.csrf, httponly=True, samesite="strict", secure=only_https(request))
        response.headers.setdefault("Content-Security-Policy", _CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if not request.url.path.startswith("/static"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(LoginRequired)
    async def to_login(request: Request, _: LoginRequired) -> Response:
        target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        return redirect(f"/dang-nhap?tiep={quote(target)}")

    @app.exception_handler(PasswordChangeRequired)
    async def to_password(request: Request, _: PasswordChangeRequired) -> Response:
        return redirect("/tai-khoan?tb=doi-mat-khau")

    @app.exception_handler(Forbidden)
    async def forbidden(request: Request, _: Forbidden) -> Response:
        return render(request, "error.html", 403, title="Không có quyền",
                      message="Trang này chỉ dành cho tài khoản quản trị.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": error.detail}, status_code=error.status_code)
        titles = {404: "Không tìm thấy trang", 400: "Yêu cầu không hợp lệ", 503: "Chưa sẵn sàng"}
        message = error.detail if error.status_code != 404 else "Đường dẫn không đúng, hoặc dữ liệu đã bị xoá."
        return render(request, "error.html", error.status_code, title=titles.get(error.status_code, "Có lỗi"),
                      message=message)

    @app.exception_handler(OverflowError)
    async def too_large_number(request: Request, _: OverflowError) -> Response:
        """Mã hoặc số trang quá lớn so với số nguyên SQLite (ví dụ /nguoi/99999999999999999999): không có dữ liệu nào
        như vậy, trả lời như không tìm thấy thay vì lỗi máy chủ."""
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "Không tìm thấy."}, status_code=404)
        return render(request, "error.html", 404, title="Không tìm thấy trang",
                      message="Đường dẫn không đúng, hoặc dữ liệu đã bị xoá.")

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError) -> Response:
        if request.url.path.startswith("/api/"):
            # Chỉ nói sai ở đâu, không nhắc lại giá trị: đó có thể là thông tin của bệnh nhân, và số vô cực thì JSON không viết được.
            wrong = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
            return JSONResponse({"detail": "Dữ liệu gửi lên không đúng dạng.", "errors": wrong}, 422)
        return render(request, "error.html", 400, title="Yêu cầu không hợp lệ",
                      message="Dữ liệu gửi lên không đúng dạng. Hãy quay lại và thử lại.")

    # --- Trang giới thiệu và đăng nhập ---------------------------------------------------
    # Mở một trang không phải HTML (JSON, PDF) thì trình duyệt tự xin tệp này
    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return FileResponse(HERE / "static" / "favicon.svg", media_type="image/svg+xml")

    @app.get("/", response_class=HTMLResponse)
    def landing(request: Request) -> Response:
        """Trang giới thiệu, cùng nội dung với trang xem thử docs/index.html: câu hỏi, câu trả lời đo được, và cơ thể 3D.
        Chưa có bằng chứng đo trên đúng mô hình đang chạy thì chỉ nêu câu hỏi và hình 3D, không nêu số nào."""
        evidence, engine = goal_evidence(), get_engine()
        if evidence is None:
            response: Response = render(request, "landing.html", **mechanism_parts())
        else:
            with engine_lock:
                if "landing" not in state:
                    state["landing"] = demo_page.app_page(engine, evidence, __version__, webfonts=settings.webfonts)
            results = database.reviews()
            who = html.escape(doctor.said_by(doctor.approval(results)) or demo_page.UNREVIEWED)
            response = HTMLResponse(doctor.amend(state["landing"].replace(demo_page.UNREVIEWED, who), doctor.swaps(results)))
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/co-che", response_class=HTMLResponse)
    def mechanism_page(request: Request) -> Response:
        """Hình 3D về cơ chế đột quỵ: kiến thức chung, không có dữ liệu của ai, nên không cần đăng nhập. ``/co-che#phong-cho``: màn hình
        phòng chờ, phim tự chạy vòng (lobby.js)."""
        return render(request, "mechanism.html", signs=Markup(mechanism.signs_html()), **mechanism_parts(lobby=True))

    @app.get("/dang-nhap", response_class=HTMLResponse)
    def login_page(request: Request, tiep: str = "") -> Response:
        if current_user(request) is not None:
            return redirect(_safe_next(tiep))
        return render(request, "login.html", next=tiep, error="")

    @app.post("/dang-nhap")
    def login(request: Request, username: str = Form(""), password: str = Form(""), csrf: str = Form(""),
              tiep: str = Form("")) -> Response:
        check_csrf(request, csrf)
        user_key, ip_key = f"u:{username.strip().lower()}", f"ip:{client_ip(request)}"
        if throttle.blocked(user_key) or ip_throttle.blocked(ip_key):
            return render(request, "login.html", 429, next=tiep,
                          error="Đăng nhập sai quá nhiều lần. Hãy đợi 5 phút rồi thử lại.")
        user = database.user_by_name(username)
        if user is None or not user["active"]:
            security.waste_password_check(password)      # trả lời chậm như khi tên có thật: không dò được tên
            known = False
        else:
            known = security.verify_password(password, user["password_hash"])
        if not known:
            throttle.fail(user_key)
            ip_throttle.fail(ip_key)
            # Không ghi nguyên văn chữ gõ vào ô tên khi tên không tồn tại: người dùng hay gõ nhầm mật khẩu vào đó.
            log(request, user, "dang_nhap_sai", "tên đăng nhập có trong hệ thống" if user is not None
                else "tên đăng nhập không tồn tại")
            return render(request, "login.html", 401, next=tiep,
                          error="Tên đăng nhập hoặc mật khẩu không đúng (hoặc tài khoản đã bị khoá).")
        throttle.reset(user_key)                         # bộ đếm theo IP giữ nguyên: một lần đúng không xoá nó
        token = database.open_session(user["id"])
        log(request, user, "dang_nhap")
        response = redirect("/tai-khoan?tb=doi-mat-khau" if user["must_change_password"] else _safe_next(tiep))
        response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", secure=only_https(request),
                            max_age=storage.SESSION_HOURS * 3600)
        rotate_csrf(request, response)
        return response

    @app.post("/dang-xuat")
    def logout(request: Request, csrf: str = Form("")) -> Response:
        check_csrf(request, csrf)
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            log(request, database.session_user(token), "dang_xuat")
            database.close_session(token)
        response = redirect("/dang-nhap?tb=da-dang-xuat")
        response.delete_cookie(SESSION_COOKIE)
        rotate_csrf(request, response)
        return response

    # --- Tổng quan và đợt khám --------------------------------------------------------------
    @app.get("/tong-quan", response_class=HTMLResponse)
    def dashboard(request: Request, user: Any = Depends(require_user)) -> Response:
        with database.connect() as conn:
            campaigns = service.campaigns_overview(conn, user)
            overdue = access.overdue(conn, user, service.SINGLES_SOURCE)
        totals = {key: sum(item[key] for item in campaigns)
                  for key in ("scored", "high", "moderate", "low", "flagged", "planned", "contacted", "examined")}
        return render(request, "dashboard.html", campaigns=campaigns, totals=totals, overdue=overdue, newcomer=not any(service.is_single(item) for item in campaigns))

    def new_campaign_context() -> dict[str, Any]:
        from . import analysis

        return {"environment_verdict": analysis.environment_verdict(get_engine().metadata),
                "guide": batch.column_guide().to_dict("records"), "max_rows": batch.MAX_ROWS,
                "environment_fields": environment_fields(), "keep_choices": access.KEEP_CHOICES, "keep_default": access.KEEP_DEFAULT,
                "populations": content.population_choices(get_engine().metadata)}

    def chosen_population(engine: PredictionEngine, value: str) -> str:
        """Bộ ngưỡng của đợt mới: lựa chọn trên biểu mẫu nếu engine có; không chọn thì lấy bộ khuyên dùng."""
        choices = [choice["key"] for choice in content.population_choices(engine.metadata)]
        if value in choices:
            return value
        return choices[0] if choices else ""

    def campaign_engine(row: Any) -> PredictionEngine:
        """Engine mang bộ ngưỡng mà đợt khám đã được chấm."""
        return get_engine().for_population(row["population"])

    @app.get("/dot-kham/moi", response_class=HTMLResponse)
    def new_campaign_page(request: Request, user: Any = Depends(require_user)) -> Response:
        return render(request, "campaign_new.html", error="", form={}, existing=None, **new_campaign_context())

    @app.post("/dot-kham/moi")
    async def new_campaign(request: Request, user: Any = Depends(require_user), csrf: str = Form(""),
                           name: str = Form(""), exam_date: str = Form(""), note: str = Form(""),
                           file: UploadFile | None = File(None), demo: str = Form(""),
                           population: str = Form(""), so_suat: str = Form(""), dong_y: str = Form(""),
                           giu: str = Form(str(access.KEEP_DEFAULT)), chi_toi: str = Form("")) -> Response:
        check_csrf(request, csrf)
        population = chosen_population(get_engine(), population)
        engine = get_engine().for_population(population)
        if demo:
            filename, data = service.demo_upload(engine)
            name = name.strip() or "Đợt thử với 50 hồ sơ mẫu"
        else:
            filename = (file.filename or "") if file is not None else ""
            data = await file.read(MAX_UPLOAD_BYTES + 1) if file is not None else b""
        submitted = await request.form()     # đã được FastAPI đọc sẵn; lấy thêm các ô môi trường theo lược đồ
        environment_raw = {field: str(submitted.get(field) or "") for field in ENVIRONMENT_FEATURES}
        form = {"name": name, "exam_date": exam_date, "note": note, "population": population, "so_suat": so_suat, "dong_y": dong_y,
                "giu": giu, "chi_toi": chi_toi, **environment_raw}
        try:
            if len(data) > MAX_UPLOAD_BYTES:
                raise service.ServiceError("Tệp lớn hơn 20 MB. Hãy tách danh sách thành nhiều tệp.")
            if not demo and dong_y != "1":
                raise service.ServiceError("Hãy đánh dấu ô xác nhận mọi người trong danh sách đã đồng ý. Chưa hỏi thì hãy hỏi trước khi tải lên.")
            environment = service.parse_environment(environment_raw)
            slots = service.parse_slots(so_suat)
            # Chấm điểm và giải thích cả tệp mất cỡ chục giây đến vài phút: chạy ở luồng riêng để các trang khác
            # (đăng nhập, phiếu khám) không phải chờ.
            campaign_id = await run_in_threadpool(
                lambda: service.import_campaign(database, engine, user=user, name=name, exam_date=exam_date,
                                                note=note, filename=filename, data=data, allow_same_file=bool(demo),
                                                environment=environment, slots=slots, consent=not demo,
                                                keep=access.parse_keep(giu), only_me=chi_toi == "1" and user["role"] != storage.ROLE_ADMIN))
        except service.ServiceError as error:
            return render(request, "campaign_new.html", 400, error=str(error), form=form,
                          existing=getattr(error, "campaign_id", None), **new_campaign_context())
        log(request, user, "tao_dot_kham", f"đợt #{campaign_id}: {name.strip()} ({filename})"
            + (f"; {slots} suất khám" if slots else "") + ("; có khai môi trường chung" if environment else "")
            + f"; ngưỡng cho {POPULATION_LABELS.get(engine.population, engine.population).lower()}"
            + ("; chỉ người tải tệp và quản trị xem được" if chi_toi == "1" else ""))
        return redirect(f"/dot-kham/{campaign_id}")

    @app.get("/tep-mau.xlsx")
    def template_excel(user: Any = Depends(require_user)) -> Response:
        return Response(batch.template_excel_bytes(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": 'attachment; filename="tep-mau-danh-sach.xlsx"'})

    @app.get("/tep-nhu-that.xlsx")
    def realistic_list(user: Any = Depends(require_user)) -> Response:
        """Danh sách như phòng nhân sự vẫn gửi (hai tầng tiêu đề, bệnh viết tắt, chữ ký) để thử tải lên."""
        return Response(real_list.workbook_bytes(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": 'attachment; filename="danh-sach-nhu-that.xlsx"'})

    @app.get("/tep-mau.csv")
    def template_file(user: Any = Depends(require_user)) -> Response:
        return Response(batch.template_frame_vi().to_csv(index=False).encode("utf-8-sig"), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="tep-mau-danh-sach.csv"'})

    def load_campaign(conn: Any, campaign_id: int) -> Any:
        row = service.campaign(conn, campaign_id)
        if row is None:
            raise HTTPException(404, "Không tìm thấy đợt khám.")
        return row

    @app.get("/dot-kham/{campaign_id}", response_class=HTMLResponse)
    def campaign_page(request: Request, campaign_id: int, nhom: str = "", trang_thai: str = "", q: str = "",
                      trang: int = 1, user: Any = Depends(require_user)) -> Response:
        chosen = service.PeopleFilter(group=nhom, status=trang_thai, query=q[:80], page=max(1, trang))
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            counts = service.stats(conn, campaign_id)
            items, total = service.people(conn, campaign_id, chosen)
            blocked = service.replace_blocked_reason(conn, campaign_id)
            duplicates = service.duplicate_codes(conn, campaign_id)
            cut_after = service.last_planned(conn, campaign_id)
            histogram = service.risk_histogram(conn, campaign_id, row["threshold_screening"], row["threshold_high"])
            who, oldest = access.who(conn, row), service.oldest_mixed_in(conn, campaign_id)
        log(request, user, "xem_dot_kham", f"đợt #{campaign_id}, trang {chosen.page}")
        pages = max(1, math.ceil(total / service.PER_PAGE))
        # Trang mở ra là danh sách mời: dưới vạch "hết suất" chỉ hiện thêm vài người, ai cần thì bấm xem hết.
        line = next((index for index, item in enumerate(items) if item["id"] == cut_after), None)
        shorten = line is not None and not (nhom or trang_thai or q) and len(items) - line > service.AFTER_CUT + 5
        return render(request, "campaign.html", campaign=row, counts=counts, people=items, total=total,
                      shorten_from=line + 1 + service.AFTER_CUT if shorten else len(items),
                      filter=chosen, pages=pages, can_replace=not blocked, duplicates=duplicates, single=service.is_single(row),
                      bands=service.band_summary(counts), errors=counts["total"] - counts["scored"],
                      environment=service.environment_items(service.stored_environment(row)),
                      notices=service.stored_notices(row), histogram=histogram, oldest=oldest, can_age=bool(oldest and service.age_step(get_engine())), aged=ceiling.told(),
                      for_company=counts["scored"] >= company.LEAST_LIST and not service.is_single(row),
                      plan=service.planner(row, counts, goal_evidence()), cut_after=cut_after,
                      verdicts=goal.VERDICTS, who=who, until=access.kept_until(row), keep_choices=access.KEEP_CHOICES,
                      population_note=content.population_note(get_engine().metadata, row["population"]))

    @app.post("/dot-kham/{campaign_id}/suat-kham")
    def save_slots(request: Request, campaign_id: int, user: Any = Depends(require_user), csrf: str = Form(""),
                   so_suat: str = Form("")) -> Response:
        """Đặt số suất khám chuyên sâu của đợt; để trống là mời mọi người vượt ngưỡng sàng lọc."""
        check_csrf(request, csrf)
        with database.connect() as conn:
            load_campaign(conn, campaign_id)
            try:
                slots = service.parse_slots(so_suat)
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
            service.set_slots(conn, campaign_id, slots)
        log(request, user, "suat_kham", f"đợt #{campaign_id}: "
            + (f"{slots} suất" if slots else "mời theo ngưỡng sàng lọc"))
        return redirect(f"/dot-kham/{campaign_id}?tb=suat-kham#suat-kham")

    @app.post("/dot-kham/{campaign_id}/tinh-tuoi")
    def save_by_age(request: Request, campaign_id: int, user: Any = Depends(require_user), csrf: str = Form(""), bat: str = Form("")) -> Response:
        """Đợt lẫn người trẻ và người già: xếp lại có tính thêm tuổi, hoặc về cách xếp thường."""
        check_csrf(request, csrf)
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            if bat and not (service.oldest_mixed_in(conn, campaign_id) and service.age_step(get_engine())):
                raise HTTPException(400, "Đợt này không cần tính thêm tuổi.")
            service.set_by_age(conn, campaign_id, bool(bat))
        log(request, user, "tinh_tuoi", f"đợt #{campaign_id}: " + ("tính thêm tuổi" if bat else "xếp thường"))
        return redirect(f"/dot-kham/{campaign_id}?tb=tinh-tuoi#suat-kham")

    @app.post("/dot-kham/{campaign_id}/ghi-da-moi")
    def invite_all(request: Request, campaign_id: int, user: Any = Depends(require_user), csrf: str = Form("")) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            load_campaign(conn, campaign_id)
            changed = service.mark_invited(conn, campaign_id, user)
        log(request, user, "cap_nhat_trang_thai", f"đợt #{campaign_id}: {so(changed)} người trong diện mời -> "
            + service.STATUS_LABELS[service.STATUS_INVITED])
        return redirect(f"/dot-kham/{campaign_id}?tb=da-ghi-moi")

    def replace_page_context(conn: Any, campaign_id: int, form: dict[str, Any] | None = None) -> dict[str, Any]:
        row = load_campaign(conn, campaign_id)
        counts = service.stats(conn, campaign_id)
        return {"campaign": row, "counts": counts, "errors": counts["total"] - counts["scored"],
                "blocked": service.replace_blocked_reason(conn, campaign_id),
                "environment_fields": environment_fields(),
                "form": form if form is not None else service.stored_environment(row)}

    @app.get("/dot-kham/{campaign_id}/thay-tep", response_class=HTMLResponse)
    def replace_page(request: Request, campaign_id: int, user: Any = Depends(require_user)) -> Response:
        with database.connect() as conn:
            context = replace_page_context(conn, campaign_id)
        return render(request, "campaign_replace.html", error="", existing=None, **context)

    @app.post("/dot-kham/{campaign_id}/thay-tep")
    async def replace_file(request: Request, campaign_id: int, user: Any = Depends(require_user),
                           csrf: str = Form(""), file: UploadFile | None = File(None)) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            load_campaign(conn, campaign_id)
        filename = (file.filename or "") if file is not None else ""
        data = await file.read(MAX_UPLOAD_BYTES + 1) if file is not None else b""
        submitted = await request.form()
        # Biểu mẫu thay tệp gửi đủ các ô môi trường (điền sẵn số đang lưu): ô để trống nghĩa là bỏ số đó.
        # Yêu cầu không mang ô môi trường nào (gọi từ nơi khác) thì giữ nguyên số đang lưu của đợt.
        has_environment = any(field in submitted for field in ENVIRONMENT_FEATURES)
        environment_raw = {field: str(submitted.get(field) or "") for field in ENVIRONMENT_FEATURES}
        try:
            if len(data) > MAX_UPLOAD_BYTES:
                raise service.ServiceError("Tệp lớn hơn 20 MB. Hãy tách danh sách thành nhiều tệp.")
            environment = service.parse_environment(environment_raw) if has_environment else None
            engine = get_engine()
            result = await run_in_threadpool(lambda: service.replace_file(database, engine, campaign_id,
                                                                          user=user, filename=filename, data=data,
                                                                          environment=environment))
        except service.ServiceError as error:
            with database.connect() as conn:
                context = replace_page_context(conn, campaign_id, environment_raw if has_environment else None)
            return render(request, "campaign_replace.html", 400, error=str(error),
                          existing=getattr(error, "campaign_id", None), **context)
        log(request, user, "thay_tep", f"đợt #{campaign_id}: {filename}, {so(result['scored'])}/{so(result['total'])} dòng chấm"
            f" được (trước {so(result['errors_before'])} dòng lỗi, nay {result['errors_after']})")
        return redirect(f"/dot-kham/{campaign_id}?tb=da-thay-tep")

    @app.post("/dot-kham/{campaign_id}/trang-thai")
    def bulk_status(request: Request, campaign_id: int, user: Any = Depends(require_user), csrf: str = Form(""),
                    ids: list[int] = Form([]), status: str = Form(""), tiep: str = Form("")) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            load_campaign(conn, campaign_id)
            try:
                changed = service.set_status(conn, campaign_id, ids, status, user)
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
        log(request, user, "cap_nhat_trang_thai",
            f"đợt #{campaign_id}: {so(changed)} người -> {service.STATUS_LABELS[status]}")
        back = _safe_next(tiep) if tiep.startswith(f"/dot-kham/{campaign_id}") else f"/dot-kham/{campaign_id}"
        return redirect(back + ("&" if "?" in back else "?") + "tb=cap-nhat")

    @app.get("/dot-kham/{campaign_id}/phan-tich", response_class=HTMLResponse)
    def analysis_page(request: Request, campaign_id: int, user: Any = Depends(require_user)) -> Response:
        from . import analysis

        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            data = analysis.campaign_analysis(conn, campaign_id, campaign_engine(row), user)
        log(request, user, "xem_phan_tich", f"đợt #{campaign_id}")
        return render(request, "analysis.html", campaign=row, a=data, check=local_check, least=company.LEAST_LIST, single=service.is_single(row))

    @app.get("/dot-kham/{campaign_id}/cho-cong-ty", response_class=HTMLResponse)
    def company_page(request: Request, campaign_id: int, user: Any = Depends(require_user)) -> Response:
        """Một trang A4 gửi công ty: cả đợt gộp lại, không có tên ai, nhóm quá nhỏ thì không nêu (``company.py``)."""
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            single = service.is_single(row)
            data = None if single else company.campaign_page(conn, campaign_id)
        if data:
            log(request, user, "xem_trang_cong_ty", f"đợt #{campaign_id}")
        return render(request, "company.html", campaign=row, c=data, single=single, least=company.LEAST_LIST, group=company.LEAST_GROUP,
                      today=storage.local_text(storage.stamp(), False), assets=MECHANISM_ASSETS)

    @app.get("/tieu-chi", response_class=HTMLResponse)
    def criteria_page(request: Request, user: Any = Depends(require_user)) -> Response:
        """Tiêu chí của từng bước, bằng chứng đi kèm phần mềm, và phần mềm tự chấm mình trên mọi danh sách của nơi này."""
        from . import analysis

        engine = get_engine()
        with database.connect() as conn:
            own = service.own_outcomes(conn, state["own"], user)
        return render(request, "criteria.html", ev=analysis.evidence(engine), goal=goal_view(local_check.glance(own)), own=own, check=local_check,
                      thresholds=engine.thresholds,
                      meta=engine.metadata, max_rows=batch.MAX_ROWS, environment_fields=environment_fields())

    @app.get("/dot-kham/{campaign_id}/tai-ve")
    def download(request: Request, campaign_id: int, dinh_dang: str = "xlsx", pham_vi: str = "tat-ca",
                 user: Any = Depends(require_user)) -> Response:
        fmt = "csv" if dinh_dang == "csv" else "xlsx"
        only_plan = pham_vi == "moi-kham"
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            data = service.export_bytes(conn, campaign_id, campaign_engine(row), fmt, only_plan, user)
        log(request, user, "tai_ve", f"đợt #{campaign_id}: {'danh sách mời khám' if only_plan else 'tất cả'} ({fmt})")
        stem = f"dot-kham-{campaign_id}-{'moi-kham' if only_plan else 'ket-qua'}"
        media = "text/csv" if fmt == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{stem}.{fmt}"'})

    @app.get("/dot-kham/{campaign_id}/xoa", response_class=HTMLResponse)
    def delete_page(request: Request, campaign_id: int, user: Any = Depends(require_admin)) -> Response:
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            counts = service.stats(conn, campaign_id)
        return render(request, "campaign_delete.html", campaign=row, counts=counts)

    @app.post("/dot-kham/{campaign_id}/xoa")
    def delete(request: Request, campaign_id: int, user: Any = Depends(require_admin), csrf: str = Form(""),
               confirm_name: str = Form("")) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            if confirm_name.strip() != row["name"]:
                counts = service.stats(conn, campaign_id)
                return render(request, "campaign_delete.html", 400, campaign=row, counts=counts,
                              error="Tên gõ lại chưa khớp với tên đợt khám. Chưa xoá gì.")
            service.delete_campaign(conn, campaign_id)
        log(request, user, "xoa_dot_kham", f"đợt #{campaign_id}: {row['name']}")
        return redirect("/tong-quan?tb=da-xoa")

    # --- Ai xem được một đợt, và giữ tới khi nào --------------------------------------------
    @app.get("/dot-kham/{campaign_id}/quyen", response_class=HTMLResponse)
    def access_page(request: Request, campaign_id: int, user: Any = Depends(require_admin)) -> Response:
        with database.connect() as conn:
            row, chosen = load_campaign(conn, campaign_id), access.staff_of(conn, campaign_id)
        staff = [one for one in database.users() if one["active"] and one["role"] == storage.ROLE_STAFF]
        return render(request, "campaign_access.html", campaign=row, staff=staff, chosen=chosen, single=service.is_single(row), keep_choices=access.KEEP_CHOICES)

    @app.post("/dot-kham/{campaign_id}/quyen")
    def access_saved(request: Request, campaign_id: int, user: Any = Depends(require_admin), csrf: str = Form(""), ai: str = Form("moi"),
                     nguoi: list[int] = Form([]), giu: str = Form("")) -> Response:
        check_csrf(request, csrf)
        keep = access.parse_keep(giu)
        with database.connect() as conn:
            load_campaign(conn, campaign_id)
            access.restrict(conn, campaign_id, nguoi if ai == "chon" else None)
            conn.execute("UPDATE campaigns SET keep_months = ? WHERE id = ?", (keep, campaign_id))
            words = access.who(conn, load_campaign(conn, campaign_id))
        log(request, user, "quyen_va_han", f"đợt #{campaign_id}: {words.lower()}; " + (f"giữ {access.KEEP_CHOICES[keep]}" if keep else "chưa đặt hạn giữ"))
        return redirect(f"/dot-kham/{campaign_id}?tb=da-dat-quyen")

    @app.get("/dot-kham/{campaign_id}/het-han", response_class=HTMLResponse)
    def expired_page(request: Request, campaign_id: int, user: Any = Depends(require_admin)) -> Response:
        """Bệnh nhân nhập tay đã hết hạn giữ hồ sơ. Danh sách tải lên thì hết hạn cả đợt, xoá ở trang xoá đợt."""
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            people = access.expired(conn, row) if service.is_single(row) else []
        return render(request, "campaign_expired.html", campaign=row, people=people, keep=access.KEEP_CHOICES.get(row["keep_months"], ""), backups=storage.KEEP_BACKUPS)

    @app.post("/dot-kham/{campaign_id}/het-han")
    def expired_removed(request: Request, campaign_id: int, user: Any = Depends(require_admin), csrf: str = Form(""), dong_y: str = Form(""),
                        nguoi: list[int] = Form([])) -> Response:
        """Xoá đúng những người đã hiện trên trang và vẫn còn hết hạn: ai vừa được ghi nhận thêm thì giữ lại."""
        check_csrf(request, csrf)
        if dong_y != "1":
            raise HTTPException(400, "Hãy đánh dấu ô xác nhận trước khi xoá. Chưa xoá gì.")
        with database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = load_campaign(conn, campaign_id)
            late = {item["id"] for item in access.expired(conn, row)} if service.is_single(row) else set()
            gone = [load_person(conn, person_id) for person_id in sorted(late & set(nguoi))]
            for item in gone:
                service.remove_person(conn, item)
        for item in gone:
            log(request, user, "xoa_benh_nhan", f"đợt #{campaign_id}, dòng {item['row_no']}, hết hạn giữ")
        return redirect("/tong-quan?tb=da-xoa-het-han")

    # --- Một người trong đợt khám ---------------------------------------------------------
    def load_person(conn: Any, person_id: int) -> dict[str, Any]:
        item = service.person(conn, person_id)
        if item is None:
            raise HTTPException(404, "Không tìm thấy người này.")
        return item

    @app.get("/nguoi/{person_id}", response_class=HTMLResponse)
    def person_page(request: Request, person_id: int, user: Any = Depends(require_user)) -> Response:
        return person_view(request, person_id, user)

    def person_view(request: Request, person_id: int, user: Any, link: str = "") -> Response:
        """Trang làm việc về một người. ``link``: đường dẫn trang riêng vừa tạo, chỉ hiện đúng một lần này."""
        with database.connect() as conn:
            item = load_person(conn, person_id)
            row = load_campaign(conn, item["campaign_id"])
            item["rank"] = service.rank_of(conn, row["id"], person_id)
            updater = database.user(item["updated_by"]) if item["updated_by"] else None
            home = measured_at_home(conn, item)
        log(request, user, "xem_nguoi", f"đợt #{row['id']}, dòng {item['row_no']}")
        context: dict[str, Any] = {
            "explained": False, "reasons_up": [], "reasons_down": [], "actions": item["actions"], "notes": [],
            "young_note": "", "what_if": None, "what_if_form": {}, "what_if_prefix": service.WHAT_IF_PREFIX,
            "field_groups": field_groups(),
        }
        if not item["ok"]:                 # dòng lỗi: in lại nguyên văn những gì đọc được từ tệp
            context["groups"] = service.profile_groups(item["profile"], raw=True)
        elif item["legacy"]:               # đợt chấm bằng phiên bản cũ: chỉ còn danh sách giá trị
            context["groups"] = service.profile_groups(service.profile_for_model(item["profile"]))
        else:
            engine = campaign_engine(row)
            profile = service.profile_for_model(item["profile"])
            detail = engine.explain(profile)
            explanation = service.explain_profile(engine, profile, explanation=detail, source=item)
            scenario = service.what_if(engine, profile, request.query_params)
            context.update(
                explained=True, groups=explanation["groups"], reasons_up=explanation["reasons_up"],
                reasons_down=explanation["reasons_down"], actions=explanation["actions"],
                notes=service.engine_notes(engine, profile),
                what_if=scenario, what_if_form=scenario["form"] if scenario else item["profile"],
                **mechanism_parts(service.illnesses(engine, profile, detail, item), profile),
                patient_link=database.patient_link(person_id), link=link, link_qr=Markup(qr_code(link)) if link else "",
                link_here=only_here(link),
            )
            if item["band"] == BAND_LOW:
                context["young_note"] = young_note(engine, profile["age"])
        return render(request, "person.html", person=item, campaign=row, updater=updater, single=service.is_single(row), wish=privacy.request_of(item), home=home, **context)

    # --- Trang riêng của bệnh nhân -----------------------------------------------------------
    # Nhân viên mở trang cho đúng một người; ai có đường dẫn thì xem được mà không cần tài khoản, nên đường dẫn dài và ngẫu
    # nhiên, hết hạn sau PATIENT_LINK_DAYS ngày, thu hồi được, và mỗi lần mở đều vào nhật ký.
    def load_scored(conn: Any, person_id: int) -> dict[str, Any]:
        item = load_person(conn, person_id)
        if not item["ok"] or item["legacy"]:
            raise HTTPException(400, "Hồ sơ này chưa chấm được bằng phiên bản hiện tại nên chưa có trang riêng.")
        return item

    @app.post("/nguoi/{person_id}/trang-rieng", response_class=HTMLResponse)
    def patient_link_new(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""),
                         viec: str = Form("")) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            item = load_scored(conn, person_id)
        where = f"đợt #{item['campaign_id']}, dòng {item['row_no']}"
        if viec == "dong":
            database.revoke_patient_link(person_id)
            log(request, user, "dong_trang_benh_nhan", where)
            return redirect(f"/nguoi/{person_id}?tb=da-dong-trang")
        token = database.open_patient_link(person_id, user)
        log(request, user, "tao_trang_benh_nhan", where)
        return person_view(request, person_id, user, link=f"{str(request.base_url).rstrip('/')}/toi/{token}")

    def measured_at_home(conn: Any, item: Mapping[str, Any]) -> dict[str, Any]:
        """Huyết áp một người tự đo ở nhà, cho trang của nhân viên và bác sĩ."""
        rows = pressure.rows(conn, item["id"])
        return {"rows": rows, "text": home_pressure.told(home_pressure.summary(rows)), "words": home_pressure.WORDS}

    def patient_view(request: Request, item: dict[str, Any], row: Any, base: str, until: str = "") -> Response:
        """Trang của một bệnh nhân: có bệnh gì, nằm ở đâu, dẫn tới đột quỵ ra sao, và bắt đầu từ việc gì. ``base``: nơi nhận những
        gì họ bấm. ``until`` rỗng khi nhân viên đang mở tại chỗ cho họ xem."""
        profile, engine = service.profile_for_model(item["profile"]), campaign_engine(row)
        found = service.illnesses(engine, profile, source=item)
        with database.connect() as conn:
            kept = access.kept_until_for(conn, row, item["id"], service.is_single(row))
        book = None
        if item["first_step"] == pressure.STEP and item["chosen"]:
            with database.connect() as conn:
                rows = pressure.rows(conn, item["id"], item["first_step_at"])
            told = home_pressure.summary(rows)
            book = {"step": pressure.STEP, "rows": rows, "slots": pressure.slots(), "words": home_pressure.WORDS, "sources": home_pressure.SOURCES,
                    "say": home_pressure.say(told), "alarm": home_pressure.alarm(told), "last": home_pressure.text(rows[-1][2:]) if rows else "",
                    "wrong": request.query_params.get("loi") == "so"}
        response = render(request, "patient.html", book=book, person=item, until=until, count=sum(key not in mechanism.MORE for key, _ in found),
                          steps=follow.patient_steps(item, service.health(profile, item)), base=base, help_word=follow.HELP, done_word=follow.DONE,
                          ask_on=storage.local_text(storage.stamp(due), False) if item["chosen"] and (due := follow.due_at(item)) > storage.now() else "",
                          before=item["before_after"] == "{}" and not item["recall"] and bool(database.switched(follow.MEASURE)),
                          wish=privacy.request_of(item), wishes=privacy.ASKS, kept=f"{kept:%d/%m/%Y}" if kept else "",
                          signs=Markup(mechanism.signs_html()), **mechanism_parts(found, profile))
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @app.get("/nguoi/{person_id}/trang-benh-nhan", response_class=HTMLResponse)
    def patient_preview(request: Request, person_id: int, user: Any = Depends(require_user)) -> Response:
        """Mở trang của bệnh nhân ngay trên màn hình này. Không tạo đường dẫn, nên đường dẫn đã gửi cho họ vẫn dùng được."""
        with database.connect() as conn:
            item = load_scored(conn, person_id)
            row = load_campaign(conn, item["campaign_id"])
        log(request, user, "xem_nguoi", f"đợt #{row['id']}, dòng {item['row_no']}, trang cho bệnh nhân")
        return patient_view(request, item, row, base=f"/nguoi/{person_id}")

    def by_link(request: Request, token: str, opened: bool = True) -> tuple[Any, Response | None]:
        """Người mà đường dẫn riêng này mở ra; sai, hết hạn hay đã đóng thì trả về trang báo. ``opened``: tính là một lần mở."""
        door = f"toi:{client_ip(request)}"
        if ip_throttle.blocked(door):
            return None, render(request, "patient_closed.html", 429, message="Có quá nhiều lần mở sai. Hãy đợi 5 phút rồi thử lại.")
        found = database.patient_by_link(token, opened) if len(token) <= 100 else None
        if found is None:
            ip_throttle.fail(door)
            return None, render(request, "patient_closed.html", 404, message="Đường dẫn này đã hết hạn hoặc đã được đóng. Hãy hỏi nơi khám để lấy đường dẫn mới.")
        return found, None

    @app.get("/toi/{token}", response_class=HTMLResponse)
    def patient_page(request: Request, token: str) -> Response:
        """Bệnh nhân mở trang của mình bằng đường dẫn riêng, không cần tài khoản."""
        found, closed = by_link(request, token)
        if closed is not None:
            return closed
        with database.connect() as conn:
            item = load_scored(conn, found["person_id"])
            row = load_campaign(conn, item["campaign_id"])
        log(request, None, "benh_nhan_mo_trang", f"đợt #{row['id']}, dòng {item['row_no']}")
        return patient_view(request, item, row, base=f"/toi/{token}", until=storage.local_text(found["expires_at"], False))

    def keep_first_step(request: Request, person_id: int, name: str, user: Any = None) -> None:
        """Ghi việc bệnh nhân chọn làm trước. Chỉ nhận một việc đang có trên trang của chính người đó; rỗng là bỏ chọn."""
        with database.connect() as conn:
            item = load_scored(conn, person_id)
        if name and name not in [key for key, _, _ in guidelines.first_steps(service.health(item["profile"], item))]:
            raise HTTPException(400, "Việc này không có trên trang. Hãy tải lại trang rồi chọn lại.")
        database.choose_first_step(person_id, name)
        log(request, user, "benh_nhan_chon_viec", f"đợt #{item['campaign_id']}, dòng {item['row_no']}")

    @app.post("/toi/{token}/viec-dau-tien")
    def patient_choice(request: Request, token: str, csrf: str = Form(""), viec: str = Form("")) -> Response:
        """Bệnh nhân bấm chọn trên trang của mình."""
        check_csrf(request, csrf)
        found, closed = by_link(request, token, opened=False)
        if closed is not None:
            return closed
        keep_first_step(request, found["person_id"], viec)
        return redirect(f"/toi/{token}#viec")

    @app.post("/nguoi/{person_id}/viec-dau-tien")
    def patient_choice_here(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), viec: str = Form("")) -> Response:
        """Bệnh nhân chọn ngay trên màn hình của nhân viên."""
        check_csrf(request, csrf)
        keep_first_step(request, person_id, viec, user)
        return redirect(f"/nguoi/{person_id}/trang-benh-nhan#viec")

    # --- Hỏi lại sau phim: câu nào bệnh nhân còn chưa rõ thì nơi khám nói lại câu đó ---------------------------------
    def keep_recall(request: Request, person_id: int, text: str, when: str, user: Any = None) -> Response:
        """``text``: JSON {khoá câu hỏi: 1 đúng ngay từ đầu, 0 chưa}. Chỉ nhận câu có trong mechanism.ASKS. ``when``: "truoc" là hỏi trước khi xem phim."""
        try:
            marks = json.loads(text[:500])
        except ValueError:
            marks = None
        if not isinstance(marks, dict) or not marks or any(key not in mechanism.ASKS or value not in (0, 1) for key, value in marks.items()):
            raise HTTPException(400, "Câu trả lời này không đọc được. Hãy tải lại trang rồi thử lại.")
        with database.connect() as conn:
            item = load_scored(conn, person_id)
        database.keep_recall(person_id, {key: int(value) for key, value in marks.items()}, before=when == "truoc")
        log(request, user, "benh_nhan_nho_lai", f"đợt #{item['campaign_id']}, dòng {item['row_no']}{', trước khi xem' if when == 'truoc' else ''}")
        return Response(status_code=204)

    @app.post("/toi/{token}/nho-lai")
    def patient_recall(request: Request, token: str, csrf: str = Form(""), cau: str = Form(""), luc: str = Form("")) -> Response:
        """Bệnh nhân trả lời xong trên trang của mình; phần 3D gửi ngầm, trang không tải lại."""
        check_csrf(request, csrf)
        found, closed = by_link(request, token, opened=False)
        return closed if closed is not None else keep_recall(request, found["person_id"], cau, luc)

    @app.post("/nguoi/{person_id}/nho-lai")
    def patient_recall_here(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), cau: str = Form(""), luc: str = Form("")) -> Response:
        """Bệnh nhân trả lời ngay trên màn hình của nhân viên."""
        check_csrf(request, csrf)
        return keep_recall(request, person_id, cau, luc, user)

    # --- Hỏi thăm: việc bệnh nhân đã chọn, bảy ngày sau có người hỏi lại --------------------------------------------
    def keep_answer(request: Request, person_id: int, word: str, user: Any = None) -> None:
        with database.connect() as conn:
            item = load_scored(conn, person_id)
            try:
                follow.answer(conn, person_id, word)
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
        log(request, user, "hoi_tham" if user else "benh_nhan_tra_loi", f"đợt #{item['campaign_id']}, dòng {item['row_no']} -> {follow.ANSWERS[word]}")

    @app.get("/hoi-tham", response_class=HTMLResponse)
    def follow_page(request: Request, user: Any = Depends(require_user)) -> Response:
        measuring = bool(database.switched(follow.MEASURE))
        with database.connect() as conn:
            board, wishes, unclear, helped = follow.board(conn, user), privacy.pending(conn, user), follow.unclear(conn, user), follow.helped(conn, user, measuring)
            for person in board["due"]:
                person["home"] = measured_at_home(conn, person)["text"]
        log(request, user, "xem_hoi_tham", f"{so(board['due_total'])} người tới lượt")
        return render(request, "follow.html", board=board, wishes=wishes, unclear=unclear, helped=helped, measuring=measuring, shown=follow.SHOWN, proof=follow.PROOF, help_word=follow.HELP)

    @app.post("/nguoi/{person_id}/con-nho")
    def still_remembers(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), nho: str = Form("")) -> Response:
        """Nhân viên gọi hỏi thăm, tiện hỏi thêm một câu: bảy ngày sau khi xem phim họ còn nhớ không."""
        check_csrf(request, csrf)
        with database.connect() as conn:
            item = load_scored(conn, person_id)
            try:
                follow.remembered(conn, person_id, nho == "1")
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
        log(request, user, "benh_nhan_nho_lai", f"đợt #{item['campaign_id']}, dòng {item['row_no']}, bảy ngày sau")
        return redirect("/hoi-tham?tb=da-hoi")

    @app.post("/hoi-tham/do-phim")
    def measure_film(request: Request, user: Any = Depends(require_user), csrf: str = Form(""), bat: str = Form("")) -> Response:
        """Bật hay tắt việc hỏi trước khi xem phim, cho mọi trang của bệnh nhân từ lúc này."""
        check_csrf(request, csrf)
        database.switch(follow.MEASURE, bat == "1")
        log(request, user, "do_phim", "bật" if bat == "1" else "tắt")
        return redirect("/hoi-tham#do-phim")

    @app.post("/toi/{token}/tra-loi")
    def patient_answer(request: Request, token: str, csrf: str = Form(""), tra_loi: str = Form("")) -> Response:
        """Bệnh nhân tự báo: làm xong rồi, hoặc cần giúp."""
        check_csrf(request, csrf)
        found, closed = by_link(request, token, opened=False)
        if closed is not None:
            return closed
        if tra_loi not in follow.FROM_PATIENT:
            raise HTTPException(400, "Hãy tải lại trang rồi chọn lại.")
        keep_answer(request, found["person_id"], tra_loi)
        return redirect(f"/toi/{token}#viec")

    def keep_pressure(request: Request, person_id: int, back: str, form: Mapping[str, str], user: Any = None) -> Response:
        """Ghi một lần đo huyết áp ở nhà, hoặc bỏ lần vừa ghi (``bo``). Số gõ sai thì quay lại trang kèm lời nhắc."""
        with database.connect() as conn:
            item = load_scored(conn, person_id)
            try:
                if form["bo"]:
                    pressure.undo(conn, item)
                else:
                    pressure.add(conn, item, form["luc"], form["tren"], form["duoi"])
            except pressure.WrongReading:
                return redirect(f"{back}?loi=so#so")
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
        log(request, user, "ghi_huyet_ap", f"đợt #{item['campaign_id']}, dòng {item['row_no']}" + (", bỏ lần vừa ghi" if form["bo"] else ""))
        return redirect(f"{back}#so")

    @app.post("/toi/{token}/huyet-ap")
    def patient_pressure(request: Request, token: str, csrf: str = Form(""), luc: str = Form(""), tren: str = Form(""), duoi: str = Form(""),
                         bo: str = Form("")) -> Response:
        """Bệnh nhân ghi số đo huyết áp ở nhà."""
        check_csrf(request, csrf)
        found, closed = by_link(request, token, opened=False)
        if closed is not None:
            return closed
        return keep_pressure(request, found["person_id"], f"/toi/{token}", {"luc": luc, "tren": tren, "duoi": duoi, "bo": bo})

    @app.post("/nguoi/{person_id}/huyet-ap")
    def patient_pressure_here(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), luc: str = Form(""),
                              tren: str = Form(""), duoi: str = Form(""), bo: str = Form("")) -> Response:
        """Nhân viên ghi hộ, khi bệnh nhân đọc số qua điện thoại hoặc đưa tờ giấy đã chép."""
        check_csrf(request, csrf)
        return keep_pressure(request, person_id, f"/nguoi/{person_id}/trang-benh-nhan", {"luc": luc, "tren": tren, "duoi": duoi, "bo": bo}, user)

    @app.post("/nguoi/{person_id}/tra-loi")
    def staff_answer(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), tra_loi: str = Form(""),
                     ve: str = Form("")) -> Response:
        """Nhân viên ghi câu trả lời sau khi hỏi. ``ve``: đang ở trang nào thì quay lại trang đó."""
        check_csrf(request, csrf)
        keep_answer(request, person_id, tra_loi, user)
        return redirect({"hoi-tham": "/hoi-tham?tb=da-hoi", "kham": f"/kham/{person_id}?tb=da-hoi", "nguoi": f"/nguoi/{person_id}?tb=da-hoi"}
                        .get(ve, f"/nguoi/{person_id}/trang-benh-nhan#viec"))

    # --- Hồ sơ là của bệnh nhân: đồng ý trước khi lưu, xin sửa, xin xoá (privacy.py) ----------------------------------
    def keep_wish(request: Request, person_id: int, kind: str, user: Any = None) -> None:
        with database.connect() as conn:
            item = load_scored(conn, person_id)
            try:
                privacy.ask(conn, person_id, kind)
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
        log(request, user, "xin_ve_ho_so", f"đợt #{item['campaign_id']}, dòng {item['row_no']} -> {privacy.ASKS.get(kind, 'rút lại yêu cầu').lower()}")

    @app.post("/toi/{token}/ho-so")
    def patient_wish(request: Request, token: str, csrf: str = Form(""), xin: str = Form("")) -> Response:
        """Bệnh nhân xin sửa hoặc xin xoá hồ sơ của mình; rỗng là rút lại."""
        check_csrf(request, csrf)
        found, closed = by_link(request, token, opened=False)
        if closed is not None:
            return closed
        keep_wish(request, found["person_id"], xin)
        return redirect(f"/toi/{token}#ho-so")

    @app.post("/nguoi/{person_id}/ho-so")
    def patient_wish_here(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), xin: str = Form("")) -> Response:
        check_csrf(request, csrf)
        keep_wish(request, person_id, xin, user)
        return redirect(f"/nguoi/{person_id}/trang-benh-nhan#ho-so")

    @app.post("/nguoi/{person_id}/yeu-cau")
    def wish_handled(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""), viec: str = Form("")) -> Response:
        """Nhân viên đã trả lời bệnh nhân (``tra-loi``), hoặc đã làm xong điều họ xin (``xong``)."""
        check_csrf(request, csrf)
        with database.connect() as conn:
            item = load_person(conn, person_id)
            if viec == "tra-loi":
                privacy.told(conn, person_id)
            else:
                privacy.ask(conn, person_id, "")
        log(request, user, "xu_ly_yeu_cau", f"đợt #{item['campaign_id']}, dòng {item['row_no']} -> {'đã trả lời' if viec == 'tra-loi' else 'đã xong'}")
        return redirect(f"/hoi-tham?tb={'da-tra-loi' if viec == 'tra-loi' else 'da-xu-ly'}")

    @app.get("/dong-y", response_class=HTMLResponse)
    def consent_sheet(request: Request) -> Response:
        """Phiếu đồng ý để in: không có dữ liệu của ai, nên mở được không cần đăng nhập."""
        return render(request, "consent.html", laws=privacy.LAWS, finish=privacy.FINISH_DAYS, reply=privacy.REPLY_WORKDAYS)

    @app.post("/dot-kham/{campaign_id}/dong-y")
    def campaign_consent(request: Request, campaign_id: int, user: Any = Depends(require_user), csrf: str = Form("")) -> Response:
        """Đợt lập trước khi có ô xác nhận: ghi bù rằng mọi người trong danh sách đã đồng ý."""
        check_csrf(request, csrf)
        with database.connect() as conn:
            load_campaign(conn, campaign_id)
            conn.execute("UPDATE campaigns SET consent_at = ? WHERE id = ? AND consent_at = ''", (storage.stamp(), campaign_id))
        log(request, user, "ghi_dong_y", f"đợt #{campaign_id}")
        return redirect(f"/dot-kham/{campaign_id}?tb=da-dong-y")

    @app.post("/nguoi/{person_id}")
    def person_update(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""),
                      status: str = Form(""), follow_note: str = Form(""), outcome: str = Form("")) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            item = load_person(conn, person_id)
            try:
                service.set_status(conn, item["campaign_id"], [person_id], status, user, note=follow_note,
                                   outcome=outcome)
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
            saved = service.person(conn, person_id)
        log(request, user, "cap_nhat_trang_thai",
            f"đợt #{item['campaign_id']}, dòng {item['row_no']} -> {saved['status_label']}")
        return redirect(f"/nguoi/{person_id}?tb=da-luu")

    # --- Sửa, xoá một bệnh nhân nhập tay (người nằm trong tệp tải lên thì sửa ở tệp) ----------------------
    def load_single(conn: Any, person_id: int) -> tuple[dict[str, Any], Any]:
        item = load_scored(conn, person_id)
        row = load_campaign(conn, item["campaign_id"])
        if not service.is_single(row):
            raise HTTPException(400, "Người này nằm trong một tệp danh sách. Hãy sửa trong tệp rồi thay tệp của đợt khám.")
        return item, row

    @app.get("/nguoi/{person_id}/sua", response_class=HTMLResponse)
    def person_edit(request: Request, person_id: int, user: Any = Depends(require_user)) -> Response:
        with database.connect() as conn:
            item, _ = load_single(conn, person_id)
        return quick_render(request, form=service.person_form(item), editing=item)

    @app.post("/nguoi/{person_id}/sua", response_class=HTMLResponse)
    async def person_edited(request: Request, person_id: int, user: Any = Depends(require_user)) -> Response:
        sent = await request.form()
        check_csrf(request, str(sent.get("csrf", "")))
        with database.connect() as conn:
            item, row = load_single(conn, person_id)
        form = service.form_values(sent)
        try:
            service.fill_bmi(form)
            await run_in_threadpool(service.update_person, database, campaign_engine(row), item, form, user)
        except service.ServiceError as error:
            return quick_render(request, 400, form=form, editing=item, error=str(error), existing=getattr(error, "person_id", None))
        log(request, user, "sua_benh_nhan", f"người #{person_id}")
        return redirect(f"/nguoi/{person_id}?tb=da-sua")

    @app.get("/nguoi/{person_id}/xoa", response_class=HTMLResponse)
    def person_remove(request: Request, person_id: int, user: Any = Depends(require_admin)) -> Response:
        with database.connect() as conn:
            item = load_person(conn, person_id)
            row = load_campaign(conn, item["campaign_id"])
        return render(request, "person_delete.html", person=item, campaign=row, single=service.is_single(row), keep=storage.KEEP_BACKUPS)

    @app.post("/nguoi/{person_id}/xoa")
    def person_removed(request: Request, person_id: int, user: Any = Depends(require_admin), csrf: str = Form(""),
                       dong_y: str = Form("")) -> Response:
        check_csrf(request, csrf)
        with database.connect() as conn:
            item = load_person(conn, person_id)
            if dong_y != "1":
                raise HTTPException(400, "Hãy đánh dấu ô xác nhận trước khi xoá. Chưa xoá gì.")
            service.remove_person(conn, item)
        log(request, user, "xoa_benh_nhan", f"đợt #{item['campaign_id']}, dòng {item['row_no']}" + (", theo yêu cầu của họ" if item["data_ask"] == privacy.ERASE else ""))
        return redirect("/tong-quan?tb=da-xoa-nguoi")

    def report_response(engine: PredictionEngine, profile: dict[str, Any], label: str, source: Any = None) -> Response:
        html = report.build_report(engine, profile, label=label, outside=service.beyond(source)).to_html(plain=True)
        return HTMLResponse(html, headers={"Content-Security-Policy": _REPORT_CSP})

    @app.get("/nguoi/{person_id}/bao-cao")
    def person_report(request: Request, person_id: int, user: Any = Depends(require_user)) -> Response:
        with database.connect() as conn:
            item = load_person(conn, person_id)
            row = load_campaign(conn, item["campaign_id"])
        if not item["ok"]:
            raise HTTPException(400, "Dòng này không chấm được nên không có báo cáo.")
        if item["legacy"]:
            raise HTTPException(400, "Đợt khám này được chấm bằng phiên bản cũ của phần mềm. Hãy chấm lại bằng tệp "
                                     "theo mẫu mới rồi mở báo cáo.")
        log(request, user, "bao_cao", f"đợt #{item['campaign_id']}, dòng {item['row_no']}")
        return report_response(campaign_engine(row), service.profile_for_model(item["profile"]), item["label"], item)

    # --- Phòng khám: màn hình làm việc của bác sĩ ---------------------------------------------
    @app.get("/kham", response_class=HTMLResponse)
    def exam_home(request: Request, user: Any = Depends(require_user)) -> Response:
        """Chọn đợt để khám. Chỉ một đợt còn người chờ thì vào thẳng danh sách khám của đợt đó."""
        with database.connect() as conn:
            rows = service.exam_campaigns(conn, user)
        open_rows = [row for row in rows if row["waiting"]]
        if len(open_rows) == 1:
            return redirect(f"/dot-kham/{open_rows[0]['id']}/kham")
        return render(request, "exam_home.html", campaigns=rows)

    @app.get("/dot-kham/{campaign_id}/kham", response_class=HTMLResponse)
    def exam_list_page(request: Request, campaign_id: int, xem: str = "cho", q: str = "", trang: int = 1,
                       user: Any = Depends(require_user)) -> Response:
        view = xem if xem in service.EXAM_VIEWS else "cho"
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            progress = service.exam_progress(conn, campaign_id)
            items, total = service.exam_list(conn, campaign_id, view, q[:80], max(1, trang))
            first = service.exam_position(conn, campaign_id, 0)["next_waiting_id"]
        log(request, user, "xem_danh_sach_kham", f"đợt #{campaign_id}")
        return render(request, "exam_list.html", campaign=row, progress=progress, people=items, total=total,
                      view=view, views=service.EXAM_VIEWS, query=q[:80], page=max(1, trang),
                      pages=max(1, math.ceil(total / service.PER_PAGE)), first_waiting=first)

    @app.get("/dot-kham/{campaign_id}/to-mang-ve", response_class=HTMLResponse)
    def take_home_page(request: Request, campaign_id: int, trang: int = 1, user: Any = Depends(require_user)) -> Response:
        """In tờ mang về cho nhiều người được mời một lần. Hình vẽ ngay trên máy đang mở trang này; trang của từng người chỉ được tải khi tới
        lượt họ, nên nhật ký truy cập vẫn ghi đủ đã mở hồ sơ của ai."""
        with database.connect() as conn:
            row = load_campaign(conn, campaign_id)
            items, total = service.exam_list(conn, campaign_id, "tat-ca", "", max(1, trang))
        return render(request, "take_home.html", campaign=row, people=[item for item in items if not item["legacy"]], total=total, assets=MECHANISM_ASSETS,
                      page=max(1, trang), pages=max(1, math.ceil(total / service.PER_PAGE)), per_page=service.PER_PAGE)

    def exam_context(conn: Any, item: dict[str, Any]) -> dict[str, Any]:
        """Mọi thứ phiếu khám cần: lý do được mời, việc nên xử lý, toàn bộ thông tin đầu vào, vị trí trong hàng chờ."""
        context: dict[str, Any] = {"explained": False, "reasons_up": [], "reasons_down": [], "notes": [],
                                   "actions": item["actions"], "groups": [], "charts": None}
        if item["ok"] and not item["legacy"]:
            engine = campaign_engine(load_campaign(conn, item["campaign_id"]))
            profile = service.profile_for_model(item["profile"])
            raw = engine.explain(profile)
            explanation = service.explain_profile(engine, profile, top=4, explanation=raw, source=item)
            context.update(explained=True, groups=explanation["groups"], reasons_up=explanation["reasons_up"],
                           reasons_down=explanation["reasons_down"], actions=explanation["actions"],
                           charts=charts.profile_charts(engine, profile, raw),
                           notes=service.engine_notes(engine, profile))
        elif item["ok"]:
            context["groups"] = service.profile_groups(service.profile_for_model(item["profile"]))
        context.update(position=service.exam_position(conn, item["campaign_id"], item["id"]), home=measured_at_home(conn, item))
        return context

    @app.get("/kham/{person_id}", response_class=HTMLResponse)
    def exam_sheet(request: Request, person_id: int, user: Any = Depends(require_user)) -> Response:
        with database.connect() as conn:
            item = load_person(conn, person_id)
            if not item["ok"]:
                return redirect(f"/nguoi/{person_id}")      # dòng lỗi không có gì để khám: về trang hồ sơ
            row = load_campaign(conn, item["campaign_id"])
            context = exam_context(conn, item)
            updater = database.user(item["updated_by"]) if item["updated_by"] else None
        log(request, user, "xem_phieu_kham", f"đợt #{row['id']}, dòng {item['row_no']}")
        return render(request, "exam_sheet.html", person=item, campaign=row, updater=updater, error="", **context)

    @app.post("/kham/{person_id}")
    def exam_save(request: Request, person_id: int, user: Any = Depends(require_user), csrf: str = Form(""),
                  outcome: str = Form(""), follow_note: str = Form(""), viec: str = Form("luu")) -> Response:
        """``viec``: ``luu`` (lưu, ở lại phiếu), ``tiep`` (lưu rồi sang người chờ kế tiếp), ``vang`` (không đến khám)."""
        check_csrf(request, csrf)
        with database.connect() as conn:
            item = load_person(conn, person_id)
            if not item["ok"]:
                raise HTTPException(400, "Dòng này không chấm được nên không ghi được kết quả khám.")
            try:
                service.record_exam(conn, item, user, outcome, follow_note, absent=viec == "vang")
            except service.ServiceError as error:
                row = load_campaign(conn, item["campaign_id"])
                form = {**item, "outcome": outcome, "follow_note": follow_note}
                return render(request, "exam_sheet.html", 400, person=form, campaign=row, updater=None,
                              error=str(error), **exam_context(conn, item))
            position = service.exam_position(conn, item["campaign_id"], person_id)
        absent = viec == "vang"
        log(request, user, "ghi_ket_qua_kham", f"đợt #{item['campaign_id']}, dòng {item['row_no']} -> "
            + ("không đến khám" if absent else service.OUTCOME_LABELS[outcome]))
        if viec == "luu":
            return redirect(f"/kham/{person_id}?tb=da-ghi-kham")
        if position["next_waiting_id"]:
            return redirect(f"/kham/{position['next_waiting_id']}?tb={'da-bo-qua' if absent else 'da-ghi-kham'}")
        return redirect(f"/dot-kham/{item['campaign_id']}/kham?xem=da-kham&tb=kham-xong")

    # --- Phân tích một hồ sơ (không lưu) -----------------------------------------------------------
    def quick_defaults() -> dict[str, Any]:
        """Giá trị ban đầu của biểu mẫu: ô số và giới tính để trống (không gợi ý sẵn một người mẫu); biến có mức
        "Không rõ" chọn sẵn "Không rõ"; bệnh nền chọn sẵn "Không". Các nút bệnh nền chưa nút nào được bấm."""
        defaults: dict[str, Any] = {}
        for name, feature in FEATURES.items():
            if feature.kind == "numeric" or name in service.REQUIRED_FIELDS:
                defaults[name] = None
            else:
                defaults[name] = feature.blank if feature.blank is not None else feature.default
        return defaults

    def reader_info() -> dict[str, Any]:
        ready, message = app.state.reader_status()
        return {"ready": ready, "message": message, "max_images": record_reader.MAX_IMAGES,
                "max_mb": record_reader.MAX_IMAGE_BYTES // (1024 * 1024)}

    def quick_render(request: Request, status_code: int = 200, *, form: Any, error: str = "", result: Any = None,
                     reading: Any = None, photo_error: str = "", editing: Any = None, existing: int | None = None) -> Response:
        """``editing``: đang sửa một bệnh nhân đã lưu, không phải nhập người mới. ``existing``: người đang giữ mã vừa ghi."""
        return render(request, "quick.html", status_code, form=form, error=error, result=result, reading=reading, editing=editing, existing=existing,
                      photo_error=photo_error, reader=reader_info(), chips=content.CHIPS,
                      graded=[FEATURES[name] for name in service.GRADED_CHIPS], bmi=FEATURES["bmi"], environment=environment_fields())

    def quick_result(engine: PredictionEngine, profile: dict[str, Any], remarks: list[str], label: str,
                     unstated: Any = (), source: Any = None) -> dict[str, Any]:
        """Mọi thứ trang kết quả cần cho một hồ sơ hợp lệ. ``unstated``: bệnh nền không được ghi, đang coi là Không. ``source``: biểu mẫu, có hai ô mô hình không dùng (``service.beyond``)."""
        assessment = engine.assess(profile)
        explanation = engine.explain(profile)
        explained = service.explain_profile(engine, profile, top=4, explanation=explanation, source=source)
        assumed = set(unstated)
        for key in ("reasons_up", "reasons_down"):   # "Không" do phần mềm tạm coi không phải điều bệnh án đã ghi
            for item in explained[key]:
                item["assumed"] = item["name"] in assumed
        return {
            "risk_text": assessment.risk_text, "band": assessment.band, "band_label": assessment.band_label,
            "risk": assessment.probability, "screening": engine.thresholds["screening"],
            "high": engine.thresholds["high"],
            "flagged": assessment.flagged, "percentile": share_below(assessment.percentile),
            "label": label.strip()[:80],
            "facts": [service.format_value("gender", profile["gender"]), service.format_value("age", profile["age"]),
                      *([f"BMI {bmi}"] if (bmi := service._bmi_text(profile["bmi"])) else [])],
            **explained,
            **mechanism_parts(service.illnesses(engine, profile, explanation, source), profile), **service.beyond(source),
            "charts": charts.profile_charts(engine, profile, explanation),
            "gaps": charts.gaps(engine, profile, float(assessment.probability), unstated),
            "notes": service.engine_notes(engine, profile, assessment, remarks),
            "young_note": young_note(engine, profile["age"]) if assessment.band == BAND_LOW else "",
        }

    def reading_view(reading: record_reader.Reading) -> dict[str, Any]:
        """Kết quả đọc ảnh, ở dạng mẫu trang đặt thẳng vào: mục nào cũng đi kèm chữ trích từ bệnh án."""
        return {
            "rows": [{"label": item.label, "value_text": item.value_text, "quote": item.quote,
                      "derived": item.derived} for item in reading.items.values()],
            "missing": reading.missing_labels, "found": len(reading.items), "total": len(record_reader.READ_FIELDS),
            "outside": [{"label": finding.label, "quote": finding.quote, "note": finding.note}
                        for finding in reading.outside],
            "prior_stroke": reading.prior_stroke, "legibility_note": reading.legibility_note,
            "notes": list(reading.notes), "pages": reading.pages, "model": reading.model,
        }

    @app.get("/cham-nhanh", response_class=HTMLResponse)
    def quick_page(request: Request, user: Any = Depends(require_user)) -> Response:
        return quick_render(request, form=quick_defaults())

    @app.post("/cham-nhanh", response_class=HTMLResponse)
    async def quick_score(request: Request, user: Any = Depends(require_user)) -> Response:
        sent = await request.form()
        check_csrf(request, str(sent.get("csrf", "")))
        engine, form = get_engine(), service.form_values(sent)
        try:
            service.fill_bmi(form)
            if form.get("action") == "save":         # cùng bộ ngưỡng chung với phần xem thử: bệnh nhân không nhất thiết đang đi làm
                person_id = await run_in_threadpool(partial(service.add_person, database, engine, user=user, form=form))
                log(request, user, "nhap_benh_nhan", f"người #{person_id}")
                return redirect(f"/nguoi/{person_id}?tb=da-nhap")
            profile, remarks = service.parse_form_profile(form)
        except service.ServiceError as error:
            return quick_render(request, 400, form=form, error=str(error), existing=getattr(error, "person_id", None))
        label = str(form.get("label", ""))[:80]
        if form.get("action") == "report":
            log(request, user, "bao_cao", "chấm một người")
            return await run_in_threadpool(report_response, engine, profile, label, form)
        log(request, user, "cham_mot_nguoi")
        unstated = service.complete_profile(form)[1]
        result = await run_in_threadpool(quick_result, engine, profile, remarks, label, unstated, form)
        return quick_render(request, form=form, result=result)

    @app.post("/cham-nhanh/anh", response_class=HTMLResponse)
    async def quick_photo(request: Request, user: Any = Depends(require_user), csrf: str = Form(""),
                          consent: str = Form(""), label: str = Form(""),
                          anh: list[UploadFile] | None = File(None)) -> Response:
        """Đọc ảnh bệnh án rồi phân tích ngay. Ảnh chỉ nằm trong bộ nhớ của lần gọi này; nhật ký chỉ ghi số ảnh và
        số mục đọc được, không ghi nội dung."""
        check_csrf(request, csrf)

        def fail(text: str, status_code: int = 400) -> Response:
            return quick_render(request, status_code, form=quick_defaults(), photo_error=text)

        ready, message = app.state.reader_status()
        if not ready:
            return fail(message, 503)
        if consent != "1":
            return fail("Hãy đánh dấu xác nhận bạn được phép gửi ảnh bệnh án này đi để đọc.")
        files = [item for item in (anh or []) if item is not None and item.filename]
        if not files:
            return fail("Chưa chọn ảnh.")
        if len(files) > record_reader.MAX_IMAGES:
            return fail(f"Mỗi lần đọc tối đa {record_reader.MAX_IMAGES} ảnh của cùng một bệnh án.")
        if not photo_quota.take(f"u:{user['id']}", len(files)):
            return fail(f"Mỗi tài khoản đọc được tối đa {PHOTO_PAGES_PER_HOUR} ảnh bệnh án mỗi giờ (mỗi lần đọc là một "
                        "lần gọi dịch vụ tính phí). Hãy thử lại sau ít phút, hoặc nhập hồ sơ bằng tay.", 429)
        images = []
        for item in files:
            data = await item.read(record_reader.MAX_IMAGE_BYTES + 1)
            if len(data) > record_reader.MAX_IMAGE_BYTES:
                return fail(f"Mỗi ảnh tối đa {record_reader.MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
            images.append(data)
        engine = get_engine()
        try:
            async with photo_slots:       # vài lần đọc cùng lúc là đủ; các lần sau chờ đến lượt
                reading = await run_in_threadpool(app.state.read_record, images)
        except record_reader.ReaderError as error:
            log(request, user, "doc_anh_benh_an", f"{len(images)} ảnh, không đọc được")
            return fail(str(error), 422)
        log(request, user, "doc_anh_benh_an",
            f"{len(images)} ảnh, đọc được {len(reading.items)}/{len(record_reader.READ_FIELDS)} mục")
        # Mục bệnh án không ghi thì để trống (không phải "Không"): quy ước bỏ trống của lược đồ sẽ báo lại từng mục.
        form: dict[str, Any] = {**dict.fromkeys(FEATURE_NAMES), **reading.values(), "label": label[:80],
                                "prior_stroke": "1" if reading.prior_stroke else "", guidelines.AFIB: "1" if reading.atrial_fibrillation else ""}
        view = reading_view(reading)
        absent = [FEATURES[name].label.lower() for name in service.REQUIRED_FIELDS if form.get(name) is None]
        if absent:
            return quick_render(request, form=form, reading=view,
                                error=f"Ảnh không cho biết {' và '.join(absent)}. Hãy điền vào ô bên dưới rồi bấm "
                                      "Phân tích hồ sơ.")
        unstated = service.complete_profile(form)[1]
        try:
            profile, remarks = service.parse_form_profile(form)
        except service.ServiceError as error:
            return quick_render(request, form=form, reading=view, error=str(error))
        return quick_render(request, form=form, reading=view,
                            result=quick_result(engine, profile, remarks, label, unstated, form))

    # --- Tài khoản và khoá API ------------------------------------------------------------------
    @app.get("/tai-khoan", response_class=HTMLResponse)
    def account(request: Request, user: Any = Depends(require_user)) -> Response:
        return render(request, "account.html", keys=database.api_keys(user["id"]), new_key="", error="")

    @app.post("/tai-khoan/mat-khau", response_class=HTMLResponse)
    def change_password(request: Request, user: Any = Depends(require_user), csrf: str = Form(""),
                        current: str = Form(""), new: str = Form(""), again: str = Form("")) -> Response:
        check_csrf(request, csrf)
        error = ""
        user_key = f"u:{user['username'].lower()}"
        if throttle.blocked(user_key):
            return render(request, "account.html", 429, keys=database.api_keys(user["id"]), new_key="",
                          error="Nhập sai mật khẩu hiện tại quá nhiều lần. Hãy đợi 5 phút rồi thử lại.")
        if not security.verify_password(current, user["password_hash"]):
            throttle.fail(user_key)              # dùng chung bộ đếm với trang đăng nhập: không dò được mật khẩu
            error = "Mật khẩu hiện tại không đúng."
        elif new != again:
            error = "Hai lần gõ mật khẩu mới không khớp."
        elif new == current:
            error = "Mật khẩu mới phải khác mật khẩu hiện tại."
        else:
            error = security.password_problem(new)
        if error:
            return render(request, "account.html", 400, keys=database.api_keys(user["id"]), new_key="", error=error)
        database.set_password(user["id"], new, must_change=False)
        log(request, user, "doi_mat_khau")
        token = database.open_session(user["id"])
        response = redirect("/tong-quan?tb=mat-khau")
        response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", secure=only_https(request),
                            max_age=storage.SESSION_HOURS * 3600)
        return response

    @app.post("/tai-khoan/khoa-api", response_class=HTMLResponse)
    def create_key(request: Request, user: Any = Depends(require_user), csrf: str = Form(""),
                   label: str = Form("")) -> Response:
        check_csrf(request, csrf)
        key = database.create_api_key(user["id"], label[:60])
        log(request, user, "tao_khoa_api", label[:60])
        return render(request, "account.html", keys=database.api_keys(user["id"]), new_key=key, error="")

    @app.post("/tai-khoan/khoa-api/{key_id}/thu-hoi")
    def revoke_key(request: Request, key_id: int, user: Any = Depends(require_user), csrf: str = Form("")) -> Response:
        check_csrf(request, csrf)
        if database.revoke_api_key(user["id"], key_id):
            log(request, user, "thu_hoi_khoa_api", f"khoá #{key_id}")
        return redirect("/tai-khoan?tb=thu-hoi")

    @app.get("/tai-lieu-api", response_class=HTMLResponse)
    def api_docs(request: Request, user: Any = Depends(require_user)) -> Response:
        results, _ = service.score_profiles(get_engine(), [_EXAMPLE, _MINIMAL_EXAMPLE], explain=True)  # kết quả thật
        fields = [{"name": name, "label": FEATURES[name].label, "required": name in service.REQUIRED_FIELDS,
                   "doc": field_doc(name)} for name in FEATURE_NAMES]
        return render(request, "api.html", example=_EXAMPLE, sample=results[0], minimal_example=_MINIMAL_EXAMPLE,
                      minimal_sample=results[1], fields=fields, environment_names=ENVIRONMENT_FEATURES,
                      statuses=service.STATUS_LABELS, max_profiles=service.MAX_API_PROFILES,
                      base_url=str(request.base_url).rstrip("/"))

    # --- Quản trị -------------------------------------------------------------------------------
    @app.get("/quan-tri/nguoi-dung", response_class=HTMLResponse)
    def users_page(request: Request, user: Any = Depends(require_admin)) -> Response:
        return render(request, "users.html", users=database.users(), created=None, error="")

    @app.post("/quan-tri/nguoi-dung", response_class=HTMLResponse)
    def create_user(request: Request, user: Any = Depends(require_admin), csrf: str = Form(""),
                    username: str = Form(""), full_name: str = Form(""), role: str = Form("staff")) -> Response:
        check_csrf(request, csrf)
        username, full_name = username.strip(), full_name.strip()
        error = ""
        if not username or not full_name:
            error = "Hãy điền cả tên đăng nhập và họ tên."
        elif not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", username):   # chỉ ASCII: không có hai tên trông giống hệt nhau
            error = "Tên đăng nhập chỉ gồm chữ không dấu, số và các dấu . _ -, tối đa 40 ký tự."
        elif database.user_by_name(username) is not None:
            error = f"Tên đăng nhập \"{username}\" đã có người dùng."
        elif role not in storage.ROLE_LABELS:
            error = "Vai trò không hợp lệ."
        if error:
            return render(request, "users.html", 400, users=database.users(), created=None, error=error)
        password = security.temporary_password()
        database.create_user(username, full_name, role, password, must_change=True)
        log(request, user, "tao_tai_khoan", f"{username} ({storage.ROLE_LABELS[role]})")
        return render(request, "users.html", users=database.users(),
                      created={"username": username, "password": password, "reset": False}, error="")

    @app.post("/quan-tri/nguoi-dung/{user_id}/khoa", response_class=HTMLResponse)
    def toggle_user(request: Request, user_id: int, user: Any = Depends(require_admin), csrf: str = Form("")) -> Response:
        check_csrf(request, csrf)
        target = database.user(user_id)
        if target is None:
            raise HTTPException(404, "Không tìm thấy tài khoản.")
        if target["id"] == user["id"]:
            return render(request, "users.html", 400, users=database.users(), created=None,
                          error="Không tự khoá tài khoản của chính mình.")
        if target["active"] and target["role"] == storage.ROLE_ADMIN and database.active_admins() <= 1:
            return render(request, "users.html", 400, users=database.users(), created=None,
                          error="Phải còn ít nhất một tài khoản quản trị đang hoạt động.")
        database.set_active(user_id, not target["active"])
        log(request, user, "khoa_tai_khoan" if target["active"] else "mo_khoa_tai_khoan", target["username"])
        return redirect("/quan-tri/nguoi-dung?tb=da-luu")

    @app.post("/quan-tri/nguoi-dung/{user_id}/dat-lai", response_class=HTMLResponse)
    def reset_user(request: Request, user_id: int, user: Any = Depends(require_admin), csrf: str = Form("")) -> Response:
        check_csrf(request, csrf)
        target = database.user(user_id)
        if target is None:
            raise HTTPException(404, "Không tìm thấy tài khoản.")
        password = security.temporary_password()
        database.set_password(user_id, password, must_change=True)
        log(request, user, "dat_lai_mat_khau", target["username"])
        return render(request, "users.html", users=database.users(),
                      created={"username": target["username"], "password": password, "reset": True}, error="")

    @app.get("/quan-tri/nhat-ky", response_class=HTMLResponse)
    def audit_page(request: Request, trang: int = 1, user: Any = Depends(require_admin)) -> Response:
        page = max(1, trang)
        rows, total = database.audit(AUDIT_PER_PAGE, (page - 1) * AUDIT_PER_PAGE)
        return render(request, "audit.html", rows=rows, page=page,
                      pages=max(1, math.ceil(total / AUDIT_PER_PAGE)), total=total)

    @app.get("/quan-tri/du-lieu", response_class=HTMLResponse)
    def backups_page(request: Request, user: Any = Depends(require_admin)) -> Response:
        files = database.backups(settings.backups) if settings.backups else []
        copies = [{"at": storage.local_text(datetime.fromtimestamp(file.stat().st_mtime, timezone.utc).isoformat()), "mb": file.stat().st_size / 1e6} for file in files]
        return render(request, "backups.html", copies=copies, folder=settings.backups, keep=storage.KEEP_BACKUPS, stem=database.path.stem)

    @app.post("/quan-tri/du-lieu/tai-ve")
    def backup_download(request: Request, user: Any = Depends(require_admin), csrf: str = Form("")) -> Response:
        """Một bản sao mới của cả cơ sở dữ liệu, tải về máy của quản trị; bản tạm trên máy chủ xoá ngay sau khi gửi."""
        check_csrf(request, csrf)
        for left in database.path.parent.glob(".tai-ve-*"):          # lần tải trước đứt mạng giữa chừng thì bản tạm còn sót lại
            if datetime.now().timestamp() - left.stat().st_mtime > 3600:
                left.unlink(missing_ok=True)
        name = f"{database.path.stem}-{storage.here():%Y%m%d-%H%M}.db"
        log(request, user, "sao_luu", name)
        copy = database.backup(database.path.with_name(f".tai-ve-{security.new_token()[:12]}.db"))
        return FileResponse(copy, media_type="application/octet-stream", filename=name, background=BackgroundTask(copy.unlink, missing_ok=True))

    # --- Bác sĩ duyệt nội dung cho bệnh nhân ---------------------------------------------------------
    def doctor_page(request: Request, status_code: int = 200, **more: Any) -> Response:
        results = database.reviews()
        changes = doctor.swaps(results)
        rows = [{**result, "standing": doctor.standing(result), "at_text": storage.local_text(result["at"]),
                 "fixes": [{**fix, "n": n, "parts": doctor.parts(fix["said"], changes)} for n, fix in enumerate(result["fixes"])]} for result in reversed(results)]
        todo = [(row, fix) for row in rows for fix in row["fixes"] if not fix["done"]]
        done = [(row, fix, old, new) for row in rows for fix in row["fixes"] if fix["done"] == doctor.NEW for old, new in fix["swaps"].items()]
        return render(request, "doctor.html", status_code, amended=False, rows=rows, todo=todo, done=done, holding=doctor.approval(results),
                      suggest=doctor.suggest, room=doctor.room, **more)

    @app.get("/quan-tri/duyet", response_class=HTMLResponse)
    def doctor_view(request: Request, user: Any = Depends(require_admin)) -> Response:
        return doctor_page(request)

    @app.post("/quan-tri/duyet")
    def doctor_result(request: Request, user: Any = Depends(require_admin), csrf: str = Form(""), ket_qua: str = Form("")) -> Response:
        """Dán kết quả của phiếu duyệt."""
        check_csrf(request, csrf)
        try:
            result = doctor.carry(doctor.read(ket_qua), database.reviews())
        except doctor.NotAResult as error:
            return doctor_page(request, 400, wrong=str(error), pasted=ket_qua[:20_000])
        database.add_review(user["id"], result)
        log(request, user, "ghi_duyet", f"{result['name'] or 'không ghi tên'}, bản {result['version']}")
        return redirect("/quan-tri/duyet?tb=da-ghi-duyet")

    @app.post("/quan-tri/duyet/{review_id}/cau/{n}")
    def doctor_fix(request: Request, review_id: int, n: int, user: Any = Depends(require_admin), csrf: str = Form(""), cach: str = Form(""),
                   dong_y: str = Form(""), cau: list[str] = Form([])) -> Response:
        """Một câu bác sĩ muốn sửa: dùng câu mới, giữ câu cũ (cả hai đều cần bác sĩ đồng ý), hoặc mở ra làm lại."""
        check_csrf(request, csrf)
        results = database.reviews()
        result = next((item for item in results if item["id"] == review_id), None)
        if result is None or not 0 <= n < len(result["fixes"]) or cach not in (doctor.NEW, doctor.KEPT, "lai"):
            raise HTTPException(404)
        fix, parts = result["fixes"][n], doctor.parts(result["fixes"][n]["said"], doctor.swaps(results))
        if cach == "lai":
            fix["done"] = ""
        elif not dong_y:
            return doctor_page(request, 400, wrong_fix=(review_id, n, "Hãy hỏi lại bác sĩ, rồi đánh dấu là bác sĩ đồng ý."), written=cau)
        elif cach == doctor.KEPT:
            fix.update(done=doctor.KEPT, swaps={})
        else:
            try:
                new = {old: doctor.tidy(line, old) for (old, _), line in zip(parts, cau, strict=True)}
                if all(line == now for line, (_, now) in zip(new.values(), parts)):
                    raise ValueError("Câu mới giống hệt câu đang dùng.")
            except ValueError as error:
                return doctor_page(request, 400, wrong_fix=(review_id, n, str(error)), written=cau)
            fix.update(done=doctor.NEW, swaps={old: line for old, line in new.items() if line != old})
        database.change_review(review_id, result)
        told, notice = {doctor.NEW: ("dùng câu mới", "da-doi-cau"), doctor.KEPT: ("giữ câu cũ", "da-giu-cau")}.get(cach, ("mở lại", "da-luu"))
        log(request, user, "sua_cau", f"{fix['where']}: {told}")
        return redirect(f"/quan-tri/duyet?tb={notice}")

    @app.post("/quan-tri/duyet/{review_id}/bo")
    def doctor_drop(request: Request, review_id: int, user: Any = Depends(require_admin), csrf: str = Form("")) -> Response:
        check_csrf(request, csrf)
        if not database.drop_review(review_id):
            raise HTTPException(404)
        log(request, user, "bo_duyet", str(review_id))
        return redirect("/quan-tri/duyet?tb=da-bo-duyet")

    # --- API JSON ----------------------------------------------------------------------------------
    @app.get("/api/v1/health", tags=["Hệ thống"], summary="Máy chủ và mô hình đang chạy")
    def health() -> dict[str, Any]:
        meta = get_engine().metadata
        return {"status": "ok", "version": __version__, "model": meta.get("model_label"),
                "trained_on": meta.get("trained_on")}

    @app.post("/api/v1/score", tags=["Chấm điểm"], summary="Chấm một hoặc nhiều hồ sơ (không lưu)")
    def api_score(request: Request, body: ScoreRequest, user: Any = Depends(api_user)) -> dict[str, Any]:
        if not api_quota.take(f"u:{user['id']}", len(body.profiles)):
            raise HTTPException(429, f"Vượt hạn mức {API_PROFILES_PER_MINUTE} hồ sơ mỗi phút cho một tài khoản; "
                                     "hãy chờ một phút rồi gửi tiếp.")
        engine = get_engine()
        if body.population not in engine.populations():
            raise HTTPException(422, "Bộ ngưỡng không hợp lệ; dùng một trong: " + ", ".join(engine.populations()))
        engine = engine.for_population(body.population)
        try:
            environment = service.parse_environment(body.environment.model_dump() if body.environment else {})
            results, notices = service.score_profiles(engine, [profile.model_dump() for profile in body.profiles],
                                                      body.explain, environment)
        except service.ServiceError as error:
            raise HTTPException(400, str(error)) from error
        log(request, user, "api_cham", f"{so(len(results))} hồ sơ, ngưỡng {engine.population}")
        return {"results": results, "notices": notices, "population": engine.population,
                "thresholds_percent": {key: round(value * 100, 2) for key, value in engine.thresholds.items()},
                "score_meaning": service.SCORE_MEANING,
                "data_origin": service.DATA_ORIGIN, "time_frame_note": report.TIME_FRAME_NOTE,
                "disclaimer": batch.DISCLAIMER}

    @app.get("/api/v1/campaigns", tags=["Đợt khám"], summary="Danh sách đợt khám và số liệu tổng hợp")
    def api_campaigns(request: Request, user: Any = Depends(api_user)) -> dict[str, Any]:
        with database.connect() as conn:
            items = service.campaigns_overview(conn, user)
        log(request, user, "api_doc", "danh sách đợt khám")
        keys = ("id", "name", "exam_date", "created_at", "population", "total", "scored", "high", "moderate", "low",
                "flagged", "slots", "planned", "contacted", "examined")
        return {"campaigns": [{key: item[key] for key in keys} for item in items]}

    @app.get("/api/v1/campaigns/{campaign_id}/people", tags=["Đợt khám"],
             summary="Người trong một đợt khám, theo thứ tự mời")
    def api_people(request: Request, campaign_id: int, flagged_only: bool = False, planned_only: bool = False,
                   status: str = "", page: int = 1, user: Any = Depends(api_user)) -> dict[str, Any]:
        if status and status not in service.STATUS_LABELS:   # gõ sai thì báo lỗi, không lặng lẽ trả về cả đợt
            raise HTTPException(422, "Trạng thái không hợp lệ; dùng một trong: " + ", ".join(service.STATUS_LABELS))
        group = "plan" if planned_only else "flagged" if flagged_only else ""
        chosen = service.PeopleFilter(group=group, status=status, page=max(1, page))
        with database.connect() as conn:
            if service.campaign(conn, campaign_id) is None:
                raise HTTPException(404, "Không tìm thấy đợt khám.")
            items, total = service.people(conn, campaign_id, chosen)
        log(request, user, "api_doc", f"đợt #{campaign_id}, trang {chosen.page}")
        keys = ("id", "rank", "row_no", "code", "name", "ok", "risk", "band", "band_label", "flagged", "in_plan",
                "prior_stroke", guidelines.AFIB, "top_increase", "top_decrease", "status", "status_label", "outcome", "follow_note",
                "first_step", "asked", "done_steps", "row_note")
        return {"total": total, "page": chosen.page, "per_page": service.PER_PAGE,
                "people": [{key: json.loads(item[key]) if key == "done_steps" else item[key] for key in keys} for item in items]}

    @app.patch("/api/v1/people/{person_id}", tags=["Đợt khám"], summary="Cập nhật trạng thái theo dõi một người")
    def api_update(request: Request, person_id: int, body: StatusUpdate, user: Any = Depends(api_user)) -> dict[str, Any]:
        with database.connect() as conn:
            item = service.person(conn, person_id)
            if item is None:
                raise HTTPException(404, "Không tìm thấy người này.")
            try:
                service.set_status(conn, item["campaign_id"], [person_id], body.status, user, note=body.note,
                                   outcome=body.outcome)
            except service.ServiceError as error:
                raise HTTPException(400, str(error)) from error
            item = service.person(conn, person_id)
        log(request, user, "api_cap_nhat", f"đợt #{item['campaign_id']}, dòng {item['row_no']} -> {item['status_label']}")
        return {"id": person_id, "status": item["status"], "status_label": item["status_label"],
                "outcome": item["outcome"], "follow_note": item["follow_note"]}

    app.add_middleware(security.BodyLimit, limit_for=body_limit)   # ngoài cùng: chặn trước mọi bước khác
    return app


def _safe_next(target: str) -> str:
    """Chỉ cho chuyển tiếp tới đường dẫn nội bộ (chống chuyển hướng ra trang lạ)."""
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/tong-quan"
