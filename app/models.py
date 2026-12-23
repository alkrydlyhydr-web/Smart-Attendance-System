"""
Data access layer (models) for Smart Attendance System.
Handles user/course/enrollment/attendance operations via MySQL.
"""

import mysql.connector
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

from app import config

def get_connection():
    conn = mysql.connector.connect(
        host=config.DB_HOST, port=config.DB_PORT,
        user=config.DB_USER, password=config.DB_PASSWORD,
        database=config.DB_NAME, autocommit=False)
    return conn

def get_db_connection_safe():
    """Attempt to connect, return None on failure (for scheduler use)."""
    try:
        return get_connection()
    except Exception as e:
        print(f" DB connection failed: {e}")
        return None

def close_connection(conn):
    if conn and conn.is_connected():
        conn.close()

def add_user(conn, university_id, full_name, email, plain_password, role):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (university_id, full_name, email, password_hash, role) "
        "VALUES (%s, %s, %s, %s, %s)",
        (university_id, full_name, email, generate_password_hash(plain_password), role))
    conn.commit()
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    row = cursor.fetchone()
    cursor.close()
    return row

def get_user_by_email(conn, email):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    row = cursor.fetchone()
    cursor.close()
    return row

def get_user_by_id(conn, user_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
    row = cursor.fetchone()
    cursor.close()
    return row

def authenticate(conn, email, password):
    user = get_user_by_email(conn, email)
    if user is None or not check_password_hash(user[4], password):
        return None
    return user

def add_course(conn, course_code, course_name, doctor_id, max_absence_rate=25.0):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO courses (course_code, course_name, doctor_id, max_absence_rate) "
        "VALUES (%s, %s, %s, %s)",
        (course_code, course_name, doctor_id, max_absence_rate))
    conn.commit()
    cursor.execute("SELECT * FROM courses WHERE course_code = %s", (course_code,))
    row = cursor.fetchone()
    cursor.close()
    return row

def get_course(conn, course_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM courses WHERE course_id = %s", (course_id,))
    row = cursor.fetchone()
    cursor.close()
    return row

def get_courses_by_doctor(conn, doctor_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM courses WHERE doctor_id = %s", (doctor_id,))
    rows = cursor.fetchall()
    cursor.close()
    return rows

def enroll_student(conn, student_id, course_id, semester):
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO enrollments (student_id, course_id, semester) VALUES (%s, %s, %s)",
            (student_id, course_id, semester))
        conn.commit()
        return True
    except mysql.connector.IntegrityError:
        conn.rollback()
        return False

def is_enrolled(conn, student_id, course_id):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM enrollments WHERE student_id = %s AND course_id = %s",
        (student_id, course_id))
    row = cursor.fetchone()
    cursor.close()
    return row[0] > 0

def get_student_courses(conn, student_id):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT c.* FROM enrollments e JOIN courses c ON e.course_id = c.course_id "
        "WHERE e.student_id = %s ORDER BY c.course_id", (student_id,))
    rows = cursor.fetchall()
    cursor.close()
    return rows

def get_course_students(conn, course_id):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT u.* FROM enrollments e JOIN users u ON e.student_id = u.user_id "
        "WHERE e.course_id = %s ORDER BY u.user_id", (course_id,))
    rows = cursor.fetchall()
    cursor.close()
    return rows

ALLOWED_STATUSES = ('present', 'absent', 'late', 'excused')

def has_attendance(conn, lecture_id, student_id):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM attendance WHERE lecture_id = %s AND student_id = %s",
        (lecture_id, student_id))
    row = cursor.fetchone()
    cursor.close()
    return row[0] > 0

def record_attendance(conn, lecture_id, student_id, status='present',
                      device_id=None, latitude=None, longitude=None,
                      source='web'):
    """Record attendance with optional device/location metadata."""
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Invalid status. Allowed: {ALLOWED_STATUSES}")
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT IGNORE INTO attendance "
            "(lecture_id, student_id, status, recorded_at, device_id, latitude, longitude, source) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (lecture_id, student_id, status, datetime.now(),
             device_id, latitude, longitude, source))
        conn.commit()
        return cursor.rowcount > 0
    except mysql.connector.Error as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()


def create_audit_log(conn, user_id, action, table_name, record_id=None,
                     details=None, ip=None):
    """إدخال سجل تدقيق (Audit Log) لأي عملية تعديل أو رصد."""
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO audit_log (user_id, action, table_name, record_id, "
            "details, ip, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (user_id, action, table_name, record_id, details, ip,
             datetime.now()))
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
from random import randint
from datetime import timedelta

