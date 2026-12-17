#!/usr/bin/env python3
"""Package reviewed boot/restore files; never discover or operate on a device."""
from datetime import datetime, timezone
import argparse
from shield_build.integrity import digest
import json
from pathlib import Path
import shutil
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--diagnostic", action="store_true", help="also package the console-first diagnostic image")
    modes.add_argument("--terminal", action="store_true", help="package the corrected terminal/logging diagnostic")
    args = parser.parse_args()
    include_diagnostic = args.diagnostic or args.terminal
    analysis = ROOT / "build/ota-analysis"
    trust = json.loads((analysis / "installed-trust/TRUST-CHECK.json").read_text())
    signature = json.loads((analysis / "signature-check.json").read_text())
    reconstruction = json.loads((analysis / "stock-9.2.4/RECONSTRUCTION.json").read_text())
    if not (trust["installed_trust_anchor_matched"]
            and signature["verification_uses_installed_certificate_only"]
            and signature["whole_file_signature_valid"]):
        raise SystemExit("installed-key package authentication evidence missing")
    stock = analysis / "stock-9.2.4"
    for name, key in (("boot.img", "boot_sha256"), ("recovery.img", "recovery_sha256")):
        if digest(stock / name) != reconstruction[key]:
            raise SystemExit("stock image differs from authenticated reconstruction")
    dtb = ROOT / "build/system/darcy.dtb"
    compatible = subprocess.check_output(["fdtget", str(dtb), "/", "compatible"], text=True).split()
    if compatible[0] != "nvidia,p2894-0050-a04":
        raise SystemExit("system payload is not the a04 candidate")
    def header(path):
        with path.open("rb") as stream:
            data = stream.read(48)
        if data[:8] != b"ANDROID!":
            raise SystemExit("not an Android boot image")
        return struct.unpack_from("<10I", data, 8)
    expected = header(stock / "recovery.img")
    wrappers = ["boot-uboot-probe.img", "boot-uboot-darcy-system.img"]
    if include_diagnostic:
        wrappers.append("boot-uboot-darcy-debug.img")
    if args.terminal:
        wrappers.append("boot-uboot-darcy-terminal.img")
        terminal_dtb = ROOT / "build/system-terminal/darcy.dtb"
        for node in ("/i2c@7000c000/temperature-sensor@4c", "/gpio-keys"):
            status = subprocess.check_output(["fdtget", str(terminal_dtb), node, "status"], text=True).strip()
            if status != "disabled":
                raise SystemExit("terminal candidate must defer sensor/power-key probing")
    for name in wrappers:
        path = ROOT / "build" / name
        actual = header(path)
        if any(actual[i] != expected[i] for i in (1, 3, 4, 5, 6, 7, 8, 9)):
            raise SystemExit("custom header differs from matching stock layout")
        if path.stat().st_size > 0x1980000:
            raise SystemExit("custom image exceeds partition capacity")
    prefix = ("shield-terminal-a04-924-" if args.terminal else
              "shield-debug-a04-924-" if args.diagnostic else "shield-a04-924-")
    name = prefix + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parent = ROOT / "build/hardware-sessions"
    parent.mkdir(parents=True, exist_ok=True)
    if not parent.resolve().is_relative_to(ROOT):
        raise SystemExit("output must stay in the workspace")
    out = parent / name
    out.mkdir()
    sources = {
        "probe-a04.img": ROOT / "build/boot-uboot-probe.img",
        "debian-a04.img": ROOT / "build/boot-uboot-darcy-system.img",
        "stock-9.2.4-recovery.img": stock / "recovery.img",
        "stock-9.2.4-boot.img": stock / "boot.img",
        "Verify-Session.ps1": ROOT / "debian/windows/Verify-Session.ps1",
        "HARDWARE_SESSION.md": ROOT / "debian/HARDWARE_SESSION.md",
        "STOCK_RECOVERY.md": ROOT / "debian/STOCK_RECOVERY.md",
        "BOARD_A04.md": ROOT / "debian/BOARD_A04.md",
        "LIVE_DEBUG.md": ROOT / "debian/LIVE_DEBUG.md",
        "TRUST-CHECK.json": analysis / "installed-trust/TRUST-CHECK.json",
        "signature-check.json": analysis / "signature-check.json",
        "RECONSTRUCTION.json": stock / "RECONSTRUCTION.json",
        "local-tests.log": ROOT / "build/debian-tests/results-a04.log",
    }
    if include_diagnostic:
        sources.update({
            "debian-a04-debug.img": ROOT / "build/boot-uboot-darcy-debug.img",
            "DEBUG_BOOT.md": ROOT / "debian/DEBUG_BOOT.md",
            "diagnostic-tests.log": ROOT / "build/debian-tests/results-a04-debug.log",
        })
    if args.terminal:
        sources.update({
            "debian-a04-terminal.img": ROOT / "build/boot-uboot-darcy-terminal.img",
            "TERMINAL_BOOT.md": ROOT / "debian/TERMINAL_BOOT.md",
            "SHUTDOWN_REVIEW.md": ROOT / "debian/SHUTDOWN_REVIEW.md",
            "shield-log-sync.service": ROOT / "debian/diagnostic/shield-log-sync.service",
            "VM-TERMINAL-CHECK.json": ROOT / "build/debian-smoke/VM-TERMINAL-CHECK.json",
            "local-tests.log": ROOT / "build/debian-tests/results-terminal.log",
        })
        # Keep this focused; don't invite another test of an earlier variant.
        for obsolete in ("debian-a04.img", "debian-a04-debug.img", "DEBUG_BOOT.md",
                         "diagnostic-tests.log", "HARDWARE_SESSION.md"):
            sources.pop(obsolete, None)
    artifacts = []
    for name, source in sources.items():
        target = out / name
        shutil.copy2(source, target)
        artifacts.append({"name": name, "bytes": target.stat().st_size, "sha256": digest(target)})
    manifest = {
        "board": "p2894-0050-a04", "android_build": "13961458_4387.0822",
        "stock_material_authenticated": True, "hardware_tested": False,
        "console_diagnostic_included": include_diagnostic,
        "terminal_diagnostic_included": args.terminal,
        "unlock_authorized": False, "flash_authorized": False,
        "probe_crc32": (ROOT / "build/probe-ramdisk.crc32").read_text().strip(),
        "usb_filesystem_changed": False, "usb_readback_verified": False,
        "kernel_release": (ROOT / "build/linux/include/config/kernel.release").read_text().strip(),
        "artifacts": artifacts,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (out / "SHA256SUMS").write_text("".join(
        f"{digest(p)}  {p.name}\n" for p in sorted(out.iterdir())
    ))
    archive = out.with_suffix(".zip")
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for p in sorted(out.iterdir()):
            z.write(p, f"{out.name}/{p.name}")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise SystemExit("ZIP integrity check failed")
    archive.with_suffix(".zip.sha256").write_text(f"{digest(archive)}  {archive.name}\n")
    (ROOT / "build/debian/current-hardware-session.txt").write_text(str(out) + "\n")
    print(archive)


if __name__ == "__main__":
    main()
