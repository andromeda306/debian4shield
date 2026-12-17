"""Exercise log rotation and bounds with an isolated filesystem and fake dmesg."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class BootCaptureTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("fakeroot"), "needs fakeroot for root-owned fixture installation")
    def test_refresh_rotation_and_size_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            output, boot, log = work / "logs", work / "boot-id", work / "kernel"
            script = (ROOT / "debian/overlay/usr/local/sbin/shield-capture-boot").read_text()
            script = script.replace("directory=/var/lib/shield-bootlogs", "directory=" + shlex.quote(str(output)))
            script = script.replace("/proc/sys/kernel/random/boot_id", str(boot))
            script = script.replace('/usr/local/lib/shield/fsync_evidence.py',
                                    str(ROOT / 'debian/overlay/usr/local/lib/shield/fsync_evidence.py'))
            (work / "capture").write_text(script)
            (work / "dmesg").write_text('#!/bin/sh\ncat "$FIXTURE_KERNEL_LOG"\n')
            (work / "dmesg").chmod(0o755)
            env = dict(os.environ, PATH=str(work) + ":" + os.environ["PATH"], FIXTURE_KERNEL_LOG=str(log))
            def run():
                subprocess.run(["fakeroot", "bash", str(work / "capture")], env=env,
                               check=True, capture_output=True)
            boot.write_text("first-boot\n")
            log.write_text("first kernel\n")
            run()
            self.assertEqual((output / "current-kernel.log").read_text(), "first kernel\n")
            self.assertEqual((output / "current-kernel.log").stat().st_mode & 0o777, 0o640)
            log.write_text("refreshed kernel\n")
            run()
            self.assertFalse((output / "previous-kernel.log").exists())
            boot.write_text("second-boot\n")
            log.write_bytes(b"X" * (3 * 1024 * 1024))
            run()
            self.assertEqual((output / "previous-kernel.log").read_text(), "refreshed kernel\n")
            self.assertEqual((output / "previous-boot-id").read_text(), "first-boot\n")
            self.assertEqual((output / "current-boot-id").read_text(), "second-boot\n")
            self.assertEqual((output / "current-kernel.log").stat().st_size, 2 * 1024 * 1024)
