from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os
import mysql.connector
from config import DB_CONFIG

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)

def class_in_room(cursor, room, day, start, end):
    cursor.execute("""
        SELECT 1 FROM courses WHERE room_id=%s AND course_date=%s
        AND start_time < %s AND end_time > %s LIMIT 1
    """, (room, day, end, start))
    return cursor.fetchone() is not None


def schedule_issue(cursor, room, teacher, day, start, end, exclude=0, *, conn, action, title_requested):
    # 與借用流程共用教室鎖，同一教師的排課也要依序檢查。
    cursor.execute("SELECT room_id FROM rooms WHERE room_id=%s FOR UPDATE", (room,))
    if not cursor.fetchone():
        return "找不到教室"
    cursor.execute("SELECT user_id FROM users WHERE user_id=%s AND role='teacher' AND account_status='approved' FOR UPDATE", (teacher,))
    if not cursor.fetchone():
        return "找不到教師"
    cursor.execute("""
        SELECT reservation_id, start_time, end_time FROM reservations
        WHERE room_id=%s AND reservation_date=%s AND status IN ('pending','approved')
        AND start_time < %s AND end_time > %s
    """, (room, day, end, start))
    bookings = cursor.fetchall()
    def fields(row):
        return tuple(row.values()) if isinstance(row, dict) else row
    details = [f"教室預約 #{i}（{st}～{et}）" for i, st, et in map(fields, bookings)]
    cursor.execute("""
        SELECT c.course_name, u.name, r.room_name, c.start_time, c.end_time,
               c.room_id=%s AS same_room, c.teacher_id=%s AS same_teacher
        FROM courses c JOIN users u ON u.user_id=c.teacher_id
        JOIN rooms r ON r.room_id=c.room_id
        WHERE c.course_id <> %s AND c.course_date=%s
        AND (c.room_id=%s OR c.teacher_id=%s)
        AND c.start_time < %s AND c.end_time > %s
    """, (room, teacher, exclude, day, room, teacher, end, start))
    for title, who, where, st, et, sr, stch in map(fields, cursor.fetchall()):
        reason = "教師及教室" if sr and stch else ("教室" if sr else "教師")
        details.append(f"{reason}衝突｜{title}／{who}／{where}（{st}～{et}）")
    if details:
        message = ("此教室已有待審核或已核准的預約，請改選時段。" if bookings
                   else "教師或教室在此時段已有課程。")
        # All callers have only read/locked rows so far. Commit the log alone.
        try:
            cursor.execute("""
                INSERT INTO course_conflict_log
                (action_name, requested_name, teacher_name, room_name, requested_day,
                 starts_at, ends_at, conflict_detail)
                SELECT %s, %s, u.name, r.room_name, %s, %s, %s, %s
                FROM users u CROSS JOIN rooms r WHERE u.user_id=%s AND r.room_id=%s
            """, (action, title_requested, day, start, end, "\n".join(details), teacher, room))
            conn.commit()
        except mysql.connector.Error:
            conn.rollback()
            app.logger.exception("衝突紀錄寫入失敗")
            return message + "（紀錄未儲存，請通知管理員。）"
        return message


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            if request.endpoint == "home":
                room_id = request.args.get("room_id", type=int)
                if room_id and room_id > 0:
                    session["pending_room_id"] = room_id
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

def account_token():
    if "account_token" not in session:
        session["account_token"] = os.urandom(32).hex()
    return session["account_token"]


@app.route("/register", methods=["GET", "POST"])
def register():
    import re
    if session.get("user_id"):
        return redirect(url_for("home"))
    if request.method == "GET":
        return render_template("accounts.html", token=account_token(), review=False)
    if request.form.get("token") != account_token():
        return "頁面已過期，請重新開啟註冊頁。", 400
    username = request.form.get("username", "").strip()
    name = request.form.get("name", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "")
    if (not re.fullmatch(r"[a-zA-Z0-9_]{3,20}", username)
            or not 1 <= len(name) <= 20 or role not in ("student", "teacher")
            or not 8 <= len(password) <= 128 or password != request.form.get("confirm")):
        flash("請確認姓名、帳號、申請身分及兩次密碼是否符合要求。")
        return redirect(url_for("register"))
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT user_id FROM users WHERE username=%s LIMIT 1", (username,))
        if cur.fetchone():
            flash("帳號已使用或已有申請，請改用其他帳號。")
            return redirect(url_for("register"))
        cur.execute("""INSERT INTO users (username, name, password_hash, role, account_status)
                       VALUES (%s,%s,%s,%s,'pending')""",
                    (username, name, generate_password_hash(password), role))
        conn.commit()
    except mysql.connector.IntegrityError:
        conn.rollback()
        flash("帳號無法建立，請確認是否重複。")
        return redirect(url_for("register"))
    finally:
        cur.close()
        conn.close()
    flash("申請已送出，管理員核准後即可登入。")
    return redirect(url_for("login"))


