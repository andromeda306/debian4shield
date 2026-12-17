"""Private offline state staging, never a live restore or physical storage test."""
import copy,hashlib,json,os,sqlite3,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'debian'))
from shield_build.appliance_state import snapshot,restore_stage
POLICY=json.loads((ROOT/'debian/appliance/state-policy.json').read_text())
class ApplianceStateTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'build');self.base=Path(self.temp.name);self.root=self.base/'source';self.root.mkdir();self.dest=self.base/'target';self.dest.mkdir()
  for root in (self.root,self.dest):
   (root/'var/lib/dpkg').mkdir(parents=True);(root/'var/lib/dpkg/status').write_text('\n\n'.join('Package: '+name+'\nStatus: install ok installed\nVersion: 1.0\n' for name in POLICY['application_packages']))
   (root/'etc').mkdir()
   (root/'etc/passwd').write_text('jellyfin:x:105:106:Jellyfin:/var/lib/jellyfin:/usr/sbin/nologin\n')
  for path,data in [('etc/machine-id',b'private-test-identity'),('etc/default/jellyfin',b'CUSTOM_JELLYFIN_SETTING=preserve'),('etc/samba/smb.conf',b'[global]\nserver string = preserve'),('etc/systemd/system/srv-media.mount',b'[Mount]\nWhat=UUID=test-fixture'),('etc/iwd/main.conf',b'[General]\nEnableNetworkConfiguration=false'),('etc/ssh/ssh_host_ed25519_key',b'FAKE TEST KEY, NOT A REAL SSH KEY'),('etc/shield/web-console.env',b'fake test credential'),('var/lib/jellyfin/plugin/config.xml',b'<Setting>preserve</Setting>')]:
   p=self.root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);p.chmod(0o600)
  db=self.root/'var/lib/jellyfin/jellyfin.db'
  with sqlite3.connect(db) as c:c.execute('CREATE TABLE users(name TEXT)');c.execute("INSERT INTO users VALUES('test-user')")
 def tearDown(self):self.temp.cleanup()
 def test_snapshot_and_restore_staging_preserve_data_without_modifying_target(self):
  result=snapshot(self.root,self.base/'snapshot',POLICY);self.assertTrue(result['private_material']);self.assertEqual(result['databases'],1)
  self.assertEqual((self.base/'snapshot').stat().st_mode&0o777,0o700)
  result=restore_stage(self.base/'snapshot',self.dest,self.base/'restore');self.assertFalse(result['installed_target_modified']);self.assertFalse(result['ownership_applied'])
  self.assertFalse((self.dest/'etc/machine-id').exists());self.assertEqual((self.base/'restore/payload/etc/machine-id').read_bytes(),b'private-test-identity')
  with sqlite3.connect(self.base/'restore/payload/var/lib/jellyfin/jellyfin.db') as c:self.assertEqual(c.execute('SELECT name FROM users').fetchall(),[('test-user',)])
  self.assertEqual((self.base/'restore/payload/etc/default/jellyfin').read_bytes(),b'CUSTOM_JELLYFIN_SETTING=preserve')
  self.assertTrue((self.base/'restore/payload/etc/systemd/system/srv-media.mount').is_file())
  metadata=json.loads((self.base/'restore/STATE.json').read_text());self.assertEqual(metadata['files']['etc/ssh/ssh_host_ed25519_key']['mode'],0o600)
 def test_version_mismatch_and_corruption_publish_nothing(self):
  snapshot(self.root,self.base/'snapshot',POLICY);status=self.dest/'var/lib/dpkg/status';status.write_text(status.read_text().replace('Version: 1.0','Version: 2.0'))
  with self.assertRaisesRegex(ValueError,'version mismatch'):restore_stage(self.base/'snapshot',self.dest,self.base/'wrong-version')
  self.assertFalse((self.base/'wrong-version').exists());status.write_text(status.read_text().replace('Version: 2.0','Version: 1.0'))
  (self.base/'snapshot/payload/etc/machine-id').write_text('changed')
  with self.assertRaisesRegex(ValueError,'changed'):restore_stage(self.base/'snapshot',self.dest,self.base/'corrupt')
  self.assertFalse((self.base/'corrupt').exists())
 def test_symlinks_and_size_budget_are_rejected_without_publishing(self):
  (self.root/'etc/shield/escape').symlink_to('/etc/passwd')
  with self.assertRaises(ValueError):snapshot(self.root,self.base/'symlink',POLICY)
  self.assertFalse((self.base/'symlink').exists());(self.root/'etc/shield/escape').unlink();small=copy.deepcopy(POLICY);small['max_bytes']=1
  with self.assertRaisesRegex(ValueError,'budget'):snapshot(self.root,self.base/'large',small)
  self.assertFalse((self.base/'large').exists())
 def test_restore_rejects_even_empty_directory_symlinks(self):
  snapshot(self.root,self.base/'snapshot',POLICY);(self.base/'snapshot/payload/empty-link').symlink_to(self.dest,target_is_directory=True)
  with self.assertRaisesRegex(ValueError,'Nonregular'):restore_stage(self.base/'snapshot',self.dest,self.base/'escape')
  self.assertFalse((self.base/'escape').exists())

 def test_committed_wal_data_is_normalized_without_touching_source(self):
  db=self.root/'var/lib/jellyfin/jellyfin.db';connection=sqlite3.connect(db)
  try:
   connection.execute('PRAGMA journal_mode=WAL');connection.execute("INSERT INTO users VALUES('wal-user')");connection.commit()
   wal=Path(str(db)+'-wal');before=wal.read_bytes();snapshot(self.root,self.base/'wal-snapshot',POLICY)
   self.assertEqual(wal.read_bytes(),before);self.assertFalse((self.base/'wal-snapshot/payload/var/lib/jellyfin/jellyfin.db-wal').exists())
   with sqlite3.connect(self.base/'wal-snapshot/payload/var/lib/jellyfin/jellyfin.db') as normalized:self.assertEqual(normalized.execute('SELECT COUNT(*) FROM users').fetchone(),(2,))
  finally:connection.close()

 def test_forged_inventory_cannot_add_files_outside_reviewed_policy(self):
  snapshot(self.root,self.base/'snapshot',POLICY)
  path=self.base/'snapshot/payload/etc/shadow';path.write_bytes(b'forbidden fake credential database')
  record=self.base/'snapshot/STATE.json';metadata=json.loads(record.read_text())
  metadata['files']['etc/shadow']=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),mode=0o600,uid=0,gid=0);record.write_text(json.dumps(metadata))
  with self.assertRaisesRegex(ValueError,'outside reviewed state policy'):restore_stage(self.base/'snapshot',self.dest,self.base/'forged')
  self.assertFalse((self.base/'forged').exists())

 def add_account(self,root,uid=1000):
  (root/'etc/shield').mkdir(parents=True,exist_ok=True);(root/'etc/shield/admin-user').write_text('shield\n')
  with (root/'etc/passwd').open('a') as passwd:
   passwd.write('root:x:0:0:root:/root:/bin/bash\nshield:x:'+str(uid)+':1000:Shield:/home/shield:/bin/bash\n')
  (root/'etc/shadow').write_text('root:!:1:0:99999:7:::\nshield:$6$FAKE_TEST_ONLY:2:0:99999:7:::\n')
  (root/'etc/group').write_text('root:x:0:\nshield:x:1000:\nsudo:x:27:shield\n')

 def test_selected_account_metadata_is_private_and_never_applied(self):
  self.add_account(self.root);self.add_account(self.dest)
  keys=self.root/'home/shield/.ssh/authorized_keys';keys.parent.mkdir(parents=True);keys.write_text('FAKE_PUBLIC_KEY_FIXTURE\n')
  before=(self.dest/'etc/shadow').read_bytes();snapshot(self.root,self.base/'account-snapshot',POLICY)
  metadata=json.loads((self.base/'account-snapshot/STATE.json').read_text());administrator=metadata['administrator']
  self.assertEqual(administrator['name'],'shield');self.assertEqual(administrator['shadow_fields'][0],'$6$FAKE_TEST_ONLY')
  self.assertFalse(administrator['password_application_performed']);self.assertNotIn('root',administrator.values())
  self.assertFalse((self.base/'account-snapshot/payload/etc/shadow').exists())
  self.assertEqual((self.base/'account-snapshot/payload/home/shield/.ssh/authorized_keys').read_text(),'FAKE_PUBLIC_KEY_FIXTURE\n')
  restore_stage(self.base/'account-snapshot',self.dest,self.base/'account-restore')
  self.assertEqual((self.dest/'etc/shadow').read_bytes(),before)

 def test_account_id_mismatch_refuses_before_publishing(self):
  self.add_account(self.root);self.add_account(self.dest,uid=1001)
  snapshot(self.root,self.base/'account-snapshot',POLICY)
  with self.assertRaisesRegex(ValueError,'identity mapping differs'):restore_stage(self.base/'account-snapshot',self.dest,self.base/'wrong-account')
  self.assertFalse((self.base/'wrong-account').exists())

 def test_jellyfin_id_mismatch_and_legacy_snapshot_require_review(self):
  source=self.base/'snapshot'
  snapshot(self.root,source,POLICY)
  passwd=self.dest/'etc/passwd'
  original=passwd.read_text()
  passwd.write_text(original.replace(':105:106:', ':107:108:'))
  with self.assertRaisesRegex(ValueError,'ownership migration'):
   restore_stage(source,self.dest,self.base/'wrong-owner')
  self.assertFalse((self.base/'wrong-owner').exists())
  passwd.write_text(original)
  record=source/'STATE.json'
  manifest=json.loads(record.read_text())
  self.assertEqual(manifest.pop('jellyfin_identity'),{'uid':105,'gid':106})
  record.write_text(json.dumps(manifest))
  with self.assertRaisesRegex(ValueError,'recreate from the offline source'):
   restore_stage(source,self.dest,self.base/'legacy')
  self.assertFalse((self.base/'legacy').exists())

 def config_fixture(self,root,actual,baseline):
  name='etc/systemd/network/20-wired.network';path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(actual)
  inventory=root/'usr/share/doc/shield-platform/file-inventory.json';inventory.parent.mkdir(parents=True,exist_ok=True)
  inventory.write_text(json.dumps(dict(files={name:dict(sha256=hashlib.sha256(baseline).hexdigest())})))
  return name

 def test_three_way_configuration_preserves_new_defaults_and_operator_changes(self):
  name=self.config_fixture(self.root,b'old-default',b'old-default');self.config_fixture(self.dest,b'new-default',b'new-default')
  snapshot(self.root,self.base/'default-snapshot',POLICY);result=restore_stage(self.base/'default-snapshot',self.dest,self.base/'default-restore')
  self.assertEqual(result['candidate_defaults_retained'],[name]);self.assertEqual((self.base/'default-restore/payload'/name).read_bytes(),b'new-default')
  self.config_fixture(self.root,b'operator-setting',b'old-default');self.config_fixture(self.dest,b'old-default',b'old-default')
  snapshot(self.root,self.base/'operator-snapshot',POLICY);restore_stage(self.base/'operator-snapshot',self.dest,self.base/'operator-restore')
  self.assertEqual((self.base/'operator-restore/payload'/name).read_bytes(),b'operator-setting')
  self.assertEqual((self.dest/name).read_bytes(),b'old-default')

 def test_concurrent_configuration_changes_require_explicit_merge(self):
  self.config_fixture(self.root,b'operator-setting',b'old-default');self.config_fixture(self.dest,b'new-default',b'new-default')
  snapshot(self.root,self.base/'conflict-snapshot',POLICY)
  with self.assertRaisesRegex(ValueError,'Configuration conflict'):restore_stage(self.base/'conflict-snapshot',self.dest,self.base/'conflict-restore')
  self.assertFalse((self.base/'conflict-restore').exists())
