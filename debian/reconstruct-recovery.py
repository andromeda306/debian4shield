#!/usr/bin/env python3
"""Reconstruct stock recovery offline; never execute the vendor shell recipe.

Inputs must come from an independently verified matching OTA. Matching the
recipe's SHA-1 is a consistency check, not independent package authentication.
Only regular workspace output is permitted. No device or partition is accessed.
"""
import argparse
import bz2
import hashlib
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
MAX_IMAGE = 0x1980000


def integer(data):
    if len(data) != 8:
        raise ValueError("truncated BSDIFF integer")
    value = int.from_bytes(data, "little")
    return -(value & ((1 << 63) - 1)) if value >> 63 else value


def decompress(data, limit):
    decoder = bz2.BZ2Decompressor()
    result = decoder.decompress(data, max_length=limit + 1)
    if len(result) > limit or not decoder.eof or decoder.unused_data:
        raise ValueError("invalid or oversized BSDIFF stream")
    return result


def apply_bsdiff(old, patch, expected_size):
    if patch[:8] != b"BSDIFF40" or len(patch) < 32:
        raise ValueError("expected BSDIFF40")
    control_length, diff_length, size = (integer(patch[i:i + 8]) for i in (8, 16, 24))
    if size != expected_size or not 0 < size <= MAX_IMAGE:
        raise ValueError("wrong recovery output size")
    if min(control_length, diff_length) < 0 or 32 + control_length + diff_length > len(patch):
        raise ValueError("invalid BSDIFF stream lengths")
    control = decompress(patch[32:32 + control_length], 1024 * 1024)
    diff = decompress(patch[32 + control_length:32 + control_length + diff_length], size)
    extra = decompress(patch[32 + control_length + diff_length:], size)
    result = bytearray(size)
    old_pos = new_pos = control_pos = diff_pos = extra_pos = 0
    while new_pos < size:
        if control_pos + 24 > len(control):
            raise ValueError("truncated BSDIFF controls")
        x, y, z = (integer(control[control_pos + i:control_pos + i + 8]) for i in (0, 8, 16))
        control_pos += 24
        if min(x, y) < 0 or new_pos + x + y > size:
            raise ValueError("invalid BSDIFF output range")
        if diff_pos + x > len(diff) or extra_pos + y > len(extra):
            raise ValueError("truncated BSDIFF data")
        for i in range(x):
            source = old[old_pos + i] if 0 <= old_pos + i < len(old) else 0
            result[new_pos + i] = (source + diff[diff_pos + i]) & 255
        new_pos += x
        old_pos += x
        diff_pos += x
        result[new_pos:new_pos + y] = extra[extra_pos:extra_pos + y]
        new_pos += y
        extra_pos += y
        old_pos += z
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "patch", "recipe", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    if not output.parent.resolve().is_relative_to(ROOT / "build"):
        parser.error("output must stay under the repository build directory")
    if output.exists() or output.is_symlink():
        parser.error("refusing existing output")
    if not args.recipe.is_file() or args.recipe.stat().st_size > 1024 * 1024:
        parser.error("recipe must be a bounded regular text file")
    recipe = args.recipe.read_text()
    source = re.search(r"--source EMMC:[^\n]+:(\d+):([a-f0-9]{40})", recipe)
    target = re.search(r"--target EMMC:[^\n]+:(\d+):([a-f0-9]{40})", recipe)
    if not source or not target:
        parser.error("recipe must explicitly supply source and target sizes/hashes")
    for path in (args.source, args.patch):
        if not path.is_file() or path.stat().st_size > MAX_IMAGE:
            parser.error("input must be a bounded regular file")
    old = args.source.read_bytes()
    if len(old) != int(source[1]) or hashlib.sha1(old).hexdigest() != source[2]:
        parser.error("boot source does not match the recovery recipe")
    result = apply_bsdiff(old, args.patch.read_bytes(), int(target[1]))
    if hashlib.sha1(result).hexdigest() != target[2]:
        parser.error("reconstructed recovery does not match the target hash")
    if result[:8] != b"ANDROID!":
        parser.error("result is not an Android boot image")
    with output.open("xb") as stream:
        stream.write(result)
    print(f"PASS: {len(result)} bytes; SHA256 {hashlib.sha256(result).hexdigest()}")
    print("Offline consistency verified; no restoration or hardware approval implied.")


if __name__ == "__main__":
    main()
