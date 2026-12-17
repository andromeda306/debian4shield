#!/usr/bin/env python3
"""Merge a verified VM package layer into a NEW regular rootfs tar, never a disk."""
import argparse
from shield_build.integrity import digest
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path(__file__).resolve().parent.parent


def name(member):
    path = PurePosixPath(member.name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Unsafe archive path")
    return str(path)


def package_list(data):
    return dict(line.split(b"\t", 1) for line in data.splitlines() if b"\t" in line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layer", type=Path)
    parser.add_argument("--base", type=Path, default=ROOT / "build/debian/rootfs.tar")
    parser.add_argument("--output", type=Path, default=ROOT / "build/debian/rootfs-web-console.tar")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "build") or output.exists():
        parser.error("output must be a new regular build/ file")
    layer_file = args.layer / "layer.tar"
    checksums = {}
    for line in (args.layer / "SHA256SUMS").read_text().splitlines():
        expected, filename = line.split()
        if PurePosixPath(filename).name != filename or filename in checksums:
            parser.error("unsafe/duplicate layer checksum entry")
        checksums[filename] = expected
        if digest(args.layer / filename) != expected:
            parser.error("layer checksum mismatch: " + filename)
    required = {"layer.tar", "before.tsv", "after.tsv"}
    if not required <= checksums.keys():
        parser.error("layer manifest must hash package metadata as well as the archive; regenerate legacy layer")
    expected = checksums["layer.tar"]
    before = package_list((args.layer / "before.tsv").read_bytes())
    after = package_list((args.layer / "after.tsv").read_bytes())
    deletions_file = args.layer / "deleted-files.json"
    deletions = set(json.loads(deletions_file.read_text())) if deletions_file.exists() else set()
    if deletions_file.exists() and "deleted-files.json" not in checksums:
        parser.error("unhashed deletion metadata")
    if any(n in {"", "."} or PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts for n in deletions):
        parser.error("unsafe deletion path")
    if not before.keys() <= after.keys():
        parser.error("layer removed packages; deletion handling requires review")
    partial = output.with_suffix(output.suffix + ".partial")
    if partial.exists():
        parser.error("partial output already exists")
    with tarfile.open(args.base) as base, tarfile.open(layer_file) as layer:
        base_manifest = next(m for m in base if name(m) == "usr/share/shield-build/packages.tsv")
        if package_list(base.extractfile(base_manifest).read()) != before:
            parser.error("APT layer base differs from rootfs; refusing to mix package databases")
        layer_members = {name(m): m for m in layer}
        replacements = set(layer_members)
        if any(p.startswith(("home/", "var/log/", "var/lib/systemd/random-seed")) or
               p in {"etc/machine-id", "etc/shadow"} or p.startswith("etc/ssh/ssh_host_")
               or p.startswith(("var/lib/samba/", "var/cache/samba/", "srv/media/", "var/lib/shield-bootlogs/"))
               or p in {"etc/shield/media-uuid", "var/lib/shield/samba-account.ready",
                         "etc/systemd/system/srv-media.mount",
                         "etc/systemd/system/smbd.service.d/30-media-mount.conf"}
               for p, member in layer_members.items() if not member.isdir()):
            parser.error("layer contains runtime identity, credentials or logs")
        with tarfile.open(partial, "w", format=tarfile.PAX_FORMAT) as merged:
            for member in base:
                if member.isdir() and name(member) in deletions:
                    parser.error("layer may delete obsolete files, not directories")
                if name(member) not in replacements and name(member) not in deletions:
                    merged.addfile(member, base.extractfile(member) if member.isfile() else None)
            for member in layer:
                merged.addfile(member, layer.extractfile(member) if member.isfile() else None)
    partial.rename(output)
    report = {"base": str(args.base), "base_sha256": digest(args.base),
              "layer_sha256": expected, "metadata_sha256": digest(args.layer / "SHA256SUMS"),
              "path": str(output), "bytes": output.stat().st_size,
              "sha256": digest(output), "hardware_tested": False}
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
