#!/usr/bin/env python3
"""Package the optional HEVC implementation with its ARM64 runtime."""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import tarfile

from shield_build.integrity import digest, verify_hashes

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_LIBRARIES = {
    "libx264.so.164": "usr/lib/aarch64-linux-gnu/libx264.so.164",
    "libdrm.so.2": "opt/shield-decoder-test/lib/libdrm.so.2",
}
README = '''# Optional Shield HEVC implementation

Contains only /opt/shield-hevc. No kernel, firmware, partition, service or
identity changes. Not installed automatically. Matching VIC kernel required.

After extracting as root, the real CLI is:

/opt/shield-hevc/bin/ffmpeg-direct -threads 1 -shield_nvdec 1 -i INPUT.mp4 -c:v libx264 -preset ultrafast -c:a aac OUTPUT.mp4

For SDR Main8 3840x2160 ->1920x1080, add -shield_scale1080 1 BEFORE -i.
Main10 supports this only when manifest main10_vic_scaling is true.
This runs NVDEC then VIC and avoids full4K CPU readback. Main10 decoding returns
full-precision planar10-bit frames unless explicitly scaling. The opt-in Main10
scaler selects high bytes then applies VIC two-tap scaling to8-bit SDR output;
this deliberately discards the low2 significant bits before filtering.
If the manifest enables pq_half_mode, mode 2 produces 1080p 10-bit PQ frames
for separate tone mapping. The default mode uses an exact CPU box average of
the decoded surface. For a build with main10_vic_scaling, experiment with
SHIELD_HEVC_PQ_VIC_TEST=1 to scale both bytes through VIC.
Mode 2 produces PQ video. Builds with tonemapx in the manifest can apply
Hable in the same invocation. See debian/HDR_TONEMAPPING.md in the repository
for the verified filter settings and test scope. Jellyfin admission is limited
to SDR.
Use an external media filesystem for full transcodes; do not fill the root disk.
The ordinary CPU path remains available by omitting -shield_nvdec.

Optional Jellyfin FFmpeg path: /opt/shield-hevc/bin/ffmpeg. Keep Jellyfin hardware
acceleration set to None: the adapter injects this custom implementation for
supported ordinary HEVC libx264 jobs. Direct Play/remux, non-HEVC, complex or
unsupported filters and HDR/Dolby Vision retain installed FFmpeg. Startup
admission failures fall back before writing output; midstream failures stop
rather than silently restarting an already-served stream. Set SHIELD_HEVC_DISABLE=1
or restore /usr/lib/jellyfin-ffmpeg/ffmpeg for immediate CPU rollback.

Supported initial runtime: Main/Main10 4:2:0, base layer, one VCL slice per
picture, <=3840x2160, short-term references (up to4 Main8/up to3 Main10).
Tiles, custom scaling lists, PCM, multilayer/range extensions, long-term refs,
midstream size/depth changes and unsupported profiles fail explicitly. SAO,
WPP and B-reference mappings are implemented; consult current acceptance docs
for what has actually run. Existing installed drivers/caps are unchanged.

New runtime reuses a bounded surface pool, <=4MiB input buffer, <=32MiB scratch,
allocation budget,2s fence timeout and fault latch. Sessions are not limited to
embedded clips. Optional -shield_max_frames N supplies a diagnostic limit;
0 uses per-job resource bounds. Long-running/concurrency/production acceptance
remains separate. No hardware encoding/NVENC claim.
'''


def copy(source, destination, mode=0o644):
    shutil.copyfile(source, destination)
    destination.chmod(mode)


def checked_inputs(base):
    receipt = json.loads((base / "BUILD.json").read_text())
    required = [str((base / name).relative_to(ROOT))
                for name in ("build/ffmpeg", "lib/libshield-hevc.so")]
    verify_hashes(ROOT, receipt["sha256"], required=required, label="Build source/artifact")
    libraries = {name: ROOT / "build/vic-research/image/stage" / relative
                 for name, relative in RUNTIME_LIBRARIES.items()}
    for name, path in libraries.items():
        with path.open("rb") as library:
            header = library.read(20)
        if header[:6] != b"\x7fELF\x02\x01" or int.from_bytes(header[18:20], "little") != 183:
            raise ValueError("ARM64 runtime required: " + name)
    return receipt, libraries


def stage_payload(base, home, receipt, libraries):
    for directory in ("bin", "lib"):
        (home / directory).mkdir(parents=True)
    copy(base / "build/ffmpeg", home / "bin/ffmpeg-hevc", 0o755)
    copy(base / "lib/libshield-hevc.so", home / "lib/libshield-hevc.so")
    for name, path in libraries.items():
        copy(path, home / "lib" / name)
    copy(ROOT / "debian/jellyfin/hevc_adapter.py", home / "bin/hevc_adapter.py")
    copy(ROOT / "debian/jellyfin/hevc_launcher.py", home / "bin/ffmpeg", 0o755)
    commands = {
        "ffprobe": '#!/bin/sh\nexec /usr/lib/jellyfin-ffmpeg/ffprobe "$@"\n',
        "ffmpeg-direct": """#!/bin/sh
set -eu
profile=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
export LD_LIBRARY_PATH="$profile/lib:/usr/lib/jellyfin-ffmpeg/lib"
export SHIELD_VIC_HALF_TEST=1 SHIELD_VIC_BILINEAR_TEST=1
export SHIELD_HEVC_DOWNLOAD_WORKERS="${SHIELD_HEVC_DOWNLOAD_WORKERS:-2}"
exec "$profile/bin/ffmpeg-hevc" -xerror "$@"
""",
    }
    for name, script in commands.items():
        path = home / "bin" / name
        path.write_text(script)
        path.chmod(0o755)
    manifest = {
        "scope": ("optional stream-driven Main/Main10 HEVC NVDEC; "
                  "Main8/Main10 SDR 4K->1080p VIC (build capability gated); experimental production acceptance"),
        **{key: receipt.get(key) is True for key in ("main10_vic_scaling", "pq_half_mode", "tonemapx")},
        "kernel": "7.3.3-shield-vic-test",
        "default_service_changed": False,
        "identities_included": False,
        "files": {str(path.relative_to(home)): digest(path) for path in sorted(home.rglob("*")) if path.is_file()},
    }
    manifest_path = home / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    manifest_path.chmod(0o644)


def pack(rootfs, archive):
    with archive.open("xb") as output, gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as tar:
            for path in sorted(rootfs.rglob("*")):
                entry = tar.gettarinfo(str(path), arcname=str(path.relative_to(rootfs)))
                entry.uid = entry.gid = entry.mtime = 0
                entry.uname = entry.gname = "root"
                if entry.isdir():
                    entry.mode = 0o755
                if entry.isfile():
                    with path.open("rb") as data:
                        tar.addfile(entry, data)
                else:
                    tar.addfile(entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base, output = args.build.resolve(), args.output.resolve()
    if not base.is_relative_to(ROOT / "build") or not output.is_relative_to(ROOT / "build") or output.exists():
        parser.error("Reviewed build and fresh output required")
    try:
        receipt, libraries = checked_inputs(base)
    except (OSError, KeyError, ValueError) as error:
        parser.error(str(error))

    output.mkdir(parents=True)
    rootfs = output / "rootfs"
    stage_payload(base, rootfs / "opt/shield-hevc", receipt, libraries)
    archive = output / "shield-hevc-runtime.tar.gz"
    pack(rootfs, archive)
    (output / "SHA256SUMS").write_text(f"{digest(archive)}  {archive.name}\n")
    (output / "README.md").write_text(README)
    print(archive)


if __name__ == "__main__":
    main()
