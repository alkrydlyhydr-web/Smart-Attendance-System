# رفع المشروع على الإنترنت — دليل النشر

نظام الحضور الذكي (Flask + MySQL + Flutter). لديك ثلاثة خيارات حسب الحاجة:

| الخيار | السرعة | التكلفة | الثبات | الأنسب لـ |
|---|---|---|---|---|
| 1) Cloudflare Tunnel سريع | دقائق | مجاني | مؤقت (يتغير الرابط عند الإيقاف) | العرض والتجربة والاختبار |
| 2) Cloudflare Tunnel مسمّى + نطاقك | ساعة | مجاني (+ ثمن النطاق) | دائم طالما جهازك يعمل | رابط ثابت من جهازك |
| 3) خادم VPS أو منصة سحابية | ساعة | قليل شهرياً | دائم 24/7 | الاستخدام الحقيقي |

> **تم التحقق على جهازك الآن:** الخادم يعمل على `127.0.0.1:5000` (قاعدة البيانات متصلة)، و`cloudflared.exe` موجود في مجلد المشروع، وتم ضبط `.env` على وضع الإنتاج: `FLASK_DEBUG=false` (خادم Waitress) و`COOKIE_SECURE=true` (الكعكات تُرسل عبر HTTPS فقط — استخدم رابط HTTPS دائماً، وللتجربة المحلية فقط أعد `COOKIE_SECURE=false`).

---

## الخيار 1: نشر فوري عبر Cloudflare Quick Tunnel (الموصى به الآن)

لا يحتاج فتح أي منفذ في الراوتر ولا شراء شيء — النفق يتصل من جهازك إلى Cloudflare ويمنحك رابط HTTPS عام.

### الخطوات

1. شغّل الخادم (إن لم يكن يعمل) وMySQL من XAMPP:

```powershell
venv\Scripts\activate
python app\main.py
```

2. في طرفية ثانية من مجلد المشروع شغّل النفق:

```powershell
.\cloudflared.exe tunnel --url http://127.0.0.1:5000
```

3. سيظهر في السجل سطر مثل:

```text
https://xxxx-yyyy.trycloudflare.com
```

هذا هو رابط موقعك العام. افتحه في أي متصفح أو من هاتفك، وسجّل الدخول بالحسابات التجريبية:

| الدور | البريد | كلمة المرور |
|---|---|---|
| المدير | admin@university.edu | admin123 |
| الدكتور | doctor@university.edu | doctor123 |
| الطالب | student@university.edu | student123 |

4. **تطبيق الجوال:** ابنِ/apk بالتطبيق على نفس الرابط:

```powershell
cd mobile_app
flutter run --dart-define=API_BASE_URL=https://xxxx-yyyy.trycloudflare.com/api/v1
flutter build apk --release --dart-define=API_BASE_URL=https://xxxx-yyyy.trycloudflare.com/api/v1
```

### ملاحظات مهمة

- الرابط **مؤقت**: يتغير في كل تشغيل جديد للنفق، ويتوقف الموقع عند إغلاق الطرفية أو النوم/إيقاف الجهاز.
- **الطريقة الموثوقة (موصى بها):** شغّل ‎`.\start-share.ps1`‎ — يشغّل الخادم إن لزم، ويبدأ النفق في الخلفية، وينتظر حتى يردّ الرابط من الإنترنت فعليًا، ثم يكتبه في `current-url.txt` وينسخه للحافظة. للإيقاف: ‎`.\start-share.ps1 -Stop`‎ — وللحالة: ‎`.\start-share.ps1 -Status`‎.
- ⚠️ خطأ قاتل تجنّبه: لا توجّه مخرجات وخطأ `Start-Process` لنفس الملف (`-RedirectStandardOutput $log -RedirectStandardError $log`) — عندها يرفض ويندوز بدء العملية أصلًا فلا يظهر أي رابط وترى لاحقًا **Error 1033**. استخدم ملفين منفصلين كما في السكربت.
- لإبقاء النفق في الخلفية يدويًا: `Start-Process .\cloudflared.exe -ArgumentList 'tunnel','--url','http://127.0.0.1:5000' -WindowStyle Hidden` (لكن لن تعرف الرابط بلا إعادة توجيه للمخرجات!)
- لإيقافه: `Get-Process cloudflared | Stop-Process -Force`
- حدّد `CORS_ORIGINS` في `.env` إلى نطاقك فقط بدل `*` عند النشر الحقيقي إن أردت تضييقاً إضافياً.

