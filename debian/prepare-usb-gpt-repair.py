#!/usr/bin/env python3
"""Prepare evidence-bound GPT patches. Does not access physical disks."""
import argparse,hashlib,json
from pathlib import Path
from shield_build.appliance import ROOT,digest
from shield_build.gpt_repair import plan,sha

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('inspection','image','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--expected-image-sha256',required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build output required')
    evidence=json.loads(a.inspection.read_text());prefix=a.inspection.with_suffix('')
    def captured(suffix):return Path(str(prefix)+suffix+'.bin').read_bytes()
    if digest(a.image)!=a.expected_image_sha256:p.error('Source image checksum mismatch')
    with a.image.open('rb') as image:
        image_prefix=image.read(65536);image.seek(1048576);image_root=image.read(65536)
    current=captured('-first64k')
    if sha(current)!=evidence['usb_first64k_sha256'] or sha(image_prefix)!=evidence['image_first64k_sha256']:p.error('Inspection/image prefix mismatch')
    record,ranges=plan(evidence['disk_bytes'],current,captured('-physical-last-sector'),captured('-current-primary-entries'),captured('-physical-backup-entries'),image_prefix,captured('-root-first64k'),image_root)
    if record['root_offset']+record['root_bytes']>a.image.stat().st_size:p.error('Root outside image')
    with a.image.open('rb') as image:
        image.seek(record['root_offset']);h=hashlib.sha256();remaining=record['root_bytes']
        while remaining:
            data=image.read(min(4*1024**2,remaining))
            if not data:raise ValueError('Short source root')
            h.update(data);remaining-=len(data)
    record.update(schema=1,disk_name=evidence['disk_name'],root_sha256=h.hexdigest(),image_sha256=a.expected_image_sha256,expected_prefix_sha256=sha(current),expected_outside_prefix_sha256=sha(current[:512]+current[17408:]),writes=[])
    out.mkdir(parents=True)
    for name,offset,before,after in ranges:
        (out/name).write_bytes(after)
        record['writes'].append(dict(file=name,offset=offset,bytes=len(after),before_sha256=sha(before),after_sha256=sha(after)))
    (out/'repair.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(output=str(out),total_write_bytes=record['total_write_bytes'],root_bytes=record['root_bytes'],physical_writes=False)))
if __name__=='__main__':main()
