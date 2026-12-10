# PasswordManager

一个基于 Python 和 Fernet 的本地命令行密码管理器，也是面向对象程序设计课程项目。用户通过主密码解锁密码库，管理网站账号、账户密码和备注。整份密码库加密后存入本地文件。

## 功能与设计

- 首次启动设置主密码，后续通过登录解锁，支持新增、查看、搜索、修改和删除条目。
- 列表以星号遮蔽密码，选中记录后可以查看详情。新增或修改账户密码时显示强度和改进建议。
- 使用 PBKDF2-HMAC-SHA256 从主密码与 16 字节随机盐派生密钥，使用 Fernet 对整个 JSON 认证加密。保存通过临时文件和原子替换完成，失败时尝试回滚。

```text
app.py → checker.py
       → vault.py → models.py
                  → crypto_engine.py → pbkdf2.py
```

## 运行

已验证的环境为 Windows PowerShell 和 Python 3.14。在仓库根目录执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

第一次运行会创建 `data/`，并提示设置至少 15 个字符且评分不低于 70 的主密码。演示请使用虚构记录。程序生成的 `data/salt.bin` 和 `data/vault.dat` 应成对保管，它们由 Git 忽略。

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

五个模块共 88 个测试方法，覆盖密钥与密文、模型校验、库操作、评分规则及 CLI。用于发布的副本在独立 Python 3.14 环境中安装依赖后重新运行了全部测试，88 项均通过。涉及存储的测试使用临时目录。根目录的 `test_fernet.py` 是早期教学实验，`tests/` 是自动化测试入口。

## 原定团队分工

| 成员 | 负责内容 |
| --- | --- |
| A | 资料调研、课程报告与排版。 |
| B | 截图、演示 PPT、操作手册与答辩。 |
| C | 加解密、盐与密钥派生、加密文件存储和密码库 CRUD。 |
| D | 数据模型、密码强度检测与 CLI 交互。 |
| E | UML 类图、代码分析、测试与检查。 |

分工来自选题阶段的计划。开发记录显示自动化测试代码由 AI 协助编写。队员 C 的交接说明记录了对应模块及已验证事项。

## 项目文档

- [项目整体概述](docs/overview.md)
- [队员 C 交接](docs/member-c.md)
- [开发知识总结](docs/learning-notes.md)
- [测试学习笔记](tests/README.md)

项目面向单进程课程演示。三次登录限制只作用于 CLI，密码评分属于启发式规则。当前缺少自动锁定、安全内存擦除和密文回放防护。
