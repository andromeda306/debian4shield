#!/usr/bin/python3
"""Small authenticated LAN console. Run as the configured unprivileged admin."""
import asyncio
import collections
from contextlib import contextmanager
import errno
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import struct
import termios
import time
from urllib.parse import urlsplit

from aiohttp import web, WSMsgType
from credentials import password_hash, password_matches
from console_process import command, read_text
from system_info import SystemInfo, system_snapshot
import media_storage

STATE = web.AppKey("console_state", dict)
SESSION_KEY = getattr(web, "RequestKey", web.AppKey)("console_session", dict)
COOKIE = "shield_console"
SESSION_SECONDS = 8 * 3600




def permitted_host(host, names):
    try:
        name = urlsplit("//" + host).hostname
        if name in names:
            return True
        addr = ipaddress.ip_address(name)
        return addr.is_private or addr.is_loopback
    except (ValueError, TypeError):
        return False


@web.middleware
async def boundary(request, handler):
    if not permitted_host(request.host, request.app[STATE]["names"]):
        raise web.HTTPForbidden(text="Unrecognized Host")
    origin = request.headers.get("Origin")
    if origin and origin != f"{request.scheme}://{request.host}":
        raise web.HTTPForbidden(text="Cross-origin request refused")
    if request.path == "/ws" or request.method == "POST":
        if origin != f"{request.scheme}://{request.host}":
            raise web.HTTPForbidden(text="Same-origin browser required")
    if (request.path.startswith("/api/") and request.path != "/api/login") or request.path == "/ws":
        session = request.app[STATE]["sessions"].get(request.cookies.get(COOKIE))
        if not session or session["expires"] <= time.monotonic():
            raise web.HTTPUnauthorized(text="Sign in required")
        request[SESSION_KEY] = session
    return await handler(request)


