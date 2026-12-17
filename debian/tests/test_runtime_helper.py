"""Verify launcher exec semantics without touching any daemon or global policy."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("cc"), "needs host C compiler")
class RuntimeHelperTests(unittest.TestCase):
    def test_exec_preserves_pid_environment_and_inherited_socket_fd(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "helper"
            subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "debian/runtime/without-thp.c"), "-o", str(binary)], check=True)
            read_fd, write_fd = os.pipe()
            try:
                env = dict(os.environ, SHIELD_EXEC_MARKER="unchanged")
                command = 'printf "%s %s\\n" "$$" "$SHIELD_EXEC_MARKER"; printf socket-ok >&' + str(write_fd) + '; grep THP_enabled /proc/self/status; exit 7'
                process = subprocess.Popen([str(binary), "/bin/sh", "-c", command],
                                           env=env, pass_fds=(write_fd,), stdout=subprocess.PIPE, text=True)
                output, _ = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 7)
                self.assertIn(str(process.pid) + " unchanged", output)
                self.assertRegex(output, r"THP_enabled:\s+0")
                self.assertEqual(os.read(read_fd, 9), b"socket-ok")
            finally:
                os.close(read_fd)
                os.close(write_fd)

    def test_optional_prctl_failure_still_executes_program(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary, library = root / "helper", root / "fail-prctl.so"
            shim = root / "fail-prctl.c"
            shim.write_text('#include <errno.h>\nint prctl(int option, ...) { (void)option; errno=22; return -1; }\n')
            subprocess.run(["cc", str(ROOT / "debian/runtime/without-thp.c"), "-o", str(binary)], check=True)
            subprocess.run(["cc", "-shared", "-fPIC", str(shim), "-o", str(library)], check=True)
            result = subprocess.run([str(binary), "/bin/true"],
                                    env=dict(os.environ, LD_PRELOAD=str(library)), capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            self.assertIn("optional THP setting unavailable", result.stderr)
