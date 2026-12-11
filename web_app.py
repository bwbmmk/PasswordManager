"""本机网页入口。复用原有加密与密码库，HTTP 服务仅监听 127.0.0.1。"""
import argparse
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import time
from urllib.parse import urlsplit
import webbrowser

from checker import PasswordChecker
from crypto_engine import FernetCipher
from models import Entry
from vault import PasswordVault

WEB_DIR = Path(__file__).resolve().parent / "web"


class WebError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class WebVault:
    """一个本地服务仅允许一个已解锁会话；没有凭据写入浏览器存储。"""
    def __init__(self, directory):
        self.directory = Path(directory)
        self.salt_path = self.directory / "salt.bin"
        self.vault_path = self.directory / "vault.dat"
        self.csrf = secrets.token_urlsafe(32)
        self.vault = None
        self.session = None
        self.touched = 0
        self.failures = 0
        self.retry_at = 0

    def initialized(self):
        salt, vault = self.salt_path.exists(), self.vault_path.exists()
        if salt != vault:
            raise WebError("密码库文件不完整，请检查 data 中的盐和密文是否配对。")
        return salt and vault

    def authorized(self, session, touch=True):
        valid = bool(session and self.session and secrets.compare_digest(session, self.session))
        if valid and time.monotonic() - self.touched > 600:
            self.lock()
            valid = False
        if valid and touch:
            self.touched = time.monotonic()
        return valid

    def lock(self):
        self.vault = None
        self.session = None

    def unlock(self, vault):
        self.vault = vault
        self.session = secrets.token_urlsafe(32)
        self.touched = time.monotonic()
        self.failures = 0
        self.retry_at = 0
        return self.session

    def initialize(self, password, confirm):
        if self.initialized():
            raise WebError("密码库已存在，请使用主密码解锁。", 409)
        if password != confirm:
            raise WebError("两次输入的主密码不一致。")
        score, _ = PasswordChecker.check(password)
        if len(password) < 15 or score < 70:
            raise WebError("主密码至少需要 15 个字符，且强度评分至少为 70 分。")
        self.directory.mkdir(parents=True, exist_ok=True)
        created = False
        try:
            salt = secrets.token_bytes(16)
            with self.salt_path.open("xb") as stream:
                created = True
                stream.write(salt)
                stream.flush()
                os.fsync(stream.fileno())
            vault = PasswordVault(FernetCipher(password, salt), str(self.vault_path))
            vault.save()
        finally:
            if created and not self.vault_path.exists():
                self.salt_path.unlink(missing_ok=True)
        return self.unlock(vault)

    def login(self, password):
        if not self.initialized():
            raise WebError("请先创建密码库。")
        if time.monotonic() < self.retry_at:
            raise WebError("连续三次解锁失败，请在 30 秒后重试。", 429)
        salt = self.salt_path.read_bytes()
        if len(salt) != 16:
            raise WebError("盐文件格式错误或已损坏。")
        vault = PasswordVault(FernetCipher(password, salt), str(self.vault_path))
        try:
            vault.load()
        except (ValueError, TypeError, KeyError):
            self.failures += 1
            if self.failures >= 3:
                self.failures = 0
                self.retry_at = time.monotonic() + 30
                raise WebError("连续三次解锁失败，请在 30 秒后重试。", 429)
            raise WebError(f"主密码错误，或文件已被篡改。还可尝试 {3 - self.failures} 次。", 401)
        return self.unlock(vault)

    def require_vault(self, session):
        if not self.authorized(session):
            raise WebError("密码库已锁定，请重新解锁。", 401)
        return self.vault

    def entries(self, session):
        vault = self.require_vault(session)
        records = []
        for entry in vault.get_all():
            score, suggestions = PasswordChecker.check(entry.password)
            records.append(dict(website=entry.website, username=entry.username, note=entry.note,
                                score=score, level=PasswordChecker.get_level(score), suggestions=suggestions))
        return records

    def find(self, session, target):
        vault = self.require_vault(session)
        for entry in vault.get_all():
            if entry.website == target.get("website") and entry.username == target.get("username"):
                return entry
        raise WebError("记录已不存在，请刷新列表。", 404)

    def change(self, session, action, data):
        vault = self.require_vault(session)
        # 每次写入前重载，兼容顺序使用原 CLI 后的变化。请勿同时操作两个入口。
        try:
            vault.load()
        except (ValueError, TypeError, KeyError):
            self.lock()
            raise WebError("磁盘密码库已变化或损坏，请重新解锁。", 401)
        if action == "delete":
            target = data.get("target", {})
            self.find(session, target)
            changed = vault.delete(target["website"], target["username"])
        else:
            entry = Entry(**data["entry"])
            if action == "add":
                changed = vault.add(entry)
            else:
                target = data.get("target", {})
                self.find(session, target)
                changed = vault.update(target["website"], target["username"], entry)
        if not changed:
            raise WebError("同一网站与用户名的记录已存在。", 409)
        try:
            vault.save()
        except OSError:
            try:
                vault.load()
            except (OSError, ValueError, TypeError, KeyError):
                self.lock()
            raise WebError("保存失败，本次操作未完成。请检查目录权限后重试。", 500)


