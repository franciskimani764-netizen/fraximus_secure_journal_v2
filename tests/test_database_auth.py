import os, tempfile, unittest
os.environ['FRAXIMUS_DATA_DIR'] = tempfile.mkdtemp(prefix='fraximus-test-')
from database import init_db, create_user, record_login_failure, login_is_locked, clear_login_failures, replace_recovery_codes, consume_recovery_code
from security import hash_recovery_code

class DatabaseAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.uid = create_user('test_admin', 'test@example.invalid', 'not-a-real-hash', '00' * 16)

    def test_login_lockout_and_reset(self):
        for _ in range(5):
            record_login_failure('test@example.invalid')
        self.assertTrue(login_is_locked('test@example.invalid'))
        clear_login_failures('test@example.invalid')
        self.assertFalse(login_is_locked('test@example.invalid'))

    def test_recovery_code_is_one_time(self):
        replace_recovery_codes(self.uid, [hash_recovery_code('test-one-time-code')])
        self.assertTrue(consume_recovery_code(self.uid, 'test-one-time-code'))
        self.assertFalse(consume_recovery_code(self.uid, 'test-one-time-code'))

if __name__ == '__main__':
    unittest.main()
