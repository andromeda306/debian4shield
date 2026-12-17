#!/usr/bin/env python3
"""Resolve explicit stable versions into a PROPOSED lock; never change active pins."""
import argparse
import email
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent


def metadata(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aiohttp", required=True)
    parser.add_argument("--ghostty", required=True)
    args = parser.parse_args()
    if not all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in [args.aiohttp, args.ghostty]):
        parser.error("explicit stable x.y.z versions required")
    out = ROOT / "build/web-console/update-proposal"
    wheels = out / "wheels"
    if out.exists():
        parser.error("proposal directory exists; preserve/review it before resolving again")
    wheels.mkdir(parents=True)
    subprocess.run([sys.executable, "-m", "pip", "download", "--only-binary=:all:",
                    "--platform", "manylinux2014_aarch64", "--platform", "manylinux_2_28_aarch64",
                    "--implementation", "cp", "--python-version", "313", "--abi", "cp313",
                    "--dest", str(wheels), "aiohttp==" + args.aiohttp], check=True)
    ghostty = metadata("https://registry.npmjs.org/ghostty-web/" + args.ghostty)
    lock = {"schema": 1, "python": "3.13", "implementation": "cpython", "architecture": "aarch64",
            "ghostty_web": {"version": args.ghostty, "url": ghostty["dist"]["tarball"],
                            "integrity": ghostty["dist"]["integrity"]}, "wheels": []}
    for path in sorted(wheels.glob("*.whl")):
        with zipfile.ZipFile(path) as wheel:
            info = email.message_from_bytes(wheel.read(next(n for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))))
        name, version = info["Name"], info["Version"]
        package = metadata(f"https://pypi.org/pypi/{name}/{version}/json")
        artifact = next(p for p in package["urls"] if p["filename"] == path.name)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha != artifact["digests"]["sha256"]:
            raise ValueError("Wheel checksum mismatch")
        lock["wheels"].append({"name": name, "version": version, "filename": path.name,
                               "url": artifact["url"], "sha256": sha})
    (out / "dependencies.proposed.lock.json").write_text(json.dumps(lock, indent=2) + "\n")
    print("Review proposed lock, licenses and advisories before copying it to debian/web-console/dependencies.lock.json; then rebuild and test.")


if __name__ == "__main__":
    main()
