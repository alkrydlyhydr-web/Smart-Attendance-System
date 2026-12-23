import urllib.request, http.cookiejar

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

# 1. Get login page to get CSRF cookie/token if any
try:
    r = opener.open('http://127.0.0.1:5000/login')
    html = r.read().decode('utf-8')
    print('Login get status:', r.status)
except Exception as e:
    print('Login get error:', e)

# 2. Test dashboards with login or redirect check
for url in ['http://127.0.0.1:5000/admin/dashboard', 'http://127.0.0.1:5000/doctor/dashboard', 'http://127.0.0.1:5000/student/dashboard']:
    try:
        r = opener.open(url)
        print(url, 'status:', r.status, 'final url:', r.url)
    except Exception as e:
        print(url, 'error:', e)
