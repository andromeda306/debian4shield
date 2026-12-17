#!/usr/bin/env python3
"""Summarize saved diagnostic traces without opening a decoder or connecting to it."""
import argparse,json
from pathlib import Path
from shield_build.decoder_status import summarize
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('run_json',type=Path)
parser.add_argument('--expected-macroblocks',required=True,type=int)
parser.add_argument('--output-frames',default=8,type=int)
parser.add_argument('--max-decoded',default=16,type=int)
args=parser.parse_args()
run=json.loads(args.run_json.read_text())
print(json.dumps(summarize(run['stderr'],args.expected_macroblocks,args.output_frames,args.max_decoded),indent=2))
