"""Mật khẩu, mã phiên, khoá API và chặn đoán mật khẩu. Chỉ dùng thư viện chuẩn."""

from __future__ import annotations

import base64
import functools
import hashlib
import hmac
import secrets
import threading
import time

MIN_PASSWORD_LENGTH = 10
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}
API_KEY_PREFIX = "sa_"


def hash_password(password: str) -> str:
    """Băm bằng scrypt với muối ngẫu nhiên; chuỗi lưu giữ cả tham số để đổi tham số sau này."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, dklen=32, **_SCRYPT)
    encode = lambda raw: base64.b64encode(raw).decode("ascii")  # noqa: E731
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${encode(salt)}${encode(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=base64.b64decode(salt),
                                n=int(n), r=int(r), p=int(p), dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


@functools.lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(16))


def waste_password_check(password: str) -> None:
    """Chạy một phép băm scrypt vô ích khi tên đăng nhập không tồn tại hoặc đã bị khoá.

    Nếu không, đăng nhập với tên không tồn tại trả lời nhanh gấp ba (không phải băm), và ai cũng đo được thời gian
    trả lời để dò ra những tên đăng nhập có thật.
    """
    verify_password(password, _dummy_hash())


def password_problem(password: str) -> str:
    """Lý do mật khẩu chưa đạt (chuỗi rỗng nếu đạt)."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Mật khẩu cần ít nhất {MIN_PASSWORD_LENGTH} ký tự."
    if password.isdigit() or password.isalpha():
        return "Mật khẩu cần có cả chữ và số."
    return ""


def temporary_password() -> str:
    """Mật khẩu tạm cho tài khoản mới hoặc khi đặt lại: người dùng phải đổi ở lần đăng nhập đầu."""
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(14))
        if not password_problem(candidate):
            return candidate


IP_LIMIT = 30          # số lần đăng nhập sai trong 5 phút từ một địa chỉ IP trước khi khoá tạm địa chỉ đó


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> str:
    """Chỉ lưu bản băm của mã phiên và khoá API: lộ cơ sở dữ liệu không lộ mã còn hiệu lực."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_api_key() -> str:
    return API_KEY_PREFIX + secrets.token_urlsafe(32)


class LoginThrottle:
    """Khoá tạm một tên đăng nhập (hoặc một địa chỉ IP) sau nhiều lần sai liên tiếp.

    Ứng dụng dùng hai bộ đếm: theo tên đăng nhập (5 lần trong 5 phút, chống dò mật khẩu một tài khoản) và theo địa
    chỉ IP với ngưỡng cao hơn (IP_LIMIT), vì cả phòng làm việc sau một đường mạng thường dùng chung một địa chỉ.
    """

    def __init__(self, limit: int = 5, window: float = 300.0) -> None:
        self.limit, self.window = limit, window
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        return [moment for moment in self._failures.get(key, []) if now - moment < self.window]

    def blocked(self, *keys: str) -> bool:
        now = time.monotonic()
        with self._lock:
            return any(len(self._recent(key, now)) >= self.limit for key in keys)

    def fail(self, *keys: str) -> None:
        now = time.monotonic()
        with self._lock:
            for key in keys:
                self._failures[key] = self._recent(key, now) + [now]

    def reset(self, *keys: str) -> None:
        with self._lock:
            for key in keys:
                self._failures.pop(key, None)


class RateLimit:
    """Giới hạn số đơn vị (ảnh, hồ sơ) một người được dùng trong một khoảng thời gian trượt.

    Dùng cho các việc tốn tiền hoặc tốn máy: đọc ảnh bệnh án gọi một dịch vụ tính phí theo lần gọi, và API chấm
    điểm chiếm CPU của máy chủ. Bộ đếm nằm trong bộ nhớ, khởi động lại máy chủ là đếm lại từ đầu.
    """

    def __init__(self, limit: int, window: float) -> None:
        self.limit, self.window = limit, window
        self._spent: dict[str, list[tuple[float, int]]] = {}
        self._lock = threading.Lock()

    def take(self, key: str, cost: int = 1) -> bool:
        """Trừ ``cost`` đơn vị của ``key`` nếu còn đủ hạn mức; trả về False (và không trừ gì) nếu không đủ."""
        now = time.monotonic()
        with self._lock:
            recent = [(moment, amount) for moment, amount in self._spent.get(key, []) if now - moment < self.window]
            if sum(amount for _, amount in recent) + cost > self.limit:
                self._spent[key] = recent
                return False
            self._spent[key] = recent + [(now, cost)]
            return True


class BodyLimit:
    """Middleware ASGI: từ chối yêu cầu có thân lớn hơn hạn mức của đường dẫn, *trước* khi máy chủ đọc hết nó.

    Không có lớp này, một người chưa đăng nhập gửi được hàng chục MB tới bất kỳ biểu mẫu nào, và máy chủ đọc, lưu
    tạm, phân tích trọn vẹn rồi mới đến bước kiểm tra đăng nhập.
    """

    def __init__(self, app, limit_for) -> None:
        self.app, self.limit_for = app, limit_for

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        limit = self.limit_for(scope["path"])
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            await self._reject(send, limit)
            return
        received, started = 0, False

        async def guarded_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _TooLarge()
            return message

        async def tracked_send(message):
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, guarded_receive, tracked_send)
        except _TooLarge:
            if not started:
                await self._reject(send, limit)

    @staticmethod
    async def _reject(send, limit: int) -> None:
        text = (f"Dữ liệu gửi lên quá lớn (tối đa {max(1, limit // (1024 * 1024))} MB cho trang này).").encode("utf-8")
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                (b"content-length", str(len(text)).encode("ascii"))]})
        await send({"type": "http.response.body", "body": text})


class _TooLarge(Exception):
    pass
