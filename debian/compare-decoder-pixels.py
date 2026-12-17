#!/usr/bin/env python3
"""Compare saved CPU/hardware NV12 captures without accessing the decoder.

Exit 0: exact match; 1: different pixels; 2: invalid input. Numeric diagnostics
never turn a failed exact-hash gate into a conformance or hardware PASS.
"""
import argparse
import json
from pathlib import Path

from shield_build.decoder_pixels import compare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--width', type=int, required=True)
    parser.add_argument('--height', type=int, required=True)
    parser.add_argument('--frames', type=int, default=8)
    args = parser.parse_args()
    try:
        report = compare(args.reference, args.candidate, args.width, args.height, args.frames)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['exact_match'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
