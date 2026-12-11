"""新增弱口令规则的回归测试，保留原有测试不变。"""
import unittest

from checker import COMMON_WEAK_PASSWORDS, PasswordChecker


class TestCommonPasswords(unittest.TestCase):
    def test_all_common_passwords_are_weak(self):
        for password in COMMON_WEAK_PASSWORDS:
            with self.subTest(password=password):
                score, suggestions = PasswordChecker.check(password)
                self.assertEqual(PasswordChecker.get_level(score), "弱")
                self.assertTrue(any("常见弱口令" in s for s in suggestions))

    def test_case_and_surrounding_whitespace(self):
        for password in ("Password123!", "P@SSW0RD123!", "  Administrator123! \t"):
            with self.subTest(password=password):
                score, suggestions = PasswordChecker.check(password)
                self.assertLessEqual(score, 39)
                self.assertTrue(any("常见弱口令" in s for s in suggestions))

    def test_does_not_raise_existing_low_score(self):
        self.assertEqual(PasswordChecker.check("123456")[0], 14)

    def test_does_not_match_substrings(self):
        _, suggestions = PasswordChecker.check("Unique!password123!Tail#7")
        self.assertFalse(any("常见弱口令" in s for s in suggestions))

    def test_unlisted_password_keeps_original_score(self):
        score, suggestions = PasswordChecker.check("K7#mQ2@vL9$xP4z")
        self.assertEqual(score, 100)
        self.assertEqual(suggestions, [])
