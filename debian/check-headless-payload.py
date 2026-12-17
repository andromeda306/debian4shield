#!/usr/bin/env python3
"""Prove the headless candidate changes only boot flags relative to terminal."""
import hashlib
from shield_build.integrity import require
import json
from pathlib import Path
import struct
import zlib
from shield_build.fdt import properties

ROOT = Path(__file__).resolve().parent.parent


def main():
    baseline = ROOT / "build/system-supported-terminal"
    headless = ROOT / "build/system-supported-headless"
    old, new = properties(baseline / "darcy.dtb"), properties(headless / "darcy.dtb")
    differences = [key for key in old.keys() | new.keys() if old.get(key) != new.get(key)]
    require(differences == [('/chosen', 'bootargs')], differences)
    args = new[("/chosen", "bootargs")].decode().rstrip("\0").split()
    for expected in ["root=PARTLABEL=darcy-root", "rootwait=90", "module_blacklist=nouveau,tegra_drm,lm90"]:
        require(expected in args, 'Artifact validation failed: expected in args')
    require(not any(('systemd.debug_shell' in a or 'systemd.mask=jellyfin' in a or 'shield-log-sync' in a for a in args)), "Artifact validation failed: not any(('systemd.debug_shell' in a or 'systemd.mask=jellyfin' in a or 'shield-log-sync' in a for a in args))")
    old_fit = properties(baseline / "darcy-supported-terminal.itb")
    new_fit = properties(headless / "darcy-supported-headless.itb")
    for node in ["/images/kernel", "/images/initramfs"]:
        require(old_fit[node, 'data'] == new_fit[node, 'data'], node)
    module_metadata = json.loads((ROOT / "build/debian-modules-supported/BUILD-METADATA.json").read_text())
    require(hashlib.sha256(new_fit['/images/kernel', 'data']).hexdigest() == module_metadata['kernel_image_sha256'], "Artifact validation failed: hashlib.sha256(new_fit['/images/kernel', 'data']).hexdigest() == module_metadata['kernel_image_sha256']")
    image = (ROOT / "build/boot-uboot-darcy-supported-headless.img").read_bytes()
    old_image = (ROOT / "build/boot-uboot-darcy-supported-terminal.img").read_bytes()
    require(image[:8] == b'ANDROID!' and len(image) <= 26738688, "Artifact validation failed: image[:8] == b'ANDROID!' and len(image) <= 26738688")
    size = struct.unpack_from("<I", image, 8)[0]
    ramdisk = struct.unpack_from("<I", image, 16)[0]
    page = struct.unpack_from("<I", image, 36)[0]
    require(page == 2048, 'Artifact validation failed: page == 2048')
    for field_offset in [8, 12, 20, 24, 28, 32, 36, 40, 44]:
        require(image[field_offset:field_offset + 4] == old_image[field_offset:field_offset + 4], 'Artifact validation failed: image[field_offset:field_offset + 4] == old_image[field_offset:field_offset + 4]')
    require(image[page:page + size] == old_image[page:page + size], 'U-Boot changed')
    offset = page + ((size + page - 1) // page) * page
    report = {"scope": "host equivalence checks; no headless hardware boot or flash authorization",
              "kernel": module_metadata["kernel_release"], "bytes": len(image),
              "sha256": hashlib.sha256(image).hexdigest(), "ramdisk_bytes": ramdisk,
              "ramdisk_crc32": f"{zlib.crc32(image[offset:offset + ramdisk]):08x}",
              "hardware_dtb_unchanged_except_bootargs": True,
              "same_kernel_and_initramfs_as_live_terminal": True,
              "jellyfin_mask_removed": True, "passwordless_debug_shell_removed": True,
              "forced_one_second_sync_removed": True, "gpu_and_optional_sensor_isolation_retained": True,
              "flash_authorized": False}
    output = ROOT / "build/live-fixes/HEADLESS-PAYLOAD-CHECK.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
