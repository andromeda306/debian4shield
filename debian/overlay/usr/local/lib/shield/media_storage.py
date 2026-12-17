#!/usr/bin/python3
"""Describe/validate the separate, UUID-pinned media filesystem. No disk writes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

MOUNT = "/srv/media"
UUID_FILE = Path("/etc/shield/media-uuid")


def query(*args):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=4)
        return json.loads(result.stdout) if result.returncode == 0 else {}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def validate(mount, root, devices, expected):
    """Pure decision logic also exercised with missing/wrong/root/bind fixtures."""
    status = {"mountpoint": MOUNT, "share_path": MOUNT + "/library", "available": False,
              "expected_uuid": expected, "uuid": mount.get("uuid"),
              "source": mount.get("source"), "filesystem": mount.get("fstype"),
              "drives": [], "reason": "Media filesystem is not mounted"}
    if mount.get("target") != MOUNT:
        return status
    device_id = mount.get("maj:min")
    if not root.get("maj:min") or not device_id or device_id == root.get("maj:min"):
        status["reason"] = "Media must not use the Debian root filesystem"
        return status
    found = False
    def visit(items, parents=()):
        nonlocal found
        for device in items:
            ancestry = (*parents, device)
            if device.get("maj:min") == device_id:
                found = True
                for d in ancestry:
                    if d.get("type") == "disk" and not any(p["path"] == d.get("path") for p in status["drives"]):
                        status["drives"].append({"path": d.get("path"), "model": (d.get("model") or "").strip(),
                                                 "transport": d.get("tran"), "size": d.get("size")})
            visit(device.get("children", []), ancestry)
    visit(devices)
    if not found or not status["drives"]:
        status["reason"] = "Media block device is unavailable"
    elif not expected:
        status["reason"] = "Media drive is not registered; configure its UUID first"
    elif (mount.get("uuid") or "").lower() != expected.lower():
        status["reason"] = "Mounted media UUID does not match the registered drive"
    elif "rw" not in mount.get("options", "").split(","):
        status["reason"] = "Media filesystem is read-only"
    else:
        status.update(available=True, reason="Media drive ready")
    return status


def inspect(expected=None):
    if expected is None:
        try:
            expected = UUID_FILE.read_text().strip()
        except OSError:
            expected = ""
    mounts = query("findmnt", "--json", "--list", "-o", "TARGET,SOURCE,FSTYPE,UUID,MAJ:MIN,OPTIONS").get("filesystems", [])
    mount = next((m for m in mounts if m.get("target") == MOUNT), {})
    # Without NAME in -o, lsblk omits children unless --tree is explicit.
    devices = query("lsblk", "--json", "--tree", "--paths", "--bytes", "-o", "PATH,TYPE,MODEL,TRAN,SIZE,MAJ:MIN") if mount else {}
    result = validate(mount,
                      next((m for m in mounts if m.get("target") == "/"), {}), devices.get("blockdevices", []), expected)
    if result["available"]:
        try:
            # Recheck device identity after helper subprocesses to catch unmount races.
            device = os.stat(MOUNT).st_dev
            if device == os.stat("/").st_dev or f"{os.major(device)}:{os.minor(device)}" != mount.get("maj:min"):
                result.update(available=False, reason="Media mount disappeared")
            elif not Path(result["share_path"]).is_dir():
                result.update(available=False, reason="Media library directory is missing")
            elif Path(result["share_path"]).is_symlink() or os.stat(result["share_path"]).st_dev != device:
                result.update(available=False, reason="Media library is a symlink or a different filesystem")
            else:
                info = os.statvfs(MOUNT)
                result.update(device_number=device, total_bytes=info.f_blocks * info.f_frsize,
                              available_bytes=info.f_bavail * info.f_frsize)
        except OSError:
            result.update(available=False, reason="Media filesystem cannot be accessed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = inspect()
    if args.check:
        if not result["available"]:
            print(result["reason"], file=sys.stderr)
            raise SystemExit(1)
    else:
        print(json.dumps(result))
