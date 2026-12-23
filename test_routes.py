import sys, os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from app.main import app

def test_all_routes():
    app.config['TESTING'] = True
    client = app.test_client()

    routes_to_test = [
        ('/', 'GET'),
        ('/login', 'GET'),
        ('/admin/dashboard', 'GET'),
        ('/doctor/dashboard', 'GET'),
        ('/student/dashboard', 'GET'),
        ('/health', 'GET')
    ]

    for route, method in routes_to_test:
        print(f"\n--- Testing {method} {route} ---")
        try:
            if method == 'GET':
                response = client.get(route, follow_redirects=True)
            else:
                response = client.post(route, follow_redirects=True)
            
            print(f"Status Code: {response.status_code}")
            if response.status_code == 500:
                print("SERVER ERROR 500 DETECTED!")
                # Print part of the HTML response or error if available
                html = response.get_data(as_text=True)
                # Find exception details if in debug mode
                lines = html.split('\n')
                for line in lines:
                    if 'exception' in line.lower() or 'error' in line.lower() or 'traceback' in line.lower():
                        print(line[:150])
        except Exception as e:
            print(f"EXCEPTION RAISED FOR {route}: {e}")

if __name__ == '__main__':
    test_all_routes()
