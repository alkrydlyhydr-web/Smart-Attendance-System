"""Full end-to-end smoke test (reads CSRF from <meta> like the browser JS does)."""
import re
import requests

BASE = "http://127.0.0.1:5000"
results = []

def token_from(html):
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)
    if m:
        return m.group(1)
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    return m.group(1) if m else ""

def login(email, pw):
    s = requests.Session()
    r = s.get(f"{BASE}/login", timeout=15)
    tok = token_from(r.text)
    r2 = s.post(f"{BASE}/login", data={"email": email, "password": pw, "csrf_token": tok}, timeout=15)
    return s, r2

def check(name, cond, extra=""):
    results.append((name, bool(cond)))
    print(("PASS" if cond else "FAIL"), name, extra)

# 1) Admin
sa, ra = login("admin@university.edu", "admin123")
check("admin dashboard 200", ra.status_code == 200, ra.url)
check("admin has add_schedule form", "add_schedule" in ra.text)
check("admin schedule table CS101/Hall A1", "CS101" in ra.text and "Hall A1" in ra.text)
tok = token_from(ra.text)
r = sa.post(f"{BASE}/admin/dashboard", data={
    "action": "add_schedule", "course_id": "1", "day_of_week": "3",
    "start_time": "13:00", "end_time": "14:00", "room": "Hall B2", "batch": "B",
    "csrf_token": tok}, timeout=15)
check("admin add non-conflicting slot", "تمت إضافة الموعد" in r.text)
r = sa.get(f"{BASE}/admin/dashboard", timeout=15)
tok = token_from(r.text)
r = sa.post(f"{BASE}/admin/dashboard", data={
    "action": "add_schedule", "course_id": "1", "day_of_week": "0",
    "start_time": "10:30", "end_time": "11:30", "room": "Hall A1", "batch": "A",
    "csrf_token": tok}, timeout=15)
check("admin conflicting slot rejected (room)", "تعارض" in r.text and "Hall A1" in r.text)

# 2) Doctor starts session
sd, rd = login("doctor@university.edu", "doctor123")
check("doctor dashboard 200", rd.status_code == 200, rd.url)
check("doctor weekly table", "جدولي الأسبوعي" in rd.text and "CS101" in rd.text)
tok = token_from(rd.text)
r = sd.post(f"{BASE}/doctor/dashboard", data={
    "action": "start_session", "course_id": "1", "duration": "10", "csrf_token": tok}, timeout=15)
check("doctor start_session flash", "تم بدء الجلسة" in r.text)
check("doctor QR image present", "data:image/png;base64" in r.text)
check("doctor countdown present", "countdown" in r.text and "data-expires" in r.text)
m = re.search(r"تم بدء الجلسة! الكود: (\d{6})", r.text)
code = m.group(1) if m else ""
check("captured 6-digit code", bool(code), code)
lm = re.search(r"/doctor/lecture/(\d+)", r.text)
lecture_id = lm.group(1) if lm else ""

# 3) Student sees + checks in
ss, rs = login("student@university.edu", "student123")
check("student dashboard 200", rs.status_code == 200, rs.url)
check("student absence section", "نسب الغياب" in rs.text)
check("student weekly table CS101", "CS101" in rs.text)
check("student sees active code", code and code in rs.text)
tok = token_from(rs.text)
r = ss.post(f"{BASE}/student/dashboard", data={"code": code, "csrf_token": tok}, timeout=15)
check("student check-in success", "تم تسجيل حضورك" in r.text)
r = ss.get(f"{BASE}/student/dashboard", timeout=15)
tok = token_from(r.text)
r = ss.post(f"{BASE}/student/dashboard", data={"code": code, "csrf_token": tok}, timeout=15)
check("student duplicate rejected", "مسبقاً" in r.text)

# 4) Doctor lecture roster shows present
if lecture_id:
    r = sd.get(f"{BASE}/doctor/lecture/{lecture_id}", timeout=15)
    check("doctor lecture page 200", r.status_code == 200)
    check("doctor lecture shows present", "present" in r.text)

# 5) Doctor starts a SECOND session and closes it without student -> absent 50% -> alerts
r = sd.get(f"{BASE}/doctor/dashboard", timeout=15)
tok = token_from(r.text)
r = sd.post(f"{BASE}/doctor/dashboard", data={
    "action": "start_session", "course_id": "1", "duration": "10", "csrf_token": tok}, timeout=15)
lm = re.search(r"/doctor/lecture/(\d+)", r.text)
lid2 = lm.group(1) if lm else ""
r = sd.get(f"{BASE}/doctor/dashboard", timeout=15)
tok = token_from(r.text)
r = sd.post(f"{BASE}/doctor/dashboard", data={
    "action": "close_session", "lecture_id": lid2, "csrf_token": tok}, timeout=15)
check("doctor close_session", "تم إغلاق الجلسة" in r.text)

r = ss.get(f"{BASE}/student/dashboard", timeout=15)
check("student absence 50% + deprivation label", "50.0%" in r.text and "تجاوز حد الحرمان" in r.text)
r = ss.get(f"{BASE}/student/notifications", timeout=15)
check("student deprivation notification", "حرمان" in r.text and "CS101" in r.text)

print("\nRESULTS:", sum(1 for _, v in results if v), "/", len(results))
for n, v in results:
    print(("PASS " if v else "FAIL ") + n)
print("ALL OK" if all(v for _, v in results) else "SOME FAILED")
