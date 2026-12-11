# Smart Attendance System

Production-ready attendance system for universities: a Flask/MySQL web
application for administrators, doctors and students, plus a native
Flutter mobile app (Android/iOS) for doctors and students.

Doctors generate a short-lived **6-digit session code** for each lecture;
students check in with that code from the web or the mobile app. Expired
sessions are closed automatically by a background scheduler, absentees are
recorded, absence rates are calculated, and students are notified when
their absence reaches the configured threshold (default 25%).

---

## Features

| Area | Details |
|---|---|
| Roles | Administrator, Doctor, Student (role-based dashboards) |
| Attendance | 6-digit expiring codes, duplicate-prevention (DB `UNIQUE` + app check), enrollment validation |
| Automation | APScheduler closes expired lectures every 2 min, marks absentees, computes absence %, sends threshold notifications |
| Web security | Session CSRF tokens, secure cookie flags, CSP + security headers, login throttling (5 fails -> 300 s lock), Flask-Limiter rate limiting |
| Mobile API | REST `/api/v1` with JWT access (120 min) + refresh (30 days) tokens, CORS, auto-refresh in the app |
| Production server | Waitress (multi-threaded) when `FLASK_DEBUG=0`; `/health` probes for web + API |
| Mobile app | Flutter (Material 3): login, student check-in / notifications / absence stats, doctor session creation, admin read-only overview |

## Project structure

```
Smart Attendance System/
|-- app/
|   |-- __init__.py        # package marker
|   |-- config.py          # env-based settings (secrets, DB, JWT, limits)
|   |-- models.py          # data layer (users, courses, lectures, attendance...)
|   |-- security.py        # CSRF, security headers, JWT, login throttling
|   |-- api.py             # mobile REST API blueprint (/api/v1)
|   `-- main.py            # web app entry point + scheduler + Waitress
|-- database/
|   `-- schema.sql         # DB creation, tables, FKs, seed data
|-- templates/             # RTL web UI (admin / doctor / student + errors)
|-- static/                # style.css
|-- mobile_app/            # Flutter app (see "Mobile app" below)
|-- .env.example           # copy to .env and fill real secrets
|-- requirements.txt
`-- venv/                  # Python virtual environment (local only)
```

## Backend setup

### 1. Python environment

```powershell
cd "c:\Users\PC\Desktop\Smart Attendance System"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Database

1. Start MySQL 8 / MariaDB (port 3306).
2. Create the schema and seed data:

```powershell
cmd /c "mysql -u root -p < database\schema.sql"
```

This creates database `smart_attendance_db` (`utf8mb4`) with tables
`users`, `courses`, `enrollments`, `lectures`, `attendance`,
`notifications`, foreign keys, `UNIQUE(student_id, lecture_id)`, and seed
accounts:

| Role | Email | Password |
|---|---|---|
| Administrator | admin@university.edu | admin123 |
| Doctor | doctor@university.edu | doctor123 |
| Student | student@university.edu | student123 |

> **Warning:** change all seed passwords and secrets before any real use.

### 3. Configuration (`.env`)

```powershell
Copy-Item .env.example .env
```

