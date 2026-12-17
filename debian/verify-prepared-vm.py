#!/usr/bin/env python3
"""Boot a regular-file VM snapshot; optional loopback-only media integration test."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import time

from shield_build.integrity import digest

ROOT = Path(__file__).resolve().parents[1]
BUILDS = {
    'headless': 'build/linux-candidate-7.3.3',
    'decoder': 'build/decoder-research/kernel-candidate/build',
    'poweroff': 'build/shutdown-research/kernel-candidate/build',
    'vic': 'build/vic-research/kernel-candidate/build',
}
RELEASES = {'headless': '7.3.3-shield-candidate',
            'decoder': '7.3.3-shield-decoder', 'poweroff': '7.3.3-shield-poweroff',
            'vic': '7.3.3-shield-vic-test'}

MEDIA_GUEST = r'''
require(samba_deferred and smb_deferred,'Samba was not deferred before media registration')
require(not p('/var/lib/shield/samba-account.ready').exists(),'account initialized before media')
p('/mnt/shield-media-control').mkdir(exist_ok=True)
subprocess.run(['mount','-t','9p','-o','trans=virtio','media-control','/mnt/shield-media-control'],check=True)
subprocess.run(['mount','/dev/vdb','/srv/media'],check=True)
uuid=subprocess.check_output(['blkid','-s','UUID','-o','value','/dev/vdb'],text=True).strip()
subprocess.run(['shield-configure-media','--uuid',uuid],check=True)
require(subprocess.check_output(['systemctl','is-active','smbd'],text=True).strip()=='active','Samba did not start')
require(p('/var/lib/shield/samba-account.ready').exists(),'account not initialized after media')
print('SHIELD_MEDIA_READY',flush=True)
def wait_marker(name):
    deadline=time.monotonic()+60
    while not (p('/mnt/shield-media-control')/name).exists():
        require(time.monotonic()<deadline,'host media-test timeout')
        time.sleep(.2)
wait_marker('transfer-done')
subprocess.run(['systemctl','stop','srv-media.mount'],check=True)
print('SHIELD_MEDIA_MISSING',flush=True)
wait_marker('missing-done')
require(not p('/srv/media/library').exists(),'media fell back onto root')
# Exercise mount-first ordering when an account still needs initialization.
subprocess.run(['systemctl','stop','shield-samba-account.service'],check=True)
p('/var/lib/shield/samba-account.ready').unlink()
secret=p('/etc/shield/samba-initial-password')
secret.write_text('shield' + chr(10))
secret.chmod(0o600)
subprocess.run(['systemctl','start','srv-media.mount','smbd.service'],check=True)
require(p('/var/lib/shield/samba-account.ready').exists(),'account setup raced the media mount')
require(not secret.exists(),'initial password was not consumed')
subprocess.run(['systemctl','stop','srv-media.mount'],check=True)
require(not json.loads(subprocess.check_output(['systemctl','--failed','--no-legend','--output=json'],text=True)),'failed media unit')
extra_media={'registered_media_activated':True,'account_created_on_demand':True,'mount_first_account_ordering':True,'missing_media_root_fallback_absent':True}
'''


def serial_result(data):
    prefix = b'SHIELD_VM_RESULT='
    for line in data.split(b'\n')[:-1]:
        offset = line.find(prefix+b'{')
        if offset >= 0:
            return json.loads(line[offset+len(prefix):].strip(b'\r'))
    return None

GUEST = r'''
import hashlib,json,os,pathlib,subprocess,time,urllib.request
p=pathlib.Path
release=EXPECTED_RELEASE
def require(value,message):
    if not value: raise RuntimeError(message)
require(os.uname().release==release,'wrong kernel')
require((p('/usr/lib/modules')/release/'modules.dep').is_file(),'running kernel modules missing')
is_packaged=p('/usr/lib/shield/appliance-release.json').is_file()
module_trees=sorted(item.parent.name for item in p('/usr/lib/modules').glob('*/modules.dep'))
if is_packaged:
    require(module_trees==[release],'packaged image must contain only its paired kernel modules')
    subprocess.run(['/usr/lib/shield-hevc/bin/ffmpeg-direct','-hide_banner','-version'],check=True,stdout=subprocess.DEVNULL,timeout=10)
    subprocess.run(['env','PYTHONDONTWRITEBYTECODE=1','PYTHONPATH=/usr/lib/shield-web-console/python','python3','/usr/lib/shield-web-console/runtime_check.py'],check=True,timeout=20)
    require('--ffmpeg=/usr/lib/shield-hevc/bin/ffmpeg' in subprocess.check_output(['systemctl','show','jellyfin','-p','ExecStart','--value'],text=True),'packaged media path not selected')
for name in (() if is_packaged else ('7.3.3-shield-candidate','7.3.3-shield-decoder','7.3.3-shield-poweroff')):
    require((p('/usr/lib/modules')/name/'modules.dep').is_file(),'missing module tree '+name)
hevc_selected=(p('/usr/lib/shield-hevc/manifest.json').is_file() and p('/usr/lib/systemd/system/jellyfin.service.d/30-shield-media-runtime.conf').is_file()) or (p('/opt/shield-hevc/manifest.json').is_file() and '--ffmpeg=/opt/shield-hevc/bin/ffmpeg' in p('/etc/default/jellyfin').read_text())
for name in ('nouveau','tegra_drm'):
    if name=='tegra_drm' and hevc_selected:
        require(not p('/etc/modprobe.d/91-shield-decoder-manual.conf').exists(),'selected HEVC profile still has manual guard')
        autoload=p('/etc/modules-load.d/shield-hevc.conf') if p('/etc/modules-load.d/shield-hevc.conf').exists() else p('/usr/lib/modules-load.d/shield-hevc.conf')
        require('tegra_drm' in autoload.read_text(),'selected HEVC autoload missing')
        continue
    require(not (p('/sys/module')/name).exists(),'unexpected driver activation')
    guard=p('/etc/modprobe.d')/('90-shield-gpu-manual.conf' if name=='nouveau' else '91-shield-decoder-manual.conf')
    if not guard.exists():guard=p('/usr/lib/modprobe.d')/guard.name
    require(('install '+name+' /bin/false') in guard.read_text(),'missing driver guard')
require(p('/etc/machine-id').read_text().strip(),'first boot machine ID missing')
require(list(p('/etc/ssh').glob('ssh_host_*_key')),'first boot host keys missing')
require(subprocess.check_output(['systemctl','is-active','shield-shutdown-capture.service'],text=True).strip()=='active','shutdown evidence service inactive')
require(subprocess.check_output(['systemctl','is-active','ssh.service'],text=True).strip()=='active','SSH inactive')
require(subprocess.check_output(['systemctl','show','systemd-fsck-root.service','-p','ConditionResult','--value'],text=True).strip()=='yes','root filesystem check skipped')
require(subprocess.check_output(['systemctl','show','systemd-fsck-root.service','-p','Result','--value'],text=True).strip()=='success','root filesystem check failed')
free=os.statvfs('/').f_bavail*os.statvfs('/').f_frsize
require(free>2*1024**3,'insufficient startup free space')
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
start=time.monotonic()
while time.monotonic()-start<300:
    try:
        with opener.open('http://127.0.0.1:8096/System/Info/Public',timeout=4) as response:
            info=json.load(response)
            if response.status==200: break
    except Exception: pass
    time.sleep(2)
else: raise RuntimeError('Jellyfin HTTP readiness deadline')
failed=json.loads(subprocess.check_output(['systemctl','--failed','--no-legend','--output=json'],text=True))
require(not failed,'failed systemd units: '+str(failed))
try:
    with opener.open('http://127.0.0.1:8080/',timeout=10) as response:
        web=response.status
except urllib.error.HTTPError as error:
    web=error.code
require(web in (200,401),'web console unavailable')
boot_timing=subprocess.check_output(['systemd-analyze','time'],text=True).strip()
samba_deferred=not (p('/etc/systemd/system/multi-user.target.wants/shield-samba-account.service').exists())
smb_deferred=not (p('/etc/systemd/system/multi-user.target.wants/smbd.service').exists())
extra_media={}
extra_packages={}
# PACKAGE_TEST_PLACEHOLDER
# MEDIA_TEST_PLACEHOLDER
print('SHIELD_VM_RESULT='+json.dumps({'package_test':extra_packages,'media_test':extra_media,'boot_timing':boot_timing,'samba_account_deferred':samba_deferred,'unregistered_smb_deferred':smb_deferred,'kernel':release,'failed_units':0,'jellyfin_http':200,'jellyfin_version':info.get('Version',info.get('version')),'web_http':web,'free_bytes':free,'private_identity_generated':True,'three_module_trees':all(name in module_trees for name in ('7.3.3-shield-candidate','7.3.3-shield-decoder','7.3.3-shield-poweroff')),'module_trees':module_trees,'module_layout':'single-paired-kernel' if is_packaged else 'legacy-multiple','drivers_inert':True,'shutdown_evidence_active':True,'readiness_seconds':time.monotonic()-start}),flush=True)
subprocess.run(['systemctl','poweroff'],check=True)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--profile', choices=BUILDS, default='headless')
    parser.add_argument('--kernel-build',type=Path,help='Explicit reviewed kernel build under build/, e.g. a CI input kit')
    parser.add_argument('--initramfs',type=Path,help='Explicit firmware initramfs under build/')
    parser.add_argument('--rauc-test',type=Path,help='Install signed fixtures only into disposable loop slots inside QEMU')
    parser.add_argument('--bootstrap-appliance',type=Path,help='Clean native ARM64 mmdebstrap assembly using explicit inputs; export only')
    parser.add_argument('--appliance-packages',type=Path,help='Install explicit package artifacts only inside the disposable VM')
    parser.add_argument('--refresh-packages', action='store_true',
                        help='Refresh signed APT packages in a disposable snapshot and export a sanitized factory archive')
    parser.add_argument('--media-test', action='store_true',
                        help='Attach a disposable media image and test SMB through loopback only')
    parser.add_argument('--media-port', type=int, default=1445)
    parser.add_argument('--recheck', action='store_true',
                        help='reparse an existing completed QEMU exit-0 serial run')
    args = parser.parse_args()
    if args.rauc_test and (args.refresh_packages or args.bootstrap_appliance or args.appliance_packages or args.media_test or args.recheck):parser.error('RAUC test requires a separate fresh VM run')
    if args.bootstrap_appliance and (args.refresh_packages or args.appliance_packages or args.media_test or args.recheck):
        parser.error('Bootstrap requires a separate fresh VM run')
    if args.media_test and (args.refresh_packages or args.recheck):
        parser.error('Media test requires its own fresh VM run')
    if not 1 <= args.media_port <= 65535:
        parser.error('Invalid loopback media port')
    image = args.image.resolve(strict=True)
    if not image.is_file() or not image.is_relative_to(ROOT/'build'):
        parser.error('image must be a regular build file')
    output = args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):
        parser.error('evidence must remain under build/')
    if args.refresh_packages and args.recheck:
        parser.error("Refresh and recheck cannot be combined")
    if args.recheck:
        receipt = output/'VM-CHECK.json'
        result = json.loads(receipt.read_text())
        if result.get('source_image_sha256') and digest(image)!=result['source_image_sha256']:raise ValueError('VM source image changed')
        log = (output/'console.log').read_bytes()
        checked = serial_result(log)
        if (result.get('qemu_exit') != 0 or result['profile'] != args.profile or
                not checked or checked['kernel'] != RELEASES[args.profile] or
                b'All filesystems unmounted.' not in log or b'reboot: Power down' not in log):
            raise ValueError('No completed successful guest/shutdown evidence to recheck')
        if checked['jellyfin_http'] != 200 or checked['failed_units'] != 0:
            raise ValueError('Guest checks failed')
        result.update(checked)
        result.update(status='PASS', serial_record_rechecked=True)
        receipt.write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result), flush=True)
        return
    if args.appliance_packages:
        args.appliance_packages=args.appliance_packages.resolve(strict=True)
        if not args.appliance_packages.is_relative_to(ROOT/'build') or not (args.appliance_packages/'BUILD.json').is_file() or args.refresh_packages:
            parser.error('Package check requires built artifacts under build/ and no refresh')
    if args.bootstrap_appliance:
        args.bootstrap_appliance=args.bootstrap_appliance.resolve(strict=True)
        if not args.bootstrap_appliance.is_relative_to(ROOT/'build') or not (args.bootstrap_appliance/'INPUTS.json').is_file():parser.error('Explicit bootstrap inputs under build/ required')
    if args.rauc_test:
        args.rauc_test=args.rauc_test.resolve(strict=True)
        if not args.rauc_test.is_relative_to(ROOT/'build') or not (args.rauc_test/'RAUC-FIXTURES.json').is_file():parser.error('Explicit RAUC fixtures under build/ required')
    output.mkdir(parents=True, exist_ok=False)
    build = (args.kernel_build or ROOT/BUILDS[args.profile]).resolve(strict=True)
    initramfs = (args.initramfs or ROOT/'build/system-supported-headless/initramfs.cpio.gz').resolve(strict=True)
    if not build.is_relative_to(ROOT/'build') or not initramfs.is_relative_to(ROOT/'build') or not initramfs.is_file():
        parser.error('Kernel build and initramfs must remain under build/')
    if (build/'include/config/kernel.release').read_text().strip()!=RELEASES[args.profile]:
        parser.error('Kernel release/profile mismatch')
    private_qemu=ROOT/'build/host-tools/root/usr/bin/qemu-system-aarch64'
    qemu=str(private_qemu) if private_qemu.is_file() else shutil.which('qemu-system-aarch64')
    if not qemu:parser.error('Install qemu-system-arm or provide the existing private host tools')
    command = [qemu,
               '-machine', 'virt', '-cpu', 'cortex-a72', '-smp', '4', '-m', '3072',
               '-nodefaults', '-display', 'none', '-serial', 'stdio', '-monitor', 'none',
               '-kernel', str(build/'arch/arm64/boot/Image'),
               '-initrd', str(initramfs),
               '-append', 'console=ttyAMA0 root=PARTLABEL=darcy-root rootwait ro panic=10 '
               'systemd.mask=darcy-thermal-guard.service systemd.mask=shield-capture-boot.service '
               'systemd.mask=systemd-networkd-wait-online.service',
               '-drive', f'file={image},if=virtio,format=raw,snapshot=on', '-net', 'none', '-no-reboot']
    if args.appliance_packages:
        command += ['-virtfs',f'local,path={args.appliance_packages},mount_tag=shield-packages,security_model=none,readonly=on,id=packages']
    if args.bootstrap_appliance:
        command += ['-virtfs',f'local,path={args.bootstrap_appliance},mount_tag=shield-bootstrap,security_model=none,readonly=on,id=bootstrap']
    if args.rauc_test:
        command += ['-virtfs',f'local,path={args.rauc_test},mount_tag=shield-rauc,security_model=none,readonly=on,id=rauc_test']
    if args.refresh_packages or args.bootstrap_appliance or args.rauc_test:
        exchange = output/'exchange'
        exchange.mkdir()
        net = command.index('-net')
        command[net:net+2] = ['-netdev','user,id=refresh', '-device','virtio-net-pci,netdev=refresh,romfile=']
        command += ['-virtfs',f'local,path={exchange},mount_tag=shield-export,security_model=none,id=export']
        append = command.index('-append')+1
        command[append] += (' systemd.mask=jellyfin.service systemd.mask=shield-web-console.service'
                            ' systemd.mask=smbd.service systemd.mask=shield-samba-account.service')
    if args.media_test:
        control=output/'media-control'
        control.mkdir()
        media=output/'disposable-media.img'
        with media.open('xb') as f:
            f.truncate(64*1024*1024)
        subprocess.run(['mkfs.ext4','-q','-F',str(media)],check=True)
        net=command.index('-net')
        command[net:net+2]=['-netdev',f'user,id=media,restrict=on,hostfwd=tcp:127.0.0.1:{args.media_port}-:445',
                            '-device','virtio-net-pci,netdev=media,romfile=']
        command+=['-drive',f'file={media},if=virtio,format=raw,snapshot=on',
                  '-virtfs',f'local,path={control},mount_tag=media-control,security_model=none,id=media_control']
    env = dict(os.environ)
    env['TMPDIR'] = str(output)
    if private_qemu.is_file():
        env['LD_LIBRARY_PATH'] = str(ROOT/'build/host-tools/root/usr/lib/x86_64-linux-gnu')
        env['QEMU_MODULE_DIR'] = str(ROOT/'build/host-tools/root/usr/lib/x86_64-linux-gnu/qemu')
    result = {'scope': 'QEMU virt userspace only; no Tegra engines, PMIC or cboot emulation',
              'profile': args.profile, 'status': 'FAIL','source_image_sha256':digest(image)}
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, env=env, bufsize=0)
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    buffer = b''
    state = 'login'
    media_transfer=False
    media_missing=False
    deadline = time.monotonic()+600
    try:
        if args.refresh_packages or args.bootstrap_appliance or args.rauc_test:
            deadline = time.monotonic()+3600
        with (output/'console.log').open('wb') as log:
            while time.monotonic()<deadline:
                for key, _ in selector.select(timeout=1):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    log.write(chunk); log.flush()
                    buffer = (buffer+chunk)[-262144:]
                    if state=='login' and b'login: ' in buffer:
                        process.stdin.write(b'shield\n'); state='password'; buffer=b''
                    elif state=='password' and b'Password:' in buffer:
                        process.stdin.write(b'shield\n'); state='shell'; buffer=b''
                    elif state=='shell' and (b'$ ' in buffer or b'$\x1b' in buffer):
                        guest = ((ROOT/'debian/vm-rauc-test.py').read_text() if args.rauc_test else (ROOT/'debian/vm-bootstrap-appliance.py').read_text() if args.bootstrap_appliance else (ROOT/'debian/vm-refresh-packages.py').read_text() if args.refresh_packages else
                                 GUEST.replace('EXPECTED_RELEASE', repr(RELEASES[args.profile])))
                        if args.rauc_test:
                            boot_store=(ROOT/'debian/rauc-boot-store.py').read_text()
                            guest=guest.replace('BOOT_STORE_SOURCE = None', 'BOOT_STORE_SOURCE = '+repr(boot_store), 1)
                        if args.appliance_packages:
                            guest=guest.replace('# PACKAGE_TEST_PLACEHOLDER',(ROOT/'debian/vm-appliance-packages.py').read_text())
                        if args.media_test:
                            guest=guest.replace('# MEDIA_TEST_PLACEHOLDER',MEDIA_GUEST)
                        script = "sudo -n python3 - <<'SHIELD_GUEST_CHECK'\n"+guest+"\nSHIELD_GUEST_CHECK\n"
                        result['guest_script_sha256']=hashlib.sha256(script.encode()).hexdigest()
                        process.stdin.write(script.encode()); state='checks'; buffer=b''
                    if args.media_test and state=='checks':
                        lines={line.strip() for line in buffer.splitlines()}
                        if b'SHIELD_MEDIA_READY' in lines and not media_transfer:
                            test_env=dict(os.environ,PYTHONPATH=str(ROOT/'build/samba-test/python'))
                            transfer=subprocess.run(['python3',str(ROOT/'debian/test-samba-network.py'),
                                '--port',str(args.media_port)],env=test_env,capture_output=True,text=True,timeout=45)
                            (output/'media-transfer.log').write_text(transfer.stdout+transfer.stderr)
                            if transfer.returncode:
                                raise RuntimeError('SMB transfer failed; see media-transfer.log')
                            result['smb_transfer']=json.loads(transfer.stdout.strip().splitlines()[-1])
                            (control/'transfer-done').touch()
                            media_transfer=True
                        if b'SHIELD_MEDIA_MISSING' in lines and not media_missing:
                            missing=subprocess.run(['python3',str(ROOT/'debian/test-samba-network.py'),
                                '--port',str(args.media_port),'--expect-unavailable'],env=test_env,
                                capture_output=True,text=True,timeout=15)
                            (output/'media-missing.log').write_text(missing.stdout+missing.stderr)
                            if missing.returncode:
                                raise RuntimeError('Missing media accepted a write')
                            result['smb_missing']=json.loads(missing.stdout.strip().splitlines()[-1])
                            (control/'missing-done').touch()
                            media_missing=True
                    if state=='checks' and b'SHIELD_VM_RESULT={' in buffer:
                        checked = serial_result(buffer)
                        if checked:
                            result.update(checked); state='poweroff'
                    if state=='checks' and b'Traceback (most recent call last):' in buffer:
                        # Drain the exception body before terminating the VM; the
                        # first UART chunk can contain only the traceback header.
                        drain_until=time.monotonic()+3
                        while time.monotonic()<drain_until:
                            for ready,_ in selector.select(timeout=.1):
                                remaining=os.read(ready.fileobj.fileno(),65536)
                                if remaining:log.write(remaining);log.flush()
                        raise RuntimeError('Guest checks failed; see serial log')
                if process.poll() is not None:
                    break
            else:
                raise TimeoutError('serial VM deadline; state='+state)
        result['qemu_exit'] = process.wait(timeout=20)
        if state!='poweroff' or result['qemu_exit']!=0:
            raise RuntimeError('VM failed; state='+state)
        result['status']='PASS'
    finally:
        selector.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill(); process.wait(timeout=5)
        (output/'VM-CHECK.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
