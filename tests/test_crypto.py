"""加密引擎与密钥派生测试。"""

import os
import unittest

from crypto_engine import derive_key, FernetCipher


class TestCrypto(unittest.TestCase):

    def setUp(self) -> None:
        self.salt = os.urandom(16)
        self.master_pwd = "TestMaster@2026!"
        self.cipher = FernetCipher(
            self.master_pwd,
            self.salt
        )

    # 1. 相同主密码与相同盐生成相同密钥
    def test_same_key(self):
        key1 = derive_key(self.master_pwd, self.salt)
        key2 = derive_key(self.master_pwd, self.salt)

        self.assertEqual(key1, key2)

    # 2. 不同主密码生成不同密钥
    def test_different_password(self):
        key1 = derive_key(self.master_pwd, self.salt)
        key2 = derive_key("WrongPassword", self.salt)

        self.assertNotEqual(key1, key2)

    # 3. 不同盐生成不同密钥
    def test_different_salt(self):
        key1 = derive_key(self.master_pwd, b"A" * 16)
        key2 = derive_key(self.master_pwd, b"B" * 16)

        self.assertNotEqual(key1, key2)

    # 4. 密钥类型和长度
    def test_key_format(self):
        key = derive_key(self.master_pwd, self.salt)

        self.assertIsInstance(key, bytes)
        self.assertEqual(len(key), 44)

    # 5. 正常加解密
    def test_encrypt_decrypt(self):
        plain = "Hello World"

        token = self.cipher.encrypt(plain)
        result = self.cipher.decrypt(token)

        self.assertIsInstance(token, bytes)
        self.assertEqual(result, plain)

    # 6. 中文及特殊字符测试
    def test_unicode(self):
        plain = "测试密码@123 😊"

        token = self.cipher.encrypt(plain)

        self.assertEqual(
            self.cipher.decrypt(token),
            plain
        )

    # 7. 相同明文加密结果不同
    def test_random_iv(self):
        token1 = self.cipher.encrypt("Hello")
        token2 = self.cipher.encrypt("Hello")

        self.assertNotEqual(token1, token2)

    # 8. 错误主密码不能解密
    def test_wrong_password(self):
        token = self.cipher.encrypt("Hello")

        wrong_cipher = FernetCipher(
            "WrongPassword",
            self.salt
        )

        with self.assertRaises(ValueError):
            wrong_cipher.decrypt(token)

    # 9. 密文篡改检测
    def test_tampered_token(self):
        token = self.cipher.encrypt("Hello")

        tampered = bytearray(token)
        tampered[30] = (
            ord("A") if tampered[30] != ord("A")
            else ord("B")
        )

        with self.assertRaises(ValueError):
            self.cipher.decrypt(bytes(tampered))

    # 10. 空字符串加解密
    def test_empty_string(self):
        token = self.cipher.encrypt("")

        self.assertEqual(
            self.cipher.decrypt(token),
            ""
        )


if __name__ == "__main__":
    unittest.main()