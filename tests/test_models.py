"""数据模型 Entry 的单元测试。"""

import unittest
import json

from models import Entry


class TestEntry(unittest.TestCase):

    def setUp(self) -> None:
        self.entry = Entry(
            "GitHub",
            "test_user",
            "Test@123456",
            "测试账号"
        )

    # 1. 正常创建对象
    def test_create_entry(self):
        self.assertEqual(self.entry.website, "GitHub")
        self.assertEqual(self.entry.username, "test_user")
        self.assertEqual(self.entry.password, "Test@123456")
        self.assertEqual(self.entry.note, "测试账号")

    # 2. 备注默认值
    def test_default_note(self):
        entry = Entry("GitHub", "user", "Test123")
        self.assertEqual(entry.note, "")

    # 3. 对象转换为字典
    def test_to_dict(self):
        data = self.entry.to_dict()

        self.assertEqual(data, {
            "website": "GitHub",
            "username": "test_user",
            "password": "Test@123456",
            "note": "测试账号"
        })

    # 4. 字典恢复为对象
    def test_from_dict(self):
        restored = Entry.from_dict(self.entry.to_dict())

        self.assertEqual(restored, self.entry)
        self.assertIsNot(restored, self.entry)

    # 5. JSON 序列化与反序列化
    def test_json_roundtrip(self):
        text = json.dumps(
            self.entry.to_dict(),
            ensure_ascii=False
        )

        restored = Entry.from_dict(json.loads(text))

        self.assertEqual(restored, self.entry)

    # 6. 默认隐藏密码
    def test_password_repr(self):
        self.assertNotIn(
            self.entry.password,
            repr(self.entry)
        )

    # 7. 空网站名称
    def test_empty_website(self):
        with self.assertRaises(ValueError):
            Entry("", "user", "Test123")

    # 8. 纯空白用户名
    def test_empty_username(self):
        with self.assertRaises(ValueError):
            Entry("GitHub", "   ", "Test123")

    # 9. 空密码
    def test_empty_password(self):
        with self.assertRaises(ValueError):
            Entry("GitHub", "user", "")

    # 10. 错误的数据类型
    def test_invalid_type(self):
        with self.assertRaises(TypeError):
            Entry(123, "user", "Test123")

    # 11. 密码中的空格必须完整保留
    def test_password_spaces(self):
        entry = Entry("GitHub", "user", " Test123 ")

        self.assertEqual(entry.password, " Test123 ")

    # 12. 反序列化时仍然执行数据校验
    def test_invalid_from_dict(self):
        data = {
            "website": "",
            "username": "user",
            "password": "Test123"
        }

        with self.assertRaises(ValueError):
            Entry.from_dict(data)


if __name__ == "__main__":
    unittest.main()