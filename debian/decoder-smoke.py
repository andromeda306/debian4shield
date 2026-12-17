#!/usr/bin/env python3
"""Bounded correctness-first decoder test; never loads drivers or changes services."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time


def frames(text):
    result = []
    for line in text.splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        fields = [part.strip() for part in line.split(',')]
        if len(fields) != 6:
            raise ValueError('Malformed framemd5 row')
        result.append((int(fields[4]), fields[5]))
    if len(result) != 8:
        raise ValueError('Expected exactly eight frames')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('cpu','vaapi'), default='cpu')
    parser.add_argument('--fixture-directory', type=Path, default=Path('/opt/shield-decoder-test/fixtures'))
    parser.add_argument('--device', type=Path)
    parser.add_argument('--ffmpeg', default='/usr/lib/jellyfin-ffmpeg/ffmpeg')
    args = parser.parse_args()
    temperatures = [int(p.read_text()) for p in Path('/sys/class/thermal').glob('thermal_zone*/temp')]
    if any(t >= 75000 for t in temperatures):
        raise RuntimeError('Temperature gate: stop at 75C')
    command = [args.ffmpeg,'-nostdin','-hide_banner','-v','error','-threads','1']
    env = dict(os.environ)
    if args.mode == 'vaapi':
        if os.uname().release != '7.3.3-shield-decoder':
            parser.error('Use the separately reviewed decoder kernel; no automatic driver loading')
        if not args.device or not args.device.name.startswith('renderD') or not args.device.is_char_device():
            parser.error('An existing, reviewed tegra render node is required; no automatic device selection')
        command += ['-hwaccel','vaapi','-hwaccel_device',str(args.device),'-hwaccel_output_format','vaapi']
        env.update(LD_LIBRARY_PATH='/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib',
                   # Jellyfin's RPATH selects its patched libva, which ignores
                   # LIBVA_DRIVERS_PATH. Override only this test subprocess.
                   LD_PRELOAD='/opt/shield-decoder-test/lib/libva.so.2:'
                              '/opt/shield-decoder-test/lib/libva-drm.so.2:'
                              '/opt/shield-decoder-test/lib/libdrm.so.2',
                   LIBVA_DRIVERS_PATH='/opt/shield-decoder-test',LIBVA_DRIVER_NAME='tegra')
    command += ['-i',str(args.fixture_directory/'mpeg2-smoke.m2v'),'-frames:v','8',
                '-vf','hwdownload,format=nv12' if args.mode=='vaapi' else 'format=nv12',
                '-f','framemd5','-']
    start=time.monotonic()
    run=subprocess.run(command,env=env,capture_output=True,text=True,timeout=20)
    if run.returncode:
        raise RuntimeError('Decoder failed without software fallback: '+run.stderr[-8192:])
    actual=frames(run.stdout)
    expected=frames((args.fixture_directory/'mpeg2-smoke-cpu.framemd5').read_text())
    if actual != expected:
        print(json.dumps(dict(status='FAIL',mode=args.mode,
                              reason='frame_reference_mismatch',
                              actual=actual,expected=expected,command=command,
                              stderr=run.stderr[-8192:],hardware_verified=False)),flush=True)
        raise ValueError('Decoded frames do not match CPU reference')
    print(json.dumps(dict(status='PASS',mode=args.mode,frames=8,
                          frame_hashes_match=True,seconds=time.monotonic()-start,
                          command=command,hardware_verified=args.mode=='vaapi')))

if __name__ == '__main__':
    main()
