import unittest, os
from security import derive_key, encrypt_bytes, decrypt_bytes, validate_password, hash_password, verify_password, sha256_bytes, make_totp_secret, _totp_code, verify_totp
class SecurityTests(unittest.TestCase):
    def test_encrypt_roundtrip(self):
        key=derive_key("StrongPassword!123",os.urandom(16))
        value=b"private journal text"
        self.assertEqual(decrypt_bytes(key,encrypt_bytes(key,value)),value)
    def test_tamper_rejected(self):
        key=derive_key("StrongPassword!123",os.urandom(16))
        enc=bytearray(encrypt_bytes(key,b"secret")); enc[-1]^=1
        with self.assertRaises(Exception): decrypt_bytes(key,bytes(enc))
    def test_password_policy(self):
        self.assertTrue(validate_password("GoodStrong!Pass123","user")[0])
        self.assertFalse(validate_password("weak","user")[0])
    def test_totp_current_code(self):
        import time
        secret = make_totp_secret()
        code = _totp_code(secret, int(time.time() // 30))
        self.assertTrue(verify_totp(secret, code))
        self.assertFalse(verify_totp(secret, "abc123"))
    def test_hash(self):
        h=hash_password("GoodStrong!Pass123")
        self.assertTrue(verify_password("GoodStrong!Pass123",h))
        self.assertFalse(verify_password("wrong",h))
if __name__=="__main__": unittest.main()
