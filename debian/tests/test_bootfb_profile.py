"""Compile the optional DT profile; never open a device or load a driver."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'build/vic-research/kernel-candidate/source'


@unittest.skipUnless(SOURCE.is_dir() and all(shutil.which(x) for x in
                       ('cpp', 'dtc', 'fdtput')), 'VIC source and DT tools required')
class BootFramebufferProfileTests(unittest.TestCase):
    def test_only_unused_sor_status_changes_from_reviewed_server(self):
        def run(*args):
            return subprocess.check_output(args, stderr=subprocess.PIPE)

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for profile in ('vic-server', 'vic-bootfb-test'):
                pre = run('cpp', '-nostdinc', '-undef', '-x', 'assembler-with-cpp',
                          '-D__DTS__', '-I' + str(SOURCE / 'arch/arm64/boot/dts'),
                          '-I' + str(SOURCE / 'include'), '-I' + str(ROOT / 'kernel/dts'),
                          str(ROOT / ('debian/dts/darcy-a04-' + profile + '.dts')))
                pre = pre.replace(b'@SYSTEM_ROOT@', b'PARTLABEL=darcy-root').replace(
                    b'@WIFI_COUNTRY@', b'PL')
                source = directory / (profile + '.dts')
                source.write_bytes(pre)
                run('dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o',
                    str(directory / (profile + '.dtb')), str(source))
            expected = directory / 'vic-server.dtb'
            for address in ('54540000', '54580000'):
                run('fdtput', '-t', 's', str(expected),
                    '/host1x@50000000/sor@' + address, 'status', 'disabled')
            self.assertEqual(
                run('dtc', '-q', '-I', 'dtb', '-O', 'dts', str(expected)),
                run('dtc', '-q', '-I', 'dtb', '-O', 'dts',
                    str(directory / 'vic-bootfb-test.dtb')))