@app.route("/admin/accounts", methods=["GET", "POST"])
@admin_required
def account_review():
    if request.method == "POST" and request.form.get("token") != account_token():
        return "頁面已過期，請重新載入。", 400
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    try:
        if request.method == "POST":
            decision = request.form.get("decision")
            uid = request.form.get("uid", type=int)
            if not uid or decision not in ("approved", "rejected"):
                return "請確認申請及審核選項。", 400
            cur.execute("""UPDATE users SET account_status=%s
                           WHERE user_id=%s AND account_status='pending'
                           AND role IN ('student','teacher')""", (decision, uid))
            changed = cur.rowcount
            conn.commit()
            flash("已完成審核。" if changed else "此申請已處理或不存在。")
            return redirect(url_for("account_review"))
        cur.execute("""SELECT user_id, username, name, role FROM users
                       WHERE account_status='pending' AND role IN ('student','teacher')
                       ORDER BY user_id""")
        return render_template("accounts.html", review=True, token=account_token(),
                               rows=cur.fetchall())
    finally:
        cur.close()
        conn.close()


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
                if user["account_status"] != "approved":
                    flash("帳號尚待管理員審核。" if user["account_status"] == "pending"
                          else "申請已退回，請聯絡管理員。")
                    return redirect(url_for("login"))
                pending_room_id = session.get("pending_room_id")
                session.clear()
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                session["name"] = user["name"]
                session["role"] = user["role"]

                if pending_room_id:
                    return redirect(url_for("home", room_id=pending_room_id))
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
        courses = []

        if session.get("role") == "admin":
            cursor.execute("""
                SELECT c.*, r.room_name, u.name AS teacher_name
                FROM courses c
                JOIN rooms r ON c.room_id = r.room_id
                JOIN users u ON c.teacher_id = u.user_id
                ORDER BY c.course_date, c.start_time
            """)
            courses = cursor.fetchall()

        elif session.get("role") == "teacher":
            cursor.execute("""
                SELECT c.*, r.room_name, u.name AS teacher_name
                FROM courses c
                JOIN rooms r ON c.room_id = r.room_id
                JOIN users u ON c.teacher_id = u.user_id
                WHERE c.teacher_id = %s
                ORDER BY c.course_date, c.start_time
            """, (session["user_id"],))
            courses = cursor.fetchall()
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

        cursor.execute("""
            SELECT user_id, name
            FROM users
            WHERE role = 'teacher' AND account_status = 'approved'
            ORDER BY name
        """)
        teachers = cursor.fetchall()
        conflict_log = []
        if session.get("role") == "admin":
            try:
                cursor.execute("SELECT * FROM course_conflict_log ORDER BY log_id DESC LIMIT 50")
                conflict_log = cursor.fetchall()
            except mysql.connector.Error:
                app.logger.exception("衝突紀錄讀取失敗")
                conflict_log = None

        return render_template(

            "index.html",
            rooms=rooms,
            items=items,
            reservations=reservations,
            courses=courses, conflict_log=conflict_log,
            teachers=teachers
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
            SELECT room_id, status FROM rooms
            WHERE room_id = %s
            FOR UPDATE
        """, (room_id,))

        room = cursor.fetchone()
        if room is None:
            conn.rollback()
            return "場地不存在", 400

        if room[1] != "available":
            conn.rollback()
            return "此教室暫停借用，請選擇其他教室", 409

        if class_in_room(cursor, room_id, reservation_date, start_time, end_time):
            conn.rollback()
            return "此教室在該時段已有課程，請選擇其他時間。", 409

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
                "406鑰匙": "1",
                "428鑰匙": "2",
                "管371鑰匙": "3"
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
            SELECT status, room_id, reservation_date, start_time, end_time FROM reservations
            WHERE reservation_id = %s
            FOR UPDATE
        """, (reservation_id,))

        row = cursor.fetchone()

        if row is None or row[0] != "pending":
            conn.rollback()
            return "預約不存在或已審核", 409

        if status == "approved" and class_in_room(cursor, *row[1:]):
            conn.rollback()
            return "與既有課程衝突，無法核准。請退回這筆申請。", 409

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

