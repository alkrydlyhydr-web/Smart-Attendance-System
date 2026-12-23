import os

path = r'app\main.py'
with open(path, 'r', encoding='utf-8') as f:
    text = f.read()

target = '''        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'add_user':'''

replacement = '''        if request.method == 'POST':
            action = request.form.get('action')
            try:
                if action == 'add_user':'''

target2 = '''        cursor = conn.cursor()'''

replacement2 = '''            except Exception as e:
                logger.error(f"Admin POST error: {e}")
                flash("الرقم الجامعي أو رمز المادة أو البريد الإلكتروني مسجل مسبقاً أو حدث خطأ في البيانات", "error")
        cursor = conn.cursor()'''

if target in text and target2 in text:
    text = text.replace(target, replacement, 1)
    text = text.replace(target2, replacement2, 1)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    print('Successfully added try/except wrapper safely')
else:
    print('Targets not found')
