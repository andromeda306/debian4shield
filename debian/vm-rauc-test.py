"""RAUC inactive-slot/signature tests with loop-backed fixtures inside QEMU only."""
import hashlib,json,os,pathlib,shutil,subprocess,time,uuid
BOOT_STORE_SOURCE = None  # Embedded by verify-prepared-vm.py
p=pathlib.Path
if os.geteuid() or os.uname().machine!='aarch64' or b'linux,dummy-virt' not in p('/proc/device-tree/compatible').read_bytes() or p('/dev/mmcblk0').exists():raise RuntimeError('Disposable QEMU without Shield eMMC required')
shared=p('/mnt/shield-rauc');shared.mkdir(exist_ok=True);subprocess.run(['mount','-t','9p','-o','trans=virtio,ro','shield-rauc',str(shared)],check=True)
fixture=json.loads((shared/'RAUC-FIXTURES.json').read_text())
for name,sha in fixture['artifacts'].items():
 if '/' in name or hashlib.sha256((shared/name).read_bytes()).hexdigest()!=sha:raise ValueError('RAUC fixture changed')
def run(args,check=True,**kwargs):
 result=subprocess.run(args,check=False,text=True,capture_output=True,timeout=600 if args[0]=='apt-get' else 90,**kwargs)
 if result.returncode and check:
  print('RAUC_COMMAND_FAILURE='+result.stdout[-1500:]+result.stderr[-1500:],flush=True)
  raise RuntimeError(' '.join(args[:3])+': '+result.stdout[-1500:]+result.stderr[-1500:])
 return result
print('RAUC_STAGE=install-tools',flush=True)
run(['apt-get','update','--error-on=any']);run(['apt-get','-y','--no-install-recommends','install','rauc','rauc-service','squashfs-tools'])
run(['systemctl','reload','dbus.service'])
lab=p('/var/lib/shield-rauc-lab');lab.mkdir(mode=0o700)
for name in fixture['artifacts']:shutil.copy2(shared/name,lab/name)
(lab/'persistent-state').write_text('DO NOT CHANGE DEVICE STATE\n');persistent=hashlib.sha256((lab/'persistent-state').read_bytes()).hexdigest()
(lab/'LAB-ONLY').touch()
backend=lab/'boot-backend'
backend.write_text(BOOT_STORE_SOURCE)
backend.chmod(0o700)
def token():return str(uuid.uuid4())
def booted(slot,identity):
 (lab/'current-boot.json').write_text(json.dumps({'running':slot,'boot_id':identity}))
def control(*args,check=True):
 return run([str(backend),*args],check=check)
def simulated_boot(identity):
 slot=control('select',identity).stdout.strip()
 booted(slot,identity)
 return slot