@app.route("/courses/add", methods=["POST"])
def add_course():
    if session.get("role") not in ["teacher", "admin"]:
        return "沒有排課權限", 403

    course_name = request.form.get("course_name")
    room_id = request.form.get("room_id")
    course_date = request.form.get("course_date")
    start_time = request.form.get("start_time")
    end_time = request.form.get("end_time")
    if session.get("role") == "admin":
        teacher_id = request.form.get("teacher_id")
    else:
        teacher_id = session.get("user_id")
    if not all([course_name, room_id, course_date,
                start_time, end_time, teacher_id]):
        return "請填寫完整課程資料", 400

    if end_time <= start_time:
        return "結束時間必須晚於開始時間", 400

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    try:
        issue = schedule_issue(cursor, room_id, teacher_id, course_date, start_time, end_time, conn=conn, action="新增", title_requested=course_name)
        if issue:
            conn.rollback()
            return issue, 409
        cursor.execute("""
            INSERT INTO courses
            (course_name, teacher_id, room_id,
             course_date, start_time, end_time)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            course_name, teacher_id, room_id,
            course_date, start_time, end_time
        ))

        conn.commit()

    except mysql.connector.Error:
        conn.rollback()
        return "新增課程失敗", 500

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))
@app.route("/courses/delete/<int:course_id>", methods=["POST"])
@login_required
def delete_course(course_id):

    role = session.get("role")
    user_id = session.get("user_id")

    if role not in ["teacher", "admin"]:
        return "沒有操作權限", 403

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        if role == "admin":
            cursor.execute(
                "DELETE FROM courses WHERE course_id = %s",
                (course_id,)
            )
        else:
            cursor.execute(
                """DELETE FROM courses
                   WHERE course_id = %s
                   AND teacher_id = %s""",
                (course_id, user_id)
            )

        if cursor.rowcount == 0:
            conn.rollback()
            return "課程不存在或沒有刪除權限", 404

        conn.commit()

    except mysql.connector.Error:
        conn.rollback()
        return "刪除課程失敗", 500

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))
@app.route("/courses/edit/<int:course_id>", methods=["GET", "POST"])
@login_required
def edit_course(course_id):

    role = session.get("role")
    user_id = session.get("user_id")

    if role not in ["teacher", "admin"]:
        return "沒有操作權限", 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        conn.start_transaction(isolation_level="READ COMMITTED")
        cursor.execute("""
            SELECT * FROM courses
            WHERE course_id = %s FOR UPDATE
        """, (course_id,))

        course = cursor.fetchone()

        if not course:
            return "找不到課程", 404

        if role == "teacher" and course["teacher_id"] != user_id:
            return "沒有修改權限", 403
        if request.method == "POST":
            course_name = request.form.get("course_name", "").strip()
            room_id = request.form.get("room_id")
            course_date = request.form.get("course_date")
            start_time = request.form.get("start_time")
            end_time = request.form.get("end_time")

            if not all([course_name, room_id, course_date,
                        start_time, end_time]):
                return "請填寫完整資料", 400

            if end_time <= start_time:
                return "結束時間必須晚於開始時間", 400

            try:
                issue = schedule_issue(cursor, room_id, course["teacher_id"], course_date,
                                       start_time, end_time, course_id, conn=conn, action="修改", title_requested=course_name)
                if issue:
                    conn.rollback()
                    return issue, 409
                cursor.execute("""
                    UPDATE courses
                    SET course_name = %s,
                        room_id = %s,
                        course_date = %s,
                        start_time = %s,
                        end_time = %s
                    WHERE course_id = %s
                """, (
                    course_name,
                    room_id,
                    course_date,
                    start_time,
                    end_time,
                    course_id
                ))

                conn.commit()

            except mysql.connector.Error:
                conn.rollback()
                return "修改課程失敗", 500

            return redirect(url_for("home"))
        cursor.execute("SELECT * FROM rooms")
        rooms = cursor.fetchall()

        return render_template(
            "edit_course.html",
            course=course,
            rooms=rooms
        )

    finally:
        cursor.close()
        conn.close()

@app.route("/api/courses")
@login_required
def api_courses():
    from flask import jsonify

    if session.get("role") not in ["teacher", "admin"]:
        return jsonify({"error": "沒有操作權限"}), 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT c.*, r.room_name, u.name AS teacher_name
            FROM courses c
            JOIN rooms r ON c.room_id = r.room_id
            JOIN users u ON c.teacher_id = u.user_id
        """)

        courses = cursor.fetchall()
        events = []

        for c in courses:
            events.append({
                "id": c["course_id"],
                "title": f'{c["course_name"]} / {c["teacher_name"]} / {c["room_name"]}',
                "start": f'{c["course_date"]}T{str(c["start_time"]).zfill(8)}',
                "end": f'{c["course_date"]}T{str(c["end_time"]).zfill(8)}'
            })

        return jsonify(events)

    finally:
        cursor.close()
        conn.close()

