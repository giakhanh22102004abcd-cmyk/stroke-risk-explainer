"""Lưu trữ SQLite một tệp: đủ cho một công ty vài nghìn nhân viên. Sao lưu bằng :meth:`Database.backup`, đừng chép tệp bằng tay.

Mỗi yêu cầu mở một kết nối riêng (SQLite chế độ WAL cho phép đọc song song với một luồng ghi).
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..schema import fold_text
from . import security

SESSION_HOURS = 10    # một ca làm việc; hết hạn thì đăng nhập lại
PATIENT_LINK_DAYS = 30        # trang riêng của bệnh nhân mở được trong bao lâu
KEEP_BACKUPS = 14             # mỗi ngày một bản sao, giữ hai tuần: hồ sơ đã xoá cũng hết trong mọi bản sao trước hạn 20 ngày của luật

ROLE_ADMIN, ROLE_STAFF = "admin", "staff"
ROLE_LABELS = {ROLE_ADMIN: "Quản trị", ROLE_STAFF: "Nhân viên y tế, nhân sự"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'staff')),
    password_hash TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    must_change_password INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS api_keys (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    prefix TEXT NOT NULL,
    key_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    last_used_at TEXT,
    revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    exam_date TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    source_name TEXT NOT NULL,
    source_sha256 TEXT NOT NULL DEFAULT '',
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    replaced_at TEXT NOT NULL DEFAULT '',
    n_total INTEGER NOT NULL,
    n_scored INTEGER NOT NULL,
    model_label TEXT NOT NULL,
    trained_on TEXT NOT NULL,
    threshold_screening REAL NOT NULL,
    threshold_high REAL NOT NULL,
    environment TEXT,
    notices TEXT,
    population TEXT NOT NULL DEFAULT 'all',
    slots INTEGER,
    consent_at TEXT NOT NULL DEFAULT '',
    restricted INTEGER NOT NULL DEFAULT 0,
    keep_months INTEGER,
    by_age INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS campaign_staff (
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (campaign_id, user_id)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    row_no INTEGER NOT NULL,
    code TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    extra TEXT NOT NULL DEFAULT '{}',
    profile TEXT NOT NULL,
    ok INTEGER NOT NULL,
    risk REAL,
    band TEXT,
    flagged INTEGER,
    percentile REAL,
    aged REAL,
    top_increase TEXT NOT NULL DEFAULT '',
    top_decrease TEXT NOT NULL DEFAULT '',
    row_note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'chua_lien_he',
    follow_note TEXT NOT NULL DEFAULT '',
    outcome TEXT NOT NULL DEFAULT '',
    sbp REAL,
    dbp REAL,
    prior_stroke INTEGER NOT NULL DEFAULT 0,
    atrial_fibrillation INTEGER NOT NULL DEFAULT 0,
    in_plan INTEGER,
    first_step TEXT NOT NULL DEFAULT '',
    first_step_at TEXT NOT NULL DEFAULT '',
    asked TEXT NOT NULL DEFAULT '',
    asked_at TEXT NOT NULL DEFAULT '',
    done_steps TEXT NOT NULL DEFAULT '{}',
    consent_at TEXT NOT NULL DEFAULT '',
    data_ask TEXT NOT NULL DEFAULT '',
    data_ask_at TEXT NOT NULL DEFAULT '',
    data_told_at TEXT NOT NULL DEFAULT '',
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at TEXT
);
CREATE INDEX IF NOT EXISTS people_by_campaign ON people(campaign_id, risk DESC);
CREATE TABLE IF NOT EXISTS patient_links (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    opened_at TEXT,
    opens INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS patient_links_by_person ON patient_links(person_id);
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    since TEXT NOT NULL,
    day TEXT NOT NULL,
    evening INTEGER NOT NULL,
    sbp INTEGER NOT NULL,
    dbp INTEGER NOT NULL,
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS readings_by_person ON readings(person_id, since);
CREATE TABLE IF NOT EXISTS switches (
    name TEXT PRIMARY KEY,
    since TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    username TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    ip TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS audit_by_time ON audit(at DESC);
"""


# Giờ hiện cho người dùng luôn là giờ Việt Nam (không có giờ mùa hè), dù máy chủ hay Docker đặt giờ khác.
VIETNAM = timezone(timedelta(hours=7))


def now() -> datetime:
    return datetime.now(timezone.utc)


def here(moment: datetime | None = None) -> datetime:
    return (moment or now()).astimezone(VIETNAM)


def stamp(moment: datetime | None = None) -> str:
    return (moment or now()).isoformat(timespec="seconds")


