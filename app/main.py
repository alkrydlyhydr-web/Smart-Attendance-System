"""
Smart Attendance System - Flask application entry point.
Provides admin dashboard, doctor session creation, and student code entry.
"""

import sys, os, logging
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from apscheduler.schedulers.background import BackgroundScheduler
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import check_password_hash

from app import config
from app import models
from app import security as sec

logging.basicConfig(level=getattr(logging, config.LOG_LEVEL, logging.INFO))
logger = logging.getLogger(__name__)

app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))
app.secret_key = config.FLASK_SECRET_KEY
app.config.update(
    SESSION_COOKIE_NAME=config.SESSION_COOKIE_NAME,
    SESSION_COOKIE_HTTPONLY=config.SESSION_COOKIE_HTTPONLY,
    SESSION_COOKIE_SAMESITE=config.SESSION_COOKIE_SAMESITE,
    SESSION_COOKIE_SECURE=config.SESSION_COOKIE_SECURE,
    PERMANENT_SESSION_LIFETIME=config.PERMANENT_SESSION_LIFETIME,
)

# Mobile API (JWT) - CSRF-exempt by design (token auth, no cookies)
from app.api import api as api_blueprint  # noqa: E402
app.register_blueprint(api_blueprint)
CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}})

# Rate limiting (protects login + API endpoints)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri=config.RATELIMIT_STORAGE_URI,
    enabled=config.RATELIMIT_ENABLED,
)
limiter.limit("10 per minute")(app.view_functions["api.login"])

# Background scheduler for closing expired lectures
scheduler = BackgroundScheduler()
scheduler.start()


@app.before_request
def _csrf_protect():
    # API blueprint uses Bearer tokens -> exempt from CSRF
    if request.blueprint == "api":
        return
    sec.validate_csrf_token()


@app.after_request
def _security_headers(response):
    return sec.apply_security_headers(response)


@app.context_processor
def _inject_csrf():
    return {"csrf_token": sec.generate_csrf_token}


@app.template_filter('hm')
def _fmt_time(value):
    """Format MySQL TIME (datetime.timedelta) or datetime as HH:MM[:SS]."""
    if value is None:
        return '-'
    if hasattr(value, 'strftime'):
        return value.strftime('%H:%M')
    try:
        total = int(value.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}"
    except Exception:
        return str(value)

# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
def get_db():
    try:
        conn = models.get_db_connection_safe()
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        conn = None
    if conn is None:
        flash('Database connection failed', 'error')
        return None
    return conn

def login_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper

def current_user():
    uid = session.get('user_id')
    if uid is None:
        return None
    conn = get_db()
    if conn is None:
        return None
    try:
        return models.get_user_by_id(conn, uid)
    finally:
        models.close_connection(conn)

def _do_login():
    if request.method == 'POST':
        if not sec.check_not_locked():
            flash('Too many failed attempts. Please wait a few minutes and try again.', 'error')
            return render_template('login.html')
        email = request.form.get('email', '')
        password = request.form.get('password', '')
        conn = get_db()
        if conn is None:
            return render_template('login.html')
        user = models.authenticate(conn, email, password)
        models.close_connection(conn)
        if user is None:
            sec.record_failed_login()
            flash('Invalid email or password', 'error')
            return render_template('login.html')
        sec.record_successful_login()
        session.clear()
        session.permanent = True
        session['user_id'] = user[0]
        # rotate CSRF token after privilege change
        session.pop(sec.CSRF_SESSION_KEY, None)
        logger.info("Web login success: user_id=%s role=%s ip=%s", user[0], user[5], request.remote_addr)
        return redirect(url_for('index'))
    return render_template('login.html')

# ------------------------------------------------------------
# Routes
# ------------------------------------------------------------
@app.route('/')
def index():
    user = current_user()
    if user is None:
        return redirect(url_for('login'))
    role = user[5]
    if role == 'admin':
        return redirect(url_for('admin_dashboard'))
    if role == 'doctor':
        return redirect(url_for('doctor_dashboard'))
    if role == 'student':
        return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    return _do_login()

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/health')
def health_check():
    conn = models.get_db_connection_safe()
    db_ok = conn is not None
    if conn is not None:
        models.close_connection(conn)
    status = 200 if db_ok else 503
    return jsonify({
        'status': 'ok' if db_ok else 'degraded',
        'database': 'connected' if db_ok else 'unavailable',
        'scheduler': 'running' if scheduler.running else 'stopped',
    }), status

