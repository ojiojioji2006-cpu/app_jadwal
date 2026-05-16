import sqlite3
import bcrypt
import time

DB_PATH = "database.db"

MAX_ATTEMPTS    = 5
LOCKOUT_SECONDS = 300  # 5 menit

_failed: dict = {}


class AuthService:

    def __init__(self):
        self._init_db()

    def _connect(self):
        return sqlite3.connect(DB_PATH)

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id                INTEGER PRIMARY KEY AUTOINCREMENT,
                    username          TEXT    UNIQUE NOT NULL,
                    password          TEXT    NOT NULL,
                    email             TEXT    DEFAULT '',
                    push_subscription TEXT    DEFAULT NULL,
                    created           TEXT    DEFAULT (datetime('now'))
                )
            """)
            conn.commit()

    def register(self, username: str, password: str, email: str = "") -> bool:
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO users (username, password, email) VALUES (?, ?, ?)",
                    (username, hashed, email)
                )
                conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def login(self, username: str, password: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT password FROM users WHERE username = ?", (username,)
            ).fetchone()
        if not row:
            return False
        return bcrypt.checkpw(password.encode(), row[0].encode())

    # ─── Rate Limiting ───────────────────────────────────────────────────

    def is_rate_limited(self, ip: str) -> tuple[bool, int]:
        data = _failed.get(ip)
        if not data:
            return False, 0
        if data["count"] >= MAX_ATTEMPTS:
            elapsed   = time.time() - data["first_time"]
            remaining = int(LOCKOUT_SECONDS - elapsed)
            if remaining > 0:
                return True, remaining
            del _failed[ip]
        return False, 0

    def record_failed(self, ip: str):
        if ip not in _failed:
            _failed[ip] = {"count": 0, "first_time": time.time()}
        _failed[ip]["count"] += 1

    def reset_attempts(self, ip: str):
        _failed.pop(ip, None)

    def remaining_attempts(self, ip: str) -> int:
        data = _failed.get(ip)
        if not data:
            return MAX_ATTEMPTS
        return max(0, MAX_ATTEMPTS - data["count"])
