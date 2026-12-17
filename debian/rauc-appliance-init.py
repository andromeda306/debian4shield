#!/usr/bin/python3.13
"""Select a full appliance slot before starting its real systemd."""
import ctypes
import json
import os
from pathlib import Path
import time

from boot_store import access
from rauc_appliance_support import database_hashes, mount, MS_BIND, MS_MOVE, MS_RDONLY

STATE = Path("/state")
PERSISTENT = {"data": "/var/lib/jellyfin", "config": "/etc/jellyfin"}

if os.getpid() != 1:
    raise RuntimeError("Appliance rehearsal init must be PID 1")
mount("devtmpfs", "/dev", b"devtmpfs")
with open("/dev/console", "rb+", buffering=0) as console:
    for fd in (0, 1, 2):
        os.dup2(console.fileno(), fd)
mount("proc", "/proc", b"proc")
mount("sysfs", "/sys", b"sysfs")
if (b"linux,dummy-virt" not in Path("/proc/device-tree/compatible").read_bytes()
        or Path("/dev/mmcblk0").exists() or "shield.rauc-appliance=1" not in Path("/proc/cmdline").read_text().split()):
    raise RuntimeError("Disposable QEMU appliance rehearsal required")

devices = ("vda", "vdb", "vdc", "vdd")
for _ in range(100):
    if all(Path("/dev", name).is_block_device() for name in devices):
        break
    time.sleep(0.1)
else:
    raise RuntimeError("Missing lab disks")

libc = ctypes.CDLL(None, use_errno=True)
with open("/overlay.ko", "rb") as module:
    if libc.syscall(273, module.fileno(), ctypes.c_char_p(b""), 0):  # ARM64 finit_module
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), "overlay.ko")
mount("/dev/vda", STATE, b"ext4")
if not (STATE / "LAB-ONLY").is_file():
    raise RuntimeError("Missing lab state marker")
boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
slot = access(STATE / "boot-state.json", ["select", boot_id])
phase = (STATE / "phase").read_text().strip()
if phase == "recover" and slot == "A":
    original = database_hashes(STATE / "A/data")
    if original != json.loads((STATE / "A-database.json").read_text()):
        raise RuntimeError("Frozen A database was changed by trial B")
    (STATE / "rollback-a-ok").write_text(boot_id)
device = {"A": "/dev/vdb", "B": "/dev/vdc"}[slot]
mount("tmpfs", "/lab", b"tmpfs", data=b"size=3G")
for directory in ("lower", "upper", "work", "input"):
    Path("/lab", directory).mkdir()
mount(device, "/lab/lower", b"ext4", MS_RDONLY, b"noload")
mount("/dev/vdd", "/lab/input", b"ext4", MS_RDONLY, b"noload")
mount("overlay", "/next", b"overlay", data=b"lowerdir=/lab/lower,upperdir=/lab/upper,workdir=/lab/work")
next_root = Path("/next")
# The disposable overlay owns generated identities, caches, and appliance writes.
# Keep systemd's remount/fsck units away from the lab-managed lower root.
(next_root / "etc/fstab").write_text("# Root and test state are mounted by the lab initramfs.\n")
for unit in ("systemd-networkd-wait-online.service", "darcy-thermal-guard.service",
             "shield-capture-boot.service"):
    target = next_root / "etc/systemd/system" / unit
    target.unlink(missing_ok=True)
    target.symlink_to("/dev/null")
if phase == "reject":
    (next_root / "etc/systemd/system/jellyfin.service").symlink_to("/dev/null")
for name in ("ab-lab", "ab-state"):
    (next_root / "mnt" / name).mkdir()
for source, target in (("/dev", "/dev"), ("/proc", "/proc"), ("/sys", "/sys"),
                       ("/lab", "/mnt/ab-lab"), ("/state", "/mnt/ab-state")):
    mount(source, next_root / target.lstrip("/"), flags=MS_MOVE)
for name, target in PERSISTENT.items():
    state = next_root / "mnt/ab-state" / slot / name
    dest = next_root / target.lstrip("/")
    if phase == "install":
        # The first systemd boot copies factory defaults before mounting A.
        continue
    mount(state, dest, flags=MS_BIND)
(next_root / "etc/shield/ab-boot.json").write_text(json.dumps(
    {"slot": slot, "device": device, "boot_id": boot_id, "phase": phase}))
units = next_root / "etc/systemd/system"
(units / "shield-rauc-appliance.service").write_text(
    "[Unit]\nAfter=dbus.service jellyfin.service\n[Service]\nType=oneshot\nTimeoutStartSec=900\n"
    "StandardOutput=journal+console\nStandardError=journal+console\n"
    "ExecStart=/usr/bin/python3 -u /mnt/ab-lab/input/run.py\n")
(units / "multi-user.target.wants/shield-rauc-appliance.service").symlink_to("../shield-rauc-appliance.service")
os.chdir("/next")
mount("/next", "/", flags=MS_MOVE)
os.chroot(".")
os.chdir("/")
os.execv("/sbin/init", ["/sbin/init"])
