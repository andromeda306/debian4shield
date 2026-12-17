"""Low-space policy with fake commands; never fills a real disk or stops services."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import shutil

ROOT = Path(__file__).resolve().parents[2]


class ResourceTests(unittest.TestCase):
    def test_real_log_rotation_retains_only_four_archives(self):
        tool = Path(shutil.which('logrotate') or ROOT / 'build/refactor/tools/usr/sbin/logrotate')
        if not tool.exists():
            self.skipTest('requires logrotate')
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            logfile = work / 'dpkg.log'
            config = work / 'logrotate.conf'
            policy = (ROOT / 'debian/overlay/etc/logrotate.d/dpkg').read_text()
            config.write_text(policy.replace('/var/log/dpkg.log', str(logfile)))
            env = dict(os.environ, LD_LIBRARY_PATH=str(ROOT / 'build/refactor/tools/usr/lib/x86_64-linux-gnu') + ':' + os.environ.get('LD_LIBRARY_PATH', ''))
            for _ in range(6):
                logfile.write_bytes(b'x' * (1024 * 1024 + 1))
                subprocess.run([str(tool), '-f', '-s', str(work / 'state'), str(config)],
                               env=env, check=True, capture_output=True)
            self.assertLessEqual(len(list(work.glob('dpkg.log.*'))), 4)
            self.assertEqual(logfile.stat().st_size, 0)

    def test_low_space_stops_only_jellyfin_and_never_auto_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            original = ROOT / 'debian/overlay/usr/local/sbin/shield-storage-guard'
            script = work / 'guard'
            script.write_text(original.read_text().replace('state=/run/shield-storage-guard',
                                                          'state=' + str(work / 'state')))
            (work / 'df').write_text('#!/bin/sh\nprintf "Filesystem Blocks Used Available Capacity Mounted\\nroot 4294967296 0 %s 1%% /\\n" "$FREE_BYTES"\n')
            (work / 'systemctl').write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$CALLS"\n')
            for name in ('df', 'systemctl'): (work / name).chmod(0o755)
            env = dict(os.environ, PATH=str(work) + ':' + os.environ['PATH'],
                       FREE_BYTES='700000000', CALLS=str(work / 'calls'))
            low = subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True)
            self.assertEqual(low.returncode, 0, low.stderr)
            self.assertEqual((work / 'calls').read_text(), '--no-block stop jellyfin.service\n')
            startup = subprocess.run(['bash', str(script), '--check-start'], env=env, capture_output=True)
            self.assertEqual(startup.returncode, 78)
            env['FREE_BYTES'] = '3000000000'
            subprocess.run(['bash', str(script)], env=env, check=True, capture_output=True)
            self.assertEqual((work / 'calls').read_text().count('stop'), 1)
            self.assertFalse((work / 'state/low-space').exists())
            subprocess.run(['bash', str(script), '--check-start'], env=env, check=True)

    def test_login_accounting_bounds_are_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'etc').mkdir()
            (work / 'etc/debian_version').write_text('13')
            config = work / 'etc/logrotate.conf'
            config.write_text('include /etc/logrotate.d\n/var/log/wtmp {\n monthly\n rotate 1\n create 0664 root utmp\n}\n/var/log/btmp {\n monthly\n rotate 1\n create 0660 root utmp\n}\n')
            command = ['bash', str(ROOT / 'debian/configure-resources.sh'), str(work)]
            subprocess.run(command, check=True)
            first = config.read_text()
            subprocess.run(command, check=True)
            self.assertEqual(first, config.read_text())
            self.assertEqual(first.count('maxsize 1M'), 2)
            self.assertEqual(first.count('rotate 2'), 2)
            self.assertIn('create 0660 root utmp', first)
            self.assertIn('include /etc/logrotate.d', first)

    def test_packaged_timer_enable_link_targets_vendor_unit(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            (work/'etc').mkdir();(work/'etc/debian_version').write_text('13')
            vendor=work/'usr/lib/systemd/system/shield-storage-guard.timer'
            vendor.parent.mkdir(parents=True);vendor.write_text('[Timer]\nOnBootSec=30s\n')
            subprocess.run(['bash',str(ROOT/'debian/configure-resources.sh'),str(work)],check=True)
            link=work/'etc/systemd/system/timers.target.wants/shield-storage-guard.timer'
            self.assertEqual(os.readlink(link),'/usr/lib/systemd/system/shield-storage-guard.timer')

    def test_package_accounting_stanzas_are_bounded_in_place(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            logs = work / 'etc/logrotate.d'
            logs.mkdir(parents=True)
            (work / 'etc/debian_version').write_text('13')
            for name in ('wtmp', 'btmp', 'alternatives.log', 'wtmp.db'):
                (logs / name).write_text('/var/log/' + name + ' {\n monthly\n rotate 12\n missingok\n}\n')
            command = ['bash', str(ROOT / 'debian/configure-resources.sh'), str(work)]
            for _ in range(2):
                subprocess.run(command, check=True)
            for path in logs.iterdir():
                text = path.read_text()
                self.assertEqual(text.count('maxsize ' + ('8M' if path.name == 'wtmp.db' else '1M')), 1)
                self.assertEqual(text.count('rotate 2'), 1)

    def test_resource_staging_keeps_identity_and_custom_logging(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'etc/jellyfin').mkdir(parents=True)
            (work / 'etc/debian_version').write_text('13')
            config = {'Serilog': {'MinimumLevel': 'Warning', 'WriteTo': [
                {'Name': 'Async', 'Args': {'configure': [{'Name': 'File', 'Args': {'path': 'custom.log'}}]}}]}}
            path = work / 'etc/jellyfin/logging.json'
            path.write_text(json.dumps(config))
            subprocess.run(['bash', str(ROOT / 'debian/configure-resources.sh'), str(work)], check=True)
            self.assertIs(json.loads(path.read_text())['FFmpeg']['imgExtractPerfTradeoff'], True)
            updated = json.loads(path.read_text())['Serilog']
            self.assertEqual(updated['MinimumLevel'], 'Warning')
            args = updated['WriteTo'][0]['Args']['configure'][0]['Args']
            self.assertEqual(args['path'], 'custom.log')
            self.assertEqual(args['fileSizeLimitBytes'], 8388608)
            self.assertTrue((work / 'etc/systemd/system/timers.target.wants/shield-storage-guard.timer').is_symlink())
            self.assertFalse((work / 'etc/machine-id').exists())

    def test_image_tradeoff_preserves_explicit_operator_override_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory);(work/'etc/jellyfin').mkdir(parents=True)
            (work/'etc/debian_version').write_text('13')
            path=work/'etc/jellyfin/logging.json'
            path.write_text(json.dumps({'FFmpeg':{'imgExtractPerfTradeoff':False,'custom':'preserved'}}))
            command=['bash',str(ROOT/'debian/configure-resources.sh'),str(work)]
            subprocess.run(command,check=True);first=path.read_text()
            subprocess.run(command,check=True)
            self.assertEqual(path.read_text(),first)
            self.assertEqual(json.loads(first)['FFmpeg'],{'imgExtractPerfTradeoff':False,'custom':'preserved'})

    def test_image_tradeoff_respects_dotnet_case_insensitive_and_flat_options(self):
        for config in ({'ffmpeg':{'IMGEXTRACTPERFTRADEOFF':False}}, {'FFmpeg:imgExtractPerfTradeoff':False}):
            with self.subTest(config=config),tempfile.TemporaryDirectory() as directory:
                work=Path(directory);(work/'etc/jellyfin').mkdir(parents=True)
                (work/'etc/debian_version').write_text('13')
                path=work/'etc/jellyfin/logging.json';path.write_text(json.dumps(config))
                subprocess.run(['bash',str(ROOT/'debian/configure-resources.sh'),str(work)],check=True)
                self.assertEqual(json.loads(path.read_text()),config)