def local_text(value: str | None, with_time: bool = True) -> str:
    """'2026-12-07T08:05:00+00:00' -> '07/12/2026 15:05', giờ Việt Nam."""
    if not value:
        return ""
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return value
    if moment.tzinfo is not None:
        moment = here(moment)
    return moment.strftime("%d/%m/%Y %H:%M" if with_time else "%d/%m/%Y")


# Cột thêm sau phiên bản đầu: cơ sở dữ liệu đã có từ trước được bổ sung khi mở.
_ADDED_COLUMNS = {
    # environment: JSON {tên biến môi trường: số} khai báo chung cho cả đợt; notices: JSON [ghi chú của tệp].
    # Cả hai cho phép NULL: đợt lập trước phiên bản 2 không có.
    "campaigns": [("source_sha256", "TEXT NOT NULL DEFAULT ''"), ("replaced_at", "TEXT NOT NULL DEFAULT ''"),
                  ("environment", "TEXT"), ("notices", "TEXT"),
                  # population: bộ ngưỡng theo quần thể dùng khi chấm đợt (PredictionEngine.for_population). Đợt lập
                  # trước khi có lựa chọn này được chấm bằng bộ gốc, nên mặc định 'all'.
                  ("population", "TEXT NOT NULL DEFAULT 'all'"),
                  # slots: số suất khám chuyên sâu của đợt; NULL là mời mọi người vượt ngưỡng sàng lọc.
                  ("slots", "INTEGER"),
                  # consent_at: lúc người tải tệp xác nhận mọi người trong danh sách đã đồng ý; rỗng là chưa ghi nhận.
                  ("consent_at", "TEXT NOT NULL DEFAULT ''"),
                  # restricted: 1 là chỉ người trong campaign_staff (và quản trị) mở được đợt; keep_months: giữ hồ sơ bao nhiêu tháng, NULL là chưa đặt.
                  ("restricted", "INTEGER NOT NULL DEFAULT 0"), ("keep_months", "INTEGER"),
                  # by_age: 1 là xếp có tính thêm tuổi (service.set_by_age); điểm để xếp của từng người khi ấy nằm ở people.aged.
                  ("by_age", "INTEGER NOT NULL DEFAULT 0")],
    # prior_stroke: tệp ghi người này đã từng đột quỵ; atrial_fibrillation: ghi rung nhĩ. Mô hình không dùng hai điều này. in_plan: có trong diện mời khám không (service.refresh_plan).
    # first_step: việc chính bệnh nhân chọn làm trước trên trang của họ (khoá của guidelines.FIRST_STEPS), và lúc chọn.
    "people": [("aged", "REAL"), ("outcome", "TEXT NOT NULL DEFAULT ''"), ("sbp", "REAL"), ("dbp", "REAL"),
               ("prior_stroke", "INTEGER NOT NULL DEFAULT 0"), ("atrial_fibrillation", "INTEGER NOT NULL DEFAULT 0"), ("in_plan", "INTEGER"),
               ("first_step", "TEXT NOT NULL DEFAULT ''"), ("first_step_at", "TEXT NOT NULL DEFAULT ''"),
               # asked, asked_at: câu trả lời của lần hỏi thăm gần nhất (follow.ANSWERS) khi việc chưa xong; done_steps: JSON {việc đã làm: lúc xong}.
               ("asked", "TEXT NOT NULL DEFAULT ''"), ("asked_at", "TEXT NOT NULL DEFAULT ''"), ("done_steps", "TEXT NOT NULL DEFAULT '{}'"),
               # consent_at: lúc bệnh nhân nhập tay đồng ý cho lưu. data_ask: họ xin sửa hay xoá hồ sơ (privacy.ASKS), data_told_at: đã trả lời họ lúc nào.
               ("consent_at", "TEXT NOT NULL DEFAULT ''"), ("data_ask", "TEXT NOT NULL DEFAULT ''"), ("data_ask_at", "TEXT NOT NULL DEFAULT ''"),
               ("data_told_at", "TEXT NOT NULL DEFAULT ''"),
               # recall: câu trả lời khi được hỏi lại sau phim, JSON {khoá của mechanism.ASKS: 1 đúng ngay từ đầu, 0 chưa}; chỉ giữ lần gần nhất.
               ("recall", "TEXT NOT NULL DEFAULT '{}'"), ("recall_at", "TEXT NOT NULL DEFAULT ''"),
               # before_after: khi nơi khám đang đo phim có giúp không, JSON {"truoc": câu trả lời trước khi xem, "sau": lần đầu sau khi xem}, mỗi bên như recall.
               ("before_after", "TEXT NOT NULL DEFAULT '{}'")],
}
# Giá trị của cột mới trên dữ liệu đã có: đợt cũ mời theo ngưỡng, nên diện mời khám là người vượt ngưỡng.
_BACKFILL = {("people", "in_plan"): "UPDATE people SET in_plan = flagged"}


