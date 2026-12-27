"""
آزمون‌های فاز دوم (بک‌اند): Equivalence Partitioning ، Boundary Value Analysis ،
سناریوهای مثبت/منفی، امنیت و پایداری.
هر تست با شناسهٔ TC-Bxx در docstring به جدول موارد آزمون گزارش وصل می‌شود.
"""
import ast
import os
import sqlite3

import pytest

import database
from app import app, MAX_TITLE_LENGTH, MAX_DESCRIPTION_LENGTH

URL = "/api/tasks"
HERE = os.path.dirname(os.path.abspath(__file__))


def make_task(client, title="t", description=""):
    return client.post(URL, json={"title": title, "description": description}).get_json()["id"]


# ===================== BVA: طول عنوان (TC-B01) =====================
@pytest.mark.parametrize("length, expected", [
    (0, 400),    # کمتر از حداقل
    (1, 201),    # حداقل مجاز
    (2, 201),    # بلافاصله بعد از حداقل
    (99, 201),   # یکی کمتر از حداکثر
    (100, 201),  # حداکثر مجاز
    (101, 400),  # یکی بیشتر از حداکثر
], ids=["len0", "len1", "len2", "len99", "len100", "len101"])
def test_tc_b01_bva_title_length(client, length, expected):
    """TC-B01 | BVA | مرزهای طول عنوان: 0,1,2,99,100,101"""
    res = client.post(URL, json={"title": "a" * length})
    assert res.status_code == expected
    if expected == 400:
        assert client.get(URL).get_json() == []  # ورودی نامعتبر ذخیره نمی‌شود


# ===================== BVA: طول توضیحات (TC-B02) =====================
@pytest.mark.parametrize("length, expected", [
    (0, 201), (1, 201), (249, 201), (250, 201), (251, 400),
], ids=["len0", "len1", "len249", "len250", "len251"])
def test_tc_b02_bva_description_length(client, length, expected):
    """TC-B02 | BVA | مرزهای طول توضیحات: 0,1,249,250,251"""
    res = client.post(URL, json={"title": "ok", "description": "d" * length})
    assert res.status_code == expected


def test_tc_b03_bva_limits_match_documented_constants():
    """TC-B03 | BVA | ثابت‌های اعتبارسنجی با مستندات (۱۰۰ و ۲۵۰) یکی هستند"""
    assert MAX_TITLE_LENGTH == 100
    assert MAX_DESCRIPTION_LENGTH == 250


def test_tc_b04_bva_length_is_measured_after_trim(client):
    """TC-B04 | BVA | فاصله‌های دو سر عنوان جزو طول حساب نمی‌شود (100 کاراکتر + فاصله مجاز است)"""
    res = client.post(URL, json={"title": "   " + "a" * 100 + "   "})
    assert res.status_code == 201
    assert len(res.get_json()["title"]) == 100


def test_tc_b05_bva_persian_characters_counted_as_characters(client):
    """TC-B05 | BVA | طول بر حسب کاراکتر است نه بایت: ۱۰۰ حرف فارسی مجاز، ۱۰۱ حرف نامجاز"""
    assert client.post(URL, json={"title": "س" * 100}).status_code == 201
    assert client.post(URL, json={"title": "س" * 101}).status_code == 400


# ===================== EP: کلاس‌های عنوان (TC-B06) =====================
@pytest.mark.parametrize("title, expected", [
    ("Buy milk", 201),                   # کلاس معتبر: انگلیسی
    ("خرید نان و شیر", 201),             # کلاس معتبر: فارسی
    ("Task ۱ - تمرین #2 !", 201),        # کلاس معتبر: ترکیبی با نشانه
    ("", 400),                           # کلاس نامعتبر: خالی
    ("     ", 400),                      # کلاس نامعتبر: فقط فاصله
    ("\u200b\u200b", 400),               # کلاس نامعتبر: فقط نویسهٔ نامرئی
    ("\u200c", 400),                     # کلاس نامعتبر: فقط نیم‌فاصله
    (123, 400),                          # کلاس نامعتبر: عدد
    (True, 400),                         # کلاس نامعتبر: بولی
    (["a"], 400),                        # کلاس نامعتبر: لیست
    (None, 400),                         # کلاس نامعتبر: null
], ids=["english", "persian", "mixed", "empty", "spaces", "zero-width", "zwnj-only",
        "int", "bool", "list", "null"])
def test_tc_b06_ep_title_classes(client, title, expected):
    """TC-B06 | EP | کلاس‌های هم‌ارز عنوان"""
    assert client.post(URL, json={"title": title}).status_code == expected


