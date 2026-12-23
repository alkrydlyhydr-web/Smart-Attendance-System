import sys, os, re
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from app.main import app

def test_real_login_flow():
    app.config['TESTING'] = True
    client = app.test_client()

    accounts = [
        ("admin@university.edu", "admin123", "Admin"),
        ("doctor@university.edu", "doctor123", "Doctor"),
        ("student@university.edu", "student123", "Student")
    ]

    for email, password, role in accounts:
        print(f"\n==================== Testing Real Login Flow for {role} ({email}) ====================")
        try:
            # 1. Get login page and extract CSRF token
            res_get = client.get('/login')
            html = res_get.get_data(as_text=True)
            
            # Find csrf token input or meta
            match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
            csrf_token = match.group(1) if match else ""
            
            # 2. Post login credentials with csrf token
            response = client.post('/login', data={
                'email': email,
                'password': password,
                'csrf_token': csrf_token
            }, follow_redirects=True)
            
            print(f"Status Code after login POST: {response.status_code}")
            final_html = response.get_data(as_text=True)
            
            if response.status_code == 500:
                print(f"SERVER ERROR 500 DETECTED for {role}!")
                for line in final_html.split('\n'):
                    if 'error' in line.lower() or 'traceback' in line.lower() or 'exception' in line.lower() or 'file' in line.lower():
                        print("  ", line.strip()[:140])
            elif response.status_code == 200:
                print(f"Dashboard successfully loaded for {role} (200 OK)")
            else:
                print(f"Response status: {response.status_code}")
        except Exception as e:
            print(f"EXCEPTION for {role}: {e}")

if __name__ == '__main__':
    test_real_login_flow()
