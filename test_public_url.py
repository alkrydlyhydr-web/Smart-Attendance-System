"""Verify the public Cloudflare tunnel URL serves the app + a real login."""
import os
import re
import requests


def _load_base():
    # start-share.ps1 writes the CURRENT tunnel URL here on every run;
    # falls back to the last known URL if the file is missing.
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "current-url.txt")
    if os.path.exists(path):
        url = open(path, encoding="utf-8").read().strip()
        if url.startswith("http"):
            return url.rstrip("/")
    return "https://newport-labels-feat-closing.trycloudflare.com"


BASE = _load_base()
print("Testing public URL:", BASE)

s = requests.Session()
r = s.get(BASE + "/health", timeout=25)
print("health:", r.status_code, r.text[:120].replace("\n", " "))

r = s.get(BASE + "/login", timeout=25)
print("login page:", r.status_code)
m = re.search(r'name="csrf-token" content="([^"]+)"', r.text)
csrf = m.group(1) if m else ""
print("csrf token found:", bool(csrf))

r = s.post(
    BASE + "/login",
    data={"email": "student@university.edu", "password": "student123", "csrf_token": csrf},
    timeout=25,
    allow_redirects=False,
)
print("POST /login:", r.status_code, "Location:", r.headers.get("Location", "-"))

r = s.get(BASE + "/student/dashboard", timeout=25)
print("student dashboard after login:", r.status_code)

r = requests.post(
    BASE + "/api/v1/auth/login",
    json={"email": "student@university.edu", "password": "student123"},
    timeout=25,
)
j = r.json()
print("API login:", r.status_code, "has_token:", bool((j.get("data") or {}).get("access_token")))