def generate_temp_code():
    return ''.join(str(randint(0, 9)) for _ in range(6))

def start_attendance_session(conn, course_id, duration_minutes=10):
    """Create a new active lecture with a 6-digit code valid for duration_minutes."""
    code = generate_temp_code()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO lectures (course_id, lecture_date, temp_code, created_at, expires_at, status) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (course_id, datetime.now().date(), code, datetime.now(),
         datetime.now() + timedelta(minutes=duration_minutes), 'active'))
    conn.commit()
    cursor.execute("SELECT lecture_id FROM lectures WHERE course_id = %s AND temp_code = %s ORDER BY lecture_id DESC LIMIT 1",
                   (course_id, code))
    row = cursor.fetchone()
    cursor.close()
    return {'lecture_id': row[0], 'code': code}

def get_lecture_by_code(conn, code):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT lecture_id, course_id, temp_code, created_at, expires_at, status, lecture_date "
        "FROM lectures WHERE temp_code = %s AND status = 'active'", (code,))
    row = cursor.fetchone()
    cursor.close()
    if row is None:
        raise ValueError(f"Lecture with code {code} not found or inactive")
    return row

def check_code_validity(code, expires_at):
    if not code.isdigit():
        return False, "Code contains non-numeric characters"
    # compare datetime objects; expires_at should be datetime
    if isinstance(expires_at, str):
        from datetime import datetime as dt
        expires_dt = dt.strptime(expires_at, '%Y-%m-%d %H:%M:%S')
    else:
        expires_dt = expires_at
    if datetime.now() > expires_dt:
        return False, "Code expired"
    return True, "Code is valid"

def create_notification(conn, student_id, course_id, message):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO notifications (student_id, course_id, message, is_read, created_at) "
        "VALUES (%s, %s, %s, %s, %s)",
        (student_id, course_id, message, False, datetime.now()))
    conn.commit()
    cursor.close()
    return True

def get_notifications(conn, student_id):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT notification_id, message, is_read, created_at FROM notifications "
        "WHERE student_id = %s ORDER BY created_at DESC", (student_id,))
    rows = cursor.fetchall()
    cursor.close()
    return rows

def get_absence_rate(conn, student_id, course_id):
    """Return (absent_count, total_lectures, rate_percent). rate = absent/total*100."""
    cursor = conn.cursor(dictionary=True)
    # total lectures for this course
    cursor.execute("SELECT COUNT(*) AS tot FROM lectures WHERE course_id = %s", (course_id,))
    tot = cursor.fetchone()['tot']
    # absent count for this student in this course
    cursor.execute(
        "SELECT COUNT(*) AS cnt FROM attendance a JOIN lectures l ON a.lecture_id = l.lecture_id "
        "WHERE a.student_id = %s AND l.course_id = %s AND a.status = 'absent'",
        (student_id, course_id))
    absent = cursor.fetchone()['cnt']
    cursor.close()
    rate = (absent / tot * 100) if tot > 0 else 0.0
    return absent, tot, rate

def notify_if_over_limit(conn, student_id, course_id):
    absent, total, rate = get_absence_rate(conn, student_id, course_id)
    if rate >= 25:
        msg = f"Warning: Your absence rate in course {course_id} is {rate:.1f}% (threshold 25%)."
        create_notification(conn, student_id, course_id, msg)

