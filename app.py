import os
import unicodedata
from functools import wraps

from flask import Flask, request, jsonify, send_from_directory
import database

# فرانت‌اند (HTML/CSS/JS) از پوشه static سرو می‌شود تا همه‌چیز روی یک آدرس باشد
app = Flask(__name__, static_folder="static", static_url_path="")

MAX_TITLE_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 250  # هماهنگ با maxlength فرم فرانت‌اند
# سقف اندازه بدنه درخواست: بدنه‌های بزرگ‌تر قبل از پردازش با 413 رد می‌شوند
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024


def to_api(task):
    """ردیف دیتابیس را به قالبی که فرانت‌اند انتظار دارد تبدیل می‌کند."""
    return {
        "id": task["id"],
        "title": task["title"],
        "description": task["description"] or "",
        "status": task["status"],
        "done": task["status"] == database.STATUS_DONE,
        # SQLite زمان را به UTC و بدون T می‌دهد؛ به ISO 8601 تبدیل می‌کنیم
        "created_at": task["created_at"].replace(" ", "T") + "Z",
    }


def has_visible_char(text):
    """آیا متن حداقل یک نویسهٔ قابل‌مشاهده دارد؟ (فاصله و نویسه‌های نامرئی مثل U+200B به‌حساب نمی‌آیند)"""
    return any(not ch.isspace() and unicodedata.category(ch) != "Cf" for ch in text)


def has_control_char(text, allowed=""):
    """وجود نویسه‌های کنترلی (مثل NUL) که در متن وظیفه جایی ندارند."""
    return any(unicodedata.category(ch) == "Cc" and ch not in allowed for ch in text)


def parse_task_fields(data):
    """
    اعتبارسنجی مشترک عنوان و توضیحات (برای ثبت و ویرایش).
    خروجی: (title, description, error_message) ؛ در صورت خطا title و description برابر None هستند.
    """
    if not isinstance(data, dict):
        return None, None, "Invalid JSON body"

    title = data.get("title")
    description = data.get("description")
    if description is None:  # فقط «ارسال‌نشدن/null» یعنی بدون توضیحات
        description = ""

    if not isinstance(title, str) or not title.strip():
        return None, None, "Title cannot be empty"
    if not isinstance(description, str):
        return None, None, "Description must be text"

    title = title.strip()
    description = description.strip()

    if not has_visible_char(title):
        return None, None, "Title cannot be empty"
    if has_control_char(title):
        return None, None, "Title contains invalid characters"
    if has_control_char(description, allowed="\n\r\t"):
        return None, None, "Description contains invalid characters"
    if len(title) > MAX_TITLE_LENGTH:
        return None, None, f"Title must be at most {MAX_TITLE_LENGTH} characters"
    if len(description) > MAX_DESCRIPTION_LENGTH:
        return None, None, f"Description must be at most {MAX_DESCRIPTION_LENGTH} characters"
    return title, description, None


def with_task_id(view):
    """
    شناسه را از آدرس می‌گیرد و فقط اگر عدد معتبر بود به view می‌دهد؛
    در غیر این صورت (مثل /api/tasks/abc) پاسخ JSON با کد 404 برمی‌گرداند.
    """
    @wraps(view)
    def wrapper(task_id):
        # فقط شناسهٔ استاندارد: ارقام ASCII، حداکثر ۱۸ رقم و بدون صفر ابتدایی (مثل 001)
        if not (task_id.isascii() and task_id.isdigit() and len(task_id) <= 18
                and str(int(task_id)) == task_id):
            return jsonify({"error": "Task not found"}), 404
        return view(int(task_id))
    return wrapper


@app.before_request
def make_sure_database_exists():
    """اگر برنامه با flask run یا WSGI اجرا شده باشد، init_db صدا زده نشده است؛ جدول را در اولین درخواست می‌سازیم."""
    if request.path.startswith("/api/"):
        database.ensure_db()


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ------------------------- اسپرینت ۱ -------------------------

@app.route("/api/tasks", methods=["POST"])
def create_task():
    title, description, error = parse_task_fields(request.get_json(silent=True))
    if error:
        return jsonify({"error": error}), 400

    task_id = database.add_task(title, description)
    return jsonify(to_api(database.get_task(task_id))), 201


@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    return jsonify([to_api(t) for t in database.get_all_tasks()]), 200


# ------------------------- اسپرینت ۲ -------------------------

@app.route("/api/tasks/<task_id>", methods=["PUT"])
@with_task_id
def edit_task(task_id):
    """ویرایش عنوان و توضیحات (با همان اعتبارسنجی ثبت وظیفه)."""
    if database.get_task(task_id) is None:
        return jsonify({"error": "Task not found"}), 404

    title, description, error = parse_task_fields(request.get_json(silent=True))
    if error:
        return jsonify({"error": error}), 400

    database.update_task(task_id, title, description)
    return jsonify(to_api(database.get_task(task_id))), 200


@app.route("/api/tasks/<task_id>", methods=["PATCH"])
@with_task_id
def update_status(task_id):
    """تغییر وضعیت: {"done": true} => Done ، {"done": false} => Pending"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("done"), bool):
        return jsonify({"error": "'done' must be true or false"}), 400

    status = database.STATUS_DONE if data["done"] else database.STATUS_PENDING
    if not database.set_task_status(task_id, status):
        return jsonify({"error": "Task not found"}), 404
    return jsonify(to_api(database.get_task(task_id))), 200


@app.route("/api/tasks/<task_id>", methods=["DELETE"])
@with_task_id
def remove_task(task_id):
    if not database.delete_task(task_id):
        return jsonify({"error": "Task not found"}), 404
    return jsonify({"id": task_id}), 200


# خطاهای مسیرهای API همیشه JSON برگردانند (نه صفحه HTML)
@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return e


@app.errorhandler(405)
def method_not_allowed(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Method not allowed"}), 405
    return e


@app.errorhandler(413)
def payload_too_large(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Request body too large"}), 413
    return e


@app.errorhandler(500)
def internal_error(e):
    # جزئیات خطا (Stack trace) هرگز به کلاینت داده نمی‌شود
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return e


if __name__ == "__main__":
    database.init_db()
    # حالت debug (دیباگر Werkzeug) فقط با تنظیم صریح FLASK_DEBUG=1 فعال می‌شود
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
