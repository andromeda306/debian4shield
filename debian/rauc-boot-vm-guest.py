#!/usr/bin/python3.13
"""Early boot and root init for the isolated ARM64 A/B rehearsal."""
import ctypes
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

from boot_store import access

LIBC = ctypes.CDLL(None, use_errno=True)
STATE = Path("/state")
DATABASE = Path("/var/lib/jellyfin/library.db")
MS_RDONLY, MS_BIND, MS_MOVE = 1, 4096, 8192


def mount(source, target, filesystem=None, flags=0):
    if LIBC.mount(os.fsencode(source) if source is not None else None, os.fsencode(target),
                  filesystem, ctypes.c_ulong(flags), None):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


def poweroff():
    for path in (DATABASE.parent, STATE):
        if LIBC.umount2(os.fsencode(path), 0):
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), str(path))
    os.sync()
    if LIBC.reboot(ctypes.c_int(0x4321fedc)):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def early_boot():
    mount("devtmpfs", "/dev", b"devtmpfs")
    with open("/dev/console", "rb+", buffering=0) as console:
        for fd in (0, 1, 2):
            os.dup2(console.fileno(), fd)
    mount("proc", "/proc", b"proc")
    mount("sysfs", "/sys", b"sysfs")
    board = Path("/sys/firmware/devicetree/base/compatible").read_bytes().split(b"\0")
    if os.getpid() != 1 or b"linux,dummy-virt" not in board or Path("/dev/mmcblk0").exists():
        raise RuntimeError("Disposable QEMU virt required")
    for _ in range(50):
        if all(Path("/dev/" + name).is_block_device() for name in ("vda", "vdb", "vdc")):
            break
        time.sleep(0.1)
    else:
        raise RuntimeError("Missing virtual disks")
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    mode, = [item.partition("=")[2] for item in Path("/proc/cmdline").read_text().split()
             if item.startswith("shield.lab=")]
    mount("/dev/vda", STATE, b"ext4")
    slot = access(STATE / "boot-state.json", ["select", boot_id])
    device = {"A": "/dev/vdb", "B": "/dev/vdc"}[slot]
    mount(device, "/next", b"ext4", MS_RDONLY)
    for name in ("dev", "proc", "sys", "state"):
        mount("/" + name, "/next/" + name, flags=MS_MOVE)
    mount("/next/state/" + slot, "/next/var/lib/jellyfin", flags=MS_BIND)
    os.chdir("/next")
    mount("/next", "/", flags=MS_MOVE)
    os.chroot(".")
    os.chdir("/")
    os.execv("/usr/bin/python3.13", ["python3.13", "-u", "/slot-init.py", slot, device, boot_id, mode])


def stage_candidate(source):
    # Clone only while the old application is quiesced in this fixture.
    # A fresh directory also isolates SQLite's journal/WAL after a cut.
    generation = Path(tempfile.mkdtemp(prefix="B-generation-", dir=STATE))
    new = generation / "library.db"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old:
        with closing(sqlite3.connect(new)) as copy:
            old.backup(copy)
    with new.open("rb") as file:
        os.fsync(file.fileno())
    link = generation / "next"
    link.symlink_to(generation.name)
    os.replace(link, STATE / "B")
    for path in (generation, STATE):
        directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def slot_init(slot, device, boot_id, mode):
    if os.getpid() != 1 or os.stat("/").st_dev != os.stat(device).st_rdev:
        raise RuntimeError("Selected root is not the guest's mounted root")
    if Path("/generation").read_text().strip() != slot:
        raise RuntimeError("Unexpected root generation")
    original = STATE / "A/library.db"
    if not os.path.samefile(DATABASE, STATE / slot / "library.db"):
        raise RuntimeError("Wrong application state mount")
    if mode in {"fail", "confirm"}:
        if slot != "B":
            raise RuntimeError("Expected trial root B")
        with closing(sqlite3.connect(DATABASE)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("ALTER TABLE library ADD COLUMN migrated INTEGER DEFAULT 1")
            db.execute("PRAGMA user_version=2")
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise RuntimeError("Invalid database")
        schema = db.execute("PRAGMA user_version").fetchone()[0]
        content = db.execute("SELECT title FROM library").fetchone()[0]
    if schema != (1 if slot == "A" else 2) or content != "sample media":
        raise RuntimeError("Application state is incompatible with selected root")
    if mode == "stage":
        if slot != "A":
            raise RuntimeError("Expected committed root A")
        stage_candidate(DATABASE)
        access(STATE / "boot-state.json", ["set-primary", "B"], running=slot, boot_id=boot_id)
    elif mode == "confirm":
        access(STATE / "boot-state.json", ["set-state", slot, "good"], running=slot, boot_id=boot_id)
    receipt = dict(root=slot, boot_id=boot_id, mode=mode, schema=schema,
                   committed_db_sha256=hashlib.sha256(original.read_bytes()).hexdigest())
    print("SHIELD_AB_BOOT=" + json.dumps(receipt), flush=True)
    if mode == "fail":
        time.sleep(30)
        raise RuntimeError("Host did not interrupt trial")
    poweroff()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        early_boot()
    else:
        slot_init(*sys.argv[1:])
