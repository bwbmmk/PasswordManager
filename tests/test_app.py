"""App 初始化、登录、业务交互及异常处理测试。"""

import unittest

from io import StringIO
from pathlib import Path
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import App
from models import Entry


class TestApp(unittest.TestCase):

    def setUp(self) -> None:
        # 创建独立的临时测试目录
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        self.base_dir = Path(self.tmp.name)

        # 全部使用虚构的测试密码
        self.master_pwd = "K7#mQ2@vL9$xP4z"
        self.account_pwd = "Z8!nR3#sT6@wY2q"

        # 捕获程序输出，避免测试时打印大量菜单
        self.output = StringIO()

        self.enterContext(
            redirect_stdout(self.output)
        )

        self.app = self._new_app()

    # ========== 测试辅助方法 ==========

    def _new_app(self):
        """创建使用临时数据目录的 App 对象。"""

        with patch(
            "app.__file__",
            str(self.base_dir / "app.py")
        ):
            return App()

    def _init_vault(self):
        """自动初始化测试密码库。"""

        with patch(
            "app.getpass",
            side_effect=[
                self.master_pwd,
                self.master_pwd
            ]
        ):
            self.assertTrue(self.app._initialize())

    def _add_sample(self):
        """向密码库添加一条测试记录并保存。"""

        vault = self.app._require_vault()

        entry = Entry(
            "GitHub",
            "user1",
            self.account_pwd,
            "测试账号"
        )

        self.assertTrue(vault.add(entry))
        vault.save()

        return entry

    # ========== 初始化测试 ==========

    # 1. 新建 App 时尚未解锁
    def test_initial_state(self):
        self.assertIsNone(self.app._vault)
        self.assertFalse(self.app._is_initialized())

        self.assertTrue(self.app._data_dir.exists())

    # 2. 两次主密码不一致
    def test_password_mismatch(self):
        with patch(
            "app.getpass",
            side_effect=["PasswordA", "PasswordB"]
        ):
            self.assertFalse(self.app._initialize())

        self.assertIsNone(self.app._vault)
        self.assertFalse(self.app._salt_path.exists())
        self.assertFalse(self.app._vault_path.exists())

    # 3. 拒绝弱主密码
    def test_weak_master_password(self):
        with patch(
            "app.getpass",
            return_value="123456"
        ):
            self.assertFalse(self.app._initialize())

        self.assertFalse(self.app._salt_path.exists())
        self.assertFalse(self.app._vault_path.exists())

    # 4. 正常初始化
    def test_initialize_success(self):
        self._init_vault()

        self.assertTrue(self.app._is_initialized())
        self.assertIsNotNone(self.app._vault)

        self.assertTrue(self.app._salt_path.exists())
        self.assertTrue(self.app._vault_path.exists())

        self.assertEqual(
            len(self.app._salt_path.read_bytes()),
            16
        )

        self.assertEqual(
            self.app._vault.get_all(),
            []
        )

    # 5. 禁止重复初始化
    def test_duplicate_initialize(self):
        self._init_vault()

        old_salt = self.app._salt_path.read_bytes()
        old_token = self.app._vault_path.read_bytes()

        with patch("app.getpass") as mock_input:
            self.assertFalse(self.app._initialize())
            mock_input.assert_not_called()

        self.assertEqual(
            self.app._salt_path.read_bytes(),
            old_salt
        )

        self.assertEqual(
            self.app._vault_path.read_bytes(),
            old_token
        )

    # 6. 盐文件丢失
    def test_missing_salt(self):
        self._init_vault()

        self.app._salt_path.unlink()

        with self.assertRaises(ValueError):
            self.app._is_initialized()

    # 7. 密码库文件丢失
    def test_missing_vault(self):
        self._init_vault()

        self.app._vault_path.unlink()

        with self.assertRaises(ValueError):
            self.app._is_initialized()

    # 8. 盐文件格式错误
    def test_invalid_salt(self):
        self._init_vault()

        self.app._salt_path.write_bytes(b"invalid")

        new_app = self._new_app()

        with self.assertRaises(ValueError):
            new_app._login()

        self.assertIsNone(new_app._vault)

    # ========== 登录测试 ==========

    # 9. 正确主密码登录
    def test_login_success(self):
        self._init_vault()
        self._add_sample()

        new_app = self._new_app()

        with patch(
            "app.getpass",
            return_value=self.master_pwd
        ):
            self.assertTrue(new_app._login())

        self.assertIsNotNone(new_app._vault)

        self.assertEqual(
            new_app._vault.get_all(),
            self.app._vault.get_all()
        )

    # 10. 第一次输错，第二次成功
    def test_login_retry(self):
        self._init_vault()

        new_app = self._new_app()

        with patch(
            "app.getpass",
            side_effect=[
                "WrongPassword",
                self.master_pwd
            ]
        ) as mock_input:

            self.assertTrue(new_app._login())

            self.assertEqual(mock_input.call_count, 2)

    # 11. 连续输错三次
    def test_login_failure(self):
        self._init_vault()

        old_salt = self.app._salt_path.read_bytes()
        old_token = self.app._vault_path.read_bytes()

        new_app = self._new_app()

        with patch(
            "app.getpass",
            return_value="WrongPassword"
        ) as mock_input:

            self.assertFalse(new_app._login())

            self.assertEqual(mock_input.call_count, 3)

        self.assertIsNone(new_app._vault)

        # 登录失败不应修改原文件
        self.assertEqual(
            new_app._salt_path.read_bytes(),
            old_salt
        )

        self.assertEqual(
            new_app._vault_path.read_bytes(),
            old_token
        )

    # ========== 新增功能测试 ==========

    # 12. 正常新增账号
    def test_add_entry(self):
        self._init_vault()

        with patch(
            "builtins.input",
            side_effect=[
                "GitHub",
                "user1",
                "测试账号"
            ]
        ), patch(
            "app.getpass",
            return_value=self.account_pwd
        ):
            self.app._add()

        records = self.app._vault.get_all()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].website, "GitHub")
        self.assertEqual(records[0].username, "user1")
        self.assertEqual(records[0].password, self.account_pwd)

        # 重新加载，验证已经保存到磁盘
        self.app._vault.load()

        self.assertEqual(
            self.app._vault.get_all(),
            records
        )

    # 13. 拒绝重复条目
    def test_add_duplicate(self):
        self._init_vault()
        self._add_sample()

        with patch(
            "builtins.input",
            side_effect=[
                "GitHub",
                "user1",
                "重复账号"
            ]
        ), patch(
            "app.getpass",
            return_value=self.account_pwd
        ):
            self.app._add()

        self.assertEqual(
            len(self.app._vault.get_all()),
            1
        )

    # 14. 用户拒绝保存弱密码
    def test_cancel_weak_password(self):
        self._init_vault()

        with patch(
            "builtins.input",
            side_effect=[
                "GitHub",
                "user1",
                "测试账号",
                "n"
            ]
        ), patch(
            "app.getpass",
            return_value="123456"
        ):
            self.app._add()

        self.assertEqual(
            self.app._vault.get_all(),
            []
        )

    # ========== 修改与删除测试 ==========

    # 15. 修改密码并清空备注
    def test_update_entry(self):
        self._init_vault()
        self._add_sample()

        new_password = "R4#fN8!uJ2@qW7s"

        with patch(
            "builtins.input",
            side_effect=[
                "GitHub",  # 原网站
                "user1",   # 原用户名
                "",        # 保留网站
                "",        # 保留用户名
                "/clear"   # 清空备注
            ]
        ), patch(
            "app.getpass",
            return_value=new_password
        ):
            self.app._update()

        records = self.app._vault.get_all()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].website, "GitHub")
        self.assertEqual(records[0].username, "user1")
        self.assertEqual(records[0].password, new_password)
        self.assertEqual(records[0].note, "")

        self.app._vault.load()

        self.assertEqual(
            self.app._vault.get_all(),
            records
        )

    # 16. 取消删除
    def test_cancel_delete(self):
        self._init_vault()
        self._add_sample()

        with patch(
            "builtins.input",
            side_effect=[
                "GitHub",
                "user1",
                "n"
            ]
        ):
            self.app._delete()

        self.assertEqual(
            len(self.app._vault.get_all()),
            1
        )

    # 17. 确认删除
    def test_delete_entry(self):
        self._init_vault()
        self._add_sample()

        with patch(
            "builtins.input",
            side_effect=[
                "GitHub",
                "user1",
                "y"
            ]
        ):
            self.app._delete()

        self.assertEqual(
            self.app._vault.get_all(),
            []
        )

        self.app._vault.load()

        self.assertEqual(
            self.app._vault.get_all(),
            []
        )

    # ========== 查询与展示测试 ==========

    # 18. 默认隐藏密码
    def test_hidden_password(self):
        self._init_vault()
        self._add_sample()

        with patch(
            "builtins.input",
            return_value="0"
        ):
            self.app._show_all()

        output = self.output.getvalue()

        self.assertIn("GitHub", output)
        self.assertIn("********", output)
        self.assertNotIn(self.account_pwd, output)

    # 19. 主动选择后显示密码
    def test_reveal_password(self):
        self._init_vault()
        self._add_sample()

        with patch(
            "builtins.input",
            return_value="1"
        ):
            self.app._show_all()

        self.assertIn(
            self.account_pwd,
            self.output.getvalue()
        )

    # 20. 搜索记录
    def test_search_entry(self):
        self._init_vault()
        self._add_sample()

        with patch(
            "builtins.input",
            side_effect=["git", "0"]
        ):
            self.app._search()

        output = self.output.getvalue()

        self.assertIn("GitHub", output)
        self.assertNotIn(self.account_pwd, output)

    # ========== 异常与回滚测试 ==========

    # 21. 保存失败时自动回滚
    def test_save_rollback(self):
        self._init_vault()

        old_entry = self._add_sample()
        vault = self.app._require_vault()

        old_token = self.app._vault_path.read_bytes()

        vault.add(
            Entry("QQ", "user2", "Test456")
        )

        with patch(
            "vault.os.replace",
            side_effect=OSError("模拟磁盘写入失败")
        ):
            self.assertFalse(
                self.app._save_changes()
            )

        # 原始磁盘数据未被修改
        self.assertEqual(
            self.app._vault_path.read_bytes(),
            old_token
        )

        # 内存数据已经回滚
        self.assertEqual(
            vault.get_all(),
            [old_entry]
        )

    # 22. 回滚失败时停止操作
    def test_rollback_failure(self):
        self._init_vault()

        vault = self.app._require_vault()

        with patch.object(
            vault,
            "save",
            side_effect=OSError("保存失败")
        ), patch.object(
            vault,
            "load",
            side_effect=OSError("回滚失败")
        ):
            with self.assertRaises(RuntimeError):
                self.app._save_changes()

        self.assertIsNone(self.app._vault)

    # 23. 初始化失败时清理文件
    def test_initialize_failure_cleanup(self):
        with patch(
            "app.getpass",
            return_value=self.master_pwd
        ), patch(
            "vault.os.replace",
            side_effect=OSError("初始化保存失败")
        ):
            with self.assertRaises(OSError):
                self.app._initialize()

        self.assertIsNone(self.app._vault)
        self.assertFalse(self.app._salt_path.exists())
        self.assertFalse(self.app._vault_path.exists())

        tmp_path = Path(
            str(self.app._vault_path) + ".tmp"
        )

        self.assertFalse(tmp_path.exists())

    # ========== 程序运行与退出测试 ==========

    # 24. 正常退出后解除密码库引用
    def test_run_exit(self):
        self._init_vault()

        new_app = self._new_app()

        with patch(
            "app.getpass",
            return_value=self.master_pwd
        ), patch(
            "builtins.input",
            return_value="0"
        ):
            new_app.run()

        self.assertIsNone(new_app._vault)

    # 25. Ctrl+C 异常退出
    def test_keyboard_interrupt(self):
        self._init_vault()

        new_app = self._new_app()

        with patch(
            "app.getpass",
            return_value=self.master_pwd
        ), patch(
            "builtins.input",
            side_effect=KeyboardInterrupt
        ):
            new_app.run()

        self.assertIsNone(new_app._vault)

    # 26. 登录失败时禁止进入菜单
    def test_failed_login_no_menu(self):
        self._init_vault()

        new_app = self._new_app()

        with patch(
            "app.getpass",
            return_value="WrongPassword"
        ), patch.object(
            new_app,
            "_menu"
        ) as mock_menu:

            new_app.run()

            mock_menu.assert_not_called()

        self.assertIsNone(new_app._vault)

    # 27. 未解锁时禁止访问密码库
    def test_require_vault(self):
        with self.assertRaises(ValueError):
            self.app._require_vault()


if __name__ == "__main__":
    unittest.main()