def close_expired_lectures_job(conn):
    """Background task: close expired active sessions, mark absents, notify if >=25%."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT lecture_id, course_id FROM lectures "
        "WHERE status = 'active' AND expires_at <= NOW()")
    expired = cursor.fetchall()
    for lecture_id, course_id in expired:
        cursor2 = conn.cursor()
        # students enrolled in this course
        cursor2.execute("SELECT student_id FROM enrollments WHERE course_id = %s", (course_id,))
        enrolled = [row[0] for row in cursor2.fetchall()]
        # mark absentees
        for sid in enrolled:
            if not has_attendance(conn, lecture_id, sid):
                record_attendance(conn, lecture_id, sid, 'absent')
                notify_if_over_limit(conn, sid, course_id)
        # close the lecture
        cursor2.execute("UPDATE lectures SET status = 'closed' WHERE lecture_id = %s", (lecture_id,))
        conn.commit()
        cursor2.close()
    cursor.close()
    return expired

# ------------------------------------------------------------------
# Mobile API / reporting helpers
# ------------------------------------------------------------------

def get_absence_stats_by_course(conn, student_id):
    """Return per-course absence stats for a student.

    Each row: {course_id, course_code, course_name, max_absence_rate,
               total_lectures, absent_count, absence_rate}
    """
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT c.course_id, c.course_code, c.course_name, c.max_absence_rate "
        "FROM enrollments e JOIN courses c ON e.course_id = c.course_id "
        "WHERE e.student_id = %s ORDER BY c.course_id", (student_id,))
    courses = cursor.fetchall()
    results = []
    for course in courses:
        cid = course["course_id"]
        cursor.execute(
            "SELECT COUNT(*) AS tot FROM lectures WHERE course_id = %s", (cid,))
        total = cursor.fetchone()["tot"]
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM attendance a "
            "JOIN lectures l ON a.lecture_id = l.lecture_id "
            "WHERE a.student_id = %s AND l.course_id = %s AND a.status = 'absent'",
            (student_id, cid))
        absent = cursor.fetchone()["cnt"]
        rate = (absent / total * 100) if total > 0 else 0.0
        results.append({
            "course_id": cid,
            "course_code": course["course_code"],
            "course_name": course["course_name"],
            "max_absence_rate": float(course["max_absence_rate"]),
            "total_lectures": total,
            "absent_count": absent,
            "absence_rate": round(rate, 2),
        })
    cursor.close()
    return results


def get_recent_attendance(conn, student_id, limit=20):
    """Recent attendance records (newest first) for the mobile app."""
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT a.lecture_id, a.status, a.recorded_at, "
        "l.course_id, c.course_code, c.course_name "
        "FROM attendance a "
        "JOIN lectures l ON a.lecture_id = l.lecture_id "
        "JOIN courses c ON c.course_id = l.course_id "
        "WHERE a.student_id = %s ORDER BY a.recorded_at DESC LIMIT %s",
        (student_id, int(limit)))
    rows = cursor.fetchall()
    cursor.close()
    for r in rows:
        if r.get("recorded_at") is not None:
            r["recorded_at"] = r["recorded_at"].strftime("%Y-%m-%d %H:%M:%S")
    return rows


def set_user_password(conn, user_id, plain_password):
    """Update a user's password (stores a fresh werkzeug hash)."""
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET password_hash = %s WHERE user_id = %s",
        (generate_password_hash(plain_password), user_id))
    conn.commit()
    cursor.close()
    return True


def mark_notification_read(conn, notification_id, student_id):
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE notifications SET is_read = TRUE "
        "WHERE notification_id = %s AND student_id = %s",
        (notification_id, student_id))
    conn.commit()
    changed = cursor.rowcount
    cursor.close()
    return changed > 0


# ------------------------------------------------------------------
# Weekly schedule helpers
# ------------------------------------------------------------------

def add_weekly_slot(conn, course_id, day_of_week, start_time, end_time, room, batch='A'):
    """Insert a weekly schedule entry. Returns True on success."""
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO weekly_schedule "
            "(course_id, day_of_week, start_time, end_time, room, batch) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (course_id, day_of_week, start_time, end_time, room, batch))
        conn.commit()
        return True
    except mysql.connector.IntegrityError:
        conn.rollback()
        return False
    finally:
        cursor.close()


def check_room_doctor_conflict(conn, course_id, day_of_week, start_time, end_time, room, batch='A'):
    """Return a conflict message (Arabic) or None.

    A new slot conflicts when there is an *overlapping* slot on the same
    weekday that shares the same room (any batch) OR the same doctor for
    another course. Overlap means: existing.start < new.end AND
    existing.end > new.start.
    """
    cursor = conn.cursor()
    # 1) Same room on same day (any batch)
    if room:
        cursor.execute(
            "SELECT c.course_code, ws.batch FROM weekly_schedule ws "
            "JOIN courses c ON ws.course_id = c.course_id "
            "WHERE ws.day_of_week = %s AND ws.room = %s "
            "AND ws.start_time < %s AND ws.end_time > %s LIMIT 1",
            (day_of_week, room, end_time, start_time))
        hit = cursor.fetchone()
        if hit:
            cursor.close()
            return f"القاعة \"{room}\" مشغولة في هذا الوقت بمادة {hit[0]} (شعبة {hit[1] or 'A'})"
    # 2) Same doctor (other course) overlapping on same day
    cursor.execute(
        "SELECT c.course_code FROM courses c JOIN weekly_schedule ws ON ws.course_id = c.course_id "
        "WHERE c.doctor_id = (SELECT doctor_id FROM courses WHERE course_id = %s) "
        "AND ws.day_of_week = %s AND ws.start_time < %s AND ws.end_time > %s "
        "AND ws.course_id <> %s LIMIT 1",
        (course_id, day_of_week, end_time, start_time, course_id))
    hit = cursor.fetchone()
    cursor.close()
    if hit:
        return f"الدكتور مشغول في هذا الوقت بمادة أخرى ({hit[0]})"
    return None