@app.route("/api/course_conflicts")
@login_required
def api_course_conflicts():
    from flask import jsonify

    if session.get("role") != "admin":
        return jsonify({"error": "沒有操作權限"}), 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                a.course_name AS course1,
                b.course_name AS course2,
                u1.name AS teacher1,
                u2.name AS teacher2,
                r1.room_name AS room1,
                r2.room_name AS room2,
                a.course_date,
                a.start_time AS start1,
                a.end_time AS end1,
                b.start_time AS start2,
                b.end_time AS end2,
                CASE
                    WHEN a.teacher_id = b.teacher_id
                    AND a.room_id = b.room_id
                    THEN '老師及教室衝突'
                    WHEN a.teacher_id = b.teacher_id
                    THEN '老師時間衝突'
                    ELSE '教室時間衝突'
                END AS conflict_type
            FROM courses a
            JOIN courses b
                ON a.course_id < b.course_id
                AND a.course_date = b.course_date
                AND a.start_time < b.end_time
                AND a.end_time > b.start_time
                AND (
                    a.teacher_id = b.teacher_id
                    OR a.room_id = b.room_id
                )
            JOIN users u1 ON a.teacher_id = u1.user_id
            JOIN users u2 ON b.teacher_id = u2.user_id
            JOIN rooms r1 ON a.room_id = r1.room_id
            JOIN rooms r2 ON b.room_id = r2.room_id
            ORDER BY a.course_date, a.start_time
        """)

        conflicts = cursor.fetchall()

        for c in conflicts:
            c["course_date"] = str(c["course_date"])
            for key in ["start1", "end1", "start2", "end2"]:
                c[key] = str(c[key])

        return jsonify(conflicts)

    finally:
        cursor.close()
        conn.close()

@app.route("/api/courses/move/<int:course_id>", methods=["POST"])
@login_required
def move_course(course_id):
    from flask import jsonify
    from datetime import date, time

    if session.get("role") != "admin":
        return jsonify({"error": "沒有操作權限"}), 403

    data = request.get_json(silent=True) or {}

    course_date = data.get("course_date")
    start_time = data.get("start_time")
    end_time = data.get("end_time")

    try:
        date.fromisoformat(course_date)
        start = time.fromisoformat(start_time)
        end = time.fromisoformat(end_time)
    except (ValueError, TypeError):
        return jsonify({"error": "日期或時間格式錯誤"}), 400

    if end <= start:
        return jsonify({"error": "時間設定錯誤"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        conn.start_transaction(isolation_level="READ COMMITTED")
        cursor.execute("""
            SELECT * FROM courses
            WHERE course_id = %s FOR UPDATE
        """, (course_id,))

        course = cursor.fetchone()

        if not course:
            return jsonify({"error": "找不到課程"}), 404

        issue = schedule_issue(cursor, course["room_id"], course["teacher_id"],
                               course_date, start_time, end_time, course_id, conn=conn, action="拖曳", title_requested=course["course_name"])
        if issue:
            conn.rollback()
            return jsonify({"error": issue}), 409

        cursor.execute("""
            UPDATE courses
            SET course_date = %s,
                start_time = %s,
                end_time = %s
            WHERE course_id = %s
        """, (
            course_date,
            start_time,
            end_time,
            course_id
        ))

        conn.commit()

        return jsonify({"success": True})

    except mysql.connector.Error:
        conn.rollback()
        return jsonify({"error": "課程移動失敗"}), 500

    finally:
        cursor.close()
        conn.close()

    # ===== 管院空間查詢模組 =====

@app.route("/rooms")
def room_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM rooms ORDER BY room_id")
        rooms = cursor.fetchall()

        return render_template("rooms.html", rooms=rooms)

    finally:
        cursor.close()
        conn.close()
        # ===== 教室管理功能 =====

@app.route("/rooms/admin")
@admin_required
def room_admin():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM rooms ORDER BY room_id")
        rooms = cursor.fetchall()
        return render_template("room_admin.html", rooms=rooms)
    finally:
        cursor.close()
        conn.close()


@app.route("/rooms/add", methods=["POST"])
@admin_required
def room_add():
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO rooms
            (room_name, location, capacity, status,
             image_url, interior_image, panorama_image)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            request.form["room_name"],
            request.form["location"],
            request.form["capacity"],
            request.form["status"],
            request.form.get("image_url", "").strip() or None,
            request.form.get("interior_image", "").strip() or None,
            request.form.get("panorama_image", "").strip() or None
        ))
        conn.commit()
        flash("新增教室成功")

    except mysql.connector.Error as e:
        conn.rollback()
        print("新增教室錯誤：", e)
        flash("新增教室失敗")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("room_admin"))



@app.route("/rooms/edit/<int:room_id>", methods=["POST"])
@admin_required
def room_edit(room_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE rooms
            SET room_name=%s, location=%s,
                capacity=%s, status=%s,
                image_url=%s, interior_image=%s,
                panorama_image=%s
            WHERE room_id=%s
        """, (
            request.form["room_name"],
            request.form["location"],
            request.form["capacity"],
            request.form["status"],
            request.form.get("image_url", "").strip() or None,
            request.form.get("interior_image", "").strip() or None,
            request.form.get("panorama_image", "").strip() or None,
            room_id
        ))
        conn.commit()
        flash("修改教室成功")

    except mysql.connector.Error as e:
        conn.rollback()
        print("修改教室錯誤：", e)
        flash("修改教室失敗")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("room_admin"))


