#!/usr/bin/env python3
"""Prepare a complete-image rewrite plan with GPT matching the physical USB size."""
import argparse,hashlib,json,struct
from pathlib import Path
from shield_build.appliance import ROOT,digest
from shield_build.gpt_repair import header,make_header,sha

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('inspection','image','output'):p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--expected-image-sha256',required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build output required')
 if digest(a.image)!=a.expected_image_sha256:p.error('Image checksum mismatch')
 evidence=json.loads(a.inspection.read_text());size=evidence['disk_bytes'];last=size//512-1
 with a.image.open('rb') as f:prefix=f.read(65536)
 if size%512 or a.image.stat().st_size>size or sha(prefix)!=evidence['image_first64k_sha256']:p.error('Inspection/image geometry mismatch')
 original=header(prefix[512:1024]);entries=prefix[1024:17408]
 if original['entries']!=2 or original['count']!=128 or original['size']!=128:p.error('Unsupported source GPT')
 first,end=struct.unpack_from('<QQ',entries,32)
 if first!=2048 or (end+1)*512>=a.image.stat().st_size or any(entries[128:]) or entries[56:128].decode('utf-16le').rstrip('\0')!='darcy-root':p.error('Unexpected source root partition')
 primary=make_header(prefix[512:1024],1,last,2,last-33,entries)
 backup=make_header(prefix[512:1024],last,1,last-32,last-33,entries)
 mbr=bytearray(prefix[:512]);protective=[i for i in range(4) if mbr[446+i*16+4]==0xee]
 if len(protective)!=1:p.error('Protective MBR required')
 struct.pack_into('<I',mbr,446+protective[0]*16+12,min(last,0xffffffff))
 commit=bytes(mbr)+primary
 h=hashlib.sha256();h.update(commit)
 with a.image.open('rb') as f:
  f.seek(1024)
  while data:=f.read(4*1024**2):h.update(data)
 out.mkdir(parents=True)
 patches=[('backup-entries.bin',(last-32)*512,entries),('backup-header.bin',last*512,backup),('primary-prefix.bin',0,commit)]
 plan=dict(schema=1,disk_bytes=size,disk_name=evidence['disk_name'],image_bytes=a.image.stat().st_size,image_sha256=a.expected_image_sha256,expected_current_prefix_sha256=evidence['usb_first64k_sha256'],expected_written_prefix_sha256=sha(commit+prefix[1024:]),expected_written_image_sha256=h.hexdigest(),patches=[])
 for name,offset,data in patches:
  (out/name).write_bytes(data);plan['patches'].append(dict(file=name,offset=offset,bytes=len(data),sha256=sha(data)))
 (out/'write.json').write_text(json.dumps(plan,indent=2)+'\n')
 print(json.dumps(dict(output=str(out),physical_writes=False,image_bytes=plan['image_bytes'],disk_bytes=size)))
if __name__=='__main__':main()