Set strong values for `FLASK_SECRET_KEY` and `JWT_SECRET_KEY`, your DB
credentials (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`),
and optionally `ABSENCE_ALERT_THRESHOLD`, `CORS_ORIGINS`, `FLASK_DEBUG`,
`HOST`, `PORT`. See `.env.example` for the full list.

### 4. Run

Development (auto-reload off, Flask dev server):

```powershell
$env:FLASK_DEBUG='1'
venv\Scripts\python.exe app\main.py
```

Production (Waitress, 8 threads):

```powershell
$env:FLASK_DEBUG='0'
venv\Scripts\python.exe app\main.py
```

Open **http://127.0.0.1:5000/login**. Health probes:
`GET /health` and `GET /api/v1/health`.

### Production deployment notes

- Put the app behind HTTPS (reverse proxy / load balancer with TLS)
  and set `SESSION_COOKIE_SECURE=true`.
- Generate unique `FLASK_SECRET_KEY` / `JWT_SECRET_KEY` (>= 32 chars).
- Run MySQL with a dedicated least-privilege user; back up the database.
- Keep `RATELIMIT_ENABLED=true`; scale with `RATELIMIT_STORAGE_URI`
  (e.g. Redis) when running multiple instances — the scheduler must run
  on **one** instance only (or be disabled on the others).
- Health-check `/health` from your orchestrator/monitor.

## Web usage

- **Administrator**: create users (doctors/students), create courses,
  enroll students in courses.
- **Doctor**: pick a course, start a session (duration 5-30 min), share
  the generated 6-digit code, review sessions and per-lecture attendance.
- **Student**: enter the 6-digit code to check in; view attendance
  history, notifications, and absence rate per course.

## Mobile REST API (`/api/v1`)

All responses: `{"ok": true, "data": ...}` or
`{"ok": false, "error": "..."}`. Auth: `Authorization: Bearer <token>`.

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/auth/login` | - | Login -> access + refresh tokens |
| POST | `/auth/refresh` | refresh token | New access token |
| GET | `/me` | any | Current profile |
| GET | `/courses` | any | Courses visible to the user (by role) |
| POST | `/lectures` | doctor | Start session -> `{lecture_id, code}` (201) |
| GET | `/lectures` | doctor/admin | Recent lectures |
| POST | `/attendance/check-in` | student | Submit 6-digit code (409 if duplicate) |
| GET | `/attendance/recent` | student | Recent attendance records |
| GET | `/notifications` | student | Notifications |
| POST | `/notifications/<id>/read` | student | Mark notification read |
| GET | `/stats/absence` | student | Absence stats per course |
| GET | `/health` | - | Liveness probe |

## Mobile app (Flutter)

Location: `mobile_app/` - package `smart_attendance`.

Screens:

- **Login** (email/password, show/hide password, server-connection test)
- **Student**: check-in with 6-digit code, recent attendance,
  notifications (tap to mark read), absence stats with progress bars
  and at-risk warnings
- **Doctor**: start a session (course dropdown + duration chips),
  big-code display card, recent sessions list
- **Admin**: read-only overview (all courses + recent lectures)
- Profile sheet with sign-out; tokens stored in `SharedPreferences`
  with automatic refresh-and-retry on 401.

### Run / build

```powershell
cd mobile_app
flutter pub get
# Android emulator (default base URL http://10.0.2.2:5000/api/v1):
flutter run
# Physical device or production server:
flutter run --dart-define=API_BASE_URL=http://192.168.1.50:5000/api/v1
flutter build apk --debug
flutter build apk --release --dart-define=API_BASE_URL=https://attendance.university.edu/api/v1
```

Notes:

- The API base URL is compile-time configurable via
  `--dart-define=API_BASE_URL=...` (see `lib/config.dart`).
- `android:usesCleartextTraffic` is enabled for local development;
  use HTTPS in production builds and remove cleartext if possible.
- Release signing: configure your keystore in
  `android/app/build.gradle.kts` (`signingConfigs`) before publishing;
  the template currently signs release builds with the debug key.
- The Android build pins `ndkVersion = "28.2.13676358"` to match the
  Flutter SDK expectation.

## Security summary

- Passwords: Werkzeug `scrypt` hashes.
- Web: per-session CSRF tokens (auto-injected into POST forms),
  rotated after login; `HttpOnly` + `SameSite` + optional `Secure`
  cookies; CSP and hardening headers on every response.
- API: short-lived JWT access tokens, refresh rotation endpoint,
  role guards on every endpoint, rate limiting, login lockout.
- Duplicate attendance is impossible: DB unique constraint +
  pre-check + `INSERT IGNORE` semantics.

## Troubleshooting

- **400 on web POST**: the CSRF token must be present - reload the page
  so the form injector runs, or disable CSRF only for local debugging.
- **429 / login locked**: too many failed attempts - wait 5 minutes
  (or restart the server in development).
- **Mobile app cannot reach server**: from an emulator use
  `10.0.2.2`; from a physical phone use your PC LAN IP via
  `--dart-define=API_BASE_URL=...`; verify with the in-app
  "Test server connection" button and `GET /api/v1/health`.
- **NDK download stalls**: install the NDK with Android Studio's SDK
  Manager on a network that can reach Google's repository, or copy a
  healthy NDK into `C:\Sdk\ndk\28.2.13676358`.
