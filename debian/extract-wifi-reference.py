#!/usr/bin/env python3
"""Extract Wi-Fi data from a local official 2017 archive; never run flash scripts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("archive", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent.parent
reference = root / "vendor/firmware-reference/nvidia-2017-9.2.1"
firmware = root / "device-info/wifi-firmware"
reference.mkdir(parents=True, exist_ok=True)
firmware.mkdir(parents=True, exist_ok=True, mode=0o700)
with args.archive.open("rb") as stream:
    archive_hash = hashlib.file_digest(stream, "sha256").hexdigest()
expected = "b58b91891f9e12a9769fa5fc0ef235d0793fb15226f226fff178e794b9fc2821"
if archive_hash != expected:
    raise SystemExit("Archive differs from the supplied/inspected 2017 9.2.1 download; review provenance before extraction")
selected = {"android-info.txt", "blob", "boot.img", "recovery.img", "vendor.img"}
found = set()
with tarfile.open(args.archive, "r|gz") as archive:
    for member in archive:
        name = member.name.removeprefix("./")
        if name in selected and member.isfile():
            destination = reference / name
            if destination.exists():
                raise SystemExit(f"Refusing to overwrite reference file: {destination}")
            with archive.extractfile(member) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output, 4 * 1024 * 1024)
            destination.chmod(0o600)
            found.add(name)
if found != selected:
    raise SystemExit(f"Missing reference members: {selected - found}")
vendor = reference / "vendor.img"
raw = reference / "vendor.raw"
with vendor.open("rb") as stream:
    sparse = struct.unpack("<I", stream.read(4))[0] == 0xED26FF3A
if sparse:
    subprocess.run(["simg2img", str(vendor), str(raw)], check=True)
else:
    shutil.copyfile(vendor, raw)
files = []
for name in ("fw_bcmdhd.bin", "nvram_darcy_a00.txt", "bcmdhd_clm_darcy.blob"):
    destination = firmware / name
    if destination.exists():
        raise SystemExit(f"Refusing to overwrite existing firmware: {destination}")
    subprocess.run(["debugfs", "-R", f"dump /firmware/{name} {destination}", str(raw)], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if not destination.is_file() or destination.stat().st_size == 0:
        raise SystemExit(f"Vendor image did not contain required firmware: {name}")
    with destination.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    files.append({"name": name, "bytes": destination.stat().st_size, "sha256": digest})
nvram = (firmware / "nvram_darcy_a00.txt").read_text(errors="replace")
if "boardtype=" not in nvram or "macaddr=" not in nvram:
    raise SystemExit("Unexpected NVRAM format; inspect before use")
mac = next(line.split("=", 1)[1].strip() for line in nvram.splitlines() if line.startswith("macaddr="))
manifest = {
    "source": "User-downloaded official NVIDIA Shield TV 2017 16GB recovery 9.2.1",
    "archive_sha256": archive_hash,
    "purpose": "Read-only Wi-Fi firmware reference; not a 9.2.4 restoration backup",
    "android_restoration_approved": False,
    "actual_radio_tested": False,
    "nvram_macaddr": mac,
    "mac_identity_requires_validation": True,
    "files": files,
}
(firmware / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))