def test_tc_b07_ep_title_with_internal_zwnj_is_valid(client):
    """TC-B07 | EP | نیم‌فاصله داخل کلمهٔ فارسی (مثل «می‌خواهم») نباید رد شود"""
    res = client.post(URL, json={"title": "می\u200cخواهم"})
    assert res.status_code == 201
    assert res.get_json()["title"] == "می\u200cخواهم"


# ===================== EP: کلاس‌های توضیحات (TC-B08) =====================
@pytest.mark.parametrize("desc, expected", [
    ("valid text", 201),     # معتبر
    ("", 201),               # معتبر: خالی
    (None, 201),             # معتبر: null یعنی بدون توضیحات
    ("   ", 201),            # معتبر: فقط فاصله → خالی ذخیره می‌شود
    (0, 400),                # نامعتبر: عدد صفر (قبلاً بی‌صدا پذیرفته می‌شد)
    (5, 400),                # نامعتبر: عدد
    (False, 400),            # نامعتبر: بولی false
    ([], 400),               # نامعتبر: لیست خالی
    ({}, 400),               # نامعتبر: شیء خالی
    (["x"], 400),            # نامعتبر: لیست
], ids=["text", "empty", "null", "spaces", "zero", "int", "false", "empty-list", "empty-dict", "list"])
def test_tc_b08_ep_description_classes(client, desc, expected):
    """TC-B08 | EP | کلاس‌های هم‌ارز توضیحات (شامل مقادیر falsy غیر رشته‌ای)"""
    res = client.post(URL, json={"title": "ok", "description": desc})
    assert res.status_code == expected


def test_tc_b09_description_omitted_is_empty_string(client):
    """TC-B09 | EP | نبودن فیلد توضیحات: وظیفه ساخته می‌شود و description رشتهٔ خالی است"""
    res = client.post(URL, json={"title": "only title"})
    assert res.status_code == 201
    assert res.get_json()["description"] == ""


def test_tc_b10_multiline_description_is_allowed(client):
    """TC-B10 | EP | توضیحات چندخطی (\\n و tab) مجاز است و بدون تغییر ذخیره می‌شود"""
    res = client.post(URL, json={"title": "ok", "description": "line1\nline2\tx"})
    assert res.status_code == 201
    assert res.get_json()["description"] == "line1\nline2\tx"


def test_tc_b11_control_characters_rejected(client):
    """TC-B11 | Negative | نویسهٔ کنترلی (NUL) در عنوان یا توضیحات رد می‌شود"""
    assert client.post(URL, json={"title": "a\x00b"}).status_code == 400
    assert client.post(URL, json={"title": "ok", "description": "a\x00b"}).status_code == 400
    assert client.post(URL, json={"title": "line1\nline2"}).status_code == 400  # عنوان تک‌خطی است
    assert client.get(URL).get_json() == []


# ===================== BVA: شناسهٔ وظیفه (TC-B12) =====================
def test_tc_b12_bva_task_id_boundaries(client):
    """TC-B12 | BVA | مرز شناسه: 0 ، اولین ، آخرین ، آخرین+1 ، 18 رقم ، 19 رقم"""
    first = make_task(client, "first")
    last = make_task(client, "last")
    assert client.patch(f"{URL}/0", json={"done": True}).status_code == 404
    assert client.patch(f"{URL}/{first}", json={"done": True}).status_code == 200
    assert client.patch(f"{URL}/{last}", json={"done": True}).status_code == 200
    assert client.patch(f"{URL}/{last + 1}", json={"done": True}).status_code == 404
    assert client.patch(f"{URL}/{'9' * 18}", json={"done": True}).status_code == 404
    assert client.patch(f"{URL}/{'9' * 19}", json={"done": True}).status_code == 404


@pytest.mark.parametrize("bad_id", ["abc", "-1", "1.5", "1e3", "%20", "١", "007", "001"],
                         ids=["alpha", "negative", "float", "exp", "space", "arabic-digit", "lead0", "lead00"])
def test_tc_b13_ep_invalid_id_formats(client, bad_id):
    """TC-B13 | EP | قالب‌های نامعتبر شناسه (حرف، منفی، اعشار، رقم عربی، صفر ابتدایی) → 404 با JSON"""
    tid = make_task(client)
    for res in (client.delete(f"{URL}/{bad_id}"),
                client.put(f"{URL}/{bad_id}", json={"title": "x"}),
                client.patch(f"{URL}/{bad_id}", json={"done": True})):
        assert res.status_code == 404
        assert res.get_json()["error"]
    assert database.get_task(tid) is not None  # هیچ وظیفه‌ای حذف/تغییر نکرد