def get_weekly_schedule(conn, course_id):
    """Return all weekly schedule entries for a course."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, day_of_week, start_time, end_time, room, batch FROM weekly_schedule "
        "WHERE course_id = %s ORDER BY day_of_week, start_time", (course_id,))
    rows = cursor.fetchall()
    cursor.close()
    return rows


def get_weekly_schedule_all(conn):
    """Return all weekly schedule entries joined with course info.
    Returns (id, code, name, doctor_name, doctor_id, day, start, end, room, batch)."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT ws.id, c.course_code, c.course_name, u.full_name, c.doctor_id, ws.day_of_week, "
        "ws.start_time, ws.end_time, ws.room, ws.batch "
        "FROM weekly_schedule ws JOIN courses c ON ws.course_id = c.course_id "
        "LEFT JOIN users u ON u.user_id = c.doctor_id "
        "ORDER BY ws.day_of_week, ws.start_time")
    rows = cursor.fetchall()
    cursor.close()
    return rows


def generate_qr_code(text):
    """Generate a real QR image (PNG data-URI) for the given text.

    Requires qrcode + Pillow (added to requirements.txt). If unavailable,
    falls back to a base64 placeholder so the page never crashes.
    """
    import base64
    try:
        import io
        import qrcode as _qr
        qr = _qr.QRCode(border=2, box_size=10)
        qr.add_data(str(text))
        qr.make(fit=True)
        buf = io.BytesIO()
        qr.make_image(fill_color="#0D3B66", back_color="white").save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return "data:image/png;base64," + base64.b64encode(str(text).encode()).decode()


def update_attendance_status(conn, lecture_id, student_id, status):
    """Update attendance status for a student in a lecture."""
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE attendance SET status = %s, recorded_at = CURRENT_TIMESTAMP "
        "WHERE lecture_id = %s AND student_id = %s",
        (status, lecture_id, student_id))
    conn.commit()
    changed = cursor.rowcount
    cursor.close()
    return changed > 0


# ------------------------------------------------------------------
# Absence-rate alerts (20% early warning / 25% deprivation limit)
# ------------------------------------------------------------------

def get_course_name(conn, course_id):
    cursor = conn.cursor()
    cursor.execute("SELECT course_code, course_name FROM courses WHERE course_id = %s", (course_id,))
    row = cursor.fetchone()
    cursor.close()
    return row


def notify_absence_thresholds(conn, student_id, course_id, threshold=25.0):
    """Notify student+doctor when absence crosses 20% (early) or threshold (25%).

    Idempotent-ish: only one message per (student, course, level) per day
    is created by checking today's notifications with the same prefix.
    """
    absent, total, rate = get_absence_rate(conn, student_id, course_id)
    if total == 0:
        return
    course = get_course_name(conn, course_id)
    label = f"{course[0]} — {course[1]}" if course else f"مادة رقم {course_id}"
    levels = []
    if rate >= threshold:
        levels.append(("حرمان", threshold))
    elif rate >= 20:
        levels.append(("إنذار مبكر", 20.0))
    for level_label, level_value in levels:
        key = f"ABS@{level_label}@{int(level_value)}@{course_id}"
        msg_student = (f"🚨 {level_label}: نسبة غيابك في مادة {label} بلغت "
                       f"{rate:.1f}% ({absent} غياب من {total} محاضرة). <!--{key}-->")
        msg_doctor = (f"📢 تنبيه للدكتور: طالب تجاوز نسبة الغياب {level_value:.0f}% "
                      f"في مادة {label} — النسبة الحالية {rate:.1f}% ‏({key})")
        # avoid spamming the same alert repeatedly today
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM notifications WHERE student_id = %s AND course_id = %s "
            "AND message LIKE %s AND DATE(created_at) = CURDATE()",
            (student_id, course_id, f"%{key}%"))
        already = cursor.fetchone()[0]
        cursor.close()
        if already:
            continue
        create_notification(conn, student_id, course_id, msg_student)
        if course:
            cursor = conn.cursor()
            cursor.execute("SELECT doctor_id FROM courses WHERE course_id = %s", (course_id,))
            drow = cursor.fetchone()
            cursor.close()
            if drow and drow[0]:
                create_notification(conn, drow[0], course_id, msg_doctor)


