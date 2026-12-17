"""Drive only the disposable VM's signed install and Jellyfin health gates."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from rauc_appliance_support import database_hashes

STATE = Path("/mnt/ab-state")
INPUT = Path("/mnt/ab-lab/input")
PATHS = {"data": "/var/lib/jellyfin", "config": "/etc/jellyfin"}
REQUEST = build_opener(ProxyHandler({}))
BOOT = json.loads(Path("/etc/shield/ab-boot.json").read_text())


def run(*args):
    return subprocess.check_output(args, text=True, timeout=600).strip()


def durable(path, text):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temporary:
        temporary.write(text)
        temporary.flush()
        os.fsync(temporary.fileno())
    os.replace(temporary.name, path)
    os.sync()


def http(path):
    with REQUEST.open("http://127.0.0.1:8096" + path, timeout=3) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected Jellyfin HTTP status {response.status}")
        return response.read()


def health():
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        try:
            report = {key.lower(): value for key, value in json.loads(http("/System/Info/Public")).items()}
            if all(report.get(key) for key in ("id", "version")):
                http("/health")
                return report
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    print(run("journalctl", "-u", "jellyfin", "-n", "20", "--no-pager"), flush=True)
    raise RuntimeError("Jellyfin readiness deadline")


def check_databases():
    paths = sorted(Path(PATHS["data"]).rglob("*.db"))
    if not paths:
        raise RuntimeError("No Jellyfin database in live state")
    for path in paths:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=15)) as db:
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise RuntimeError(f"SQLite check failed for {path.name}")
    return [path.name for path in paths]


def clone_jellyfin(destination):
    destination.mkdir(exist_ok=True)
    for name, path in PATHS.items():
        run("cp", "-a", path, str(destination / name))


def rauc_transaction(backend):
    policy = Path("/usr/sbin/policy-rc.d")
    if policy.exists():
        raise RuntimeError("Unexpected existing policy-rc.d in disposable root")
    policy.write_text("#!/bin/sh\nexit 101\n")
    policy.chmod(0o755)
    try:
        run("dpkg", "-i", *map(str, sorted((INPUT / "debs").glob("*.deb"))))
    finally:
        policy.unlink()
    run("systemctl", "reload", "dbus.service")
    run("systemctl", "mask", "--runtime", "rauc.service")
    config = Path("/run/shield-rauc-appliance.conf")
    config.write_text(
        "[system]\ncompatible=nvidia,p2894-0050-a04\nbootloader=custom\nbundle-formats=plain\n"
        f"statusfile={STATE}/status.raucs\n[keyring]\npath={INPUT}/trusted.pem\n"
        f"[handlers]\nbootloader-custom-backend={backend}\n"
        "[slot.rootfs.0]\ndevice=/dev/vdb\ntype=ext4\nbootname=A\n"
        "[slot.rootfs.1]\ndevice=/dev/vdc\ntype=ext4\nbootname=B\n")
    command = ("rauc", f"--conf={config}")
    version = run("rauc", "--version")
    run("systemd-run", "--unit=shield-rauc-lab", *command, "service", f"--override-boot-slot={BOOT['slot']}")
    try:
        for _ in range(25):
            status = subprocess.run([*command, "status"], capture_output=True, timeout=8)
            if status.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("RAUC service unavailable")
        if BOOT["slot"] == "A":
            print(run(*command, "install", str(INPUT / "candidate.raucb")), flush=True)
        else:
            print(run(*command, "status", "mark-good"), flush=True)
    except Exception:
        print(run("journalctl", "-u", "shield-rauc-lab", "--no-pager", "-n", "35"), flush=True)
        raise
    finally:
        run("systemctl", "stop", "shield-rauc-lab.service")
    return version


def main():
    if (os.getuid() or b"linux,dummy-virt" not in Path("/proc/device-tree/compatible").read_bytes()
            or Path("/dev/mmcblk0").exists() or not (STATE / "LAB-ONLY").is_file()
            or BOOT["boot_id"] != Path("/proc/sys/kernel/random/boot_id").read_text().strip()):
        raise RuntimeError("Disposable QEMU appliance rehearsal required")
    phase, slot = BOOT["phase"], BOOT["slot"]
    print(f"SHIELD_AB_PHASE={phase}:{slot}", flush=True)
    if slot != {"install": "A", "reject": "B", "recover": "A", "confirm": "B", "verify": "B"}[phase]:
        raise RuntimeError(f"Unexpected slot {slot} for {phase}")
    version = json.loads(Path("/usr/lib/shield/appliance-release.json").read_text())["version"]
    expected = json.loads((INPUT / "roots.json").read_text())[slot]
    if version != expected:
        raise RuntimeError(f"Wrong factory version in {slot}")
    snapshots = STATE / "A-database.json"
    result = dict(BOOT, platform=version)
    if phase == "reject":
        try:
            http("/health")
        except URLError as reason:
            result["jellyfin_unhealthy"] = str(reason.reason)
        else:
            raise RuntimeError("Rejected trial unexpectedly healthy")
        metadata = json.loads((STATE / "boot-state.json").read_text())
        if (metadata["committed"], metadata["candidate"], metadata["trial_boot"]) != ("A", "B", BOOT["boot_id"]):
            raise RuntimeError("Rejected trial had incorrect pending metadata")
        durable(STATE / "phase", "recover")
    else:
        info = health()
        result.update(jellyfin_version=info["version"], jellyfin_id=info["id"],
                      jellyfin_health="Healthy", databases=check_databases())
        identity = STATE / "jellyfin-id"
        if phase == "install":
            durable(identity, info["id"])
        elif identity.read_text() != info["id"]:
            raise RuntimeError("Jellyfin identity changed across slot boots")
        if phase == "recover":
            # The masked B test must not have touched A while A was offline.
            if (STATE / "rollback-a-ok").read_text() != BOOT["boot_id"]:
                raise RuntimeError("Rollback did not preserve the frozen A database")
            result["rollback_database_unchanged"] = True
        if phase in {"install", "recover", "confirm"}:
            backend = STATE / "boot-backend"
            backend.write_bytes((INPUT / "boot-backend").read_bytes())
            backend.chmod(0o700)
            durable(STATE / "current-boot.json", json.dumps({"running": slot, "boot_id": BOOT["boot_id"]}))
        if phase in {"install", "recover"}:
            run("systemctl", "stop", "jellyfin.service")
            if phase == "install":
                clone_jellyfin(STATE / "A")
            generation = Path(tempfile.mkdtemp(prefix="B-generation-", dir=STATE))
            clone_jellyfin(generation)
            frozen = database_hashes(STATE / "A/data")
            if not frozen or frozen != database_hashes(generation / "data"):
                raise RuntimeError("Trial state clone differs from quiesced A")
            durable(snapshots, json.dumps(frozen))
            link = generation / "link"
            link.symlink_to(generation.name)
            os.replace(link, STATE / "B")
            os.sync()
            result["rauc_version"] = rauc_transaction(backend)
            durable(STATE / "phase", "reject" if phase == "install" else "confirm")
        elif phase == "confirm":
            result["rauc_version"] = rauc_transaction(backend)
            durable(STATE / "phase", "verify")
    metadata = json.loads((STATE / "boot-state.json").read_text())
    expected_state = {"install": ("A", "B"), "reject": ("A", "B"), "recover": ("A", "B"),
                      "confirm": ("B", None), "verify": ("B", None)}[phase]
    if (metadata["committed"], metadata["candidate"]) != expected_state:
        raise RuntimeError(f"Unexpected post-step boot metadata {metadata}")
    result["committed"], result["candidate"] = expected_state
    print("SHIELD_AB_BOOT=" + json.dumps(result), flush=True)
    run("systemctl", "--no-block", "poweroff" if phase == "verify" else "reboot")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"SHIELD_AB_ERROR={type(error).__name__}: {error}", flush=True)
        raise
