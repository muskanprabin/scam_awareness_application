
import unittest
import json
from app import app, get_db_connection

class AdminFeaturesTestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False # Disable CSRF for testing
        self.client = app.test_client()
        self.app_context = app.app_context()
        self.app_context.push()
        
        # Clean up test user if exists
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE email = 'test_unit@example.com'")
        conn.commit()
        conn.close()
        
        # Setup Test Admin Session
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1 # Assuming ID 1 is admin
            sess['role'] = 'admin'
            sess['full_name'] = 'Test Admin'

    def tearDown(self):
        self.app_context.pop()

    def test_admin_user_management_flow(self):
        print("\nTesting Admin User Management Flow...")
        
        # 1. Add User
        print(" -> Adding new user...")
        response = self.client.post('/admin/users/add', data={
            'full_name': 'Test User Unit',
            'email': 'test_unit@example.com',
            'password': 'password123',
            'role': 'user'
        })
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data['success'])
        
        # Get ID of created user from DB
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM users WHERE email = 'test_unit@example.com'")
        user_id = cursor.fetchone()[0]
        print(f"    Created User ID: {user_id}")
        
        # 2. Get User
        print(" -> Fetching user details...")
        response = self.client.get(f'/admin/users/{user_id}')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data['success'])
        self.assertEqual(data['user']['email'], 'test_unit@example.com')
        
        # 3. Update User
        print(" -> Updating user...")
        response = self.client.post('/admin/users/update', data={
            'user_id': user_id,
            'full_name': 'Test User Update',
            'email': 'test_unit@example.com',
            'role': 'admin',
            'is_active': 'true'
        })
        self.assertEqual(response.status_code, 200)
        
        # Verify Update (Refresh connection to see changes)
        conn.close()
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT full_name, role FROM users WHERE user_id = %s", (user_id,))
        updated_user = cursor.fetchone()
        self.assertEqual(updated_user[0], 'Test User Update')
        self.assertEqual(updated_user[1], 'admin')
        print("    Update successful.")
        
        # 4. Delete User
        print(" -> Deleting user...")
        response = self.client.post(f'/admin/users/delete/{user_id}')
        self.assertEqual(response.status_code, 200)
        
        # Verify Delete
        cursor.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
        deleted_user = cursor.fetchone()
        self.assertIsNone(deleted_user)
        print("    Delete successful.")
        
        conn.close()

    def test_automated_moderation(self):
        print("\nTesting Automated Content Moderation...")
        
        # Login as User for reporting
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['role'] = 'user'
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 1. Submit High Risk Scam
        print(" -> Submitting 'Bank Fraud' report (High Risk)...")
        self.client.post('/submit_report', data={
            'title': 'Test Bank Fraud',
            'description': 'Test Description',
            'scam_type': 'Bank Fraud',
            'location': 'Kathmandu',
            'amount_lost': '1000',
            'contact_number': '9800000000',
            'scammer_details': 'Scammer X',
            'priority': 'medium' # User tries to set medium
        })
        
        # Verify Priority = High
        cursor.execute("SELECT priority FROM scam_reports WHERE title = 'Test Bank Fraud' ORDER BY created_at DESC LIMIT 1")
        priority = cursor.fetchone()[0]
        self.assertEqual(priority, 'high')
        print(f"    Priority set to: {priority} (Expected: high)")
        
        # Cleanup
        cursor.execute("DELETE FROM scam_reports WHERE title = 'Test Bank Fraud'")
        conn.commit()
        conn.close()

if __name__ == '__main__':
    unittest.main()