# ------------------------------------------------------------------
# Anti-tamper helpers (جامعة الحكمت spec: geo-fence, device lock)
# ------------------------------------------------------------------

import hmac
import hashlib
import base64
import os

from app import config


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km between two lat/lng points."""
    from math import radians, sin, cos, asin, sqrt

    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    c = 2 * asin(sqrt(a))
    return 6371.0088 * c


def geo_check(lat, lng):
    """
    Return (within: bool, distance_km: float | None, message: str | None).
    If geo-fencing is disabled, returns (True, None, None).
    """
    if not config.GEO_ENABLED or not config.GEO_LAT or not config.GEO_LNG:
        return True, None, None
    try:
        c_lat = float(config.GEO_LAT)
        c_lng = float(config.GEO_LNG)
        d = haversine_km(lat, lng, c_lat, c_lng)
        within = d * 1000 <= config.GEO_RADIUS_M
        return within, d, None if within else f"أنت خارج النطاق المسموح ({d:.2f} كم من الحرم)"
    except Exception as e:
        return False, None, f"فشل التحقق من الموقع: {e}"


def is_device_locked(conn, lecture_id, device_id):
    """True if this device already checked someone into this lecture."""
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT student_id FROM device_locks WHERE lecture_id = %s AND device_id = %s",
            (lecture_id, device_id))
        row = cursor.fetchone()
        return row[0] if row else None
    finally:
        cursor.close()


def lock_device_for_student(conn, lecture_id, student_id, device_id):
    """Bind a device to a student for a lecture. Returns True if locked."""
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO device_locks (lecture_id, student_id, device_id) VALUES (%s, %s, %s)",
            (lecture_id, student_id, device_id))
        conn.commit()
        return True
    except mysql.connector.IntegrityError:
        conn.rollback()
        return False
    finally:
        cursor.close()

        cursor.close()


def generate_rotating_qr_token(lecture_id, secret=None, window_seconds=None):
    """
    Time-window token: base64url(lecture_id:window:hmac).
    Valid for current and previous window (±1) so a short clock skew is OK.
    """
    if secret is None:
        secret = config.QR_SECRET_KEY
    if window_seconds is None:
        window_seconds = config.QR_WINDOW_SECONDS
    now = int(datetime.now().timestamp())
    window = now // max(window_seconds, 1)
    msg = f"{lecture_id}:{window}".encode()
    sig = hmac.new(str(secret).encode(), msg, hashlib.sha256).hexdigest()[:16]
    payload = f"{lecture_id}:{window}:{sig}"
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")


def verify_rotating_qr_token(token, secret=None, window_seconds=None):
    """
    Verify a rotating QR token. Returns lecture_id (int) or None if invalid.
    """
    if secret is None:
        secret = config.QR_SECRET_KEY
    if window_seconds is None:
        window_seconds = config.QR_WINDOW_SECONDS
    try:
        padding = "=" * (-len(token) % 4)
        payload = base64.urlsafe_b64decode(token + padding).decode()
        parts = payload.split(":")
        if len(parts) != 3:
            return None
        lecture_id = int(parts[0])
        window = int(parts[1])
        sig = parts[2]
    except Exception:
        return None
    now = int(datetime.now().timestamp())
    for w in (window, window - 1, window + 1):
        msg = f"{lecture_id}:{w}".encode()
        expected = hmac.new(str(secret).encode(), msg, hashlib.sha256).hexdigest()[:16]
        if hmac.compare_digest(expected, sig):
            return lecture_id
    return None


def log_audit(conn, user_id, action, table_name, record_id=None,
              details=None, ip=None):
    """Write an audit-log row (table audit_log must exist)."""
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO audit_log (user_id, action, table_name, record_id, details, ip) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (user_id, action, table_name, record_id, details, ip))
        conn.commit()
        return cursor.lastrowid
    except mysql.connector.Error:
        conn.rollback()
        return None
    finally:
        cursor.close()

