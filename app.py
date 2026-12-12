from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os
import mysql.connector
from config import DB_CONFIG

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            return "沒有管理員權限", 403
        return f(*args, **kwargs)
    return decorated_function

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT * FROM users WHERE username = %s",
                (username,)
            )
            user = cursor.fetchone()

            if user and check_password_hash(
                user["password_hash"], password
            ):
                session.clear()
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                session["name"] = user["name"]
                session["role"] = user["role"]

                return redirect(url_for("home"))

            flash("帳號或密碼錯誤")

        finally:
            cursor.close()
            conn.close()

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))
@app.route("/")
@login_required
def home():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM rooms")
        rooms = cursor.fetchall()

        cursor.execute("SELECT * FROM items")
        items = cursor.fetchall()

        cursor.execute("""
            SELECT reservations.*, rooms.room_name,
                (SELECT COUNT(*)
                 FROM reservation_items
                 WHERE reservation_items.reservation_id =
                       reservations.reservation_id) AS item_count,
                (SELECT MIN(borrowed_at)
                 FROM reservation_items
                 WHERE reservation_items.reservation_id =
                       reservations.reservation_id) AS borrowed_at,
                (SELECT MIN(returned_at)
                 FROM reservation_items
                 WHERE reservation_items.reservation_id =
                       reservations.reservation_id) AS returned_at
            FROM reservations
            LEFT JOIN rooms
            ON reservations.room_id = rooms.room_id
            ORDER BY reservations.reservation_id DESC
        """)
        reservations = cursor.fetchall()

        return render_template(
            "index.html",
            rooms=rooms,
            items=items,
            reservations=reservations
        )

    finally:
        cursor.close()
        conn.close()


