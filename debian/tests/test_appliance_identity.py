"""Installed release metadata is a declaration, never proof of transactional health."""
import json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'debian/web-console'))
sys.path.insert(0,str(ROOT/'debian/overlay/usr/local/lib/shield'))
from system_info import appliance_identity
class ApplianceIdentityTests(unittest.TestCase):
 def test_package_version_kernel_mismatch_and_missing_metadata_are_explicit(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/'release.json';self.assertEqual(appliance_identity(path)['status'],'unmanaged')
   data=dict(schema=1,product='debian-shield',version='0.1.0~dev1',suite='trixie',architecture='arm64',board='nvidia,p2894-0050-a04',kernel='reviewed-kernel')
   path.write_text(json.dumps(data));good=appliance_identity(path,'reviewed-kernel')
   self.assertEqual(good['status'],'package-declared');self.assertTrue(good['kernel_matches']);self.assertEqual(good['update_status'],'not-implemented')
   self.assertFalse(appliance_identity(path,'other-kernel')['kernel_matches'])
 def test_malformed_oversized_unknown_and_control_fields_are_rejected(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/'release.json'
   for content in ('not json','[]','x'*4097,'{"schema":99}',json.dumps(dict(schema=1,product='debian-shield',version='bad\nvalue'))):
    path.write_text(content);self.assertEqual(appliance_identity(path)['status'],'invalid')
