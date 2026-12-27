import os
import pytest
import database
from app import app

TEST_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_tasks.db")
URL = "/api/tasks"


@pytest.fixture
def client(monkeypatch):
    # برای تست از دیتابیس جدا استفاده می‌کنیم تا داده‌های اصلی خراب نشود
    monkeypatch.setattr(database, "DB_NAME", TEST_DB)
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    database.init_db()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


# ---------- Add Task ----------
def test_add_task_success(client):
    res = client.post(URL, json={"title": "Buy milk"})
    assert res.status_code == 201
    task = res.get_json()
    # فرانت‌اند کل وظیفه را در پاسخ POST انتظار دارد
    assert task["title"] == "Buy milk"
    assert task["status"] == "Pending"
    assert task["done"] is False
    assert isinstance(task["id"], int)


def test_title_is_trimmed(client):
    task = client.post(URL, json={"title": "  hello  "}).get_json()
    assert task["title"] == "hello"


def test_description_is_optional(client):
    assert client.post(URL, json={"title": "No desc"}).status_code == 201


# ---------- Validation ----------
def test_empty_title_rejected(client):
    assert client.post(URL, json={"title": ""}).status_code == 400


def test_whitespace_title_rejected(client):
    assert client.post(URL, json={"title": "   "}).status_code == 400


def test_missing_title_rejected(client):
    assert client.post(URL, json={}).status_code == 400


def test_non_string_title_rejected(client):
    assert client.post(URL, json={"title": 123}).status_code == 400


def test_non_object_body_rejected(client):
    assert client.post(URL, json=["a", "b"]).status_code == 400


def test_too_long_title_rejected(client):
    assert client.post(URL, json={"title": "a" * 101}).status_code == 400


def test_too_long_description_rejected(client):
    res = client.post(URL, json={"title": "ok", "description": "d" * 251})
    assert res.status_code == 400


def test_rejected_task_is_not_saved(client):
    client.post(URL, json={"title": "   "})
    assert client.get(URL).get_json() == []


# ---------- View Tasks ----------
def test_view_tasks(client):
    client.post(URL, json={"title": "Task 1", "description": "desc"})
    res = client.get(URL)
    data = res.get_json()
    assert res.status_code == 200
    assert len(data) == 1
    assert data[0]["title"] == "Task 1"
    assert data[0]["description"] == "desc"
    assert data[0]["status"] == "Pending"
    assert data[0]["created_at"]


def test_created_at_is_iso_format(client):
    client.post(URL, json={"title": "t"})
    created = client.get(URL).get_json()[0]["created_at"]
    assert "T" in created and created.endswith("Z")


def test_newest_task_first(client):
    client.post(URL, json={"title": "first"})
    client.post(URL, json={"title": "second"})
    titles = [t["title"] for t in client.get(URL).get_json()]
    assert titles == ["second", "first"]


# ---------- Persistence ----------
def test_persistence(client):
    client.post(URL, json={"title": "Persistent task"})
    # شبیه‌سازی اجرای مجدد: مستقیم از دیتابیس می‌خوانیم
    tasks = database.get_all_tasks()
    assert tasks[0]["title"] == "Persistent task"


# ======================= اسپرینت ۲ =======================

def make_task(client, title="t", description=""):
    return client.post(URL, json={"title": title, "description": description}).get_json()["id"]


# ---------- ویرایش ----------
def test_edit_task_success(client):
    tid = make_task(client, "old", "old desc")
    res = client.put(f"{URL}/{tid}", json={"title": "new", "description": "new desc"})
    assert res.status_code == 200
    task = res.get_json()
    assert task["title"] == "new"
    assert task["description"] == "new desc"
    assert task["id"] == tid


def test_edit_is_saved_in_database(client):
    tid = make_task(client, "old")
    client.put(f"{URL}/{tid}", json={"title": "new", "description": "d"})
    saved = database.get_task(tid)
    assert saved["title"] == "new"
    assert saved["description"] == "d"
    assert client.get(URL).get_json()[0]["title"] == "new"


def test_edit_trims_values(client):
    tid = make_task(client)
    task = client.put(f"{URL}/{tid}", json={"title": "  x  ", "description": "  y  "}).get_json()
    assert task["title"] == "x" and task["description"] == "y"


def test_edit_without_description_clears_it(client):
    tid = make_task(client, "t", "something")
    task = client.put(f"{URL}/{tid}", json={"title": "t"}).get_json()
    assert task["description"] == ""


def test_edit_keeps_status_and_created_at(client):
    tid = make_task(client)
    before = client.patch(f"{URL}/{tid}", json={"done": True}).get_json()
    after = client.put(f"{URL}/{tid}", json={"title": "renamed"}).get_json()
    assert after["done"] is True
    assert after["created_at"] == before["created_at"]


