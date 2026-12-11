# PasswordManager

一个基于 Python 和 Fernet 的本地密码管理器，提供浏览器图形界面和命令行入口。用户通过主密码解锁密码库，管理网站账号、账户密码和备注。整份密码库加密后存入本地文件。

## 功能与设计

- 首次启动设置主密码，后续通过登录解锁，支持新增、查看、搜索、修改和删除条目。
- 列表以星号遮蔽密码，选中记录后可以查看详情。新增或修改账户密码时显示强度和改进建议。
- 使用 PBKDF2-HMAC-SHA256 从主密码与 16 字节随机盐派生密钥，使用 Fernet 对整个 JSON 认证加密。保存通过临时文件和原子替换完成，失败时尝试回滚。

```text
app.py / web_app.py → checker.py
                    → vault.py → models.py
                               → crypto_engine.py → pbkdf2.py
```

## 运行

Windows 双击启动：

- **网页图形界面**：[start_web.cmd](start_web.cmd) 启动本地服务并打开浏览器。页面支持鼠标跟随高光、点击波纹和减少动态效果设置。使用结束后，在启动窗口按 Ctrl+C 停止服务。
- **命令行**：[start_cli.bat](start_cli.bat) 启动 `app.py`，在终端里操作密码库。

启动器使用 Python 3.11 或更新版本，首次运行会创建 `.venv` 并按需联网安装依赖。也可以在仓库根目录手动启动。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe web_app.py
# 或启动命令行
.\.venv\Scripts\python.exe app.py
```

第一次运行会创建 `data/`，并提示设置至少 15 个字符且评分不低于 70 的主密码。网页与命令行使用同一个 `data/`，请关闭其中一个入口后再使用另一个。程序生成的 `data/salt.bin` 和 `data/vault.dat` 应成对保管，它们由 Git 忽略。

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试覆盖加密存储、模型、密码评分、命令行和本地网页接口。涉及存储的测试使用临时目录。根目录的 `test_fernet.py` 是早期教学实验，`tests/` 是自动化测试入口。

## 项目文档

- [项目整体概述](docs/overview.md)
- [加密与存储维护说明](docs/maintenance.md)
- [开发知识总结](docs/learning-notes.md)
- [测试学习笔记](tests/README.md)

项目按单进程运行设计。CLI 连续三次登录失败后退出，网页对连续失败进行限流，并在闲置 10 分钟后自动锁定。密码评分属于启发式规则。当前缺少安全内存擦除和密文回放防护。
