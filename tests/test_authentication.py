"""Tests for password hashing and local account input rules."""

import unittest

from authentication import hash_password, validate_account, verify_password


class AuthenticationTests(unittest.TestCase):
    def test_password_hash_verifies_without_storing_plaintext(self):
        password = "A-very-long-test-password!"
        encoded = hash_password(password)
        self.assertNotIn(password, encoded)
        self.assertTrue(verify_password(password, encoded))
        self.assertFalse(verify_password("wrong-password", encoded))

    def test_account_validation_requires_name_email_and_long_password(self):
        self.assertIsNotNone(validate_account("", "admin@example.edu", "A-very-long-password"))
        self.assertIsNotNone(validate_account("Admin", "invalid-email", "A-very-long-password"))
        self.assertIsNotNone(validate_account("Admin", "admin@example.edu", "short"))
        self.assertIsNone(validate_account("Admin", "admin@example.edu", "A-very-long-password"))


if __name__ == "__main__":
    unittest.main()