# Thanh trên của mọi trang đếm người cần hỏi thăm, nên chỉ đọc đúng những người đó. Lập sau khi các cột đã có đủ.
_LATE_INDEXES = ("CREATE INDEX IF NOT EXISTS people_by_step ON people(first_step_at) WHERE first_step != ''",
                 "CREATE INDEX IF NOT EXISTS people_by_ask ON people(data_ask_at) WHERE data_ask != ''")


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    for table, columns in _ADDED_COLUMNS.items():
        present = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, spec in columns:
            if name not in present:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {spec}")
                if (table, name) in _BACKFILL:
                    conn.execute(_BACKFILL[table, name])


def check_copy(conn: sqlite3.Connection) -> None:
    """Báo lỗi khi tệp hỏng, hoặc không phải dữ liệu của ứng dụng này."""
    try:
        sound = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    except sqlite3.DatabaseError as error:
        raise ValueError("Tệp này không phải bản sao lưu, hoặc đã hỏng.") from error
    if not sound or not {"users", "campaigns", "people", "audit"} <= tables:
        raise ValueError("Tệp này không phải bản sao lưu, hoặc đã hỏng.")


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._prepare()

    def _prepare(self) -> None:
        """Lập bảng còn thiếu và bổ sung cột mới, nên cơ sở dữ liệu của phiên bản cũ mở được ngay."""
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            _add_missing_columns(conn)
            for statement in _LATE_INDEXES:
                conn.execute(statement)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        # fold(): chữ thường, bỏ dấu - để ô tìm kiếm khớp "nguyễn" với "NGUYỄN" (LIKE của SQLite chỉ bỏ hoa/thường
        # với chữ không dấu).
        conn.create_function("fold", 1, lambda value: "" if value is None else fold_text(value), deterministic=True)
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- Sao lưu và phục hồi ------------------------------------------------------
    def backup(self, target: str | Path) -> Path:
        """Chép cả cơ sở dữ liệu ra một tệp, kể cả khi máy chủ đang chạy.

        Chép tệp ``.db`` bằng tay thì có thể thiếu những gì vừa ghi: SQLite để chúng trong tệp ``-wal`` bên cạnh. Bản sao được kiểm rồi mới
        mang tên thật, nên một tệp có tên đúng là một bản dùng được. Chỉ tài khoản đang chạy lệnh đọc được nó.
        """
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".dang-ghi")
        part.unlink(missing_ok=True)
        part.touch(mode=0o600)
        with self.connect() as conn, closing(sqlite3.connect(part)) as copy:
            conn.backup(copy)
            copy.execute("PRAGMA journal_mode = DELETE")      # bản sao là đúng một tệp
            check_copy(copy)
        os.replace(part, target)
        return target

    def backups(self, folder: str | Path) -> list[Path]:
        """Các bản sao hằng ngày trong thư mục, mới nhất trước."""
        return sorted(Path(folder).glob(f"{self.path.stem}-{'[0-9]' * 8}.db"), reverse=True)

    def daily_backup(self, folder: str | Path, keep: int = KEEP_BACKUPS) -> Path | None:
        """Mỗi ngày một bản, giữ ``keep`` bản mới nhất. Hôm nay có rồi thì thôi."""
        target = Path(folder) / f"{self.path.stem}-{here():%Y%m%d}.db"
        made = None if target.exists() else self.backup(target)
        for old in self.backups(folder)[keep:]:
            old.unlink()
        return made

    def restore(self, source: str | Path) -> Path:
        """Đưa dữ liệu của một bản sao trở lại, kể cả bản của phiên bản cũ. Dữ liệu đang có được sao lưu trước; trả về bản đó, để làm
        nhầm vẫn quay lại được. Mọi người phải đăng nhập lại."""
        source = Path(source).resolve()
        if not source.is_file() or source == self.path.resolve():
            raise ValueError(f"Không thấy bản sao lưu {source}.")
        with closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as saved:
            check_copy(saved)
            before = self.backup(self.path.with_name(f"{self.path.stem}-truoc-phuc-hoi-{here():%Y%m%d-%H%M%S}.db"))
            with self.connect() as conn:
                saved.backup(conn)
        self._prepare()
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions")
        return before

    # --- Tài khoản --------------------------------------------------------------
    def create_user(self, username: str, full_name: str, role: str, password: str,
                    must_change: bool = True) -> int:
        if role not in ROLE_LABELS:
            raise ValueError(f"Vai trò không hợp lệ: {role}")
        with self.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, full_name, role, password_hash, must_change_password, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (username.strip(), full_name.strip(), role, security.hash_password(password),
                 int(must_change), stamp()),
            )
            return int(cursor.lastrowid)

    def user_by_name(self, username: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()

    def user(self, user_id: int) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    def users(self) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users ORDER BY active DESC, role, username").fetchall()

    def set_password(self, user_id: int, password: str, must_change: bool) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE users SET password_hash = ?, must_change_password = ? WHERE id = ?",
                         (security.hash_password(password), int(must_change), user_id))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            if must_change:   # quản trị đặt lại mật khẩu (thường vì nghi lộ): khoá API cũ cũng phải mất hiệu lực
                conn.execute("UPDATE api_keys SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                             (stamp(), user_id))

    def set_active(self, user_id: int, active: bool) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE users SET active = ? WHERE id = ?", (int(active), user_id))
            if not active:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
                conn.execute("UPDATE api_keys SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                             (stamp(), user_id))

    def active_admins(self) -> int:
        with self.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND active = 1").fetchone()[0])

    # --- Phiên đăng nhập --------------------------------------------------------
    def open_session(self, user_id: int) -> str:
        token = security.new_token()
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at < ?", (stamp(),))
            conn.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                         (security.digest(token), user_id, stamp(), stamp(now() + timedelta(hours=SESSION_HOURS))))
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (stamp(), user_id))
        return token

    def session_user(self, token: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute(
                "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id"
                " WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.active = 1",
                (security.digest(token), stamp()),
            ).fetchone()

    def close_session(self, token: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (security.digest(token),))

    # --- Khoá API ---------------------------------------------------------------
    def create_api_key(self, user_id: int, label: str) -> str:
        key = security.new_api_key()
        with self.connect() as conn:
            conn.execute("INSERT INTO api_keys (user_id, label, prefix, key_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                         (user_id, label.strip() or "Khoá API", key[:10], security.digest(key), stamp()))
        return key

    def api_keys(self, user_id: int) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM api_keys WHERE user_id = ? ORDER BY revoked_at IS NOT NULL, id DESC",
                                (user_id,)).fetchall()

    def revoke_api_key(self, user_id: int, key_id: int) -> bool:
        with self.connect() as conn:
            cursor = conn.execute("UPDATE api_keys SET revoked_at = ? WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
                                  (stamp(), key_id, user_id))
            return cursor.rowcount > 0

    def api_key_user(self, key: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT users.*, api_keys.id AS key_id FROM api_keys JOIN users ON users.id = api_keys.user_id"
                " WHERE api_keys.key_hash = ? AND api_keys.revoked_at IS NULL AND users.active = 1",
                (security.digest(key),),
            ).fetchone()
            if row is not None:
                conn.execute("UPDATE api_keys SET last_used_at = ? WHERE id = ?", (stamp(), row["key_id"]))
            return row

    # --- Trang riêng của bệnh nhân -----------------------------------------------
    def open_patient_link(self, person_id: int, user: Any, days: int = PATIENT_LINK_DAYS) -> str:
        """Đường dẫn mới cho một người; đường dẫn cũ của họ mất hiệu lực ngay. Cơ sở dữ liệu chỉ giữ mã băm."""
        token = security.new_token()
        with self.connect() as conn:
            conn.execute("UPDATE patient_links SET revoked_at = ? WHERE person_id = ? AND revoked_at IS NULL", (stamp(), person_id))
            conn.execute("INSERT INTO patient_links (person_id, token_hash, created_by, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                         (person_id, security.digest(token), user["id"], stamp(), stamp(now() + timedelta(days=days))))
        return token

    def patient_link(self, person_id: int) -> sqlite3.Row | None:
        """Đường dẫn còn dùng được của một người, nếu có."""
        with self.connect() as conn:
            return conn.execute("SELECT * FROM patient_links WHERE person_id = ? AND revoked_at IS NULL AND expires_at > ?"
                                " ORDER BY id DESC LIMIT 1", (person_id, stamp())).fetchone()

    def revoke_patient_link(self, person_id: int) -> bool:
        with self.connect() as conn:
            return conn.execute("UPDATE patient_links SET revoked_at = ? WHERE person_id = ? AND revoked_at IS NULL",
                                (stamp(), person_id)).rowcount > 0

    def patient_by_link(self, token: str, opened: bool = True) -> sqlite3.Row | None:
        """Người mà đường dẫn này mở ra, hoặc None khi sai, hết hạn hay đã thu hồi. ``opened``: ghi lại lần mở."""
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM patient_links WHERE token_hash = ? AND revoked_at IS NULL AND expires_at > ?",
                               (security.digest(token), stamp())).fetchone()
            if row is not None and opened:
                conn.execute("UPDATE patient_links SET opened_at = ?, opens = opens + 1 WHERE id = ?", (stamp(), row["id"]))
            return row

    def choose_first_step(self, person_id: int, name: str) -> None:
        """Việc bệnh nhân chọn làm trước; rỗng là bỏ chọn. Chọn lại một việc đã làm thì việc đó thôi nằm trong phần đã làm."""
        with self.connect() as conn:
            conn.execute("UPDATE people SET first_step = ?, first_step_at = ?, asked = '', asked_at = '', done_steps = json_remove(done_steps, ?) WHERE id = ?",
                         (name, stamp() if name else "", f'$."{name}"', person_id))

    def keep_recall(self, person_id: int, marks: dict[str, int], before: bool = False) -> None:
        """Bệnh nhân vừa trả lời. ``before``: họ được hỏi trước khi xem phim, chỉ ghi lần đầu tiên; còn lại là hỏi lại sau phim, thay cho lần trước."""
        with self.connect() as conn:
            row = conn.execute("SELECT recall, before_after FROM people WHERE id = ?", (person_id,)).fetchone()
            pair = json.loads(row["before_after"])
            if before:
                if not pair and row["recall"] == "{}":
                    conn.execute("UPDATE people SET before_after = ? WHERE id = ?", (json.dumps({"truoc": marks}), person_id))
                return
            if "truoc" in pair and "sau" not in pair:
                pair["sau"] = marks
            conn.execute("UPDATE people SET recall = ?, recall_at = ?, before_after = ? WHERE id = ?", (json.dumps(marks), stamp(), json.dumps(pair), person_id))

    def switched(self, name: str) -> str:
        """Công tắc ``name`` được bật từ lúc nào; rỗng là đang tắt."""
        with self.connect() as conn:
            row = conn.execute("SELECT since FROM switches WHERE name = ?", (name,)).fetchone()
        return row["since"] if row else ""

    def switch(self, name: str, on: bool) -> None:
        with self.connect() as conn:
            if on:
                conn.execute("INSERT OR IGNORE INTO switches (name, since) VALUES (?, ?)", (name, stamp()))
            else:
                conn.execute("DELETE FROM switches WHERE name = ?", (name,))

    # --- Bác sĩ duyệt nội dung cho bệnh nhân (doctor.py) -------------------------
    def reviews(self) -> list[dict[str, Any]]:
        """Các lần bác sĩ duyệt, cũ trước mới sau."""
        with self.connect() as conn:
            return [{**json.loads(row["result"]), "id": row["id"], "at": row["at"]} for row in conn.execute("SELECT id, at, result FROM reviews ORDER BY id")]

    def add_review(self, user_id: int, result: Mapping[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute("INSERT INTO reviews (at, user_id, result) VALUES (?, ?, ?)", (stamp(), user_id, json.dumps(result, ensure_ascii=False)))

    def change_review(self, review_id: int, result: Mapping[str, Any]) -> None:
        kept = {key: value for key, value in result.items() if key not in ("id", "at")}
        with self.connect() as conn:
            conn.execute("UPDATE reviews SET result = ? WHERE id = ?", (json.dumps(kept, ensure_ascii=False), review_id))

    def drop_review(self, review_id: int) -> bool:
        with self.connect() as conn:
            return conn.execute("DELETE FROM reviews WHERE id = ?", (review_id,)).rowcount > 0

    # --- Nhật ký truy cập -------------------------------------------------------
    def log(self, user: Any, action: str, detail: str = "", ip: str = "") -> None:
        """Ghi một dòng nhật ký: ai, lúc nào, làm gì với dữ liệu nào (không ghi dữ liệu sức khỏe)."""
        user_id = user["id"] if user is not None else None
        username = user["username"] if user is not None else ""
        with self.connect() as conn:
            conn.execute("INSERT INTO audit (at, user_id, username, action, detail, ip) VALUES (?, ?, ?, ?, ?, ?)",
                         (stamp(), user_id, username, action, detail[:500], ip[:64]))

    def audit(self, limit: int, offset: int = 0) -> tuple[list[sqlite3.Row], int]:
        with self.connect() as conn:
            total = int(conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0])
            rows = conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            return rows, total
