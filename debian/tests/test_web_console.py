"""Real HTTP/WebSocket/PTY behavior; only a disposable local shell is started."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import re
import hashlib
import io
import subprocess
import tarfile
import tempfile
import shutil
import sys
from unittest.mock import AsyncMock, patch
import unittest

try:
    from aiohttp import CookieJar, WSServerHandshakeError
    from aiohttp.test_utils import TestClient, TestServer
except ImportError:
    raise unittest.SkipTest("web console tests need python3-aiohttp or the isolated build/web-console/python tools")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "debian/web-console"))
sys.path.insert(0, str(ROOT / "debian/overlay/usr/local/lib/shield"))
spec = importlib.util.spec_from_file_location("shield_web_console", ROOT / "debian/web-console/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class WebConsoleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # HTTP/PTY unit tests do not require a downloaded Ghostty distribution.
        # A valid empty WASM module exercises serving/MIME/CSP; actual Ghostty
        # rendering and dependency integrity have separate browser/VM checks.
        self.assets = tempfile.TemporaryDirectory()
        static = Path(self.assets.name) / 'static'
        shutil.copytree(ROOT / 'debian/web-console/static', static)
        (static / 'ghostty-vt.wasm').write_bytes(b'\0asm\x01\0\0\0')
        self.app = server.create_app("test-user", server.password_hash("test-password"),
                                     static)
        self.client = TestClient(TestServer(self.app), cookie_jar=CookieJar(unsafe=True))
        await self.client.start_server()
        self.origin = str(self.client.make_url("/")).rstrip("/")

    async def asyncTearDown(self):
        await self.client.close()
        self.assets.cleanup()

    async def login(self):
        response = await self.client.post("/api/login", json={"username": "test-user", "password": "test-password"},
                                          headers={"Origin": self.origin})
        self.assertEqual(response.status, 200)
        return response

    async def test_authentication_origin_and_host_boundaries(self):
        self.assertEqual((await self.client.get("/api/info")).status, 401)
        self.assertEqual((await self.client.get("/api/journal")).status, 401)
        for origin in [None, "https://untrusted.example"]:
            response = await self.client.post("/api/login", json={"username": "test-user", "password": "test-password"},
                                              headers={"Origin": origin} if origin else {})
            self.assertEqual(response.status, 403)
        self.assertEqual((await self.client.get("/", headers={"Host": "attacker.example:8080"})).status, 403)
        wrong = await self.client.post("/api/login", json={"username": "test-user", "password": "wrong"},
                                       headers={"Origin": self.origin})
        self.assertEqual(wrong.status, 401)
        response = await self.login()
        self.assertTrue(response.cookies[server.COOKIE]["httponly"])
        self.assertEqual(response.cookies[server.COOKIE]["samesite"], "Strict")
        self.assertEqual((await self.client.get("/api/info")).status, 200)
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/ws", headers={"Origin": "https://untrusted.example"})

    async def test_system_info_and_local_assets(self):
        await self.login()
        data = await (await self.client.get("/api/info")).json()
        self.assertGreater(data["uptime_seconds"], 0)
        self.assertGreater(data["memory"]["total"], 0)
        self.assertGreater(data["disk"]["total"], 0)
        self.assertEqual(data["username"], "test-user")
        wasm = await self.client.get("/ghostty-vt.wasm")
        self.assertEqual((await wasm.read())[:4], b"\0asm")
        self.assertIn("application/wasm", wasm.headers["Content-Type"])
        self.assertIn("frame-ancestors 'none'", wasm.headers["Content-Security-Policy"])
        self.assertEqual((await self.client.get("/server.py")).status, 404)

    async def test_media_upload_stream_and_boundaries(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as folder:
            library = Path(folder)
            (library / "Films").mkdir()
            (library / "shortcut").symlink_to(library / "Films")
            ready = {"available": True, "share_path": str(library),
                     "device_number": library.stat().st_dev}
            body = b"video" * 150_000
            headers = {"Origin": self.origin}
            params = {"folder": "Films/Series/Season 01", "name": "Film.mkv"}
            self.assertEqual((await self.client.post("/api/upload", headers=headers,
                                                     params=params, data=body)).status, 401)
            await self.login()
            self.assertEqual((await self.client.post("/api/upload", params=params, data=body)).status, 403)
            with patch.object(server.media_storage, "inspect", return_value=ready):
                response = await self.client.get("/api/upload")
                self.assertEqual(await response.json(), {"folders": ["Films"]})
                for parent, name in (("Films", "Series"), ("Films/Series", "Season 01")):
                    response = await self.client.post("/api/upload/folders", headers=headers,
                                                      params={"folder": parent}, json={"name": name})
                    self.assertEqual(response.status, 201, await response.text())
                    self.assertEqual((library / parent / name).stat().st_mode & 0o7777, 0o2770)
                    listing = await self.client.get("/api/upload", params={"folder": parent})
                    self.assertEqual(await listing.json(), {"folders": [name]})
                response = await self.client.post("/api/upload/folders", headers=headers,
                                                  params={"folder": "Films/Series"}, json={"name": "Season 01"})
                self.assertEqual(response.status, 409)
                for folder, status in (("Films/../Films", 400), ("shortcut/Series", 503)):
                    listing = await self.client.get("/api/upload", params={"folder": folder})
                    self.assertEqual(listing.status, status)
                    response = await self.client.post("/api/upload/folders", headers=headers,
                                                      params={"folder": folder}, json={"name": "bad"})
                    self.assertEqual(response.status, status)
                response = await self.client.post("/api/upload", headers=headers,
                                                  params=params, data=body)
                self.assertEqual(response.status, 201, await response.text())
                uploaded = library / params["folder"] / params["name"]
                self.assertEqual(uploaded.read_bytes(), body)
                response = await self.client.post("/api/upload", headers=headers,
                                                  params=params, data=b"changed")
                self.assertEqual(response.status, 409)
                self.assertEqual(uploaded.read_bytes(), body)
                for bad, code in (({"folder": "..", "name": "bad"}, 400),
                                  ({"folder": "shortcut", "name": "bad"}, 503),
                                  ({"name": "../outside"}, 400)):
                    response = await self.client.post("/api/upload", headers=headers,
                                                      params=bad, data=b"bad")
                    self.assertEqual(response.status, code)
            for media in ({"available": False, "reason": "Media missing"},
                          dict(ready, device_number=ready["device_number"] + 1)):
                with patch.object(server.media_storage, "inspect", return_value=media):
                    response = await self.client.post("/api/upload", headers=headers,
                                                      params={"name": "bad"}, data=body)
                    self.assertEqual(response.status, 503)
            self.assertEqual(sorted(p.name for p in library.rglob("*")),
                             ["Film.mkv", "Films", "Season 01", "Series", "shortcut"])

    async def test_concurrent_info_polls_share_one_snapshot(self):
        await self.login()
        with patch.object(server, "system_snapshot", new=AsyncMock(return_value={"probe": True})) as snapshot:
            responses = await asyncio.gather(*(self.client.get("/api/info") for _ in range(12)))
            self.assertTrue(all(r.status == 200 for r in responses))
            self.assertEqual(snapshot.await_count, 1)
            self.app[server.STATE]["info"].updated -= 6
            await self.client.get("/api/info")
            self.assertEqual(snapshot.await_count, 2)

    async def test_kernel_snapshot_is_authenticated_and_path_is_fixed(self):
        self.assertEqual((await self.client.get("/api/kernel")).status, 401)
        await self.login()
        with patch.object(server, "read_text", return_value="[0.000000] Booting Linux") as read:
            response = await self.client.get("/api/kernel")
            self.assertEqual(response.status, 200)
            self.assertIn("Booting Linux", await response.text())
            read.assert_called_once_with("/var/lib/shield-bootlogs/current-kernel.log")
        self.assertEqual((await self.client.get("/api/kernel?boot=../../etc/shadow")).status, 400)
        with patch.object(server, "read_text", return_value=""):
            self.assertEqual((await self.client.get("/api/kernel?boot=previous")).status, 404)

    async def test_previous_boot_download_is_authenticated_and_fixed_argument(self):
        self.assertEqual((await self.client.get("/api/journal?boot=previous")).status, 401)
        await self.login()
        with patch.object(server, "command", new=AsyncMock(return_value="previous-boot-marker")) as journal:
            response = await self.client.get("/api/journal?boot=previous")
            self.assertEqual(response.status, 200)
            self.assertIn("previous-boot-marker", await response.text())
            self.assertIn("--boot=-1", journal.call_args.args)
            self.assertEqual((await self.client.get("/api/journal?boot=--file=/etc/shadow")).status, 400)

    async def test_real_pty_resize_ctrl_c_logout_and_reaping(self):
        await self.login()
        ws = await self.client.ws_connect("/ws", headers={"Origin": self.origin})
        await ws.send_json({"type": "resize", "cols": 103, "rows": 37})
        # Split markers so merely echoed input cannot satisfy the output checks.
        await ws.send_json({"type": "input", "data": "printf 'PTY_%s\\n' READY; stty size; printf 'SHELL_PID=%s\\n' $$\n"})
        output = ""
        async with asyncio.timeout(8):
            while "PTY_READY" not in output or "37 103" not in output or not re.search(r"SHELL_PID=(\d+)", output):
                message = await ws.receive()
                self.assertIsInstance(message.data, bytes)
                output += message.data.decode(errors="replace")
        pid = int(re.search(r"SHELL_PID=(\d+)", output)[1])
        await ws.send_json({"type": "input", "data": "sleep 30\n"})
        await asyncio.sleep(0.1)
        await ws.send_json({"type": "input", "data": "\x03"})
        await asyncio.sleep(0.1)
        await ws.send_json({"type": "input", "data": "printf 'CTRL_%s\\n' OK\n"})
        async with asyncio.timeout(5):
            while "CTRL_OK" not in output:
                output += (await ws.receive()).data.decode(errors="replace")
        response = await self.client.post("/api/logout", json={}, headers={"Origin": self.origin})
        self.assertEqual(response.status, 200)
        await ws.close()
        async with asyncio.timeout(5):
            while Path(f"/proc/{pid}").exists():
                await asyncio.sleep(0.05)
        self.assertEqual((await self.client.get("/api/info")).status, 401)

    async def test_bad_resize_closes_socket_and_missing_auth_refused(self):
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/ws", headers={"Origin": self.origin})
        await self.login()
        ws = await self.client.ws_connect("/ws", headers={"Origin": self.origin})
        await ws.send_json({"type": "resize", "cols": 65536, "rows": -1})
        async with asyncio.timeout(5):
            while not ws.closed:
                await ws.receive()

    async def test_expired_session_and_rate_limit(self):
        await self.login()
        for session in self.app[server.STATE]["sessions"].values():
            session["expires"] = 0
        self.assertEqual((await self.client.get("/api/info")).status, 401)
        for _ in range(10):
            response = await self.client.post("/api/login", json={"username": "test-user", "password": "wrong"},
                                              headers={"Origin": self.origin})
        self.assertEqual(response.status, 429)


class WebConsoleHashTests(unittest.TestCase):
    def test_hash_validation_and_no_implicit_credential(self):
        first, second = server.password_hash("password"), server.password_hash("password")
        self.assertNotEqual(first, second)
        self.assertTrue(server.password_matches("password", first))
        self.assertFalse(server.password_matches("wrong", first))
        with self.assertRaises(ValueError):
            server.create_app("shield", "invalid")

    def test_password_config_is_private_and_failed_rotation_preserves_existing(self):
        import credentials
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "web-console.env"
            credentials.write_config(path, "shield", "first-password")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            original = path.read_bytes()
            with patch.object(credentials.os, "replace", side_effect=OSError("simulated I/O failure")):
                with self.assertRaises(OSError):
                    credentials.write_config(path, "shield", "new-password")
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(directory).iterdir()), [path])


class WebConsoleLayerTests(unittest.TestCase):
    def test_layer_merge_preserves_ownership_and_refuses_wrong_base_or_identity(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "build/web-console") as temporary:
            work = Path(temporary)
            base, layer = work / "base.tar", work / "layer.tar"
            def archive(path, entries):
                with tarfile.open(path, "w") as target:
                    for name, content, uid, mode in entries:
                        member = tarfile.TarInfo(name)
                        member.size = len(content)
                        member.uid = member.gid = uid
                        member.mode = mode
                        target.addfile(member, io.BytesIO(content))
            archive(base, [("usr/share/shield-build/packages.tsv", b"base\t1\n", 0, 0o644),
                           ("home/shield/keep", b"keep", 1000, 0o640),
                           ("usr/lib/obsolete", b"old", 0, 0o644)])
            archive(layer, [("etc/shield/web-console.env", b"hash-only", 0, 0o600)])
            (work / "before.tsv").write_bytes(b"base\t1\n")
            (work / "after.tsv").write_bytes(b"base\t1\npython3\t3\n")
            def checksum():
                (work / "SHA256SUMS").write_text("".join(
                    hashlib.sha256((work / n).read_bytes()).hexdigest() + "  " + n + "\n"
                    for n in ["layer.tar", "before.tsv", "after.tsv", "deleted-files.json"] if (work / n).exists()))
            checksum()
            args = ["python3", str(ROOT / "debian/apply-web-console-layer.py"), str(work),
                    "--base", str(base), "--output", str(work / "merged.tar")]
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with tarfile.open(work / "merged.tar") as merged:
                self.assertEqual(merged.getmember("home/shield/keep").uid, 1000)
                self.assertEqual(merged.getmember("etc/shield/web-console.env").mode, 0o600)
            # Existing output must never be overwritten.
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
            (work / "merged.tar").unlink()
            (work / "deleted-files.json").write_text('["usr/lib/obsolete"]')
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
            checksum()
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with tarfile.open(work / "merged.tar") as merged:
                self.assertNotIn("usr/lib/obsolete", merged.getnames())
                self.assertEqual(merged.extractfile("home/shield/keep").read(), b"keep")
            (work / "merged.tar").unlink()
            (work / "before.tsv").write_bytes(b"base\twrong\n")
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
            (work / "before.tsv").write_bytes(b"base\t1\n")
            archive(layer, [("etc/ssh/ssh_host_ed25519_key", b"forbidden", 0, 0o600)])
            checksum()
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
