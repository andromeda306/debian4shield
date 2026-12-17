#!/usr/bin/env python3
"""Package only the Samba/media/log configuration; no device or service actions."""
import hashlib
import io
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent.parent
FILES = ["install-samba.sh", "configure-samba-root.sh", "samba/smb.conf.in",
         "overlay/usr/local/lib/shield/media_storage.py",
         "overlay/usr/local/sbin/shield-media-check", "overlay/usr/local/sbin/shield-configure-media",
         "overlay/usr/local/sbin/shield-samba-account",
         "overlay/etc/systemd/system/shield-samba-account.service",
         "overlay/etc/systemd/system/smbd.service.d/20-shield-media.conf",
         "overlay/etc/systemd/journald.conf.d/10-bounded.conf"]

out = ROOT / "build/samba-test"
out.mkdir(exist_ok=True, parents=True)
archive = out / "samba-addon.tar.gz"
with tarfile.open(archive, "w:gz") as target:
    checksums = []
    for name in FILES:
        source = ROOT / "debian" / name
        info = target.gettarinfo(str(source), name)
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        with source.open("rb") as stream:
            target.addfile(info, stream)
        checksums.append(hashlib.sha256(source.read_bytes()).hexdigest() + "  " + name)
    data = ("\n".join(checksums) + "\n").encode()
    info = tarfile.TarInfo("SOURCE-SHA256SUMS")
    info.size = len(data)
    info.mode = 0o644
    target.addfile(info, io.BytesIO(data))
archive.with_suffix(".gz.sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n")
print(archive)