booted('A',token())
control('initialize')
loops=[]
try:
 for name in ('active.ext4','inactive.ext4'):
  if name=='inactive.ext4':shutil.copy2(lab/'active.ext4',lab/name)
  device=run(['losetup','--find','--show',str(lab/name)]).stdout.strip()
  if not device.startswith('/dev/loop'):raise ValueError('Unexpected slot device')
  loops.append(device)
 conf=lab/'system.conf';conf.write_text('[system]\ncompatible=nvidia,p2894-0050-a04\nbootloader=custom\nbundle-formats=plain\nstatusfile='+str(lab/'status.raucs')+'\n[keyring]\npath='+str(lab/'trusted.pem')+'\n[handlers]\nbootloader-custom-backend='+str(backend)+'\n[slot.rootfs.0]\ndevice='+loops[0]+'\ntype=ext4\nbootname=A\n[slot.rootfs.1]\ndevice='+loops[1]+'\ntype=ext4\nbootname=B\n')
 print('RAUC_STAGE=start-service',flush=True)
 run(['systemctl','stop','rauc.service'],check=False)
 run(['systemd-run','--unit=shield-rauc-vm','--property=RuntimeMaxSec=300','--property=LimitCORE=0','rauc','--conf='+str(conf),'service','--override-boot-slot=A'])
 for attempt in range(30):
  result=run(['rauc','--conf='+str(conf),'status'],check=False)
  if result.returncode==0:break
  time.sleep(1)
 else:raise RuntimeError('RAUC custom service did not start: '+run(['journalctl','-u','shield-rauc-vm','--no-pager'],check=False).stdout[-3000:])
 def hashes():return {name:hashlib.sha256((lab/name).read_bytes()).hexdigest() for name in ('active.ext4','inactive.ext4')}
 before=hashes();rejected={};print('RAUC_STAGE=reject-invalid',flush=True)
 for name in ('wrong-key','corrupt','wrong-board'):
  result=run(['rauc','--conf='+str(conf),'install',str(lab/(name+'.raucb'))],check=False);rejected[name]=result.returncode!=0
  if not rejected[name] or hashes()!=before:raise RuntimeError('Rejected update modified a slot: '+name)
 print('RAUC_STAGE=install-valid',flush=True)
 result=run(['rauc','--conf='+str(conf),'install',str(lab/'valid.raucb')]);after=hashes()
 if after['active.ext4']!=before['active.ext4']:raise RuntimeError('Active slot changed')
 mounted=lab/'mounted';mounted.mkdir();run(['mount','-o','ro',loops[1],str(mounted)])
 try:
  if (mounted/'usr/lib/shield/release.txt').read_text()!='candidate\n':raise RuntimeError('Inactive slot content differs')
 finally:run(['umount',str(mounted)])
 state=json.loads((lab/'boot-state.json').read_text())
 if state['committed']!='A' or state['candidate']!='B' or state['trial_boot'] is not None:raise RuntimeError('Unexpected committed or candidate slot')
 print('RAUC_STAGE=boot-trial-model',flush=True)
 failed_boot=token()
 if simulated_boot(failed_boot)!='B' or simulated_boot(failed_boot)!='B':raise RuntimeError('Trial not selected once per boot')
 if simulated_boot(token())!='A' or control('get-state','B').stdout.strip()!='bad':raise RuntimeError('Unconfirmed trial did not fall back')
 if control('set-state','B','good',check=False).returncode==0:raise RuntimeError('Stale mark-good accepted')
 run(['rauc','--conf='+str(conf),'install',str(lab/'valid.raucb')])
 if simulated_boot(token())!='B':raise RuntimeError('Second trial not selected')
 control('set-state','B','good')
 if simulated_boot(token())!='B' or control('get-primary').stdout.strip()!='B':raise RuntimeError('Confirmed slot was not persisted')
 if hashes()['active.ext4']!=before['active.ext4']:raise RuntimeError('Active slot changed during trial')
 if hashlib.sha256((lab/'persistent-state').read_bytes()).hexdigest()!=persistent:raise RuntimeError('Persistent state changed')
 record={'status':'PASS_RAUC_INACTIVE_LOOP_SLOT_TEST','rauc_version':run(['rauc','--version']).stdout.strip(),'rejections':rejected,'active_slot_unchanged':True,'inactive_content_verified':True,'persistent_marker_unchanged':True,'current_slot':'A','next_primary':'B','unconfirmed_trial_fell_back':True,'confirmed_trial_persisted':True,'stale_confirmation_rejected':True,'boot_slot_override_for_vm':True,'actual_slot_boot_tested':False,'physical_device_access':False,'scope':'RAUC installed a loop-backed slot; boot identity changes simulated inside QEMU'}
 print('SHIELD_VM_RESULT='+json.dumps({'kernel':os.uname().release,'rauc_test':record}),flush=True)
finally:
 run(['systemctl','stop','shield-rauc-vm.service'],check=False)
 for device in loops:run(['losetup','--detach',device],check=False)
subprocess.run(['systemctl','poweroff'],check=True)
