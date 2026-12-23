import unittest
from app.main import app

class TestSystemAuthenticated(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def login(self, email, password):
        with self.app as c:
            c.get('/login')
            with c.session_transaction() as sess:
                token = sess.get('csrf_token', 'test-token')
            return c.post('/login', data={
                'email': email,
                'password': password,
                'csrf_token': token
            }, follow_redirects=False)

    def test_student_dashboard_content(self):
        self.login('student@university.edu', 'student123')
        r = self.app.get('/student/dashboard', follow_redirects=False)
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        
        print("Checking student dashboard assertions...")
        self.assertIn("الأحد", html)
        self.assertIn("مقرراتك المسجلة", html)
        self.assertIn("<td><span class=\"badge badge-present\">CS101</span></td>", html)
        print("Assertions passed: found <td>CS101</td> and Arabic day output successfully.")

if __name__ == '__main__':
    unittest.main()




