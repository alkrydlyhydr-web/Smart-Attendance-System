import os

path = r'templates\student_dashboard.html'
with open(path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Update day
old_meta = '<div class="hero-meta">اليوم: {{ today_label }} • تابع حضورك وسجل في المحاضرات الفعالة فوراً</div>'
new_meta = '''<div class="hero-meta">اليوم: 
            {% set days_ar = {'Sunday':'الأحد', 'Monday':'الإثنين', 'Tuesday':'الثلاثاء', 'Wednesday':'الأربعاء', 'Thursday':'الخميس', 'Friday':'الجمعة', 'Saturday':'السبت'} %}
            {{ days_ar.get(today_label, today_label) }}
            • تابع حضورك وسجل في المحاضرات الفعالة فوراً
        </div>'''

if old_meta in text:
    text = text.replace(old_meta, new_meta)
    print('Updated day meta successfully')

# 2. Update table
old_table_block = '''            <thead>
                <tr>
                    <th>رمز المقرر</th>
                    <th>اسم المقرر</th>
                    <th>الأستاذ</th>
                </tr>
            </thead>
            <tbody>
                {% for c in courses %}
                <tr>
                    <td><span class="badge badge-present">{{ c[0] }}</span></td>
                    <td><strong>{{ c[1] }}</strong></td>
                    <td>{{ c[2] or 'عضو هيئة التدريس' }}</td>
                </tr>'''

new_table_block = '''            <thead>
                <tr>
                    <th>رمز المقرر</th>
                    <th>اسم المقرر</th>
                    <th>حد الغياب %</th>
                </tr>
            </thead>
            <tbody>
                {% for c in courses %}
                <tr>
                    <td><span class="badge badge-present">{{ c[1] }}</span></td>
                    <td><strong>{{ c[2] }}</strong></td>
                    <td>{{ c[4] }}%</td>
                </tr>'''

if old_table_block in text:
    text = text.replace(old_table_block, new_table_block)
    print('Updated table columns successfully')

with open(path, 'w', encoding='utf-8') as f:
    f.write(text)
print('Successfully saved student_dashboard.html via fix_student_page.py')