---

## الخيار 2: رابط ثابت على نطاقك عبر Cloudflare Named Tunnel

يحتاج نطاقاً (دومين) تضيفه أولاً إلى Cloudflare بخطة مجانية، ثم:

```powershell
.\cloudflared.exe tunnel login
.\cloudflared.exe tunnel create smart-attendance
.\cloudflared.exe tunnel route dns smart-attendance attendance.<نطاقك>.com
```

أنشئ ملف إعدادات `%USERPROFILE%\.cloudflared\config.yml`:

```yaml
tunnel: <معرّف-النفق-من-الأمر-السابق>
credentials-file: C:\Users\<اسمك>\.cloudflared\<معرّف النفق>.json
ingress:
  - hostname: attendance.<نطاقك>.com
    service: http://127.0.0.1:5000
  - service: http_status:404
```

ثم شغّل: `.\cloudflared.exe tunnel --config %USERPROFILE%\.cloudflared\config.yml run smart-attendance`
ولتشغيله تلقائياً مع الويندوز: `.\cloudflared.exe service install`

يبقى الرابط ثابتاً، لكن جهازك يجب أن يعمل وMySQL والخادم يعملان باستمرار.

---

## الخيار 3أ: منصة سحابية PaaS (Render / Railway) — الأبسط دائماً

المشروع مهيأ لها: `Procfile` + `requirements.txt` + قراءة متغير `PORT`.

1. **قاعدة بيانات MySQL سحابية** (المنصات لا تملك MySQL مدمجاً غالباً — استخدم **Aiven مجاناً** أو **PlanetScale** أو **Railway MySQL**): أنشئ قاعدة بيانات واحصل على `host/port/user/password/name`.
2. ارفع المشروع إلى GitHub — **وفي هذه الحالة يجب أولاً تهيئة Git داخل مجلد المشروع** (المجلد الحالي ليس مستودعاً بعد؛ استخدم `git init` من داخل مجلد المشروع نفسه):

```powershell
cd "C:\Users\PC\Desktop\Smart Attendance System"
git init
git add .
git commit -m "Smart Attendance System"
```

وتأكد أن `.env` مدرج في `.gitignore` (تم إنشاؤه الآن) — **لا ترفعه أبداً**.

3. في Render: New → Web Service → اربط مستودع GitHub → Build: `pip install -r requirements.txt` → Start: `python app/main.py` → أضف متغيرات البيئة:

```text
FLASK_DEBUG=false
COOKIE_SECURE=true
FLASK_SECRET_KEY=<قيمة_طويلة_عشوائية>
JWT_SECRET_KEY=<أخرى_مختلفة>
DB_HOST=<مضيف-قاعدة-البيانات-السحابية>
DB_PORT=3306
DB_NAME=smart_attendance_db
DB_USER=<المستخدم>
DB_PASSWORD=<كلمة-المرور>
CORS_ORIGINS=*
```

4. بعد نجاح النشر، شغّل مرة واحدة على قاعدة البيانات السحابية: `Get-Content database\schema.sql -Raw | mysql -h <HOST> -u <USER> -p<PASS>` لإنشاء الجداول والبيانات الأولية.

> ⚠️ **تنبيه المجدول:** على منصات التوسع التلقائي (عدة نسخ) قد يعمل مجدول إغلاق الجلسات أكثر من مرة — أبقِ عدد النسخ = 1 أو عطّل المجدول على النسخ الإضافية. وعلى الخطة المجانية في Render ينام الخادم بعد خمول، فيتغير تأثير المجدول أثناء النوم.

