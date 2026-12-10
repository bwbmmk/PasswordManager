"""密码强度评分算法测试。"""

import unittest

from checker import PasswordChecker


class TestPasswordChecker(unittest.TestCase):

    # 1. 空密码
    def test_empty_password(self):
        score, suggestions = PasswordChecker.check("")

        self.assertEqual(score, 0)
        self.assertTrue(suggestions)

    # 2. 纯空白密码
    def test_whitespace_password(self):
        score, _ = PasswordChecker.check("    ")

        self.assertEqual(score, 0)

    # 3. 非字符串类型
    def test_invalid_type(self):
        with self.assertRaises(TypeError):
            PasswordChecker.check(123456)

    # 4. 纯数字密码
    def test_digit_password(self):
        score, _ = PasswordChecker.check("135792")

        self.assertEqual(score, 34)

    # 5. 纯小写字母密码
    def test_lowercase_password(self):
        score, _ = PasswordChecker.check("azxmqp")

        self.assertEqual(score, 34)

    # 6. 纯大写字母密码
    def test_uppercase_password(self):
        score, _ = PasswordChecker.check("AZXMQP")

        self.assertEqual(score, 34)

    # 7. 纯特殊字符密码
    def test_special_password(self):
        score, _ = PasswordChecker.check("@#$!%&")

        self.assertEqual(score, 34)

    # 8. 字符种类丰富但长度不足
    def test_short_password(self):
        score, _ = PasswordChecker.check("Aa1!")

        self.assertEqual(score, 39)

    # 9. 长度不足12时限制最高分数
    def test_medium_length_limit(self):
        score, _ = PasswordChecker.check("Ab@7xQ#9")

        self.assertEqual(score, 69)

    # 10. 强密码获得满分
    def test_strong_password(self):
        score, suggestions = PasswordChecker.check(
            "K7#mQ2@vL9$xP4z"
        )

        self.assertEqual(score, 100)
        self.assertEqual(suggestions, [])

    # 11. 连续重复字符检测
    def test_repeated_characters(self):
        score, suggestions = PasswordChecker.check(
            "Ab1111@XmQ7#zLp"
        )

        self.assertEqual(score, 85)

        self.assertIn(
            "避免连续重复相同的字符",
            suggestions
        )

    # 12. 正序连续字符检测
    def test_ascending_sequence(self):
        score, suggestions = PasswordChecker.check("123456")

        self.assertEqual(score, 14)

        self.assertIn(
            "避免使用连续排列的字母或数字",
            suggestions
        )

    # 13. 倒序连续字符检测
    def test_descending_sequence(self):
        score, suggestions = PasswordChecker.check("654321")

        self.assertEqual(score, 14)

        self.assertIn(
            "避免使用连续排列的字母或数字",
            suggestions
        )

    # 14. 字母连续排列检测
    def test_alphabet_sequence(self):
        score, _ = PasswordChecker.check("abcdef")

        self.assertEqual(score, 14)

    # 15. 重复子串检测
    def test_repeated_substring(self):
        score, suggestions = PasswordChecker.check(
            "Aa1!Aa1!Aa1!Aa1!"
        )

        self.assertEqual(score, 39)

        self.assertIn(
            "避免使用具有重复周期的密码",
            suggestions
        )

    # 16. 分数下限与上限检查
    def test_score_range(self):
        passwords = [
            "",
            "a",
            "aaaa",
            "123456",
            "abcd1234",
            "Aa1!",
            "测试密码",
            "😀😀😀😀",
            "K7#mQ2@vL9$xP4z",
            "a" * 100
        ]

        for pwd in passwords:
            with self.subTest(password=pwd):
                score, suggestions = PasswordChecker.check(pwd)

                self.assertGreaterEqual(score, 0)
                self.assertLessEqual(score, 100)

                self.assertIsInstance(score, int)
                self.assertIsInstance(suggestions, list)

    # 17. 密码强度等级边界
    def test_level_boundaries(self):
        cases = [
            (0, "弱"),
            (39, "弱"),
            (40, "一般"),
            (69, "一般"),
            (70, "较强"),
            (89, "较强"),
            (90, "强"),
            (100, "强")
        ]

        for score, expected in cases:
            with self.subTest(score=score):
                self.assertEqual(
                    PasswordChecker.get_level(score),
                    expected
                )


if __name__ == "__main__":
    unittest.main()