@app.route("/rooms/delete/<int:room_id>", methods=["POST"])
@admin_required
def room_delete(room_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        if room_id in (1, 2, 3):
            flash("此教室已綁定鑰匙，不可直接刪除")
            return redirect(url_for("room_admin"))

        cursor.execute("""
            SELECT COUNT(*) FROM reservations
            WHERE room_id=%s
        """, (room_id,))

        if cursor.fetchone()[0] > 0:
            flash("此教室已有預約紀錄，不可刪除")
        else:
            cursor.execute("""
                DELETE FROM rooms WHERE room_id=%s
            """, (room_id,))
            conn.commit()
            flash("刪除教室成功")

    except mysql.connector.Error:
        conn.rollback()
        flash("刪除教室失敗")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("room_admin"))
    # ===== 360度全景瀏覽 =====

@app.route("/rooms/panorama/<int:room_id>")
def room_panorama(room_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM rooms WHERE room_id=%s",
            (room_id,)
        )
        room = cursor.fetchone()

        if room is None:
            return "教室不存在", 404

        return render_template(
            "room_panorama.html",
            room=room
        )
    finally:
        cursor.close()
        conn.close()
        # ===== 管院平面圖 =====

@app.route("/rooms/map")
def room_map():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM rooms ORDER BY room_id")
        rooms = cursor.fetchall()
        return render_template("room_map.html", rooms=rooms)

    finally:
        cursor.close()
        conn.close()
if __name__ == "__main__":
    app.run(debug=True)

