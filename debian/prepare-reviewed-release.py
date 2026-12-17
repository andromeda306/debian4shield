#!/usr/bin/env python3
"""Package verified local review outputs; never deploys or authorizes device writes."""
import datetime
import argparse
from shield_build.integrity import digest, require
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samba", action="store_true", help="package the separately verified Samba image")
    args = parser.parse_args()
    evidence = ROOT / ("build/samba-test" if args.samba else "build/update-review")
    proof = json.loads((evidence / "VERIFICATION.json").read_text())
    payload = json.loads((ROOT / "build/update-review/kernel/PAYLOAD-CHECK.json").read_text())
    boot = ROOT / "build/boot-uboot-darcy-supported-terminal.img"
    disk = ROOT / ("build/debian/usb-disk-samba-final.img.xz" if args.samba else "build/debian/usb-disk-reviewed.img.xz")
    stock = ROOT / "build/ota-analysis/stock-9.2.4/recovery.img"
    require(proof['local_tests'] >= 30 and proof['native_arm64_tests'] >= 9, "Artifact validation failed: proof['local_tests'] >= 30 and proof['native_arm64_tests'] >= 9")
    require(proof['kernel'] == payload['kernel'], "Artifact validation failed: proof['kernel'] == payload['kernel']")
    require(digest(boot) == payload['sha256'], "Artifact validation failed: digest(boot) == payload['sha256']")
    require(digest(disk) == disk.with_suffix(disk.suffix + '.sha256').read_text().split()[0], "Artifact validation failed: digest(disk) == disk.with_suffix(disk.suffix + '.sha256').read_text().split()[0]")
    require(digest(boot) == proof['artifacts'][str(boot.relative_to(ROOT))], "Artifact validation failed: digest(boot) == proof['artifacts'][str(boot.relative_to(ROOT))]")
    require(digest(disk) == proof['artifacts'][str(disk.relative_to(ROOT))], "Artifact validation failed: digest(disk) == proof['artifacts'][str(disk.relative_to(ROOT))]")
    require(digest(stock) == 'ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d', "Artifact validation failed: digest(stock) == 'ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d'")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if args.samba:
        require(all((proof[k] == 'PASS' for k in ['smb_transfer', 'jellyfin_media_read', 'missing_drive_boot', 'share_stops_on_unmount', 'previous_boot_journal'])), "Artifact validation failed: all((proof[k] == 'PASS' for k in ['smb_transfer', 'jellyfin_media_read', 'missing_drive_boot', 'share_stops_on_unmount', 'previous_boot_journal']))")
    out = ROOT / "build/releases" / (("shield-samba-" if args.samba else "shield-reviewed-") + stamp)
    out.mkdir(parents=True)
    files = {
        disk.name: disk,
        "boot-supported-terminal.img": boot,
        "stock-9.2.4-recovery.img": stock,
        "shield-web-console-addon.tar.gz": ROOT / "build/web-console/shield-web-console-addon.tar.gz",
        "VERIFICATION.json": evidence / "VERIFICATION.json",
        "PAYLOAD-CHECK.json": ROOT / "build/update-review/kernel/PAYLOAD-CHECK.json",
        "MAINTENANCE.md": ROOT / "debian/MAINTENANCE.md",
        "WEB_CONSOLE.md": ROOT / "debian/WEB_CONSOLE.md",
        "STOCK_RECOVERY.md": ROOT / "debian/STOCK_RECOVERY.md",
        "Verify-Session.ps1": ROOT / "debian/windows/Verify-Session.ps1",
        "local-tests.log": evidence / ("local-tests.log" if args.samba else "final-tests.log"),
        "native-tests.log": evidence / "exact-image-native-tests.log",
        "dependencies.lock.json": ROOT / "debian/web-console/dependencies.lock.json",
    }
    if args.samba:
        files.update({"SAMBA.md": ROOT / "debian/SAMBA.md",
                      "samba-addon.tar.gz": ROOT / "build/samba-test/samba-addon.tar.gz",
                      "storage-and-logs.log": evidence / "previous-boot-and-missing-drive.log"})
    for name, source in files.items():
        shutil.copy2(source, out / name)
    readme = """# Reviewed Debian Shield candidate

PRIVATE working package; includes your authenticated NVIDIA recovery material.
Do not redistribute stock firmware. No device operation is authorized by this
package. Preserve the existing USB boot journal/pstore before replacing it.

- usb-disk-reviewed.img.xz is the whole-disk external USB image; never Fastboot it.
- boot-supported-terminal.img is the separate Linux7.3.3 recovery-slot candidate;
  it is not a disk image. It needs explicit recovery-only write approval.
- stock-9.2.4-recovery.img is the matching authenticated recovery-only rollback,
  whose prior approval persists. Do not flash Android boot/DTB/low-level firmware,
  partition tables or userdata, use fastboot boot, or relock.

First verify local files on Windows:
powershell -NoProfile -ExecutionPolicy Bypass -File .\\Verify-Session.ps1 -Directory .
The verifier only reads local files. PowerShell execution was not run by the
agent; this is the same verifier previously checked by the user on Windows.

The exact rebuilt filesystem boots under7.3.3 in QEMU with matching modules,
Jellyfin HTTP/API and software encode pass,30 local/9 native tests and Chromium
Ghostty/mobile/terminal/journal checks pass. Shield hardware remains unverified.
See VERIFICATION.json and MAINTENANCE.md for scope and unresolved hardware gates.

Initial Linux/web access: shield / shield. Web: http://<Shield-IP>:8080.
No baked SSH keys; machine/host identity is generated on first boot. Both old
comparison and new candidate module sets are retained. The supported-terminal
payload enables tty9 debug shell, pauses Jellyfin for that boot and syncs USB
journals frequently; ordinary VM tests did not use those Shield-only bootargs.
This is diagnostic bring-up, not a production security policy or hardware proof.
"""
    if args.samba:
        readme = readme.replace("usb-disk-reviewed.img.xz", disk.name).replace(
            "30 local/9 native tests", f'{proof["local_tests"]} local/{proof["native_arm64_tests"]} native tests').replace(
            "Jellyfin HTTP/API and software encode pass,", "Jellyfin HTTP/API and SMB transfers pass,")
        readme += """
Samba is included. Windows share: \\\\<Shield-IP>\\Media, shield / shield.
The share deliberately stays unavailable until a separate ext4 media filesystem
is mounted and registered by UUID. The OS root cannot be used as fallback.
See SAMBA.md before configuration. No physical drive has been formatted.
The web console shows the backing drive and downloads current/previous logs.
Persistent journals are capped at128MiB/14days with512MiB keep-free reservation;
abrupt USB/power failure may still lose the final messages. Serial capture is
the next step when a verified physical UART is available.
"""
    (out / "README.md").write_text(readme)
    entries = [{"name": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
               for p in sorted(out.iterdir()) if p.is_file()]
    (out / "manifest.json").write_text(json.dumps({
        "scope": "host/ARM64-VM verified; hardware pending", "kernel": proof["kernel"],
        "flash_authorized": False, "physical_usb_written": False, "hardware_tested": False,
        "artifacts": entries,
    }, indent=2) + "\n")
    (out / "SHA256SUMS").write_text("".join(f'{p["sha256"]}  {p["name"]}\n' for p in entries))
    archive = out.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as zipped:
        for path in sorted(out.iterdir()):
            zipped.write(path, out.name + "/" + path.name)
    with zipfile.ZipFile(archive) as zipped:
        require(zipped.testzip() is None, 'Artifact validation failed: zipped.testzip() is None')
    archive.with_suffix(".zip.sha256").write_text(digest(archive) + "  " + archive.name + "\n")
    (ROOT / "build/debian/current-reviewed-release.txt").write_text(str(out) + "\n")
    print(archive)


if __name__ == "__main__":
    main()