@app.route("/reserve", methods=["POST"])
@login_required
def reserve():
    applicant_name = request.form.get("applicant_name")
    student_id = request.form.get("student_id")
    room_id = request.form.get("room_id")
    reservation_date = request.form.get("reservation_date")
    start_time = request.form.get("start_time")
    end_time = request.form.get("end_time")
    purpose = request.form.get("purpose", "")

    if not all([
        applicant_name, student_id, room_id,
        reservation_date, start_time, end_time
    ]):
        return "請填寫所有必填欄位", 400

    if end_time <= start_time:
        return "結束時間必須晚於開始時間", 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        conn.start_transaction()

        cursor.execute("""
            SELECT room_id FROM rooms
            WHERE room_id = %s
            FOR UPDATE
        """, (room_id,))

        if cursor.fetchone() is None:
            conn.rollback()
            return "場地不存在", 400

        cursor.execute("""
            SELECT COUNT(*) FROM reservations
            WHERE room_id = %s
            AND reservation_date = %s
            AND status IN ('pending', 'approved')
            AND start_time < %s
            AND end_time > %s
        """, (
            room_id,
            reservation_date,
            end_time,
            start_time
        ))

        if cursor.fetchone()[0] > 0:
            conn.rollback()
            return "此場地在該時段已被預約，請選擇其他時間", 409

        cursor.execute("""
            INSERT INTO reservations
            (applicant_name, student_id, room_id,
            reservation_date, start_time, end_time,
            purpose, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            applicant_name,
            student_id,
            room_id,
            reservation_date,
            start_time,
            end_time,
            purpose,
            "pending"
        ))

        reservation_id = cursor.lastrowid

        cursor.execute("""
            SELECT item_id, item_name FROM items
            ORDER BY item_id
        """)

        item_rows = cursor.fetchall()

        for (item_id, item_name) in item_rows:

            try:
                quantity = int(
                    request.form.get(f"item_{item_id}", "0")
                )

            except ValueError:
                conn.rollback()
                return "借用數量格式錯誤", 400

            if quantity < 0:
                conn.rollback()
                return "借用數量不可小於0", 400

            if quantity == 0:
                continue
            key_rooms = {
                "會議室A鑰匙": "1",
                "會議室B鑰匙": "2",
                "多功能教室鑰匙": "3"
            }

            if item_name in key_rooms:
                if key_rooms[item_name] != str(room_id):
                    conn.rollback()
                    return "不可借用其他教室的鑰匙", 400
            cursor.execute("""
                UPDATE items
                SET available_quantity = available_quantity - %s
                WHERE item_id = %s
                AND available_quantity >= %s
            """, (
                quantity,
                item_id,
                quantity
            ))

            if cursor.rowcount == 0:
                conn.rollback()
                return "器材庫存不足", 409

            cursor.execute("""
                INSERT INTO reservation_items
                (reservation_id, item_id, quantity)
                VALUES (%s, %s, %s)
            """, (
                reservation_id,
                item_id,
                quantity
            ))

        conn.commit()

    except mysql.connector.Error:
        conn.rollback()
        return "預約儲存失敗", 500

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))


@app.route("/review/<int:reservation_id>", methods=["POST"])
@admin_required
def review(reservation_id):
    status = request.form.get("status")
    review_comments = request.form.get("review_comment", "").strip()
    
    print("表單欄位：", list(request.form.keys()))
    print("收到的審核意見：", repr(review_comments))
    
    if status not in ("approved", "rejected"):
        return "審核狀態錯誤", 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        conn.start_transaction()

        cursor.execute("""
            SELECT status FROM reservations
            WHERE reservation_id = %s
            FOR UPDATE
        """, (reservation_id,))

        row = cursor.fetchone()

        if row is None or row[0] != "pending":
            conn.rollback()
            return "預約不存在或已審核", 409

        if status == "rejected":

            cursor.execute("""
                SELECT item_id, quantity
                FROM reservation_items
                WHERE reservation_id = %s
                ORDER BY item_id
            """, (reservation_id,))

            item_rows = cursor.fetchall()

            for item_id, quantity in item_rows:

                cursor.execute("""
                    UPDATE items
                    SET available_quantity = available_quantity + %s
                    WHERE item_id = %s
                """, (
                    quantity,
                    item_id
                ))

        cursor.execute("""
            UPDATE reservations
            SET status = %s,
                review_comment = %s
            WHERE reservation_id = %s
        """, (
            status,
            review_comments,
            reservation_id
        ))

        conn.commit()

    except mysql.connector.Error as e:
        conn.rollback()
        print("審核錯誤 : ", e)
        return "審核更新失敗", 500

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))

@app.route("/borrow/<int:reservation_id>", methods=["POST"])
@admin_required
def borrow(reservation_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        conn.start_transaction()

        cursor.execute("""
            SELECT status FROM reservations
            WHERE reservation_id = %s
            FOR UPDATE
        """, (reservation_id,))

        row = cursor.fetchone()

        if row is None or row[0] != "approved":
            conn.rollback()
            return "此預約尚未核准或不存在", 409

        cursor.execute("""
            UPDATE reservation_items
            SET borrowed_at = NOW()
            WHERE reservation_id = %s
            AND borrowed_at IS NULL
            AND returned_at IS NULL
        """, (reservation_id,))

        if cursor.rowcount == 0:
            conn.rollback()
            return "沒有可領取的器材或已經領取", 409

        conn.commit()

    except mysql.connector.Error:
        conn.rollback()
        return "器材領取失敗", 500

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))


@app.route("/return/<int:reservation_id>", methods=["POST"])
@admin_required
def return_items(reservation_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        conn.start_transaction()

        cursor.execute("""
            SELECT status FROM reservations
            WHERE reservation_id = %s
            FOR UPDATE
        """, (reservation_id,))

        row = cursor.fetchone()

        if row is None or row[0] != "approved":
            conn.rollback()
            return "預約狀態錯誤", 409

        cursor.execute("""
            SELECT item_id, quantity
            FROM reservation_items
            WHERE reservation_id = %s
            AND borrowed_at IS NOT NULL
            AND returned_at IS NULL
            ORDER BY item_id
            FOR UPDATE
        """, (reservation_id,))

        item_rows = cursor.fetchall()

        if not item_rows:
            conn.rollback()
            return "尚未領取器材或已經歸還", 409

        for item_id, quantity in item_rows:
            cursor.execute("""
                UPDATE items
                SET available_quantity = available_quantity + %s
                WHERE item_id = %s
            """, (quantity, item_id))

        cursor.execute("""
            UPDATE reservation_items
            SET returned_at = NOW()
            WHERE reservation_id = %s
            AND borrowed_at IS NOT NULL
            AND returned_at IS NULL
        """, (reservation_id,))

        conn.commit()

    except mysql.connector.Error:
        conn.rollback()
        return "器材歸還失敗", 500

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))
if __name__ == "__main__":
    app.run(debug=True)

    