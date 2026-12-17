"""Soak health gates and explicit live-access barrier; no device contact."""
import contextlib,copy,importlib.util,io,re,runpy,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('soak',ROOT/'debian/monitor-shield-ssh.py');monitor=importlib.util.module_from_spec(spec);spec.loader.exec_module(monitor)
class SoakMonitorTests(unittest.TestCase):
 def healthy(self):return dict(boot_token='first-boot',kernel='reviewed',uptime_seconds=1000,root_free_bytes=3*1024**3,root_block='mmcblk0p33',root_writable=True,storage_fault_messages=0,temperatures_millicelsius=[42000],units={name:dict(ActiveState='active',NRestarts='0') for name in ('jellyfin','guard')},failed_units=[],journal_allocated_bytes=32*1024**2,gpu_fault_messages=0,jellyfin_http=200)
 def test_active_http_does_not_hide_unsafe_conditions(self):
  healthy=self.healthy();self.assertEqual(monitor.assess(healthy),[])
  for changes in ({'root_free_bytes':100},{'temperatures_millicelsius':[]},{'temperatures_millicelsius':[65000]},{'journal_allocated_bytes':200*1024**2},{'gpu_fault_messages':1},{'failed_units':['failed.service']},{'jellyfin_http':0}):
   record=copy.deepcopy(healthy);record.update(changes);self.assertTrue(monitor.assess(record))
 def test_restart_reboot_and_inactive_guards_fail(self):
  baseline=self.healthy()
  for change in ('restart','reboot','inactive','kernel','boot-token'):
   record=copy.deepcopy(baseline)
   if change=='restart':record['units']['jellyfin']['NRestarts']='1'
   if change=='reboot':record['uptime_seconds']=10
   if change=='inactive':record['units']['guard']['ActiveState']='inactive'
   if change=='kernel':record['kernel']='different'
   if change=='boot-token':record['boot_token']='new-boot';record['uptime_seconds']=2000
   self.assertTrue(monitor.assess(record,baseline))
 def test_storage_alerts_classify_replay_and_device_failures(self):
  healthy = self.healthy()
  self.assertIn('Root filesystem is read-only', monitor.assess(healthy | {'root_writable': False}))
  self.assertIn('Root block device changed', monitor.assess(healthy | {'root_block': 'sda1'}, healthy))
  self.assertIn('Kernel storage errors or journal replay',
                monitor.assess(healthy | {'storage_fault_messages': 1}))
  for line in (
      'EXT4-fs (mmcblk0p33): recovery complete',
      'EXT4-fs (mmcblk0p33): INFO: recovery required on readonly filesystem',
      'EXT4-fs error (device mmcblk0p33): journal has aborted',
      'mmc0: Timeout waiting for hardware interrupt.',
      'mmcblk0: error -110 transferring data',
      'Buffer I/O error on dev mmcblk0p33, logical block 99',
      'JBD2: Error while async write back metadata buffers',
  ):
   with self.subTest(line=line):
    self.assertIsNotNone(re.search(monitor.STORAGE_PATTERN, line, re.I))
  for line in (
      'mmc0: new HS400 MMC card at address 0001',
      'mmcblk0: mmc0:0001 14.7 GiB',
      'EXT4-fs (mmcblk0p33): re-mounted rw.',
  ):
   with self.subTest(line=line):
    self.assertIsNone(re.search(monitor.STORAGE_PATTERN, line, re.I))
 def test_no_implicit_live_access(self):
  argv=['monitor-shield-ssh.py']
  for key in ('host','identity','known-hosts','output'):argv+=['--'+key,'unused']
  with patch.object(sys,'argv',argv),patch('subprocess.run',side_effect=AssertionError('No implicit SSH')),contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/monitor-shield-ssh.py'),run_name='__main__')
  self.assertEqual(raised.exception.code,2)
