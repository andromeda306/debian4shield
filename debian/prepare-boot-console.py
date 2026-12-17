#!/usr/bin/env python3
"""Prepare file-only boot console variants from the known eMMC and USB payloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from shield_build.fdt import properties

ROOT = Path(__file__).resolve().parents[1]
BASES = {
    "emmc": ("build/internal-storage-review/emmc-candidate/boot-emmc-trial.img",
             "7361c3ab16928f41854ecb7139c19691e6f03fcf658eb5d8f037e020c1b51b19", "UDA"),
    "usb": ("build/boot-uboot-darcy-supported-vic-bootfb-test.img",
            "97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145", "darcy-root"),
}
CONSOLE_ARGS = (
    "loglevel=5",
    "printk.time=1",
    "systemd.show_status=yes",
    "systemd.log_color=1",
    "systemd.status_unit_format=description",
)
BOOTARGS = ("/chosen", "bootargs")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*args, cwd=None):
    return subprocess.check_output(args, text=True, cwd=cwd,
                                   env=dict(os.environ, SOURCE_DATE_EPOCH="0"))


def unpack(image, into):
    args = shlex.split(run("unpack_bootimg", "--boot_img", image, "--out", into, "--format=mkbootimg"))
    return dict(zip(args[::2], args[1::2], strict=True))


def prepare_image(profile, output):
    source, expected, root = BASES[profile]
    source = ROOT / source
    if sha(source.read_bytes()) != expected:
        raise ValueError(f"Reviewed {profile} base changed")
    result = output / f"boot-{profile}-console.img"
    with tempfile.TemporaryDirectory(dir=output) as directory:
        work = Path(directory)
        original = unpack(source, work / "original")
        old_fit = properties(Path(original["--ramdisk"]))
        files = {"kernel": "Image.gz", "fdt": "darcy.dtb", "initramfs": "initramfs.cpio.gz"}
        for component, filename in files.items():
            data = old_fit[f"/images/{component}", "data"]
            if hashlib.sha256(data).digest() != old_fit[f"/images/{component}/hash", "value"]:
                raise ValueError(f"Original FIT {component} hash differs")
            (work / filename).write_bytes(data)
        dtb = work / "darcy.dtb"
        before = properties(dtb)
        args = before[BOOTARGS].rstrip(b"\0").decode()
        options = args.split()
        console_keys = {arg.split("=")[0] for arg in CONSOLE_ARGS} | {"quiet", "splash", "ignore_loglevel"}
        if (f"root=PARTLABEL={root}" not in options or "console=tty0" not in options
                or any(word.split("=")[0] in console_keys for word in options)):
            raise ValueError("Unexpected original boot console arguments")
        revised = args + " " + " ".join(CONSOLE_ARGS)
        run("fdtput", "-t", "s", dtb, *BOOTARGS, revised)
        after = properties(dtb)
        if after != (before | {BOOTARGS: revised.encode() + b"\0"}):
            raise ValueError("Device tree changed outside bootargs")

        fit = work / "console.itb"
        (work / "darcy.its").write_bytes((ROOT / "kernel/darcy.its").read_bytes())
        run("mkimage", "-f", "darcy.its", fit, cwd=work)
        new_fit = properties(fit)
        mutable = {("/", "timestamp"), ("/images/fdt", "data"), ("/images/fdt/hash", "value")}
        if (new_fit.keys() != old_fit.keys()
                or any(old_fit[key] != new_fit[key] for key in old_fit.keys() - mutable)
                or new_fit["/images/fdt", "data"] != dtb.read_bytes()
                or new_fit["/images/fdt/hash", "value"] != hashlib.sha256(dtb.read_bytes()).digest()):
            raise ValueError("Unexpected FIT change")

        wrap = original | {"--ramdisk": str(fit)}
        run("mkbootimg", *(value for item in wrap.items() for value in item), "--output", result)
        checked = unpack(result, work / "checked")
        if (checked.keys() != original.keys() or result.stat().st_size > 26738688
                or any(checked[key] != original[key] for key in checked.keys() - {"--kernel", "--ramdisk"})
                or Path(checked["--kernel"]).read_bytes() != Path(original["--kernel"]).read_bytes()
                or Path(checked["--ramdisk"]).read_bytes() != fit.read_bytes()):
            raise ValueError("Android wrapper validation failed")
    return dict(image=result.name, sha256=sha(result.read_bytes()), base_sha256=expected, bootargs=revised)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output.resolve()
    if not output.is_relative_to(ROOT / "build") or output.exists():
        parser.error("Use a fresh output directory under build/")
    output.mkdir()
    results = [prepare_image(profile, output) for profile in BASES]
    (output / "BOOT-CHECK.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