# ------------------------------------------------------------
# Admin routes
# ------------------------------------------------------------
def _require_role(expected_role):
    user = current_user()
    if user is None or user[5] != expected_role:
        flash('Unauthorized access', 'error')
        return False
    return True

@app.route('/admin/dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if not _require_role('admin'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'add_user':
                models.add_user(conn,
                    int(request.form.get('university_id')),
                    request.form.get('full_name'),
                    request.form.get('email'),
                    request.form.get('password'),
                    request.form.get('role', 'student'))
                flash('تمت إضافة المستخدم بنجاح', 'success')
            elif action == 'add_course':
                models.add_course(conn,
                    request.form.get('course_code'),
                    request.form.get('course_name'),
                    int(request.form.get('doctor_id')),
                    float(request.form.get('max_absence_rate', 25.0)))
                flash('تمت إضافة المادة بنجاح', 'success')
            elif action == 'enroll':
                ok = models.enroll_student(conn,
                    int(request.form.get('student_id')),
                    int(request.form.get('course_id')),
                    request.form.get('semester'))
                if ok:
                    flash('تم ربط الطالب بالمادة بنجاح', 'success')
                else:
                    flash('الطالب مسجل مسبقاً في هذه المادة', 'error')
            elif action == 'add_schedule':
                course_id = int(request.form.get('course_id'))
                day_of_week = int(request.form.get('day_of_week'))
                start_time = request.form.get('start_time')
                end_time = request.form.get('end_time')
                room = request.form.get('room') or None
                batch = request.form.get('batch', 'A') or 'A'
                conflict = models.check_room_doctor_conflict(
                    conn, course_id, day_of_week, start_time, end_time, room, batch)
                if conflict:
                    flash(f'⚠️ تعارض في الجدولة: {conflict}', 'error')
                else:
                    ok = models.add_weekly_slot(conn, course_id, day_of_week, start_time, end_time, room, batch)
                    if ok:
                        flash('تمت إضافة الموعد للجدول الأسبوعي بنجاح', 'success')
                    else:
                        flash('حدث خطأ: ربما الموعد مضاف مسبقاً', 'error')
        cursor = conn.cursor()
        cursor.execute("SELECT user_id, full_name, email, role FROM users")
        users = cursor.fetchall()
        cursor.execute("SELECT * FROM courses")
        courses = cursor.fetchall()
        try:
            schedule_rows = models.get_weekly_schedule_all(conn)
        except Exception:
            schedule_rows = []
        cursor.close()
        return render_template('admin_dashboard.html', users=users, courses=courses, schedule_rows=schedule_rows)
    finally:
        models.close_connection(conn)

@app.route('/admin/users')
def admin_users():
    if not _require_role('admin'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "DB error", 500
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id, full_name, email, role FROM users")
        rows = cursor.fetchall()
        cursor.close()
        return render_template('admin_users.html', users=rows)
    finally:
        models.close_connection(conn)

# ------------------------------------------------------------
# Doctor routes
# ------------------------------------------------------------
@app.route('/doctor/dashboard', methods=['GET', 'POST'])
def doctor_dashboard():
    if not _require_role('doctor'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'start_session':
                course_id = int(request.form.get('course_id'))
                duration = int(request.form.get('duration', 10))
                result = models.start_attendance_session(conn, course_id, duration)
                flash(f"تم بدء الجلسة! الكود: {result['code']} (صالح لمدة {duration} دقيقة)", 'success')
            elif action == 'close_session':
                lecture_id = int(request.form.get('lecture_id'))
                cursor_tmp = conn.cursor()
                cursor_tmp.execute("SELECT course_id, temp_code, status FROM lectures WHERE lecture_id = %s", (lecture_id,))
                lec = cursor_tmp.fetchone()
                if lec and lec[2] == 'active':
                    cid = lec[0]
                    # mark absentees first, then close, then notify thresholds
                    cursor_tmp.execute("SELECT student_id FROM enrollments WHERE course_id = %s", (cid,))
                    enrolled = [row[0] for row in cursor_tmp.fetchall()]
                    cursor_tmp.close()
                    for sid in enrolled:
                        if not models.has_attendance(conn, lecture_id, sid):
                            models.record_attendance(conn, lecture_id, sid, 'absent')
                    cursor_tmp = conn.cursor()
                    cursor_tmp.execute("UPDATE lectures SET status='closed' WHERE lecture_id=%s", (lecture_id,))
                    conn.commit()
                    cursor_tmp.close()
                    for sid in enrolled:
                        models.notify_absence_thresholds(conn, sid, cid)
                    flash('تم إغلاق الجلسة واعتماد الغياب وفحص نسب الغياب (20% / 25%)', 'success')
                else:
                    cursor_tmp.close()
                    flash('الجلسة غير موجودة أو مغلقة مسبقاً', 'error')
            elif action == 'regenerate_code':
                lecture_id = int(request.form.get('lecture_id'))
                new_code = models.generate_temp_code()
                cursor_tmp = conn.cursor()
                cursor_tmp.execute(
                    "UPDATE lectures SET temp_code=%s, expires_at = DATE_ADD(NOW(), INTERVAL 10 MINUTE) WHERE lecture_id=%s",
                    (new_code, lecture_id))
                conn.commit()
                cursor_tmp.close()
                flash(f'تم تجديد الكود: {new_code}', 'success')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM courses WHERE doctor_id = %s", (session['user_id'],))
        courses = cursor.fetchall()
        cursor.execute(
            "SELECT l.lecture_id, l.course_id, l.temp_code, l.expires_at, l.status, l.lecture_date "
            "FROM lectures l JOIN courses c ON l.course_id = c.course_id "
            "WHERE c.doctor_id = %s ORDER BY l.lecture_id DESC LIMIT 20",
            (session['user_id'],))
        sessions = cursor.fetchall()
        # weekly schedule for this doctor
        try:
            cursor.execute(
                "SELECT ws.day_of_week, ws.start_time, ws.end_time, ws.room, ws.batch, c.course_code, c.course_name, c.course_id "
                "FROM weekly_schedule ws JOIN courses c ON ws.course_id = c.course_id "
                "WHERE c.doctor_id = %s ORDER BY ws.day_of_week, ws.start_time", (session['user_id'],))
            weekly = cursor.fetchall()
        except Exception:
            weekly = []
        cursor.close()
        # Real QR codes for active sessions (QR encodes only the 6-digit code).
        sessions = [
            (s[0], s[1], s[2], s[3], s[4], s[5],
             models.generate_qr_code(s[2]) if s[4] == 'active' else '')
            for s in sessions
        ]
        return render_template('doctor_dashboard.html', courses=courses, sessions=sessions, weekly=weekly)
    finally:
        models.close_connection(conn)

@app.route('/doctor/lecture/<int:lecture_id>', methods=['GET', 'POST'])
def doctor_lecture_view(lecture_id):
    if not _require_role('doctor'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        # ownership check (prevents viewing others' lectures)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT l.course_id, c.course_code, c.course_name, l.status, l.temp_code, l.expires_at "
            "FROM lectures l JOIN courses c ON c.course_id = l.course_id "
            "WHERE l.lecture_id = %s AND c.doctor_id = %s",
            (lecture_id, session['user_id']))
        lec = cursor.fetchone()
        cursor.close()
        if lec is None:
            flash('هذه المحاضرة غير موجودة أو لا تخصك', 'error')
            return redirect(url_for('doctor_dashboard'))
        if request.method == 'POST':
            sid = int(request.form.get('student_id', 0) or 0)
            status = request.form.get('status', 'present')
            if status not in ('present', 'absent', 'late', 'excused') or sid <= 0:
                flash('حالة غير صالحة', 'error')
            else:
                if models.has_attendance(conn, lecture_id, sid):
                    models.update_attendance_status(conn, lecture_id, sid, status)
                else:
                    models.record_attendance(conn, lecture_id, sid, status)
                # re-evaluate absence thresholds after manual change
                models.notify_absence_thresholds(conn, sid, lec[0])
                flash('تم تحديث حالة الحضور', 'success')
        cursor = conn.cursor()
        # ALL enrolled students (present/absent marked), not only checked-in ones
        # users: user_id, university_id, full_name, email, password_hash, role, created_at
        cursor.execute(
            "SELECT u.user_id, u.full_name, u.email, a.status, a.recorded_at "
            "FROM enrollments e JOIN users u ON u.user_id = e.student_id "
            "LEFT JOIN attendance a ON a.lecture_id = %s AND a.student_id = e.student_id "
            "WHERE e.course_id = %s ORDER BY u.full_name",
            (lecture_id, lec[0]))
        records = cursor.fetchall()
        cursor.close()
        return render_template('doctor_lecture.html', records=records, lecture_id=lecture_id, lecture=lec)
    finally:
        models.close_connection(conn)


# ------------------------------------------------------------
# Student weekly schedule + auto-detect active session
# ------------------------------------------------------------
@app.route('/student/weekly', methods=['GET'])
def student_weekly():
    if not _require_role('student'):
        return redirect(url_for('login'))
    sid = session['user_id']
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        # doctor name (instead of id), enrolled courses only
        cursor = conn.cursor()
        cursor.execute(
            "SELECT c.course_code, c.course_name, u.full_name, "
            "ws.day_of_week, ws.start_time, ws.end_time, ws.room, ws.batch "
            "FROM weekly_schedule ws "
            "JOIN courses c ON ws.course_id = c.course_id "
            "JOIN enrollments e ON e.course_id = c.course_id "
            "LEFT JOIN users u ON u.user_id = c.doctor_id "
            "WHERE e.student_id = %s ORDER BY ws.day_of_week, ws.start_time",
            (sid,))
        weekly = cursor.fetchall()
        cursor.close()
        # Active sessions today (for the "register now" banner)
        today_weekday = datetime.now().weekday()
        mapping = {6: 0, 0: 1, 1: 2, 2: 3, 3: 4}
        db_weekday = mapping.get(today_weekday)
        active_sessions = []
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT l.lecture_id, c.course_code, c.course_name, l.temp_code, "
                "l.expires_at, l.status "
                "FROM lectures l "
                "JOIN courses c ON l.course_id = c.course_id "
                "JOIN enrollments e ON e.course_id = c.course_id AND e.student_id = %s "
                "WHERE l.status = 'active' AND l.expires_at > NOW() "
                "ORDER BY l.lecture_id DESC LIMIT 20", (sid,))
            active_sessions = cursor.fetchall()
            cursor.close()
        except Exception:
            active_sessions = []
        return render_template('student_weekly.html', weekly=weekly,
                               active_sessions=active_sessions,
                               today_label=datetime.now().strftime('%A'))
    finally:
        models.close_connection(conn)

# ------------------------------------------------------------
# Student routes
# ------------------------------------------------------------
@app.route('/student/dashboard', methods=['GET', 'POST'])
def student_dashboard():
    if not _require_role('student'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        me = session['user_id']
        if request.method == 'POST':
            code = request.form.get('code', '').strip()
            if not code.isdigit() or len(code) != 6:
                flash('كود الجلسة يجب أن يكون 6 أرقام', 'error')
            else:
                try:
                    lecture = models.get_lecture_by_code(conn, code)
                    # lecture tuple (get_lecture_by_code): lecture_id, course_id,
                    # temp_code, created_at, expires_at, status, lecture_date
                    lecture_id, course_id, _, _, expires_at, status, _ = lecture
                    if status != 'active':
                        flash('هذه الجلسة لم تعد مفتوحة', 'error')
                    elif datetime.now() > expires_at:
                        flash('انتهت صلاحية الكود', 'error')
                    elif not models.is_enrolled(conn, me, course_id):
                        flash('أنت غير مسجّل في هذه المادة', 'error')
                    elif models.has_attendance(conn, lecture_id, me):
                        flash('لقد سجّلت حضورك في هذه الجلسة مسبقاً', 'error')
                    else:
                        models.record_attendance(conn, lecture_id, me, 'present')
                        flash('تم تسجيل حضورك بنجاح ✅', 'success')
                except ValueError as e:
                    flash(str(e), 'error')
        # enrolled courses (course_id, code, name, doctor_id, max_rate)
        student_courses = models.get_student_courses(conn, me)
        course_ids = [c[0] for c in student_courses]
        notifs = models.get_notifications(conn, me)

        # Auto-detect ACTIVE sessions for today's weekday, FROM STUDENT'S OWN COURSES only.
        # Python weekday(): Mon=0..Sun=6 -> DB day_of_week: Sun=0, Mon=1, Tue=2, Wed=3, Thu=4
        today_weekday = datetime.now().weekday()
        mapping = {6: 0, 0: 1, 1: 2, 2: 3, 3: 4}
        db_weekday = mapping.get(today_weekday)  # Fri/Sat -> None (no classes)
        active_sessions = []
        weekly = []
        absence_rows = []
        if course_ids:
            ph = ",".join(["%s"] * len(course_ids))
            try:
                cursor = conn.cursor()
                cursor.execute(
                    f"SELECT l.lecture_id, c.course_code, c.course_name, l.temp_code, "
                    f"l.expires_at, l.status, ws.start_time, ws.end_time, ws.room, "
                    f"u.full_name, a.attendance_id "
                    f"FROM lectures l "
                    f"JOIN courses c ON l.course_id = c.course_id "
                    f"JOIN enrollments e ON e.course_id = c.course_id AND e.student_id = %s "
                    f"LEFT JOIN weekly_schedule ws ON ws.course_id = c.course_id AND ws.day_of_week = %s "
                    f"LEFT JOIN users u ON u.user_id = c.doctor_id "
                    f"LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = %s "
                    f"WHERE l.status = 'active' AND l.expires_at > NOW() "
                    f"AND l.course_id IN ({ph}) "
                    f"ORDER BY l.lecture_id DESC LIMIT 20",
                    [me, db_weekday if db_weekday is not None else -1, me] + course_ids)
                active_sessions = cursor.fetchall()
                cursor.close()
            except Exception as e:
                logger.warning("active sessions query failed: %s", e)
                active_sessions = []
            # Weekly schedule for enrolled courses
            try:
                cursor = conn.cursor()
                cursor.execute(
                    f"SELECT c.course_code, c.course_name, u.full_name, "
                    f"ws.day_of_week, ws.start_time, ws.end_time, ws.room, ws.batch, c.course_id "
                    f"FROM weekly_schedule ws "
                    f"JOIN courses c ON ws.course_id = c.course_id "
                    f"LEFT JOIN users u ON u.user_id = c.doctor_id "
                    f"WHERE ws.course_id IN ({ph}) "
                    f"ORDER BY ws.day_of_week, ws.start_time", course_ids)
                weekly = cursor.fetchall()
                cursor.close()
            except Exception as e:
                logger.warning("weekly schedule query failed: %s", e)
                weekly = []
        # Absence rate per course (for progress bars + status chips)
        try:
            stats = models.get_absence_stats_by_course(conn, me)
            for s in stats:
                rate = float(s.get('absence_rate', 0) or 0)
                if rate >= float(s.get('max_absence_rate', 25)):
                    s['status_label'] = 'تجاوز حد الحرمان'
                    s['status_class'] = 'badge-absent'
                elif rate >= 20:
                    s['status_label'] = 'إنذار مبكر'
                    s['status_class'] = 'badge-late'
                else:
                    s['status_label'] = 'منتظم'
                    s['status_class'] = 'badge-present'
            absence_rows = stats
        except Exception as e:
            logger.warning("absence stats failed: %s", e)

        return render_template('student_dashboard.html',
                               courses=student_courses, notifications=notifs,
                               active_sessions=active_sessions, today_label=datetime.now().strftime('%A'),
                               weekly=weekly, absence_rows=absence_rows)
    finally:
        models.close_connection(conn)

@app.route('/student/notifications')
def student_notifications():
    if not _require_role('student'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "DB error", 500
    try:
        notifs = models.get_notifications(conn, session['user_id'])
        return render_template('student_notifications.html', notifications=notifs)
    finally:
        models.close_connection(conn)

# ------------------------------------------------------------
# Background job for scheduler
# ------------------------------------------------------------
def run_close_expired_lectures():
    """Wrapper for scheduler to call with a fresh DB connection."""
    conn = models.get_db_connection_safe()
    if conn is None:
        logger.warning("Scheduler: could not connect to DB")
        return
    try:
        models.close_expired_lectures_job(conn)
    except Exception as e:
        logger.error(f"Scheduler error: {e}")
    finally:
        models.close_connection(conn)

# Register the background job
scheduler.add_job(run_close_expired_lectures, 'interval', minutes=2, id='close_expired_lectures', replace_existing=True)

# ------------------------------------------------------------
# Error handlers
# ------------------------------------------------------------
@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500


if __name__ == '__main__':
    if config.FLASK_DEBUG:
        app.run(host=config.HOST, port=config.PORT, debug=True, use_reloader=False)
    else:
        from waitress import serve
        logger.info("Starting production server (Waitress) on %s:%s", config.HOST, config.PORT)
        serve(app, host=config.HOST, port=config.PORT, threads=8)