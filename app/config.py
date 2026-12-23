"""Production configuration for Smart Attendance System.

All secrets come from environment variables (or a local .env file).
Never commit a real .env file to version control.
"""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


def _get_bool(name, default=False):
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _get_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# --- Flask -----------------------------------------------------------------
FLASK_APP_NAME = "Smart Attendance System"
# In production you MUST set FLASK_SECRET_KEY in the environment.
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
FLASK_DEBUG = _get_bool("FLASK_DEBUG", False)
HOST = os.environ.get("APP_HOST", "0.0.0.0")
PORT = _get_int("APP_PORT", _get_int("PORT", 5000))  # PORT fallback: PaaS (Render/Railway) injects $PORT

# --- Database (MySQL / MariaDB) --------------------------------------------
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = _get_int("DB_PORT", 3306)
DB_NAME = os.environ.get("DB_NAME", "smart_attendance_db")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")

# --- Sessions / cookies ------------------------------------------------------
SESSION_COOKIE_NAME = "session_attendance"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = _get_bool("COOKIE_SECURE", False)
PERMANENT_SESSION_LIFETIME = _get_int("SESSION_MAX_AGE", 28800)  # 8h default

# --- JWT (mobile API) --------------------------------------------------------
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or FLASK_SECRET_KEY
JWT_ACCESS_EXPIRE_MINUTES = _get_int("JWT_ACCESS_EXPIRE_MINUTES", 120)
JWT_REFRESH_EXPIRE_DAYS = _get_int("JWT_REFRESH_EXPIRE_DAYS", 30)

# --- Rate limiting -----------------------------------------------------------
RATELIMIT_ENABLED = _get_bool("RATELIMIT_ENABLED", True)
RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")

# --- CORS (mobile app origins) ----------------------------------------------
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()]

# --- APScheduler -------------------------------------------------------------
SCHEDULER_API_ENABLED = False
# The job is registered in app/main.py; kept here for documentation purposes.
CLOSE_LECTURES_INTERVAL_MINUTES = _get_int("CLOSE_LECTURES_INTERVAL_MINUTES", 2)

# --- Notifications / absence -------------------------------------------------
ABSENCE_ALERT_THRESHOLD = float(os.environ.get("ABSENCE_ALERT_THRESHOLD", "25"))
ABSENCE_WARNING_THRESHOLD = float(os.environ.get("ABSENCE_WARNING_THRESHOLD", "15"))

# --- Anti-tamper (جامعة الحكمت spec) -----------------------------------------
# GPS geo-fencing: set GEO_ENABLED=true + campus center + radius (meters)
GEO_ENABLED = _get_bool("GEO_ENABLED", False)
GEO_LAT = os.environ.get("GEO_LAT", "")
GEO_LNG = os.environ.get("GEO_LNG", "")
GEO_RADIUS_M = float(os.environ.get("GEO_RADIUS_M", "500"))

# Device lock: prevent >1 student checking in from the same device/lecture
DEVICE_LOCK_ENABLED = _get_bool("DEVICE_LOCK_ENABLED", False)

# Dynamic QR: rotating time-window token, refreshed every QR_WINDOW_SECONDS
QR_WINDOW_SECONDS = _get_int("QR_WINDOW_SECONDS", 12)
QR_SECRET_KEY = os.environ.get("QR_SECRET_KEY") or JWT_SECRET_KEY

# --- Reporting / archiving ---------------------------------------------------
REPORTS_DIR = os.environ.get("REPORTS_DIR", os.path.join(BASE_DIR, "reports"))
BACKUP_DIR = os.environ.get("BACKUP_DIR", os.path.join(BASE_DIR, "backups"))

# --- Logging -----------------------------------------------------------------
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
LOG_FILE = os.environ.get("LOG_FILE", "")
