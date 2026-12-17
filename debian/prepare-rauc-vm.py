#!/usr/bin/env python3
"""Create signed TEST-ONLY RAUC fixtures; no slot/device installation or production keys."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tools-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();tools=a.tools_root.resolve(strict=True)
 if not out.is_relative_to(ROOT/'build') or out.exists() or not tools.is_relative_to(ROOT/'build'):p.error('Workspace tool root and fresh build output required')
 out.mkdir(mode=0o700);env=dict(os.environ,PATH=str(tools/'usr/bin')+':'+os.environ['PATH'],LD_LIBRARY_PATH=str(tools/'usr/lib/x86_64-linux-gnu'))
 def run(command,check=True):
  result=subprocess.run(command,env=env,capture_output=True,text=True,timeout=60)
  with (out/'commands.log').open('a') as log:log.write(' '.join(command)+'\n'+result.stdout+result.stderr)
  if check:result.check_returncode()
  return result
 for label in ('trusted','untrusted'):
  run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-sha256','-days','2','-subj','/CN=Shield-RAUC-VM-TEST-ONLY-'+label,'-keyout',str(out/(label+'.key')),'-out',str(out/(label+'.pem'))]);(out/(label+'.key')).chmod(0o600)
 for label in ('active','candidate'):
  content=out/(label+'-tree');(content/'usr/lib/shield').mkdir(parents=True);(content/'usr/lib/shield/release.txt').write_text(label+'\n')
  image=out/(label+'.ext4');image.touch();image.chmod(0o600)
  with image.open('r+b') as stream:stream.truncate(16*1024**2)
  run(['mke2fs','-q','-t','ext4','-F','-d',str(content),str(image)])
 for name,compatible,key in (('valid','nvidia,p2894-0050-a04','trusted'),('wrong-board','not-a-shield','trusted'),('wrong-key','nvidia,p2894-0050-a04','untrusted')):
  content=out/(name+'-content');content.mkdir();shutil.copy2(out/'candidate.ext4',content/'rootfs.ext4')
  (content/'manifest.raucm').write_text('[update]\ncompatible='+compatible+'\nversion=0.0.1-vm-test\n[bundle]\nformat=plain\n[image.rootfs]\nfilename=rootfs.ext4\n')
  run(['rauc','bundle','--cert='+str(out/(key+'.pem')),'--key='+str(out/(key+'.key')),'--mksquashfs-args=-processors 1 -comp gzip',str(content),str(out/(name+'.raucb'))])
 shutil.copy2(out/'valid.raucb',out/'corrupt.raucb')
 with (out/'corrupt.raucb').open('r+b') as stream:stream.seek(4096);old=stream.read(1);stream.seek(4096);stream.write(bytes([old[0]^1]))
 results={}
 for name,expected in (('valid',True),('wrong-key',False),('corrupt',False)):
  result=run(['rauc','--keyring='+str(out/'trusted.pem'),'info',str(out/(name+'.raucb'))],check=False);results[name]=result.returncode==0
  if results[name]!=expected:raise RuntimeError('Unexpected signature verification for '+name)
 artifacts={name:sha(out/name) for name in ('active.ext4','candidate.ext4','valid.raucb','wrong-board.raucb','wrong-key.raucb','corrupt.raucb','trusted.pem')}
 receipt=dict(status='PASS_RAUC_TEST_BUNDLE_VERIFICATION',rauc_version=run(['rauc','--version']).stdout.strip(),artifacts=artifacts,signature_results=results,private_test_keys=True,production_signing=False,slot_installation=False,scope='Host bundle/signature smoke only; no boot selector or hardware update proof')
 (out/'RAUC-FIXTURES.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
if __name__=='__main__':main()
