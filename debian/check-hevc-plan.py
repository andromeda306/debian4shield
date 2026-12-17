#!/usr/bin/env python3
"""Plan one reviewed Main8 HEVC access unit locally; never access hardware."""
import argparse,hashlib,json
from pathlib import Path
from hevc.plan import first_idr_payload, workspace
ROOT=Path(__file__).resolve().parents[1]
FIXTURE_SHA='10dad00bfd135b9efec433cd6ca89d8217650db8fbea22ba02e7f9537457fe74'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixture',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();source=a.fixture.resolve(strict=True);out=a.output.resolve()
    if not source.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('Build fixture and fresh build output required')
    data=source.read_bytes()
    if hashlib.sha256(data).hexdigest()!=FIXTURE_SHA:
        p.error('Only the reviewed synthetic Main8 first frame is accepted')
    payload,nals=first_idr_payload(data)
    receipt=dict(status='PASS_HOST_PLAN_ONLY',firmware_jobs_executed=False,
                 fixture_sha256=FIXTURE_SHA,workspace=workspace(192,192),nal_envelope=nals,
                 pending=['SPS/PPS and VAAPI translation','slice skip-length mapping',
                          'method constants and DRM relocations','hardware status and CPU pixels'])
    out.mkdir(parents=True);(out/'slice.bin').write_bytes(payload)
    (out/'PLAN.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(receipt['status'])
if __name__=='__main__':main()
