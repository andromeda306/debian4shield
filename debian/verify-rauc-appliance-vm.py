#!/usr/bin/env python3
"""Install, boot and health-check signed appliance slots in one isolated ARM64 VM."""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from importlib import import_module

from shield_build.appliance_image import check_archive

boot_fixture = import_module("verify-rauc-boot-vm")
ROOT = boot_fixture.ROOT
SOURCE = ROOT / "debian"
MIB = 1024**2
SLOT_MIB = 1536


def build_slot(archive, tree, output):
    subprocess.run(
        ["fakeroot", "bash", "-euc",
         'tar --numeric-owner -xpf "$1" -C "$2"; truncate -s "$3"M "$4"; '
         'mke2fs -q -F -t ext4 -d "$2" "$4"; e2fsck -fn "$4"',
         "build-slot", str(archive), str(tree), str(SLOT_MIB), str(output)],
        env=dict(os.environ, FAKEROOTDONTTRYCHOWN="1"), check=True,
    )


def build_inputs(tree, image, size_mib):
    # RAUC checks the owner of a plain bundle even on a read-only filesystem.
    subprocess.run(
        ["fakeroot", "bash", "-euc",
         'chown -R 0:0 "$1"; truncate -s "$2"M "$3"; mke2fs -q -F -t ext4 -d "$1" "$3"',
         "build-inputs", str(tree), str(size_mib), str(image)],
        env=dict(os.environ, FAKEROOTDONTTRYCHOWN="1"), check=True,
    )


def sign_bundle(output, bundle_tree, image, tools):
    certificate, key = output / "trusted.pem", output / "private-test.key"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-sha256", "-days", "2", "-subj", "/CN=Shield appliance VM only",
                    "-keyout", str(key), "-out", str(certificate)], check=True, capture_output=True)
    key.chmod(0o600)
    shutil.move(image, bundle_tree / "rootfs.ext4")
    (bundle_tree / "manifest.raucm").write_text(
        "[update]\ncompatible=nvidia,p2894-0050-a04\nversion=0.0.1-vm-test\n"
        "[bundle]\nformat=plain\n[image.rootfs]\nfilename=rootfs.ext4\n")
    env = dict(os.environ, PATH=f"{tools}/usr/bin:{os.environ['PATH']}",
               LD_LIBRARY_PATH=f"{tools}/usr/lib/x86_64-linux-gnu")
    bundle = output / "candidate.raucb"
    subprocess.run(["rauc", "bundle", f"--cert={certificate}", f"--key={key}",
                    "--mksquashfs-args=-processors 2 -comp gzip", str(bundle_tree), str(bundle)],
                   env=env, check=True)
    subprocess.run(["rauc", f"--keyring={certificate}", "info", str(bundle)], env=env, check=True)
    return bundle, certificate


def initramfs(output, sysroot, module):
    tree = output / "initramfs"
    boot_fixture.python_runtime(tree, sysroot)
    for name in ("dev", "proc", "sys", "state", "next", "lab"):
        (tree / name).mkdir()
    for target, source in {"init": "rauc-appliance-init.py",
                           "rauc_appliance_support.py": "rauc-appliance-support.py"}.items():
        shutil.copy2(SOURCE / source, tree / target)
    (tree / "init").chmod(0o755)
    shutil.copy2(module, tree / "overlay.ko")
    names = [".", *(str(path.relative_to(tree)) for path in sorted(tree.rglob("*")))]
    archive = subprocess.run(["cpio", "--quiet", "--null", "-o", "-H", "newc", "--owner=0:0"],
                             input=("\0".join(names) + "\0").encode(), capture_output=True,
                             cwd=tree, check=True).stdout
    (output / "initramfs.cpio.gz").write_bytes(gzip.compress(archive, mtime=0))


