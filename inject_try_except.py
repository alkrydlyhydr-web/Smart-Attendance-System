import os

path = r'app\main.py'
with open(path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
in_admin = False
for i, line in enumerate(lines):
    if 'def admin_dashboard():' in line:
        in_admin = True
    if in_admin and "if request.method == 'POST':" in line:
        new_lines.append(line)
        new_lines.append('            try:\n')
        continue
    if in_admin and 'cursor = conn.cursor()' in line and i > 210:
        in_admin = False
        new_lines.append('            except Exception as e:\n')
        new_lines.append('                logger.error(f"Admin POST error: {e}")\n')
        new_lines.append('                flash("الرقم الجامعي أو رمز المادة أو البريد الإلكتروني مسجل مسبقاً أو حدث خطأ في البيانات", "error")\n')
    new_lines.append(line)

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('Successfully injected try/except into admin_dashboard POST handler via script')
