"""网页接口端到端测试：只使用临时目录和虚构数据。"""
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch

from crypto_engine import FernetCipher
from vault import PasswordVault
from web_app import create_server, WebVault

MASTER = "FakeOnly!M7#qR2@vL9"
PASSWORD = "FakeOnly!T7#rQ4@vL8"


class TestWeb(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.service = WebVault(Path(self.temp.name) / "data")
        self.server = create_server(self.service, 0)
        self.thread = Thread(target=lambda: self.server.serve_forever(poll_interval=0.01), daemon=True)
        self.thread.start()
        self.cookie = ""

    def tearDown(self):
        self.server.shutdown()
        self.thread.join(timeout=3)
        self.server.server_close()
        self.temp.cleanup()

    def request(self, path, data=None, headers=None, raw=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        request_headers = {"X-CSRF-Token": self.service.csrf, "Content-Type": "application/json", "Cookie": self.cookie}
        request_headers.update(headers or {})
        body = raw if raw is not None else json.dumps(data).encode() if data is not None else None
        connection.request("POST" if body is not None else "GET", path, body=body, headers=request_headers)
        response = connection.getresponse()
        content = response.read()
        if response.getheader("Set-Cookie"):
            self.cookie = response.getheader("Set-Cookie").split(";", 1)[0]
        status, result_headers = response.status, dict(response.getheaders())
        connection.close()
        result = json.loads(content) if "application/json" in result_headers.get("Content-Type", "") else content
        return status, result, result_headers

    def initialize(self):
        self.assertEqual(self.request("/api/initialize", {"password": MASTER, "confirm": MASTER})[0], 200)

    def entry(self, **kwargs):
        return dict(website="虚构站点", username="demo_user", password=PASSWORD, note="虚构备注", **kwargs)

    def test_status_does_not_create_data(self):
        status, data, _ = self.request("/api/status")
        self.assertEqual(status, 200)
        self.assertFalse(data["initialized"])
        self.assertFalse(self.service.directory.exists())

    def test_initialize_lock_and_login_are_compatible_with_original_vault(self):
        self.initialize()
        vault = PasswordVault(FernetCipher(MASTER, self.service.salt_path.read_bytes()), str(self.service.vault_path))
        vault.load()
        self.assertEqual(vault.get_all(), [])
        self.assertEqual(self.request("/api/lock", {})[0], 200)
        self.assertEqual(self.request("/api/entries")[0], 401)
        self.assertEqual(self.request("/api/login", {"password": MASTER})[0], 200)

    def test_master_password_policy_and_confirmation(self):
        for password, confirm in (("Password123!", "Password123!"), (MASTER, "different")):
            with self.subTest(password=password):
                self.assertEqual(self.request("/api/initialize", {"password": password, "confirm": confirm})[0], 400)
                self.assertFalse(self.service.salt_path.exists())

    def test_existing_database_not_overwritten(self):
        self.initialize()
        before = self.service.vault_path.read_bytes()
        self.assertEqual(self.request("/api/initialize", {"password": MASTER, "confirm": MASTER})[0], 409)
        self.assertEqual(before, self.service.vault_path.read_bytes())

    def test_crud_persistence_and_no_plain_password_in_list(self):
        self.initialize()
        entry = self.entry()
        self.assertEqual(self.request("/api/add", {"entry": entry})[0], 200)
        status, records, _ = self.request("/api/entries")
        self.assertEqual(status, 200)
        self.assertNotIn("password", records["entries"][0])
        target = dict(website=entry["website"], username=entry["username"])
        self.assertEqual(self.request("/api/reveal", target)[1]["password"], PASSWORD)
        updated = dict(entry, website="已修改", note="更新备注")
        self.assertEqual(self.request("/api/update", {"target": target, "entry": updated})[0], 200)
        self.assertNotIn(PASSWORD.encode(), self.service.vault_path.read_bytes())
        self.request("/api/lock", {})
        self.request("/api/login", {"password": MASTER})
        self.assertEqual(self.request("/api/entries")[1]["entries"][0]["note"], "更新备注")
        self.assertEqual(self.request("/api/delete", {"target": dict(website="已修改", username=entry["username"])})[0], 200)
        self.assertEqual(self.request("/api/entries")[1]["entries"], [])

    def test_duplicate_and_missing_target(self):
        self.initialize()
        self.request("/api/add", {"entry": self.entry()})
        self.assertEqual(self.request("/api/add", {"entry": self.entry()})[0], 409)
        self.assertEqual(self.request("/api/reveal", {"website": "不存在", "username": "nobody"})[0], 404)

    def test_weak_account_can_be_saved_with_warning(self):
        self.initialize()
        entry = dict(self.entry(), password="Password123!")
        self.assertEqual(self.request("/api/add", {"entry": entry})[0], 200)
        self.assertEqual(self.request("/api/entries")[1]["entries"][0]["level"], "弱")

    def test_private_endpoints_require_session(self):
        self.initialize()
        self.cookie = ""
        for path, data in (("/api/entries", None), ("/api/reveal", {}), ("/api/add", {"entry": self.entry()}), ("/api/delete", {"target": {}})):
            with self.subTest(path=path):
                self.assertEqual(self.request(path, data)[0], 401)

    def test_csrf_token_required(self):
        self.assertEqual(self.request("/api/check", {"password": "abc"}, {"X-CSRF-Token": "wrong"})[0], 403)

    def test_cross_origin_and_wrong_host_rejected(self):
        for headers in ({"Origin": "https://other.example.invalid"}, {"Host": "other.example.invalid"}, {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("/api/status", headers=headers)[0], 403)

    def test_bad_input_and_body_limit(self):
        self.assertEqual(self.request("/api/check", raw=b"not json")[0], 400)
        self.assertEqual(self.request("/api/check", raw=b"x" * 65537)[0], 413)
        self.assertEqual(self.request("/api/check", {"password": 1})[0], 400)

    def test_three_failures_throttle_then_allow_retry(self):
        self.initialize()
        self.request("/api/lock", {})
        for expected in (401, 401, 429):
            self.assertEqual(self.request("/api/login", {"password": "WrongDemoOnly!"})[0], expected)
        self.assertEqual(self.request("/api/login", {"password": MASTER})[0], 429)
        self.service.retry_at = 0
        self.assertEqual(self.request("/api/login", {"password": MASTER})[0], 200)

    def test_idle_expiry_and_status_polling_does_not_extend_session(self):
        self.initialize()
        before = self.service.touched
        self.request("/api/status")
        self.assertEqual(self.service.touched, before)
        self.service.touched = time.monotonic() - 601
        self.assertFalse(self.request("/api/status")[1]["unlocked"])
        self.assertEqual(self.request("/api/entries")[0], 401)

    def test_real_activity_renews_session(self):
        self.initialize()
        self.service.touched = time.monotonic() - 100
        self.assertEqual(self.request("/api/touch", {})[0], 200)
        self.assertLess(time.monotonic() - self.service.touched, 2)

    def test_tampered_file_rejected(self):
        self.initialize()
        self.request("/api/lock", {})
        self.service.vault_path.write_bytes(b"invalid-fake-ciphertext")
        self.assertEqual(self.request("/api/login", {"password": MASTER})[0], 401)

    def test_save_failure_rolls_back(self):
        self.initialize()
        with patch("vault.os.replace", side_effect=OSError("simulated")):
            self.assertEqual(self.request("/api/add", {"entry": self.entry()})[0], 500)
        self.assertEqual(self.request("/api/entries")[1]["entries"], [])

    def test_demo_endpoint_is_not_published(self):
        self.assertEqual(self.request("/api/demo-login", {})[0], 404)
        self.assertFalse(self.service.directory.exists())

    def test_static_assets_and_sensitive_paths(self):
        for path in ("/", "/app.js", "/style.css"):
            status, _, headers = self.request(path)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for path in ("/data/vault.dat", "/data/salt.bin", "/../web_app.py"):
            self.assertEqual(self.request(path)[0], 404)
