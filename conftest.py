import os
import pytest
import database
from app import app

TEST_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_tasks_phase2.db")


@pytest.fixture
def client(monkeypatch):
    """کلاینت تست با دیتابیس جداگانه؛ برای هر تست از نو ساخته و بعد حذف می‌شود."""
    monkeypatch.setattr(database, "DB_NAME", TEST_DB)
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    database.init_db()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
