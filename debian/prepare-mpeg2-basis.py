#!/usr/bin/env python3
"""Generate a host-only transform experiment; CPU review is a separate gate."""
import argparse
import json
from pathlib import Path
from shield_build.integrity import digest
from shield_build.mpeg2_basis import FRAMES, HEIGHT, WIDTH, MODES, ideal_nv12, settings, stream

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--mode', choices=MODES, default='baseline')
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT / 'build') or out.exists():
        parser.error('Need fresh output under build/')
    out.mkdir(parents=True)
    files = {}
    for name, dc in (('dc', True), ('ac', False)):
        for suffix, data in (('.m2v', stream(dc, args.mode)), ('-ideal.nv12', ideal_nv12(dc, args.mode))):
            path = out / (name + suffix)
            path.write_bytes(data)
            files[path.name] = dict(bytes=len(data), sha256=digest(path))
    report = dict(scope='Synthetic MPEG2 basis diagnostics, not conformance certification',
                  hardware_tested=False, cpu_review_required=True,
                  mathematical_reference='Double precision IDCT, mismatch control, floor(x+0.5)',
                  width=WIDTH, height=HEIGHT, frames=FRAMES, mode=args.mode,
                  settings=settings(args.mode), files=files)
    (out / 'BASIS.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