@pytest.mark.parametrize("body", [
    {"title": ""},
    {"title": "   "},
    {},
    {"title": 123},
    {"title": None},
    {"title": "a" * 101},
    {"title": "ok", "description": "d" * 251},
    {"title": "ok", "description": 5},
    ["not", "an", "object"],
])
def test_edit_invalid_input_rejected_and_not_saved(client, body):
    tid = make_task(client, "original", "orig desc")
    res = client.put(f"{URL}/{tid}", json=body)
    assert res.status_code == 400
    saved = database.get_task(tid)
    assert saved["title"] == "original" and saved["description"] == "orig desc"


def test_edit_missing_task_returns_404(client):
    res = client.put(f"{URL}/999", json={"title": "x"})
    assert res.status_code == 404
    assert "error" in res.get_json()


def test_edit_missing_task_with_invalid_body_returns_404(client):
    assert client.put(f"{URL}/999", json={"title": ""}).status_code == 404


# ---------- تغییر وضعیت ----------
def test_toggle_done_and_back(client):
    tid = make_task(client)
    res = client.patch(f"{URL}/{tid}", json={"done": True})
    assert res.status_code == 200
    assert res.get_json()["done"] is True
    assert res.get_json()["status"] == "Done"
    res = client.patch(f"{URL}/{tid}", json={"done": False})
    assert res.get_json()["status"] == "Pending"
    assert res.get_json()["done"] is False


@pytest.mark.parametrize("body", [{"done": "yes"}, {"done": 1}, {}, {"done": None}, ["x"]])
def test_patch_invalid_body(client, body):
    tid = make_task(client)
    assert client.patch(f"{URL}/{tid}", json=body).status_code == 400
    assert database.get_task(tid)["status"] == "Pending"


def test_patch_missing_task(client):
    assert client.patch(f"{URL}/999", json={"done": True}).status_code == 404


# ---------- حذف ----------
def test_delete_task(client):
    tid = make_task(client)
    res = client.delete(f"{URL}/{tid}")
    assert res.status_code == 200
    assert client.get(URL).get_json() == []
    assert database.get_task(tid) is None


def test_delete_only_removes_target(client):
    a = make_task(client, "a")
    b = make_task(client, "b")
    client.delete(f"{URL}/{a}")
    remaining = client.get(URL).get_json()
    assert [t["id"] for t in remaining] == [b]


def test_delete_missing_task(client):
    assert client.delete(f"{URL}/999").status_code == 404


def test_delete_twice_second_is_404(client):
    tid = make_task(client)
    assert client.delete(f"{URL}/{tid}").status_code == 200
    assert client.delete(f"{URL}/{tid}").status_code == 404


# ---------- مسیرها / متدهای نامعتبر: همیشه JSON ----------
def test_non_numeric_id_returns_json_404(client):
    for method in (client.put, client.patch):
        res = method(f"{URL}/abc", json={"title": "x", "done": True})
        assert res.status_code == 404
        assert res.get_json()["error"]
    assert client.delete(f"{URL}/abc").status_code == 404


def test_huge_id_returns_404_not_500(client):
    huge = "9" * 30
    assert client.delete(f"{URL}/{huge}").status_code == 404
    assert client.put(f"{URL}/{huge}", json={"title": "x"}).status_code == 404
    assert client.patch(f"{URL}/{huge}", json={"done": True}).status_code == 404


def test_unsupported_method_returns_json_405(client):
    res = client.put(URL, json={"title": "x"})
    assert res.status_code == 405
    assert res.get_json()["error"]


# ---------- ماندگاری تغییرات (Persistence) ----------
def test_changes_survive_restart(client):
    """ویرایش، وضعیت و حذف باید در فایل دیتابیس ذخیره شوند.
    «ری‌استارت» را با خواندن مستقیم از فایل (بدون استفاده از اپ) شبیه‌سازی می‌کنیم."""
    keep = make_task(client, "keep", "d")
    gone = make_task(client, "gone")
    client.put(f"{URL}/{keep}", json={"title": "edited", "description": "new"})
    client.patch(f"{URL}/{keep}", json={"done": True})
    client.delete(f"{URL}/{gone}")

    tasks = database.get_all_tasks(TEST_DB)  # اتصال تازه به فایل
    assert len(tasks) == 1
    assert tasks[0]["title"] == "edited"
    assert tasks[0]["description"] == "new"
    assert tasks[0]["status"] == "Done"


# ---------- سرو شدن فرانت‌اند ----------
def test_frontend_is_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "تسک‌فلو".encode("utf-8") in res.data
    res.close()
    for f in ("script.js", "style.css", "tailwind-config.js"):
        r = client.get("/" + f)
        assert r.status_code == 200
        r.close()
