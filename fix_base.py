import os

path = r'templates\base.html'
with open(path, 'r', encoding='utf-8') as f:
    text = f.read()

target = '''            <div class="header-actions">
                {% if session.get('user_id') %}
                    <a href="{{ url_for('logout') }}" class="icon-btn" title="تسجيل الخروج">
                        <i class="bi bi-box-arrow-left text-base"></i>
                    </a>
                {% endif %}
            </div>'''

replacement = '''            <div class="header-actions">
                {% if session.get('user_id') %}
                    <a href="{{ url_for('logout') }}" class="icon-btn" title="تسجيل الخروج" style="display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; font-size: 12px; font-weight: 700; background: rgba(255,255,255,0.2); border-radius: 10px; color: #fff; text-decoration: none;">
                        <i class="bi bi-box-arrow-left text-base"></i> خروج
                    </a>
                {% endif %}
            </div>'''

if target in text:
    text = text.replace(target, replacement)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    print('Successfully updated base.html via fix_base.py')
else:
    print('Target not found in base.html')
