"""Mật khẩu, mã phiên, khoá API và chặn đoán mật khẩu. Chỉ dùng thư viện chuẩn."""

from __future__ import annotations

import base64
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


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> str:
    """Chỉ lưu bản băm của mã phiên và khoá API: lộ cơ sở dữ liệu không lộ mã còn hiệu lực."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_api_key() -> str:
    return API_KEY_PREFIX + secrets.token_urlsafe(32)


class LoginThrottle:
    """Khoá tạm một tên đăng nhập (hoặc một địa chỉ IP) sau nhiều lần sai liên tiếp."""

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
