import urllib.request

try:
    r = urllib.request.urlopen('http://127.0.0.1:5000/static/style.css')
    print('CSS Status:', r.status)
    print('CSS Content-Type:', r.headers.get('Content-Type'))
    body = r.read().decode('utf-8')
    print('Contains .app-shell:', '.app-shell' in body)
    print('Contains .top-header:', '.top-header' in body)
except Exception as e:
    print('CSS Error:', e)

try:
    r2 = urllib.request.urlopen('http://127.0.0.1:5000/login')
    print('Login Status:', r2.status)
    login_html = r2.read().decode('utf-8')
    print('Contains top-header:', 'top-header' in login_html)
    print('Links style.css:', 'style.css' in login_html)
    print('Contains literal backtick n:', '`n' in login_html)
except Exception as e:
    print('Login Error:', e)