async def headers(request, response):
    response.headers.update({
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; "
        "font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    })
    if request.path in {"/ghostty-web.js", "/ghostty-vt.wasm", "/app.js", "/style.css"}:
        response.headers["Cache-Control"] = "no-cache"


async def login(request):
    now = time.monotonic()
    attempts = request.app[STATE]["attempts"]
    while attempts and attempts[0] < now - 60:
        attempts.popleft()
    if len(attempts) >= 10:
        raise web.HTTPTooManyRequests(text="Wait a minute before signing in again")
    attempts.append(now)
    try:
        data = await request.json()
        user, password = data["username"], data["password"]
        if not isinstance(password, str) or len(password) > 1024:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise web.HTTPBadRequest(text="Invalid sign-in data") from None
    valid = await asyncio.to_thread(password_matches, password, request.app[STATE]["password_hash"])
    if user != request.app[STATE]["username"] or not valid:
        raise web.HTTPUnauthorized(text="Incorrect username or password")
    sessions = request.app[STATE]["sessions"]
    for key in list(sessions):
        if sessions[key]["expires"] <= now:
            del sessions[key]
    if len(sessions) >= 32:
        raise web.HTTPServiceUnavailable(text="Session limit reached")
    key = secrets.token_urlsafe(32)
    sessions[key] = {"expires": now + SESSION_SECONDS, "sockets": set()}
    response = web.json_response({"username": user})
    response.set_cookie(COOKIE, key, httponly=True, samesite="Strict",
                        secure=request.secure, max_age=SESSION_SECONDS)
    return response


async def logout(request):
    session = request.app[STATE]["sessions"].pop(request.cookies.get(COOKIE), None)
    if session:
        for ws in list(session["sockets"]):
            await ws.close()
    response = web.json_response({"ok": True})
    response.del_cookie(COOKIE)
    return response




async def info(request):
    state = request.app[STATE]
    value = dict(await state['info'].get())
    value['console'] = {'authenticated_sessions': sum(
        s['expires'] > time.monotonic() for s in state['sessions'].values()),
        'open_terminals': len(state['sockets'])}
    return web.json_response(value)


def upload_name(value):
    if (not value or value in {".", ".."} or "/" in value or "\\" in value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            or len(os.fsencode(value)) > 255):
        raise web.HTTPBadRequest(text="Invalid file or folder name")
    return value


def upload_directory(path, device, *, parent=None):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    if os.fstat(fd).st_dev == device:
        return fd
    os.close(fd)
    raise web.HTTPServiceUnavailable(text="Media drive changed")


@contextmanager
def upload_location(directory, device, parts):
    fd = upload_directory(directory, device)
    try:
        for part in parts:
            child = upload_directory(part, device, parent=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


async def upload_target(request):
    folder = request.query.get("folder", "")
    parts = tuple(upload_name(part) for part in folder.split("/")) if folder else ()
    media = await asyncio.to_thread(media_storage.inspect)
    if not media["available"]:
        raise web.HTTPServiceUnavailable(text=media["reason"])
    return Path(media["share_path"]), media["device_number"], parts


async def upload_folders(request):
    location = await upload_target(request)
    try:
        with upload_location(*location) as fd:
            with os.scandir(fd) as entries:
                names = sorted(entry.name for entry in entries
                               if not entry.name.startswith(".") and entry.is_dir(follow_symlinks=False))
    except OSError:
        raise web.HTTPServiceUnavailable(text="Media folder is unavailable") from None
    return web.json_response({"folders": names})


async def create_upload_folder(request):
    try:
        body = await request.json()
        if not isinstance(body, dict) or not isinstance(body.get("name"), str):
            raise ValueError
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Enter a folder name") from None
    name = upload_name(body["name"])
    if name.startswith("."):
        raise web.HTTPBadRequest(text="Folder names cannot start with a dot")
    location = await upload_target(request)
    try:
        with upload_location(*location) as fd:
            os.mkdir(name, 0o770, dir_fd=fd)
            child = upload_directory(name, location[1], parent=fd)
            try:
                os.fchmod(child, 0o2770)
            finally:
                os.close(child)
    except FileExistsError:
        raise web.HTTPConflict(text="That name already exists") from None
    except OSError as error:
        raise upload_error(error) from None
    return web.json_response({"name": name}, status=201)


async def upload_io(function, *args, **kwargs):
    # Let an in-flight syscall finish before closing or recycling its fd.
    task = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


def publish_upload(file, fd, location, name):
    file.flush()
    os.fsync(file.fileno())
    with upload_location(*location) as current:
        if not os.path.samestat(os.fstat(current), os.fstat(fd)):
            raise web.HTTPServiceUnavailable(text="Media folder changed during upload")
        os.link(f"/proc/self/fd/{file.fileno()}", name, dst_dir_fd=current, follow_symlinks=True)


def upload_error(error):
    if error.errno in (errno.ENOSPC, errno.EDQUOT):
        return web.HTTPInsufficientStorage(text="Media drive is full")
    if error.errno in (errno.EACCES, errno.EPERM):
        return web.HTTPForbidden(text="This media folder is not writable")
    return web.HTTPServiceUnavailable(text="Could not write to the media drive")


async def upload(request):
    name = upload_name(request.query.get("name"))
    size = request.content_length
    if size is None:
        raise web.HTTPLengthRequired(text="File size is required")
    if request.headers.get("Content-Encoding", "identity") != "identity":
        raise web.HTTPBadRequest(text="Upload an uncompressed request body")
    state = request.app[STATE]
    if state.get("uploading"):
        raise web.HTTPConflict(text="Another upload is in progress")
    state["uploading"] = True
    try:
        location = await upload_target(request)
        with upload_location(*location) as fd:
            try:
                os.stat(name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise FileExistsError(name)
            space = os.fstatvfs(fd)
            if size > space.f_bavail * space.f_frsize:
                raise OSError(errno.ENOSPC, "Media drive is full")
            # ext4 anonymous file stays invisible until the final atomic link.
            temporary = os.open(".", os.O_TMPFILE | os.O_WRONLY, 0o660, dir_fd=fd)
            with os.fdopen(temporary, "wb") as file:
                os.fchmod(file.fileno(), 0o660)
                remaining = size
                while remaining:
                    chunk = await asyncio.wait_for(request.content.read(min(remaining, 256 * 1024)), 30)
                    if not chunk:
                        raise web.HTTPBadRequest(text="Upload ended early")
                    await upload_io(file.write, chunk)
                    remaining -= len(chunk)
                await upload_io(publish_upload, file, fd, location, name)
    except FileExistsError:
        raise web.HTTPConflict(text="A file with this name already exists") from None
    except TimeoutError:
        raise web.HTTPRequestTimeout(text="Upload stalled") from None
    except OSError as error:
        raise upload_error(error) from None
    finally:
        state["uploading"] = False
    return web.json_response({"name": name, "bytes": size}, status=201)

async def journal(request):
    boot = request.query.get("boot", "current")
    if boot not in {"current", "previous"}:
        raise web.HTTPBadRequest(text="Choose current or previous boot")
    output = await command("journalctl", "--boot=" + ("0" if boot == "current" else "-1"),
                           "-n", "1500", "--no-pager", "-o", "short-monotonic")
    filename = "shield-boot.log" if boot == "current" else "shield-previous-boot.log"
    return web.Response(text=output or f"No {boot} boot journal is available\n", content_type="text/plain",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})


async def kernel_snapshot(request):
    boot = request.query.get("boot", "current")
    if boot not in {"current", "previous"}:
        raise web.HTTPBadRequest(text="Choose current or previous boot")
    output = await asyncio.to_thread(read_text, f"/var/lib/shield-bootlogs/{boot}-kernel.log")
    if not output:
        raise web.HTTPNotFound(text="No saved kernel snapshot is available for that boot")
    return web.Response(text=output, content_type="text/plain",
                        headers={"Content-Disposition": f'attachment; filename="shield-{boot}-kernel.log"'})


async def ready(fd, writing=False):
    loop = asyncio.get_running_loop()
    future = loop.create_future()
    def wake():
        if not future.done():
            future.set_result(None)
    (loop.add_writer if writing else loop.add_reader)(fd, wake)
    try:
        await future
    finally:
        (loop.remove_writer if writing else loop.remove_reader)(fd)


async def terminal(request):
    app = request.app[STATE]
    if len(app["sockets"]) >= 4:
        raise web.HTTPServiceUnavailable(text="Four terminals are already open")
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=16384, compress=False)
    app["sockets"].add(ws)
    try:
        await ws.prepare(request)
    except BaseException:
        app["sockets"].discard(ws)
        raise
    request[SESSION_KEY]["sockets"].add(ws)
    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    env = {**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"}
    # Never pass credential hashes or service-specific secrets into the shell.
    env = {k: v for k, v in env.items() if not k.startswith("SHIELD_WEB_") and k != "PYTHONPATH"}
    proc = None
    pump = None
    try:
        proc = await asyncio.create_subprocess_exec(
            "/usr/bin/python3", str(Path(__file__).with_name("pty-shell.py")),
            stdin=slave, stdout=slave, stderr=slave, env=env, start_new_session=True)
        os.close(slave)
        slave = -1
        os.set_blocking(master, False)
        async def output():
            try:
                while True:
                    await ready(master)
                    try:
                        data = os.read(master, 8192)
                    except BlockingIOError:
                        continue
                    if not data:
                        break
                    await ws.send_bytes(data)
            except (OSError, ConnectionError):
                pass
            finally:
                if not asyncio.current_task().cancelling():
                    await ws.close()
        pump = asyncio.create_task(output())
        async with asyncio.timeout(max(0.1, request[SESSION_KEY]["expires"] - time.monotonic())):
            async for message in ws:
                if message.type != WSMsgType.TEXT:
                    break
                try:
                    data = json.loads(message.data)
                    if data["type"] == "resize":
                        rows, cols = data["rows"], data["cols"]
                        if type(rows) is not int or type(cols) is not int or not (2 <= rows <= 200 and 2 <= cols <= 500):
                            raise ValueError
                        fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
                    elif data["type"] == "input" and isinstance(data["data"], str):
                        pending = data["data"].encode()
                        while pending:
                            try:
                                pending = pending[os.write(master, pending):]
                            except BlockingIOError:
                                await ready(master, writing=True)
                    else:
                        raise ValueError
                except (ValueError, KeyError, TypeError):
                    await ws.close(code=1008, message=b"Invalid terminal message")
                    break
    except (TimeoutError, OSError, ConnectionError):
        pass
    finally:
        if pump:
            pump.cancel()
        os.close(master)
        if slave >= 0:
            os.close(slave)
        if proc:
            try:
                os.killpg(proc.pid, signal.SIGHUP)
            except ProcessLookupError:
                pass
        if pump:
            await asyncio.gather(pump, return_exceptions=True)
        if proc:
            try:
                await asyncio.wait_for(proc.wait(), 2)
            except TimeoutError:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await proc.wait()
        app["sockets"].discard(ws)
        request[SESSION_KEY]["sockets"].discard(ws)
        await ws.close()
    return ws


def create_app(username, encoded_password, assets=None):
    salt, digest = encoded_password.split(":")
    if len(bytes.fromhex(salt)) != 16 or len(bytes.fromhex(digest)) != 64:
        raise ValueError("Invalid web-console password hash")
    app = web.Application(middlewares=[boundary], client_max_size=4096)
    app[STATE] = dict(username=username, password_hash=encoded_password, sessions={}, info=SystemInfo(username, lambda: system_snapshot(username)),
                      attempts=collections.deque(), sockets=set(),
                      names={socket.gethostname(), socket.gethostname() + ".local", "localhost",
                             *filter(None, os.environ.get("SHIELD_WEB_HOSTNAMES", "").split(","))})
    app.on_response_prepare.append(headers)
    app.router.add_post("/api/login", login)
    app.router.add_post("/api/logout", logout)
    app.router.add_get("/api/info", info)
    app.router.add_get("/api/upload", upload_folders)
    app.router.add_post("/api/upload", upload)
    app.router.add_post("/api/upload/folders", create_upload_folder)
    app.router.add_get("/api/journal", journal)
    app.router.add_get("/api/kernel", kernel_snapshot)
    app.router.add_get("/ws", terminal)
    assets = Path(assets or Path(__file__).with_name("static"))
    async def asset(request):
        name = request.match_info.get("name", "index.html")
        if name not in {"index.html", "app.js", "style.css", "ghostty-web.js", "ghostty-vt.wasm"}:
            raise web.HTTPNotFound()
        return web.FileResponse(assets / name)
    app.router.add_get("/", asset)
    app.router.add_get("/{name}", asset)
    async def shutdown(application):
        for ws in list(application[STATE]["sockets"]):
            await ws.close(code=1001, message=b"Service stopping")
    app.on_shutdown.append(shutdown)
    return app


if __name__ == "__main__":
    from runtime_check import verify_runtime
    verify_runtime()
    web.run_app(create_app(os.environ["SHIELD_WEB_USER"], os.environ["SHIELD_WEB_PASSWORD_HASH"]),
                host=os.environ.get("SHIELD_WEB_BIND", "0.0.0.0"),
                port=int(os.environ.get("SHIELD_WEB_PORT", "8080")), access_log=None)
