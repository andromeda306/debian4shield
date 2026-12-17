#!/usr/bin/env python3
"""Stage verified regular-file artifacts for review, without device access."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,63}", args.name):
        parser.error("name must be a simple directory name")
    subprocess.run(["python3", str(ROOT / "debian/artifact-report.py"), "--verify"], check=True)
    report_path = ROOT / "build/debian/artifact-report.json"
    report = json.loads(report_path.read_text())
    parent = ROOT / "build/releases"
    parent.mkdir(parents=True, exist_ok=True)
    if not parent.resolve().is_relative_to(ROOT):
        parser.error("release directory must stay within the repository")
    out = parent / args.name
    out.mkdir()  # Refuse an existing release; never overwrite reviewed bytes.
    for entry in report["artifacts"]:
        source = ROOT / entry["path"]
        if source.suffix == ".tar":
            continue  # Deployment needs the ext4 image, not a duplicate archive.
        subprocess.run(["cp", "--reflink=auto", "--sparse=always", "--",
                        str(source), str(out / source.name)], check=True)
    shutil.copy2(report_path, out / report_path.name)
    for name in ("DEPLOYMENT.md", "LIVE_DEBUG.md", "GPU_ROADMAP.md", "UPSTREAM_AUDIT.md"):
        shutil.copy2(ROOT / "debian" / name, out / name)
    shutil.copy2(ROOT / "debian/gpu-inspect.sh", out / "gpu-inspect.sh")
    (out / "README.txt").write_text(
        "EXPERIMENTAL HOST-VALIDATED BUILD; NOT APPROVED FOR SHIELD FLASHING\n\n"
        "Debian 13 ARM64, CLI only, Jellyfin, initial login shield / shield.\n"
        "No baked-in SSH login key; unique host keys generated on first boot.\n"
        "rootfs.img is an ext4 FILESYSTEM, not a partitioned disk image.\n"
        "Its deployment partition must be named darcy-root; grow ext4 offline.\n"
        "Historical comparison packager: artifacts may use the older baseline.\n"
        "For current supported builds use prepare-reviewed-release.py and its proof receipts.\n"
        "Authenticated matching 9.2.4 recovery exists; no device write is authorized here.\n"
        "Read DEPLOYMENT.md. No installer or disk writer is included.\n"
    )
    lines = []
    for path in sorted(out.iterdir()):
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        lines.append(f"{digest}  {path.name}\n")
    (out / "SHA256SUMS").write_text("".join(lines))
    print(out)


if __name__ == "__main__":
    main()
