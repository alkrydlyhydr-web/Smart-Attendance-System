import os

path = r'app\main.py'
with open(path, 'r', encoding='utf-8') as f:
    code = f.read()

target = '''        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'add_user':'''

replacement = '''        if request.method == 'POST':
            action = request.form.get('action')
            try:
                if action == 'add_user':'''

target2 = '''                        flash('حدث خطأ: ربما الموعد مضاف مسبقاً', 'error')'''

replacement2 = '''                        flash('حدث خطأ: ربما الموعد مضاف مسبقاً', 'error')
            except Exception as e:
                logger.error(f"Admin POST action error ({action}): {e}")
                flash('الرقم الجامعي أو رمز المادة أو البريد الإلكتروني مسجل مسبقاً أو حدث خطأ في البيانات', 'error')'''

if target in code and target2 in code:
    code = code.replace(target, replacement, 1)
    code = code.replace(target2, replacement2, 1)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(code)
    print('Successfully added try/except wrapper via script file')
else:
    print('Targets not found')
