#!/usr/bin/env python3
"""Private offline snapshot/restore staging only; never modifies a running install."""
import argparse,json
from pathlib import Path
from shield_build.appliance import ROOT
from shield_build.appliance_state import snapshot,restore_stage

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('snapshot','restore-stage'));p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--snapshot',type=Path);p.add_argument('--offline',action='store_true');a=p.parse_args()
 if not a.offline:p.error('Source/target must be offline: --offline required')
 policy=json.loads((ROOT/'debian/appliance/state-policy.json').read_text())
 if a.action=='snapshot':result=snapshot(a.root,a.output,policy)
 else:
  if not a.snapshot:p.error('--snapshot required')
  result=restore_stage(a.snapshot,a.root,a.output)
 print(json.dumps(result))
if __name__=='__main__':main()
