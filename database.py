import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "tasks.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

STATUS_PENDING = "Pending"
STATUS_DONE = "Done"

_ready_databases = set()  # مسیر دیتابیس‌هایی که جدولشان ساخته شده است


def get_connection(db_name=None):
    conn = sqlite3.connect(db_name or DB_NAME)
    conn.row_factory = sqlite3.Row  # نتایج را مثل دیکشنری برمی‌گرداند
    return conn


@contextmanager
def _session(db_name=None):
    """اتصال را حتی هنگام بروز خطا می‌بندد و در حالت موفق commit می‌کند."""
    conn = get_connection(db_name)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_name=None):
    """جدول را (اگر وجود نداشت) می‌سازد."""
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        schema = f.read()
    with _session(db_name) as conn:
        conn.executescript(schema)
    _ready_databases.add(db_name or DB_NAME)


def ensure_db(db_name=None):
    """اگر فایل دیتابیس یا جدول هنوز ساخته نشده باشد آن را می‌سازد (ارزان؛ فقط بار اول کار می‌کند)."""
    path = db_name or DB_NAME
    if path in _ready_databases and os.path.exists(path):
        return
    init_db(db_name)


def add_task(title, description="", db_name=None):
    with _session(db_name) as conn:
        cursor = conn.execute(
            "INSERT INTO tasks (title, description) VALUES (?, ?)",
            (title, description),
        )
        return cursor.lastrowid


def get_task(task_id, db_name=None):
    with _session(db_name) as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None


def get_all_tasks(db_name=None):
    with _session(db_name) as conn:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def update_task(task_id, title, description, db_name=None):
    """عنوان و توضیحات را ویرایش می‌کند. اگر وظیفه وجود نداشت False برمی‌گرداند."""
    with _session(db_name) as conn:
        cursor = conn.execute(
            "UPDATE tasks SET title = ?, description = ? WHERE id = ?",
            (title, description, task_id),
        )
        return cursor.rowcount > 0


def set_task_status(task_id, status, db_name=None):
    with _session(db_name) as conn:
        cursor = conn.execute(
            "UPDATE tasks SET status = ? WHERE id = ?", (status, task_id)
        )
        return cursor.rowcount > 0


def delete_task(task_id, db_name=None):
    with _session(db_name) as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cursor.rowcount > 0
