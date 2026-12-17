#!/usr/bin/env python3
"""Reject a module cache from a different config/kernel, even at the same release."""
import argparse
from shield_build.integrity import digest
import json
from pathlib import Path


def validate(stage, build):
    metadata = json.loads((stage / "BUILD-METADATA.json").read_text())
    expected = {
        "kernel_release": (build / "include/config/kernel.release").read_text().strip(),
        "config_sha256": digest(build / ".config"),
        "kernel_image_sha256": digest(build / "arch/arm64/boot/Image.gz"),
    }
    if any(metadata.get(key) != value for key, value in expected.items()):
        raise ValueError("Staged modules do not match the selected kernel/config; preserve and restage the cache")
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(validate(args.stage, args.build), sort_keys=True))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Module cache validation failed: {error}\n")


if __name__ == "__main__":
    main()