# ===================== تغییر وضعیت (TC-B14 ..) =====================
def test_tc_b14_status_change_is_idempotent(client):
    """TC-B14 | Positive | ارسال دوبارهٔ done=true خطا نمی‌دهد و وضعیت Done می‌ماند"""
    tid = make_task(client)
    for _ in range(2):
        res = client.patch(f"{URL}/{tid}", json={"done": True})
        assert res.status_code == 200 and res.get_json()["status"] == "Done"


def test_tc_b15_patch_ignores_extra_fields(client):
    """TC-B15 | Negative | PATCH فقط وضعیت را عوض می‌کند؛ فیلدهای اضافی (title/id/status) نادیده گرفته می‌شوند"""
    tid = make_task(client, "original")
    res = client.patch(f"{URL}/{tid}", json={"done": True, "title": "hacked", "id": 999, "status": "Pending"})
    assert res.status_code == 200
    saved = database.get_task(tid)
    assert saved["title"] == "original" and saved["status"] == "Done" and saved["id"] == tid


# ===================== ثبت و فهرست =====================
def test_tc_b16_empty_list_returns_empty_array(client):
    """TC-B16 | Positive | فهرست وظایف در پایگاه‌دادهٔ خالی: 200 و []"""
    res = client.get(URL)
    assert res.status_code == 200 and res.get_json() == []


def test_tc_b17_non_json_content_type_rejected(client):
    """TC-B17 | Negative | بدنه با Content-Type غیر JSON → 400 و ذخیره نمی‌شود"""
    res = client.post(URL, data='{"title": "x"}', content_type="text/plain")
    assert res.status_code == 400 and res.get_json()["error"]
    assert client.get(URL).get_json() == []


def test_tc_b18_malformed_json_rejected(client):
    """TC-B18 | Negative | JSON خراب → 400 با پیام JSON"""
    res = client.post(URL, data="{bad json", content_type="application/json")
    assert res.status_code == 400 and res.get_json()["error"]


def test_tc_b19_each_error_response_is_json_with_error_key(client):
    """TC-B19 | Negative | همهٔ خطاهای API قالب {"error": ...} و Content-Type=JSON دارند"""
    responses = [
        client.post(URL, json={"title": ""}),
        client.put(f"{URL}/999", json={"title": "x"}),
        client.patch(f"{URL}/999", json={"done": True}),
        client.delete(f"{URL}/999"),
        client.get("/api/unknown"),
        client.delete(URL),
    ]
    for res in responses:
        assert res.status_code >= 400
        assert res.mimetype == "application/json"
        assert isinstance(res.get_json()["error"], str)


# ===================== امنیت =====================
def test_tc_b20_sql_injection_is_stored_literally(client):
    """TC-B20 | Security | رشتهٔ تزریق SQL به‌صورت متن ساده ذخیره می‌شود و جدول سالم می‌ماند"""
    payload = "x'); DROP TABLE tasks;--"
    res = client.post(URL, json={"title": payload, "description": "' OR '1'='1"})
    assert res.status_code == 201
    tasks = client.get(URL).get_json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == payload
    assert tasks[0]["description"] == "' OR '1'='1"


def test_tc_b21_sql_injection_in_id_path(client):
    """TC-B21 | Security | تزریق در شناسهٔ مسیر ('1 OR 1=1') هیچ وظیفه‌ای را حذف نمی‌کند"""
    make_task(client, "a")
    make_task(client, "b")
    assert client.delete(f"{URL}/1%20OR%201=1").status_code == 404
    assert len(client.get(URL).get_json()) == 2


def test_tc_b22_html_payload_returned_verbatim_as_json(client):
    """TC-B22 | Security | محتوای HTML/اسکریپت بدون اجرا و با Content-Type=JSON برگردانده می‌شود
    (escape در نمایش بر عهدهٔ فرانت‌اند است که از textContent استفاده می‌کند)"""
    payload = "<script>alert(1)</script>"
    client.post(URL, json={"title": payload})
    res = client.get(URL)
    assert res.mimetype == "application/json"
    assert res.get_json()[0]["title"] == payload


def test_tc_b23_oversized_body_rejected_with_json_413(client):
    """TC-B23 | Security | بدنهٔ چندمگابایتی قبل از پردازش با 413 (JSON) رد می‌شود و چیزی ذخیره نمی‌شود"""
    import json
    big = json.dumps({"title": "x", "description": "d" * 2_000_000})
    res = client.post(URL, data=big, content_type="application/json")
    assert res.status_code == 413
    assert res.get_json()["error"]
    assert client.get(URL).get_json() == []