## الخيار 3ب: خادم VPS خاص (Ubuntu) — دائم واحترافي

1. اشترِ VPS (مثلاً Hetzner/DigitalOcean ~4–6$) بنظام Ubuntu، وافتح `22` و`80` و`443` في جدار النار (UFW).
2. وجّه نطاقك (سجل A) إلى عنوان IP الخادم.
3. ثبّت الحزم وانسخ المشروع:

```bash
sudo apt update && sudo apt install -y python3-venv mysql-server nginx git
sudo mysql -e "CREATE DATABASE smart_attendance_db CHARACTER SET utf8mb4;"
sudo mysql smart_attendance_db < schema.sql
```

4. أنشئ البيئة وملف `.env` على الخادم (نفس متغيرات الخيار 3أ مع `DB_HOST=localhost`).

5. أنشئ خدمة systemd (`/etc/systemd/system/smart-attendance.service`):

```ini
[Unit]
Description=Smart Attendance System
After=network.target mysql.service

[Service]
WorkingDirectory=/opt/smart-attendance
ExecStart=/opt/smart-attendance/venv/bin/python app/main.py
EnvironmentFile=/opt/smart-attendance/.env
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now smart-attendance
```

6. خلف Nginx + HTTPS بمفتاح Let's Encrypt:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d attendance.<نطاقك>.com
```

أضف في كتلة Nginx الحارسة لـ `5000` فقط: `proxy_pass http://127.0.0.1:5000;` مع ترويسات `Host` و`X-Forwarded-Proto`.

## بعد النشر — تطبيق الجوال

أعد بناء التطبيق بعنوان API العام (HTTPS):

```powershell
cd mobile_app
flutter build apk --release --dart-define=API_BASE_URL=https://<نطاقك>/api/v1
```

وللتجربة فقط من الهاتف على نفس النفق: استبدل `<نطاقك>` برابط `trycloudflare.com` المؤقت.

## إجراءات أمنية إلزامية قبل أي نشر حقيقي

- غيّر كلمات مرور الحسابات الأولية في قاعدة البيانات (admin123/doctor123/student123 للتجربة فقط) أو احذفها.
- استخدم `FLASK_SECRET_KEY` و`JWT_SECRET_KEY` فريدين وطويلين (≥32 حرفاً)، ولا ترفع `.env` أبداً إلى Git.
- `COOKIE_SECURE=true` + HTTPS إلزاميان في الإنتاج (تم ضبطهما الآن — لا تستخدم نسخ http معهما وإلا لن يعمل تسجيل الدخول).
- قيّد `CORS_ORIGINS` إلى نطاقك/تطبيقك بدل `*` كلما أمكن.
- على MySQL: مستخدم مخصص بأقل الصلاحيات + نسخ احتياطي دوري، وليس `root` بلا كلمة مرور.

## استكشاف الأخطاء

| المشكلة | الحل |
|---|---|
| صفحة الدخول لا تقبل الدخول على الرابط العام | `COOKIE_SECURE=true` مع http — استخدم رابط HTTPS الخاص بالنفق/النطاق |
| خطأ 400 عند أي إرسال (POST) | توكن CSRF: حدّث الصفحة ثم سجّل الدخول من جديد (تم إصلاحه في الكود؛ إن استمر أعد تشغيل الخادم بأحدث نسخة) |
| `429` أو قفل تسجيل الدخول | محاولات فاشلة كثيرة — انتظر 5 دقائق |
| الجوال لا يتصل | تحقق من `--dart-define=API_BASE_URL` يطابق عنوان الخادم + `/api/v1`، وافتح `https://<نطاقك>/api/v1/health` |
| الموقع بطيء/نائم على المجاني | خطط النوم المجانية في PaaS — رقِّ أو اختر VPS |
| المنفذ 5000 مشغول محلياً | أوقف العملية المُصغِّية: `Get-NetTCPConnection -LocalPort 5000 -State Listen` ثم `Stop-Process` |
