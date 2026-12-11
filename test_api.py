"""Smoke test for the mobile REST API (/api/v1)."""
import requests

BASE = "http://127.0.0.1:5000/api/v1"
results = []

def check(name, cond, extra=""):
    results.append((name, bool(cond)))
    print(("PASS" if cond else "FAIL"), name, extra)

r = requests.get(f"{BASE}/health", timeout=15)
check("api health", r.status_code == 200, r.text[:120])

r = requests.post(f"{BASE}/auth/login", json={"email": "student@university.edu", "password": "student123"}, timeout=15)
data = r.json()
tok = (data.get("data") or {}).get("access_token", "")
check("student jwt login", r.status_code == 200 and bool(tok))
H = {"Authorization": f"Bearer {tok}"}

r = requests.get(f"{BASE}/weekly-schedule", headers=H, timeout=15)
j = r.json()
rows = j.get("data") or []
check("weekly-schedule has CS101 slots", any(x.get("course_code") == "CS101" for x in rows), f"n={len(rows)}")
check("weekly time format HH:MM:SS", bool(rows) and rows[0].get("start_time", "").count(":") == 2, str(rows[0]) if rows else "")

r = requests.get(f"{BASE}/sessions/active", headers=H, timeout=15)
j = r.json()
rows = j.get("data") or []
check("sessions/active returns list", r.status_code == 200, f"n={len(rows)}")
if rows:
    check("active session has code+expiry", bool(rows[0].get("code")) and bool(rows[0].get("expires_at")))

r = requests.get(f"{BASE}/stats/absence", headers=H, timeout=15)
j = r.json()
rows = j.get("data") or []
check("absence stats present", r.status_code == 200 and any(x.get("course_code") == "CS101" for x in rows), str(rows)[:200])

r = requests.get(f"{BASE}/notifications", headers=H, timeout=15)
check("notifications endpoint", r.status_code == 200)

r = requests.post(f"{BASE}/auth/login", json={"email": "doctor@university.edu", "password": "doctor123"}, timeout=15)
dtok = (r.json().get("data") or {}).get("access_token", "")
check("doctor jwt login", bool(dtok))
DH = {"Authorization": f"Bearer {dtok}"}
r = requests.get(f"{BASE}/weekly-schedule", headers=DH, timeout=15)
rows = r.json().get("data") or []
check("doctor weekly-schedule", r.status_code == 200 and len(rows) >= 2, f"n={len(rows)}")

print("\nRESULTS:", sum(1 for _, v in results if v), "/", len(results))
print("ALL OK" if all(v for _, v in results) else "SOME FAILED")