def create_server(service, port=8765):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # 不记录 URL、请求正文或账户数据。

        def send(self, status, data, content_type="application/json; charset=utf-8", session=None):
            if isinstance(data, (dict, list)):
                data = json.dumps(data, ensure_ascii=False).encode("utf-8")
            elif isinstance(data, str):
                data = data.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            if session is not None:
                self.send_header("Set-Cookie", f"pm_session={session}; HttpOnly; SameSite=Strict; Path=/" + ("; Max-Age=0" if not session else ""))
            self.end_headers()
            self.wfile.write(data)

        def validate_host(self):
            expected = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != expected:
                raise WebError("仅允许从本机地址访问。", 403)
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + expected:
                raise WebError("请求来源不被允许。", 403)
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                raise WebError("不允许跨站请求。", 403)

        def session_cookie(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get("Cookie", ""))
                return cookie["pm_session"].value if "pm_session" in cookie else ""
            except Exception:
                return ""

        def do_GET(self):
            try:
                self.validate_host()
                path = urlsplit(self.path).path
                session = self.session_cookie()
                if path == "/api/status":
                    self.send(200, dict(initialized=service.initialized(), unlocked=service.authorized(session, touch=False),
                                        csrf=service.csrf))
                elif path == "/api/entries":
                    self.send(200, dict(entries=service.entries(session)))
                else:
                    files = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
                    if path not in files:
                        raise WebError("页面不存在。", 404)
                    name, mime = files[path]
                    self.send(200, (WEB_DIR / name).read_bytes(), mime + "; charset=utf-8")
            except WebError as error:
                self.send(error.status, dict(error=str(error)))
            except OSError:
                self.send(500, dict(error="无法读取本机文件，请检查目录权限与文件是否完整。"))

        def do_POST(self):
            try:
                self.validate_host()
                if not secrets.compare_digest(self.headers.get("X-CSRF-Token", ""), service.csrf):
                    raise WebError("页面凭证已失效，请刷新后重试。", 403)
                if self.headers.get_content_type() != "application/json":
                    raise WebError("请求格式错误。", 415)
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 65536:
                    # 消费有界的超限正文，避免 Windows 在关闭未读连接时重置响应。
                    # 无论声明多大，最多读取 64 KiB + 1，不为巨大请求分配内存。
                    if length > 0:
                        self.connection.settimeout(5)
                        self.rfile.read(min(length, 65537))
                    raise WebError("输入内容过长。", 413)
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise WebError("请求格式错误。")
                path = urlsplit(self.path).path
                session = self.session_cookie()
                if path in ("/api/initialize", "/api/login"):
                    if path == "/api/initialize":
                        new_session = service.initialize(data["password"], data["confirm"])
                    else:
                        new_session = service.login(data["password"])
                    self.send(200, dict(ok=True), session=new_session)
                elif path == "/api/lock":
                    service.require_vault(session)
                    service.lock()
                    self.send(200, dict(ok=True), session="")
                elif path == "/api/touch":
                    service.require_vault(session)
                    self.send(200, dict(ok=True))
                elif path == "/api/check":
                    score, suggestions = PasswordChecker.check(data["password"])
                    self.send(200, dict(score=score, level=PasswordChecker.get_level(score), suggestions=suggestions))
                elif path == "/api/reveal":
                    entry = service.find(session, data)
                    self.send(200, dict(password=entry.password))
                elif path in ("/api/add", "/api/update", "/api/delete"):
                    service.change(session, path.rsplit("/", 1)[-1], data)
                    self.send(200, dict(ok=True))
                else:
                    raise WebError("接口不存在。", 404)
            except WebError as error:
                self.send(error.status, dict(error=str(error)))
            except (ValueError, TypeError, KeyError, AttributeError):
                self.send(400, dict(error="请检查输入内容，所有记录字段都必须是字符串且必填项不能为空。"))
            except OSError:
                self.send(500, dict(error="文件操作失败，请检查 data 目录权限与可用空间。"))

    server = HTTPServer(("127.0.0.1", port), Handler)
    server.timeout = 1
    return server


def main():
    parser = argparse.ArgumentParser(description="本地密码管理器图形界面")
    parser.add_argument("--port", type=int, default=8765, help="本机端口，0 表示自动分配")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args()
    service = WebVault(Path(__file__).resolve().parent / "data")
    try:
        server = create_server(service, args.port)
    except OSError:
        print("启动失败：端口可能已占用。可用 --port 0 自动选择空闲端口。", flush=True)
        return 1
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"图形界面已启动：{url}", flush=True)
    print("本地模式：沿用项目 data/ 中的加密密码库。", flush=True)
    print("请保留此窗口。按 Ctrl+C 停止服务。", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.lock()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
