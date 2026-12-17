#!/usr/bin/env python3
"""Verify A/B root switching across cold ARM64 VM boots with regular files only."""
import argparse
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "debian"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def filesystem(tree, image, mib):
    with image.open("xb") as stream:
        stream.truncate(mib * 1024**2)
    subprocess.run(["mke2fs", "-q", "-F", "-t", "ext4", "-d", str(tree), str(image)], check=True)


def python_runtime(tree, sysroot):
    (tree / "usr/bin").mkdir(parents=True)
    lib = tree / "usr/lib"
    platform = lib / "aarch64-linux-gnu"
    platform.mkdir(parents=True)
    shutil.copy2(sysroot / "usr/bin/python3.13", tree / "usr/bin")
    shutil.copytree(sysroot / "usr/lib/python3.13", lib / "python3.13",
                    ignore=shutil.ignore_patterns("__pycache__", "test", "tests"))
    for name in ("ld-linux-aarch64.so.1", "libc.so.6", "libm.so.6", "libz.so.1",
                 "libexpat.so.1", "libffi.so.8", "libsqlite3.so.0", "libuuid.so.1"):
        shutil.copy2(sysroot / "usr/lib/aarch64-linux-gnu" / name, platform / name)
    (tree / "lib").symlink_to("usr/lib")
    (lib / "ld-linux-aarch64.so.1").symlink_to("aarch64-linux-gnu/ld-linux-aarch64.so.1")
    shutil.copy2(SOURCE / "rauc-boot-store.py", tree / "boot_store.py")


def prepare(output, sysroot):
    early = output / "initramfs"
    python_runtime(early, sysroot)
    for folder in ("dev", "proc", "sys", "state", "next", "var/lib/jellyfin"):
        (early / folder).mkdir(parents=True)
    shutil.copy2(SOURCE / "rauc-boot-vm-guest.py", early / "init")
    (early / "init").chmod(0o755)
    names = b".\0" + b"\0".join(str(path.relative_to(early)).encode() for path in sorted(early.rglob("*"))) + b"\0"
    archive = subprocess.run(["cpio", "--quiet", "--null", "-o", "-H", "newc", "--owner=0:0"],
                             input=names, capture_output=True, cwd=early, check=True).stdout
    (output / "initramfs.cpio.gz").write_bytes(gzip.compress(archive, mtime=0))
    early.joinpath("init").rename(early / "slot-init.py")
    for slot in ("A", "B"):
        (early / "generation").write_text(slot + "\n")
        filesystem(early, output / f"{slot}.ext4", 96)

    state = output / "state"
    (state / "A").mkdir(parents=True)
    database = state / "A/library.db"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("CREATE TABLE library(title TEXT NOT NULL)")
        db.execute("INSERT INTO library VALUES ('sample media')")
        db.execute("PRAGMA user_version=1")
    (state / "boot-state.json").write_text(json.dumps(dict(version=1, committed="A",
                                                          candidate=None, trial_boot=None)))
    filesystem(state, output / "state.ext4", 32)
    return sha(database)


def serial_records(log):
    records = []
    for line in log.read_text(errors="replace").splitlines():
        _, marker, payload = line.partition("SHIELD_AB_BOOT=")
        if not marker:
            continue
        try:
            # Journald can prefix the receipt and kernel messages can follow it.
            record, _ = json.JSONDecoder().raw_decode(payload)
        except json.JSONDecodeError:
            continue
        records.append(record)
    return records


def boot(qemu, kernel, output, mode, number):
    command = [str(qemu), "-machine", "virt", "-cpu", "cortex-a57", "-m", "768",
               "-nodefaults", "-display", "none", "-serial", "stdio", "-monitor", "none",
               "-net", "none", "-no-reboot", "-kernel", str(kernel),
               "-initrd", str(output / "initramfs.cpio.gz"),
               "-append", f"console=ttyAMA0 rdinit=/init panic=2 shield.lab={mode}"]
    for name in ("state", "A", "B"):
        path = output / (name + ".ext4")
        readonly = ",readonly=on" if name != "state" else ""
        command += ["-drive", f"file={path},format=raw,if=virtio,cache=none{readonly}"]
    log = output / f"boot-{number}-{mode}.log"
    with log.open("wb") as serial:
        if mode == "fail":
            with subprocess.Popen(command, stdout=serial, stderr=subprocess.STDOUT) as trial:
                deadline = time.monotonic() + 75
                try:
                    while trial.poll() is None and time.monotonic() < deadline:
                        if serial_records(log):
                            break
                        time.sleep(0.1)
                    else:
                        raise RuntimeError(f"Trial did not reach its interruption point in {log}")
                finally:
                    if trial.poll() is None:
                        trial.kill()
                    trial.wait(timeout=5)
                if trial.returncode != -signal.SIGKILL:
                    raise RuntimeError(f"Expected hard interruption in {log}")
        else:
            subprocess.run(command, check=True, stdout=serial, stderr=subprocess.STDOUT, timeout=75)
    records = serial_records(log)
    if len(records) != 1:
        raise RuntimeError(f"Missing A/B boot receipt in {log}")
    return records[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kernel", "sysroot", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    kernel, sysroot, output = (getattr(args, name).resolve() for name in ("kernel", "sysroot", "output"))
    if (not all(path.is_relative_to(ROOT / "build") for path in (kernel, sysroot, output))
            or not kernel.is_file() or not sysroot.is_dir() or output.exists()):
        parser.error("Explicit local build inputs and fresh output required")
    cached_qemu = ROOT / "build/ci-tools-local/qemu-system-aarch64"
    qemu = cached_qemu if cached_qemu.is_file() else shutil.which("qemu-system-aarch64")
    if not qemu:
        parser.error("QEMU ARM64 is required")

    output.mkdir()
    database = prepare(output, sysroot)
    roots = {slot: sha(output / f"{slot}.ext4") for slot in ("A", "B")}
    records = []
    for number, (mode, root) in enumerate((("stage", "A"), ("fail", "B"), ("stage", "A"),
                                           ("confirm", "B"), ("verify", "B")), 1):
        result = boot(qemu, kernel, output, mode, number)
        if (result["root"] != root or result["mode"] != mode
                or result["committed_db_sha256"] != database
                or result["schema"] != (1 if root == "A" else 2)):
            raise RuntimeError(f"Unexpected result for boot {number}: {result}")
        records.append(result)
        print(f"PASS boot {number}, root {root}, database schema {result['schema']}", flush=True)
    if (len({record["boot_id"] for record in records}) != len(records)
            or any(sha(output / f"{slot}.ext4") != expected for slot, expected in roots.items())):
        raise RuntimeError("Expected distinct kernel boot IDs and unchanged roots")
    receipt = dict(status="PASS", scope="QEMU virt, minimal roots and synthetic SQLite library",
                   kernel_sha256=sha(kernel), root_sha256=roots, boots=records,
                   trial_vm_interrupted=True, physical_device_access=False)
    (output / "BOOT-CHECK.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
