#!/usr/bin/env python3
"""Build package-owned platform/profile artifacts; never installs or accesses devices."""
import argparse,json
from pathlib import Path
from shield_build.appliance import ROOT,build

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
 p.add_argument('--manifest',type=Path,default=ROOT/'debian/appliance/release.json')
 p.add_argument('--input',action='append',default=[],metavar='NAME=BUILD_PATH',help='Explicit hash-locked component artifact');a=p.parse_args()
 inputs={}
 for item in a.input:
  name,separator,value=item.partition('=')
  if not separator or not value or name in inputs:p.error('Each input requires a unique name and path')
  inputs[name]=Path(value)
 print(json.dumps(build(a.manifest,a.output,inputs),indent=2))
if __name__=='__main__':main()