def test_tc_b24_debug_mode_not_hardcoded():
    """TC-B24 | Security | اجرای برنامه با debug=True ثابت (دیباگر Werkzeug) نباید در کد باشد"""
    tree = ast.parse(open(os.path.join(HERE, "app.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "run":
            for kw in node.keywords:
                assert not (kw.arg == "debug" and isinstance(kw.value, ast.Constant) and kw.value.value is True)
    assert app.debug is False


# ===================== پایداری و مدیریت خطای داخلی =====================
def test_tc_b25_api_works_when_database_not_initialised(monkeypatch, tmp_path):
    """TC-B25 | Robustness | اجرای برنامه بدون فراخوانی init_db (مثل flask run / WSGI): جدول خودکار ساخته می‌شود"""
    db_file = str(tmp_path / "fresh.db")
    monkeypatch.setattr(database, "DB_NAME", db_file)
    app.config["TESTING"] = True
    with app.test_client() as c:
        assert c.get(URL).status_code == 200
        assert c.post(URL, json={"title": "works"}).status_code == 201
        assert c.get(URL).get_json()[0]["title"] == "works"


def test_tc_b26_database_failure_returns_json_500_without_traceback(client, monkeypatch):
    """TC-B26 | Robustness | خطای غیرمنتظرهٔ دیتابیس → 500 با JSON عمومی و بدون افشای جزئیات داخلی"""
    def boom():
        raise sqlite3.OperationalError("database is locked: /secret/path/tasks.db")
    monkeypatch.setattr(database, "get_all_tasks", boom)
    old_testing, old_prop = app.config["TESTING"], app.config.get("PROPAGATE_EXCEPTIONS")
    app.config["TESTING"], app.config["PROPAGATE_EXCEPTIONS"] = False, False
    try:
        res = client.get(URL)
    finally:
        app.config["TESTING"], app.config["PROPAGATE_EXCEPTIONS"] = old_testing, old_prop
    assert res.status_code == 500
    assert res.mimetype == "application/json"
    assert "secret" not in res.get_data(as_text=True)
    assert res.get_json()["error"] == "Internal server error"


def test_tc_b27_connection_closed_even_on_sql_error():
    """TC-B27 | Robustness | اتصال دیتابیس هنگام خطای SQL بسته می‌شود (نشت اتصال ندارد)"""
    held = {}
    with pytest.raises(sqlite3.OperationalError):
        with database._session(":memory:") as conn:
            held["conn"] = conn
            conn.execute("SELECT * FROM table_that_does_not_exist")
    with pytest.raises(sqlite3.ProgrammingError):
        held["conn"].execute("SELECT 1")


# ===================== ماندگاری =====================
def test_tc_b28_persian_text_roundtrip_in_database_file(client):
    """TC-B28 | Persistence | متن فارسی/نیم‌فاصله بدون تغییر در فایل دیتابیس ذخیره و خوانده می‌شود"""
    from conftest import TEST_DB
    client.post(URL, json={"title": "می\u200cخواهم بخوانم", "description": "توضیحات فارسی ۱۲۳"})
    row = database.get_all_tasks(TEST_DB)[0]
    assert row["title"] == "می\u200cخواهم بخوانم"
    assert row["description"] == "توضیحات فارسی ۱۲۳"


def test_tc_b29_failed_edit_does_not_change_stored_data(client):
    """TC-B29 | Persistence | ویرایش نامعتبر (فقط نویسهٔ نامرئی) رکورد قبلی را تغییر نمی‌دهد"""
    from conftest import TEST_DB
    tid = make_task(client, "original", "desc")
    assert client.put(f"{URL}/{tid}", json={"title": "\u200b", "description": "x"}).status_code == 400
    assert database.get_task(tid, TEST_DB)["title"] == "original"


def test_tc_b30_full_lifecycle_regression(client):
    """TC-B30 | Regression | چرخهٔ کامل: ثبت → ویرایش → Done → فهرست → حذف → فهرست خالی"""
    tid = make_task(client, "lifecycle", "d")
    assert client.put(f"{URL}/{tid}", json={"title": "edited", "description": "d2"}).status_code == 200
    assert client.patch(f"{URL}/{tid}", json={"done": True}).get_json()["status"] == "Done"
    listed = client.get(URL).get_json()
    assert [(t["title"], t["description"], t["status"]) for t in listed] == [("edited", "d2", "Done")]
    assert client.delete(f"{URL}/{tid}").status_code == 200
    assert client.get(URL).get_json() == []
