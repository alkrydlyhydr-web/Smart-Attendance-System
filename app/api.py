"""Mobile REST API (JWT) for the Smart Attendance System.

Endpoints (prefix /api/v1):
    POST /auth/login           -> {access_token, refresh_token, user}
    POST /auth/refresh         -> {access_token}
    GET  /me                   -> current user profile
    GET  /courses              -> courses visible to the user (by role)
    POST /lectures             -> doctor: start a session, returns code
    GET  /lectures             -> doctor/admin: lecture list
    POST /attendance/check-in  -> student: submit the 6-digit code
    GET  /attendance/recent    -> student's recent attendance
    GET  /notifications        -> student's notifications
    POST /notifications/<id>/read
    GET  /stats/absence        -> student's absence stats per course
    GET  /health               -> liveness probe (DB connected?)

All responses are JSON. Auth uses "Authorization: Bearer <token>".
"""
from datetime import datetime

import jwt
from flask import Blueprint, jsonify, request

from app import models, security

api = Blueprint("api", __name__, url_prefix="/api/v1")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _err(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def _ok(data, status=200):
    return jsonify({"ok": True, "data": data}), status


def _user_dict(row):
    """users table: user_id, university_id, full_name, email, password_hash, role, created_at"""
    if row is None:
        return None
    return {
        "user_id": row[0],
        "university_id": row[1],
        "full_name": row[2],
        "email": row[3],
        "role": row[5],
    }


def _db():
    return models.get_db_connection_safe()


def _require_auth(roles=None):
    """Return (user_dict, None) or (None, error_response)."""
    token = security.extract_bearer_token()
    if not token:
        return None, _err("Missing Authorization token", 401)
    try:
        claims = security.decode_token(token, expected_type="access")
    except jwt.ExpiredSignatureError:
        return None, _err("Token expired", 401)
    except jwt.InvalidTokenError:
        return None, _err("Invalid token", 401)
    conn = _db()
    if conn is None:
        return None, _err("Database unavailable", 503)
    try:
        row = models.get_user_by_id(conn, int(claims["sub"]))
    finally:
        models.close_connection(conn)
    if row is None:
        return None, _err("User not found", 401)
    user = _user_dict(row)
    if roles and user["role"] not in roles:
        return None, _err("Forbidden role", 403)
    return user, None


def _json_body():
    data = request.get_json(silent=True) or {}
    if not data and request.form:
        data = dict(request.form)
    return data


# ---------------------------------------------------------------------------
# Auth & health
# ---------------------------------------------------------------------------

@api.route("/health", methods=["GET"])
def health():
    conn = _db()
    db_ok = conn is not None
    if conn:
        models.close_connection(conn)
    return _ok({"status": "ok", "database": "connected" if db_ok else "down"}, status=200 if db_ok else 503)


@api.route("/auth/login", methods=["POST"])
def login():
    if not security.check_not_locked():
        return _err("Too many failed attempts. Try again in a few minutes.", 429)
    data = _json_body()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    if not email or not password:
        return _err("Email and password are required", 400)
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        user = models.authenticate(conn, email, password)
    finally:
        models.close_connection(conn)
    if user is None:
        security.record_failed_login()
        return _err("Invalid email or password", 401)
    security.record_successful_login()
    u = _user_dict(user)
    return _ok({
        "access_token": security.create_access_token(u["user_id"], u["role"]),
        "refresh_token": security.create_refresh_token(u["user_id"], u["role"]),
        "token_type": "Bearer",
        "expires_in_minutes": 120,
        "user": u,
    })


@api.route("/auth/refresh", methods=["POST"])
def refresh():
    token = security.extract_bearer_token() or _json_body().get("refresh_token")
    if not token:
        return _err("Refresh token required", 401)
    try:
        claims = security.decode_token(token, expected_type="refresh")
    except jwt.ExpiredSignatureError:
        return _err("Refresh token expired", 401)
    except jwt.InvalidTokenError:
        return _err("Invalid refresh token", 401)
    return _ok({
        "access_token": security.create_access_token(int(claims["sub"]), claims.get("role", "student")),
        "token_type": "Bearer",
    })


@api.route("/me", methods=["GET"])
def me():
    user, err = _require_auth()
    if err:
        return err
    return _ok(user)



# ---------------------------------------------------------------------------
# Courses & lectures
# ---------------------------------------------------------------------------

@api.route("/courses", methods=["GET"])
def list_courses():
    user, err = _require_auth()
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        if user["role"] == "doctor":
            rows = models.get_courses_by_doctor(conn, user["user_id"])
        elif user["role"] == "student":
            rows = models.get_student_courses(conn, user["user_id"])
        else:
            cur = conn.cursor()
            cur.execute("SELECT * FROM courses ORDER BY course_id")
            rows = cur.fetchall()
            cur.close()
    finally:
        models.close_connection(conn)
    courses = [
        {"course_id": r[0], "course_code": r[1], "course_name": r[2],
         "doctor_id": r[3], "max_absence_rate": float(r[4])}
        for r in rows
    ]
    return _ok(courses)


@api.route("/lectures", methods=["POST"])
def start_lecture():
    user, err = _require_auth(roles=["doctor"])
    if err:
        return err
    data = _json_body()
    try:
        course_id = int(data.get("course_id"))
        duration = int(data.get("duration", 10))
    except (TypeError, ValueError):
        return _err("course_id and duration must be integers", 400)
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        course = models.get_course(conn, course_id)
        if course is None:
            return _err("Course not found", 404)
        if course[3] != user["user_id"]:
            return _err("You do not own this course", 403)
        result = models.start_attendance_session(conn, course_id, duration)
    finally:
        models.close_connection(conn)
    return _ok({"lecture_id": result["lecture_id"], "code": result["code"],
                "duration_minutes": duration}, 201)


@api.route("/lectures", methods=["GET"])
def list_lectures():
    user, err = _require_auth(roles=["doctor", "admin"])
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        cur = conn.cursor()
        if user["role"] == "doctor":
            cur.execute(
                "SELECT l.lecture_id, l.course_id, c.course_code, l.temp_code, "
                "l.lecture_date, l.expires_at, l.status "
                "FROM lectures l JOIN courses c ON c.course_id = l.course_id "
                "WHERE c.doctor_id = %s ORDER BY l.lecture_id DESC LIMIT 50",
                (user["user_id"],))
        else:
            cur.execute(
                "SELECT l.lecture_id, l.course_id, c.course_code, l.temp_code, "
                "l.lecture_date, l.expires_at, l.status "
                "FROM lectures l JOIN courses c ON c.course_id = l.course_id "
                "ORDER BY l.lecture_id DESC LIMIT 50")
        rows = cur.fetchall()
        cur.close()
    finally:
        models.close_connection(conn)
    lectures = [{
        "lecture_id": r[0], "course_id": r[1], "course_code": r[2], "code": r[3],
        "lecture_date": r[4].strftime("%Y-%m-%d") if r[4] else None,
        "expires_at": r[5].strftime("%Y-%m-%d %H:%M:%S") if r[5] else None,
        "status": r[6],
    } for r in rows]
    return _ok(lectures)



# ---------------------------------------------------------------------------
# Attendance
# ---------------------------------------------------------------------------

@api.route("/attendance/check-in", methods=["POST"])
def check_in():
    user, err = _require_auth(roles=["student"])
    if err:
        return err
    code = str(_json_body().get("code", "")).strip()
    if not code.isdigit() or len(code) != 6:
        return _err("Code must be exactly 6 digits", 400)
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        try:
            lecture = models.get_lecture_by_code(conn, code)
        except ValueError:
            return _err("Invalid or inactive code", 404)
        lecture_id, course_id = lecture[0], lecture[1]
        if datetime.now() > lecture[4]:
            return _err("Code has expired", 400)
        if not models.is_enrolled(conn, user["user_id"], course_id):
            return _err("You are not enrolled in this course", 403)
        if models.has_attendance(conn, lecture_id, user["user_id"]):
            return _err("You have already checked in for this session", 409)
        models.record_attendance(conn, lecture_id, user["user_id"], "present")
    finally:
        models.close_connection(conn)
    return _ok({"lecture_id": lecture_id, "course_id": course_id, "status": "present"})


@api.route("/attendance/recent", methods=["GET"])
def recent_attendance():
    user, err = _require_auth(roles=["student"])
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        rows = models.get_recent_attendance(conn, user["user_id"])
    finally:
        models.close_connection(conn)
    return _ok(rows)


# ---------------------------------------------------------------------------
# Notifications & stats
# ---------------------------------------------------------------------------

@api.route("/notifications", methods=["GET"])
def notifications():
    user, err = _require_auth(roles=["student"])
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        rows = models.get_notifications(conn, user["user_id"])
    finally:
        models.close_connection(conn)
    out = [{
        "notification_id": r[0], "message": r[1], "is_read": bool(r[2]),
        "created_at": r[3].strftime("%Y-%m-%d %H:%M:%S") if r[3] else None,
    } for r in rows]
    return _ok(out)


@api.route("/notifications/<int:notification_id>/read", methods=["POST"])
def mark_read(notification_id):
    user, err = _require_auth(roles=["student"])
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        changed = models.mark_notification_read(conn, notification_id, user["user_id"])
    finally:
        models.close_connection(conn)
    if not changed:
        return _err("Notification not found", 404)
    return _ok({"notification_id": notification_id, "is_read": True})


@api.route("/stats/absence", methods=["GET"])
def absence_stats():
    user, err = _require_auth(roles=["student"])
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        rows = models.get_absence_stats_by_course(conn, user["user_id"])
    finally:
        models.close_connection(conn)
    return _ok(rows)


# ---------------------------------------------------------------------------
# Weekly schedule & live sessions (University of Al-Hikmah)
# ---------------------------------------------------------------------------

def _time_str(v):
    """Format a MySQL TIME (timedelta) or datetime value as HH:MM:SS."""
    if v is None:
        return None
    if hasattr(v, "strftime"):
        return v.strftime("%H:%M:%S")
    try:
        total = int(v.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"
    except Exception:
        return str(v)


@api.route("/weekly-schedule", methods=["GET"])
def weekly_schedule():
    """Weekly schedule: student -> enrolled courses; doctor -> own courses; admin -> all."""
    user, err = _require_auth()
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        cur = conn.cursor()
        if user["role"] == "student":
            cur.execute(
                "SELECT c.course_id, c.course_code, c.course_name, u.full_name, "
                "ws.day_of_week, ws.start_time, ws.end_time, ws.room, ws.batch "
                "FROM weekly_schedule ws "
                "JOIN courses c ON c.course_id = ws.course_id "
                "JOIN enrollments e ON e.course_id = c.course_id "
                "LEFT JOIN users u ON u.user_id = c.doctor_id "
                "WHERE e.student_id = %s ORDER BY ws.day_of_week, ws.start_time",
                (user["user_id"],))
        elif user["role"] == "doctor":
            cur.execute(
                "SELECT c.course_id, c.course_code, c.course_name, u.full_name, "
                "ws.day_of_week, ws.start_time, ws.end_time, ws.room, ws.batch "
                "FROM weekly_schedule ws "
                "JOIN courses c ON c.course_id = ws.course_id "
                "LEFT JOIN users u ON u.user_id = c.doctor_id "
                "WHERE c.doctor_id = %s ORDER BY ws.day_of_week, ws.start_time",
                (user["user_id"],))
        else:
            cur.execute(
                "SELECT c.course_id, c.course_code, c.course_name, u.full_name, "
                "ws.day_of_week, ws.start_time, ws.end_time, ws.room, ws.batch "
                "FROM weekly_schedule ws "
                "JOIN courses c ON c.course_id = ws.course_id "
                "LEFT JOIN users u ON u.user_id = c.doctor_id "
                "ORDER BY ws.day_of_week, ws.start_time")
        rows = cur.fetchall()
        cur.close()
    finally:
        models.close_connection(conn)
    out = [{
        "course_id": r[0], "course_code": r[1], "course_name": r[2],
        "doctor_name": r[3], "day_of_week": r[4],
        "start_time": _time_str(r[5]), "end_time": _time_str(r[6]),
        "room": r[7], "batch": r[8],
    } for r in rows]
    return _ok(out)


@api.route("/sessions/active", methods=["GET"])
def active_sessions_api():
    """Active (unexpired) attendance sessions the student can check into now."""
    user, err = _require_auth(roles=["student"])
    if err:
        return err
    conn = _db()
    if conn is None:
        return _err("Database unavailable", 503)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT l.lecture_id, c.course_id, c.course_code, c.course_name, "
            "u.full_name, l.temp_code, l.expires_at, ws.room, ws.batch "
            "FROM lectures l "
            "JOIN courses c ON c.course_id = l.course_id "
            "JOIN enrollments e ON e.course_id = c.course_id "
            "LEFT JOIN users u ON u.user_id = c.doctor_id "
            "LEFT JOIN weekly_schedule ws ON ws.course_id = c.course_id "
            "WHERE e.student_id = %s AND l.status = 'active' AND l.expires_at > NOW() "
            "ORDER BY l.lecture_id DESC LIMIT 50",
            (user["user_id"],))
        rows = cur.fetchall()
        cur.close()
        # which of these already checked in?
        checked = set()
        cur = conn.cursor()
        cur.execute(
            "SELECT lecture_id FROM attendance WHERE student_id = %s", (user["user_id"],))
        checked = {r[0] for r in cur.fetchall()}
        cur.close()
    finally:
        models.close_connection(conn)
    out = [{
        "lecture_id": r[0], "course_id": r[1], "course_code": r[2],
        "course_name": r[3], "doctor_name": r[4], "code": r[5],
        "expires_at": r[6].strftime("%Y-%m-%d %H:%M:%S") if r[6] else None,
        "room": r[7], "batch": r[8],
        "already_checked_in": r[0] in checked,
    } for r in rows]
    return _ok(out)