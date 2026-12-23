import os

path = r'app\main.py'
with open(path, 'r', encoding='utf-8') as f:
    text = f.read()

target = '''@app.route('/admin/dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if not _require_role('admin'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'add_user':'''

replacement = '''@app.route('/admin/dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if not _require_role('admin'):
        return redirect(url_for('login'))
    conn = get_db()
    if conn is None:
        return "Database error", 500
    try:
        if request.method == 'POST':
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
    print('Successfully added try/except wrapper via fix_admin_clean.py script')
else:
    print('Targets not found')
