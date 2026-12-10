"""密码库管理与加密持久化测试。"""

import os
import unittest
import json

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from crypto_engine import FernetCipher
from models import Entry
from vault import PasswordVault


class TestVault(unittest.TestCase):

    def setUp(self) -> None:
        # 创建独立临时目录
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        self.path = Path(self.tmp.name) / "test_vault.dat"

        # 创建加密引擎
        self.salt = os.urandom(16)
        self.master_pwd = "TestMaster@2026!"

        self.cipher = FernetCipher(
            self.master_pwd,
            self.salt
        )

        # 创建密码库
        self.vault = PasswordVault(
            self.cipher,
            str(self.path)
        )

        self.entry = Entry(
            "GitHub",
            "user1",
            "Test@123",
            "测试账号"
        )

    # 1. 新增条目
    def test_add(self):
        self.assertTrue(self.vault.add(self.entry))

        self.assertEqual(
            self.vault.get_all(),
            [self.entry]
        )

    # 2. 拒绝重复条目
    def test_duplicate(self):
        self.vault.add(self.entry)

        duplicate = Entry(
            "GitHub", "user1", "AnotherPassword"
        )

        self.assertFalse(self.vault.add(duplicate))
        self.assertEqual(len(self.vault.get_all()), 1)

    # 3. 同一网站允许多个账号
    def test_multiple_accounts(self):
        self.vault.add(self.entry)

        another = Entry(
            "GitHub", "user2", "Test456"
        )

        self.assertTrue(self.vault.add(another))
        self.assertEqual(len(self.vault.get_all()), 2)

    # 4. 模糊查询与大小写匹配
    def test_search(self):
        self.vault.add(self.entry)

        self.assertEqual(
            self.vault.search("GIT"),
            [self.entry]
        )

        self.assertEqual(
            self.vault.search("user1"),
            [self.entry]
        )

        self.assertEqual(
            self.vault.search("不存在的网站"),
            []
        )

    # 5. 空关键词返回全部记录
    def test_empty_search(self):
        self.vault.add(self.entry)

        self.assertEqual(
            self.vault.search(""),
            self.vault.get_all()
        )

    # 6. 修改密码
    def test_update(self):
        self.vault.add(self.entry)

        new_entry = Entry(
            "GitHub", "user1", "NewPassword"
        )

        self.assertTrue(
            self.vault.update(
                "GitHub", "user1", new_entry
            )
        )

        self.assertEqual(
            self.vault.get_all(),
            [new_entry]
        )

    # 7. 修改不存在的条目
    def test_update_missing(self):
        self.assertFalse(
            self.vault.update(
                "QQ", "user1", self.entry
            )
        )

    # 8. 修改后出现重复冲突
    def test_update_duplicate(self):
        another = Entry("QQ", "user2", "Test456")

        self.vault.add(self.entry)
        self.vault.add(another)

        self.assertFalse(
            self.vault.update(
                "GitHub", "user1", another
            )
        )

        self.assertEqual(
            self.vault.get_all(),
            [self.entry, another]
        )

    # 9. 删除条目
    def test_delete(self):
        self.vault.add(self.entry)

        self.assertTrue(
            self.vault.delete("GitHub", "user1")
        )

        self.assertEqual(self.vault.get_all(), [])

    # 10. 删除不存在的条目
    def test_delete_missing(self):
        self.assertFalse(
            self.vault.delete("GitHub", "user1")
        )

    # 11. add 的防御性拷贝
    def test_add_copy(self):
        self.vault.add(self.entry)

        self.entry.password = "Changed"

        self.assertEqual(
            self.vault.get_all()[0].password,
            "Test@123"
        )

    # 12. get_all 的防御性拷贝
    def test_get_all_copy(self):
        self.vault.add(self.entry)

        records = self.vault.get_all()

        records[0].password = "Changed"
        records.clear()

        self.assertEqual(len(self.vault.get_all()), 1)

        self.assertEqual(
            self.vault.get_all()[0].password,
            "Test@123"
        )

    # 13. search 的防御性拷贝
    def test_search_copy(self):
        self.vault.add(self.entry)

        records = self.vault.search("git")
        records[0].password = "Changed"

        self.assertEqual(
            self.vault.get_all()[0].password,
            "Test@123"
        )

    # 14. 保存与重新加载
    def test_save_load(self):
        self.vault.add(self.entry)
        self.vault.save()

        new_cipher = FernetCipher(
            self.master_pwd,
            self.salt
        )

        new_vault = PasswordVault(
            new_cipher,
            str(self.path)
        )

        new_vault.load()

        self.assertEqual(
            new_vault.get_all(),
            self.vault.get_all()
        )

    # 15. 空密码库保存与加载
    def test_empty_vault(self):
        self.vault.save()

        self.assertTrue(self.path.exists())

        self.vault.load()

        self.assertEqual(self.vault.get_all(), [])

    # 16. 文件不应直接包含明文数据
    def test_encrypted_storage(self):
        self.vault.add(self.entry)
        self.vault.save()

        token = self.path.read_bytes()

        self.assertNotIn(
            self.entry.password.encode(),
            token
        )

        self.assertNotIn(
            self.entry.website.encode(),
            token
        )

    # 17. 错误主密码不能加载
    def test_wrong_password(self):
        self.vault.add(self.entry)
        self.vault.save()

        wrong_cipher = FernetCipher(
            "WrongPassword",
            self.salt
        )

        wrong_vault = PasswordVault(
            wrong_cipher,
            str(self.path)
        )

        with self.assertRaises(ValueError):
            wrong_vault.load()

    # 18. 密文被篡改后不能加载
    def test_tampered_file(self):
        self.vault.add(self.entry)
        self.vault.save()

        token = bytearray(self.path.read_bytes())
        token[30] = (
            ord("A") if token[30] != ord("A")
            else ord("B")
        )

        self.path.write_bytes(bytes(token))

        with self.assertRaises(ValueError):
            self.vault.load()

    # 19. 密码库文件不存在
    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            self.vault.load()

    # 20. 解密后的数据格式错误
    def test_invalid_format(self):
        plain = json.dumps({"invalid": "data"})
        token = self.cipher.encrypt(plain)

        self.path.write_bytes(token)

        with self.assertRaises(ValueError):
            self.vault.load()

    # 21. 加载失败时保留原内存数据
    def test_load_failure(self):
        self.vault.add(self.entry)

        data = [
            self.entry.to_dict(),
            {
                "website": "",
                "username": "user2",
                "password": "Test456"
            }
        ]

        token = self.cipher.encrypt(
            json.dumps(data)
        )

        self.path.write_bytes(token)

        with self.assertRaises(ValueError):
            self.vault.load()

        self.assertEqual(
            self.vault.get_all(),
            [self.entry]
        )

    # 22. 原子写入与临时文件清理
    def test_atomic_save_failure(self):
        self.vault.add(self.entry)
        self.vault.save()

        # 记录原有密文
        old_token = self.path.read_bytes()

        self.vault.add(
            Entry("QQ", "user2", "Test456")
        )

        # 模拟文件替换失败
        with patch(
            "vault.os.replace",
            side_effect=OSError("模拟保存失败")
        ):
            with self.assertRaises(OSError):
                self.vault.save()

        # 验证原文件没有被修改
        self.assertEqual(
            self.path.read_bytes(),
            old_token
        )

        # 验证临时文件已被清理
        tmp_path = Path(str(self.path) + ".tmp")

        self.assertFalse(tmp_path.exists())

        # 重新加载，验证原始数据仍然完整
        self.vault.load()

        self.assertEqual(
            self.vault.get_all(),
            [self.entry]
        )


if __name__ == "__main__":
    unittest.main()