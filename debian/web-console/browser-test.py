#!/usr/bin/env python3
"""Exercise Ghostty WASM + real shell in Chromium, locally or against the VM."""
import asyncio
import importlib.util
import json
import os
import sys
from pathlib import Path

from aiohttp import web
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "debian/overlay/usr/local/lib/shield"))
OUT = ROOT / "build/web-console"


async def main():
    runner = None
    url = os.environ.get("CONSOLE_TEST_URL")
    user = os.environ.get("CONSOLE_TEST_USER", "console-test")
    password = os.environ.get("CONSOLE_TEST_PASSWORD", "console-test-password")
    if not url:
        spec = importlib.util.spec_from_file_location("server", Path(__file__).with_name("server.py"))
        server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(server)
        app = server.create_app(user, server.password_hash(password),
                                OUT / "addon/usr/local/lib/shield-web-console/static")
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        url = f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
    errors = []
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1280, "height": 1000})
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.goto(url)
            await page.locator('input[name="username"]').fill(user)
            await page.locator('input[name="password"]').fill(password)
            await page.get_by_role("button", name="Sign in", exact=True).click()
            await expect(page.locator("#connection")).to_have_text("Connected", timeout=30000)
            await expect(page.locator('#clients')).to_contain_text('Established inbound TCP connections')
            await page.locator("#terminal canvas").first.wait_for()
            await expect(page.locator(".card")).to_have_count(7)
            for width in (1280, 1024, 751):
                await page.set_viewport_size({"width": width, "height": 1000})
                boxes = await page.locator("#summary .card").evaluate_all(
                    "(cards) => cards.map(card => card.getBoundingClientRect().toJSON())"
                )
                assert len({box["top"] for box in boxes}) == 1, width
                assert max(box["width"] for box in boxes) - min(box["width"] for box in boxes) <= 1, width
                assert all(0 <= box["left"] < box["right"] <= width for box in boxes), width
            await page.set_viewport_size({"width": 1280, "height": 1000})
            await page.evaluate("term.focus()")
            await page.keyboard.type("printf '\\033[32mWEB_%s\\033[0m\\n' CONSOLE_OK; stty size; id -un")
            await page.keyboard.press("Enter")
            screen = "(() => { const b = term.buffer.active; let s = ''; for (let i=0;i<b.length;i++) s += b.getLine(i)?.translateToString() + '\\n'; return s; })()"
            async with asyncio.timeout(15):
                while "WEB_CONSOLE_OK" not in await page.evaluate(screen):
                    await asyncio.sleep(0.1)
            output = await page.evaluate(screen)
            async with page.expect_download() as download_event:
                await page.get_by_role("link", name="Download boot log").click()
            download = await download_event.value
            journal = Path(await download.path()).read_text()
            assert journal.strip()
            if runner is None:
                assert "systemd" in journal.lower(), "VM service could not read the system journal"
            await expect(page.locator("#media-storage")).not_to_contain_text("Checking")
            info = await (await page.request.get(url + "/api/info")).json()
            assert info['console']['authenticated_sessions'] >= 1
            await expect(page.locator('.card').filter(has_text='OS profile')).to_contain_text(info.get('appliance', {}).get('version') or 'Unmanaged image')
            assert 'connections' in info['network']
            media = info.get("media", {})
            expected_source = os.environ.get("CONSOLE_EXPECT_MEDIA_SOURCE")
            if expected_source:
                assert media.get("available") and media.get("source") == expected_source, media
                assert media.get("drives"), media
                await expect(page.locator("#media-storage")).to_contain_text(media["drives"][0]["path"])
            async with page.expect_download() as previous_event:
                await page.get_by_role("link", name="Previous boot log", exact=True).click()
            previous = Path(await (await previous_event.value).path()).read_text()
            assert previous.strip()
            if os.environ.get("CONSOLE_EXPECT_KERNEL_LOG") == "yes":
                async with page.expect_download() as kernel_event:
                    await page.get_by_role("link", name="Early kernel log", exact=True).click()
                kernel = Path(await (await kernel_event.value).path()).read_text()
                assert "[    0.000000]" in kernel and "Linux version" in kernel
            marker = os.environ.get("CONSOLE_PREVIOUS_BOOT_MARKER")
            if marker:
                assert marker in previous, "Persisted marker missing from previous-boot download"
            await page.screenshot(path=str(OUT / ("vm-dashboard.png" if runner is None else "dashboard.png")), full_page=True)
            await page.set_viewport_size({"width": 390, "height": 844})
            await page.wait_for_timeout(300)
            assert await page.locator("#summary .card").evaluate_all(
                "(cards) => new Set(cards.map(card => card.getBoundingClientRect().left)).size === 2"
            )
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            await page.screenshot(path=str(OUT / ("vm-mobile.png" if runner is None else "mobile.png")), full_page=True)
            await page.get_by_role("button", name="Reconnect", exact=True).click()
            await expect(page.locator("#connection")).to_have_text("Connected")
            await page.get_by_role("button", name="Sign out", exact=True).click()
            await page.locator("#login").wait_for(state="visible")
            assert (await page.request.get(url + "/api/info")).status == 401
            assert not errors, errors
            await browser.close()
            receipt = {"scope": os.environ.get("CONSOLE_TEST_SCOPE", "ARM64 target-kernel VM" if runner is None else "x86-64 local backend"),
                       "ghostty_wasm_rendered": True, "real_pty_command": "WEB_CONSOLE_OK",
                       "system_info_cards": 7, "mobile_layout": True,
                       "journal_download": True,
                       "previous_boot_download": True, "media_drive_panel": True,
                       "early_kernel_download": os.environ.get("CONSOLE_EXPECT_KERNEL_LOG") == "yes",
                       "media_source": media.get("source"), "media_available": media.get("available"),
                       "reconnect_logout": True, "javascript_errors": errors,
                       "terminal_output": output}
            filename = "vm-browser-check.json" if runner is None else "browser-check.json"
            (OUT / filename).write_text(json.dumps(receipt, indent=2) + "\n")
            print(json.dumps({k: v for k, v in receipt.items() if k != "terminal_output"}, indent=2))
    finally:
        if runner:
            await runner.cleanup()


asyncio.run(main())