def prepare_input(args, roots, bundle, certificate, shared):
    (shared / "candidate.raucb").hardlink_to(bundle)
    shutil.copy2(certificate, shared / "trusted.pem")
    (shared / "roots.json").write_text(json.dumps(roots))
    for target, source in {"run.py": "rauc-appliance-guest.py",
                           "rauc_appliance_support.py": "rauc-appliance-support.py",
                           "boot-backend": "rauc-boot-store.py"}.items():
        shutil.copy2(SOURCE / source, shared / target)
    shutil.copytree(args.rauc_debs, shared / "debs", ignore=lambda _, paths: [
        name for name in paths if not name.endswith(".deb")])
    build_inputs(shared, args.output / "inputs.ext4", bundle.stat().st_size // MIB + 256)


def prepare_state(output, state):
    (state / "phase").write_text("install")
    (state / "LAB-ONLY").touch()
    (state / "boot-state.json").write_text(json.dumps(
        dict(version=1, committed="A", candidate=None, trial_boot=None)))
    boot_fixture.filesystem(state, output / "state.ext4", 4096)
    with (output / "B.ext4").open("xb") as empty:
        empty.truncate(SLOT_MIB * MIB)


def prepare(args, roots):
    output = args.output
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        scratch = Path(scratch)
        for name in ("a", "b", "bundle", "input", "state"):
            (scratch / name).mkdir()
        build_slot(args.root_a, scratch / "a", output / "A.ext4")
        initramfs(output, scratch / "a", args.overlay_module)
        build_slot(args.root_b, scratch / "b", scratch / "candidate.ext4")
        candidate_hash = boot_fixture.sha(scratch / "candidate.ext4")
        bundle, certificate = sign_bundle(output, scratch / "bundle", scratch / "candidate.ext4", args.tools_root)
        prepare_input(args, roots, bundle, certificate, scratch / "input")
        prepare_state(output, scratch / "state")
    return candidate_hash


def boot(qemu, kernel, output):
    command = [str(qemu), "-machine", "virt", "-cpu", "cortex-a72", "-smp", "4", "-m", "3072",
               "-nodefaults", "-display", "none", "-serial", "stdio", "-monitor", "none",
               "-nic", "none", "-kernel", str(kernel), "-initrd", str(output / "initramfs.cpio.gz"),
               "-append", "console=ttyAMA0 rdinit=/init panic=0 shield.rauc-appliance=1"]
    for name in ("state", "A", "B", "inputs"):
        path = output / (name + ".ext4")
        if not path.is_file() or path.is_symlink():
            raise RuntimeError("Only disposable regular disk images are permitted")
        if "," in str(path):
            raise RuntimeError("QEMU disk paths must not contain commas")
        readonly = ",readonly=on" if name in {"A", "inputs"} else ""
        command += ["-drive", f"file={path},format=raw,if=virtio,cache=none{readonly}"]
    log = output / "vm.log"
    count = 0
    with log.open("wb") as serial, subprocess.Popen(command, stdout=serial, stderr=subprocess.STDOUT) as vm:
        deadline = time.monotonic() + 1800
        try:
            while vm.poll() is None and time.monotonic() < deadline:
                records = boot_fixture.serial_records(log)
                serial_text = log.read_text(errors="replace")
                if any(marker in serial_text for marker in ("Kernel panic - not syncing", "SHIELD_AB_ERROR=")):
                    raise RuntimeError(f"VM rehearsal failed. See {log}")
                if len(records) > count:
                    for record in records[count:]:
                        print(f"Reached {record['phase']} on {record['slot']}", flush=True)
                    count = len(records)
                time.sleep(1)
            if vm.poll() is None or vm.returncode:
                raise RuntimeError(f"QEMU did not shut down cleanly. See {log}")
        finally:
            if vm.poll() is None:
                vm.kill()
                vm.wait()
    return boot_fixture.serial_records(log)


def verify_run(qemu, kernel, output, roots, candidate):
    active = boot_fixture.sha(output / "A.ext4")
    records = boot(qemu, kernel, output)
    final = {slot: boot_fixture.sha(output / (slot + ".ext4")) for slot in roots}
    sequence = [(record["phase"], record["slot"]) for record in records]
    if (sequence != [("install", "A"), ("reject", "B"), ("recover", "A"), ("confirm", "B"), ("verify", "B")]
            or len({r["boot_id"] for r in records}) != 5
            or not records[2].get("rollback_database_unchanged")
            or not records[1].get("jellyfin_unhealthy")
            or {r.get("jellyfin_health") for i, r in enumerate(records) if i != 1} != {"Healthy"}
            or len({r.get("jellyfin_id") for i, r in enumerate(records) if i != 1}) != 1
            or final != {"A": active, "B": candidate}):
        raise RuntimeError(f"Unexpected boot results or on-disk slot bytes: {sequence} {final}")
    subprocess.run(["e2fsck", "-fn", str(output / "state.ext4")], check=True)
    receipt = dict(status="PASS", scope="Isolated ARM64 QEMU, full Debian appliance slots and real Jellyfin",
                   root_versions=roots, slot_sha256=final, bundle_sha256=boot_fixture.sha(output / "candidate.raucb"),
                   boots=records, vm_instances=1, physical_device_access=False, jellyfin_schema_upgrade=False)
    (output / "APPLIANCE-UPDATE-CHECK.json").write_text(json.dumps(receipt, indent=2) + "\n")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root-a", "root-b", "kernel", "overlay-module", "tools-root", "rauc-debs", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    for name, path in vars(args).items():
        path = path.resolve()
        if not path.is_relative_to(ROOT / "build") or (path.exists() if name == "output" else not path.exists()):
            parser.error("Use explicit workspace build inputs and a fresh output directory")
        setattr(args, name, path)
    if not list(args.rauc_debs.glob("*.deb")):
        parser.error("ARM64 RAUC and dependencies must be staged offline")
    proofs = [check_archive(path) for path in (args.root_a, args.root_b)]
    kernel = subprocess.check_output(["modinfo", "-F", "vermagic", str(args.overlay_module)], text=True).split()[0]
    if proofs[0]["version"] == proofs[1]["version"] or any(p["kernel"] != kernel for p in proofs):
        parser.error("Need distinct full appliance releases with paired kernel modules")
    qemu = ROOT / "build/ci-tools-local/qemu-system-aarch64"
    if not qemu.is_file():
        qemu = shutil.which("qemu-system-aarch64")
    if qemu is None:
        parser.error("QEMU ARM64 is required")

    args.output.mkdir(mode=0o700)
    roots = dict(zip(("A", "B"), (p["version"] for p in proofs), strict=True))
    candidate = prepare(args, roots)
    verify_run(qemu, args.kernel, args.output, roots, candidate)


if __name__ == "__main__":
    main()
