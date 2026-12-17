#!/usr/bin/env python3
"""Fetch verified pinned browser assets and create a portable console add-on."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import PurePosixPath
import csv
import struct
import subprocess

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build/web-console"
LOCKFILE = ROOT / "debian/web-console/dependencies.lock.json"


def download(url, path):
    if not path.exists():
        partial = path.with_suffix(path.suffix + ".partial")
        with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as output:
            shutil.copyfileobj(response, output)
        partial.replace(path)


def stage_runtime(lock, lib):
    """Install hash-locked ARM64 wheels as private files; never run target pip."""
    wheels = OUT / "wheels"
    wheels.mkdir(exist_ok=True)
    runtime = lib / "python"
    if runtime.exists():
        shutil.rmtree(runtime)
    runtime.mkdir()
    for entry in lock["wheels"]:
        path = wheels / entry["filename"]
        if path.name != entry["filename"] or not entry["url"].startswith("https://files.pythonhosted.org/"):
            raise ValueError("Invalid wheel location in lock")
        download(entry["url"], path)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                raise ValueError(f"Wheel integrity mismatch: {path.name}")
        with zipfile.ZipFile(path) as wheel:
            for name in wheel.namelist():
                relative = PurePosixPath(name)
                if relative.is_absolute() or ".." in relative.parts or ".data" in relative.parts[0]:
                    raise ValueError("Unsupported/unsafe wheel layout")
                if name.endswith("/"):
                    continue
                destination = runtime / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(wheel.read(name))
    # Wheels carry debugging symbols; retain them in the downloaded cache, not
    # in the tiny deployed console. Keep all runtime symbols and package metadata.
    native = {}
    for path in runtime.rglob("*.so"):
        content = path.read_bytes()
        if content[:4] != b"\x7fELF" or struct.unpack_from("<H", content, 18)[0] != 183:
            raise ValueError("Runtime wheel contains a non-AArch64 native library")
        before = path.stat().st_size
        subprocess.run(["aarch64-linux-gnu-strip", "--strip-unneeded", str(path)], check=True)
        native[str(path.relative_to(runtime))] = {"before": before, "after": path.stat().st_size}
    # RECORD describes installed files after this intentional transformation.
    for record in runtime.glob("*.dist-info/RECORD"):
        rows = list(csv.reader(record.read_text().splitlines()))
        for row in rows:
            if row[0] in native:
                content = (runtime / row[0]).read_bytes()
                row[1:] = ["sha256=" + base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode().rstrip("="), str(len(content))]
        with record.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
    (lib / "runtime-transform.json").write_text(json.dumps({
        "tool": subprocess.check_output(["aarch64-linux-gnu-strip", "--version"], text=True).splitlines()[0],
        "operation": "strip-unneeded; runtime symbols preserved; original wheels retained in build cache",
        "native_libraries": native,
    }, indent=2) + "\n")
    shutil.copy2(LOCKFILE, lib / "dependencies.lock.json")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lock = json.loads(LOCKFILE.read_text())
    ghostty = lock["ghostty_web"]
    archive = OUT / f"ghostty-web-{ghostty['version']}.tgz"
    download(ghostty["url"], archive)
    data = archive.read_bytes()
    if "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode() != ghostty["integrity"]:
        raise SystemExit("Ghostty archive integrity mismatch; refusing assets")
    stage = OUT / "addon"
    if stage.exists():
        # Regenerate output only; downloaded hash-locked wheels/assets stay cached.
        shutil.rmtree(stage)
    stage.mkdir(exist_ok=True)
    lib = stage / "usr/local/lib/shield-web-console"
    shutil.copytree(ROOT / "debian/web-console/static", lib / "static", dirs_exist_ok=True)
    for name in ["server.py", "credentials.py", "pty-shell.py", "runtime_check.py",
                 "console_process.py", "system_info.py", "network_info.py"]:
        shutil.copy2(ROOT / "debian/web-console" / name, lib / name)
    shutil.copy2(ROOT / "debian/overlay/usr/local/lib/shield/media_storage.py", lib / "media_storage.py")
    stage_runtime(lock, lib)
    with tarfile.open(archive) as source:
        for name, destination in [
            ("package/dist/ghostty-web.umd.cjs", lib / "static/ghostty-web.js"),
            ("package/dist/ghostty-vt.wasm", lib / "static/ghostty-vt.wasm"),
            ("package/LICENSE", lib / "GHOSTTY-WEB-LICENSE"),
        ]:
            destination.write_bytes(source.extractfile(name).read())
    if not (lib / "static/ghostty-vt.wasm").read_bytes().startswith(b"\0asm"):
        raise SystemExit("Invalid WASM asset")
    (lib / "GHOSTTY-WEB-PROVENANCE.json").write_text(json.dumps({
        "package": "ghostty-web", **ghostty,
        "note": "Ghostty-derived WASM parser, browser canvas renderer; not native desktop libghostty",
    }, indent=2) + "\n")
    (lib / "FILES-SHA256.json").write_text(json.dumps({
        str(p.relative_to(lib)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(lib.rglob("*")) if p.is_file() and p.name != "FILES-SHA256.json"
    }, indent=2) + "\n")
    shutil.copy2(ROOT / "debian/web-console/shield-web-console.service", stage / "shield-web-console.service.in")
    shutil.copy2(ROOT / "debian/install-web-console.sh", stage / "install-web-console.sh")
    shutil.copy2(ROOT / "debian/WEB_CONSOLE.md", stage / "README.md")
    shutil.copy2(ROOT / "debian/MAINTENANCE.md", stage / "MAINTENANCE.md")
    release = OUT / "shield-web-console-addon.tar.gz"
    with tarfile.open(release, "w:gz") as target:
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                info = target.gettarinfo(str(path), str(path.relative_to(stage)))
                info.uid = info.gid = 0
                info.uname = info.gname = "root"
                info.mode = 0o755 if path.name == "install-web-console.sh" else 0o644
                with path.open("rb") as stream:
                    target.addfile(info, stream)
    digest = hashlib.file_digest(release.open("rb"), "sha256").hexdigest()
    release.with_suffix(release.suffix + ".sha256").write_text(f"{digest}  {release.name}\n")
    print(release)


if __name__ == "__main__":
    main()
