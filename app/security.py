"""Security helpers: CSRF protection, secure headers, JWT tokens.

Kept framework-light so it can be unit-tested without a full app context.
"""
import secrets
import time
from datetime import datetime, timedelta, timezone

import jwt
from flask import abort, g, request, session

from app import config

CSRF_SESSION_KEY = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"
CSRF_FORM_FIELD = "csrf_token"


# ---------------------------------------------------------------------------
# CSRF (web forms)
# ---------------------------------------------------------------------------

def generate_csrf_token():
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token():
    """Validate the CSRF token on state-changing web requests."""
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return True
    expected = session.get(CSRF_SESSION_KEY, "")
    provided = (
        request.headers.get(CSRF_HEADER, "")
        or request.form.get(CSRF_FORM_FIELD, "")
    )
    if not expected or not provided:
        abort(400, "Missing CSRF token")
    if not secrets.compare_digest(expected, provided):
        abort(400, "Invalid CSRF token")
    return True


def csrf_exempt():
    """Mark the current view as CSRF-exempt (e.g. token-based API routes)."""
    g._csrf_exempt = True
    return True


def csrf_is_exempt():
    return getattr(g, "_csrf_exempt", False)


# ---------------------------------------------------------------------------
# Secure response headers
# ---------------------------------------------------------------------------

def apply_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault(
        "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
    )
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; object-src 'none'; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'self'",
    )
    if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


# ---------------------------------------------------------------------------
# JWT tokens (mobile API)
# ---------------------------------------------------------------------------

def _now():
    return datetime.now(timezone.utc)


def create_access_token(user_id, role):
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": _now(),
        "exp": _now() + timedelta(minutes=config.JWT_ACCESS_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET_KEY, algorithm="HS256")


def create_refresh_token(user_id, role):
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "refresh",
        "iat": _now(),
        "exp": _now() + timedelta(days=config.JWT_REFRESH_EXPIRE_DAYS),
    }
    return jwt.encode(payload, config.JWT_SECRET_KEY, algorithm="HS256")


def decode_token(token, expected_type="access"):
    """Return claims dict or raise jwt exceptions."""
    claims = jwt.decode(token, config.JWT_SECRET_KEY, algorithms=["HS256"])
    if claims.get("type") != expected_type:
        raise jwt.InvalidTokenError("Wrong token type")
    return claims


def extract_bearer_token():
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


# ---------------------------------------------------------------------------
# Simple in-memory login throttling (per IP + email)
# ---------------------------------------------------------------------------

_login_attempts = {}  # key -> (fail_count, lock_until_epoch)
MAX_FAILURES = 5
LOCK_SECONDS = 300  # 5 minutes


def _throttle_key():
    email = (request.form.get("email") or request.json.get("email", "") if request.is_json else request.form.get("email", ""))
    ip = request.access_route[0] if request.access_route else request.remote_addr or "unknown"
    return f"{ip}:{str(email).lower()}"


def check_not_locked():
    rec = _login_attempts.get(_throttle_key())
    if rec and rec[1] > time.time():
        return False
    return True


def record_failed_login():
    key = _throttle_key()
    count, _ = _login_attempts.get(key, (0, 0))
    count += 1
    lock_until = time.time() + LOCK_SECONDS if count >= MAX_FAILURES else 0
    _login_attempts[key] = (count, lock_until)


def record_successful_login():
    _login_attempts.pop(_throttle_key(), None)
