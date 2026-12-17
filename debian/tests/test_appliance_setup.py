"""First-boot defaults and retry semantics; no installed OS is touched."""
import importlib.util,json,os,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('application_setup',ROOT/'debian/appliance/application_setup.py');setup=importlib.util.module_from_spec(spec);spec.loader.exec_module(setup)
class ApplianceSetupTests(unittest.TestCase):
 def test_fresh_defaults_are_bounded_private_and_idempotent(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);a=setup.prepare(root,'test',(os.getuid(),os.getgid()));self.assertEqual(len(a['changed']),2)
   state=root/'var/lib/shield/appliance-setup.json';before=state.stat().st_mtime_ns
   self.assertFalse(json.loads(state.read_text())['database_migrations_performed'])
   for name in ('encoding.xml','logging.json'):self.assertEqual((root/'etc/jellyfin'/name).stat().st_mode&0o777,0o640)
   b=setup.prepare(root,'test',(os.getuid(),os.getgid()));self.assertEqual(b['changed'],[]);self.assertEqual(state.stat().st_mtime_ns,before)
 def test_explicit_operator_values_and_unknown_settings_are_preserved(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);setup.prepare(root,'test',(os.getuid(),os.getgid()));p=root/'etc/jellyfin/encoding.xml';tree=ET.fromstring(p.read_bytes());tree.find('EncoderPreset').text='fast';ET.SubElement(tree,'OperatorSetting').text='preserve';p.write_bytes(ET.tostring(tree));before=p.read_bytes()
   log=root/'etc/jellyfin/logging.json';log.write_text('{"ffmpeg":{"IMGEXTRACTPERFTRADEOFF":false},"custom":"preserve"}');log_before=log.read_bytes()
   result=setup.prepare(root,'new',(os.getuid(),os.getgid()));self.assertEqual(result['changed'],[]);self.assertEqual(p.read_bytes(),before);self.assertEqual(log.read_bytes(),log_before)
 def test_parse_failure_and_path_redirection_stop_before_any_mutation(self):
  with tempfile.TemporaryDirectory() as directory,tempfile.TemporaryDirectory() as outside:
   root=Path(directory);(root/'etc/jellyfin').mkdir(parents=True);log=root/'etc/jellyfin/logging.json';log.write_text('{invalid')
   with self.assertRaises(ValueError):setup.prepare(root,'test',(os.getuid(),os.getgid()))
   self.assertFalse((root/'etc/jellyfin/encoding.xml').exists());self.assertFalse((root/'var/lib/shield/appliance-setup.json').exists())
   log.unlink();log.symlink_to(Path(outside)/'unowned')
   with self.assertRaises(ValueError):setup.prepare(root,'test',(os.getuid(),os.getgid()))
   self.assertFalse((Path(outside)/'unowned').exists())
 def test_interrupted_configuration_retries_without_resetting_completed_files(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);original=setup.atomic_write;calls=[]
   def interrupted(*args):
    calls.append(args[0])
    if len(calls)==2:raise OSError('Simulated interruption')
    return original(*args)
   with patch.object(setup,'atomic_write',side_effect=interrupted):
    with self.assertRaises(OSError):setup.prepare(root,'test',(os.getuid(),os.getgid()))
   before=(root/'etc/jellyfin/encoding.xml').read_bytes();self.assertFalse((root/'var/lib/shield/appliance-setup.json').exists())
   setup.prepare(root,'test',(os.getuid(),os.getgid()));self.assertEqual((root/'etc/jellyfin/encoding.xml').read_bytes(),before)
