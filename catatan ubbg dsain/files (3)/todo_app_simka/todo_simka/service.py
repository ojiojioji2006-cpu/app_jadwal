import sqlite3
from datetime import date

DB_PATH = "database.db"


class Task:
    def __init__(self, id: int, title: str, date: str, time: str = ""):
        self.id    = id
        self.title = title
        self.date  = date
        self.time  = time  # jam upload/deadline, opsional

    @property
    def is_today(self) -> bool:
        return self.date == date.today().isoformat()

    @property
    def is_tomorrow(self) -> bool:
        from datetime import timedelta
        return self.date == (date.today() + timedelta(days=1)).isoformat()

    @property
    def is_overdue(self) -> bool:
        return self.date < date.today().isoformat()

    @property
    def status(self) -> str:
        if self.is_overdue:  return "overdue"
        if self.is_today:    return "today"
        if self.is_tomorrow: return "tomorrow"
        return "upcoming"


class TaskService:

    def __init__(self, username: str):
        self.username = username
        self._init_db()

    def _connect(self):
        return sqlite3.connect(DB_PATH)

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT    NOT NULL,
                    title    TEXT    NOT NULL,
                    date     TEXT    NOT NULL,
                    time     TEXT    DEFAULT '',
                    created  TEXT    DEFAULT (datetime('now'))
                )
            """)
            conn.commit()

    def get_all(self) -> list[Task]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, title, date, time FROM tasks WHERE username = ? ORDER BY date ASC, time ASC",
                (self.username,)
            ).fetchall()
        return [Task(r[0], r[1], r[2], r[3]) for r in rows]

    def add_task(self, title: str, date: str, time: str = ""):
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO tasks (username, title, date, time) VALUES (?, ?, ?, ?)",
                (self.username, title, date, time)
            )
            conn.commit()

    def delete_task(self, task_id: int):
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM tasks WHERE id = ? AND username = ?",
                (task_id, self.username)
            )
            conn.commit()
