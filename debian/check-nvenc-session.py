#!/usr/bin/env python3
"""Check a consolidated NVENC session capture (nvenc-session.bin).

The file holds "NVS1", the record and log lengths, the kernel's frame records
and the diagnostic log. Each record has a 20-byte header (``NVR2``, frame,
elapsed microseconds, bitstream bytes, anomaly flags), the 128-byte completion
and the bitstream. IDR frames are decoded alone. The P frames are decoded after
their reference IDR as one stream. Every decoded picture is compared with its
source input from the session fixtures.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

_SPEC = importlib.util.spec_from_file_location(
    'nvenc_idr_check', Path(__file__).resolve().parent / 'check-nvenc-idr.py')
single = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(single)

LIMIT = 1024 * 1024 + 16384 + 12
HEADER, STATUS = 20, 128
FLAGS = {1: 'status', 2: 'type', 4: 'index', 8: 'slices', 128: 'bounds'}
IDR, P = 3, 0


def parse(blob):
    if len(blob) < 12 or blob[:4] != b'NVS1':
        raise ValueError('Not an NVS1 session capture')
    record_bytes, log_bytes = struct.unpack_from('<II', blob, 4)
    if 12 + record_bytes + log_bytes != len(blob):
        raise ValueError('Session lengths do not match the file')
    records_blob = blob[12:12 + record_bytes]
    log = blob[12 + record_bytes:].decode('utf-8', 'replace')
    records, offset = [], 0
    while offset < len(records_blob):
        if len(records_blob) - offset < HEADER + STATUS:
            raise ValueError(f'Truncated record at byte {offset}')
        magic, frame, elapsed, size, flags = struct.unpack_from('<4sIIII', records_blob, offset)
        if magic != b'NVR2' or frame != len(records):
            raise ValueError(f'Bad record header at byte {offset}')
        end = offset + HEADER + STATUS + size
        if size > single.CAPACITY or end > len(records_blob):
            raise ValueError(f'Frame {frame} size {size} is out of range')
        status = records_blob[offset + HEADER:offset + HEADER + STATUS]
        records.append(dict(frame=frame, elapsed_us=elapsed, flags=flags, status=status,
                            packet=records_blob[offset + HEADER + STATUS:end]))
        offset = end
    return records, log


def decode(ffmpeg, stream, count):
    result = subprocess.run(
        [ffmpeg, '-hide_banner', '-loglevel', 'error', '-xerror', '-err_detect', 'explode',
         '-hwaccel', 'none', '-threads', '1', '-f', 'h264', '-i', 'pipe:0',
         '-map', '0:v:0', '-frames:v', str(count + 1), '-pix_fmt', 'yuv420p',
         '-f', 'yuv4mpegpipe', 'pipe:1'],
        input=stream, capture_output=True, timeout=30)
    if result.returncode or result.stderr:
        raise ValueError('Software decoder rejected the stream: ' +
                         result.stderr.decode(errors='replace').strip())
    header, _, body = result.stdout.partition(b'\n')
    if not {b'W256', b'H256', b'Ip'}.issubset(header.split()):
        raise ValueError('Expected progressive 256x256 output')
    frames = []
    while body:
        frame_header, _, body = body.partition(b'\n')
        if frame_header.split()[:1] != [b'FRAME'] or len(body) < single.FRAME_BYTES:
            raise ValueError('Malformed decoder output')
        frames.append(body[:single.FRAME_BYTES])
        body = body[single.FRAME_BYTES:]
    if len(frames) != count:
        raise ValueError(f'Expected {count} decoded frames, got {len(frames)}')
    return frames


def describe(record, plan):
    status = record['status']
    packet = record['packet']
    nal = single.nal_types(packet) if packet else []
    return dict(frame=record['frame'], type='P' if plan['type'] == P else 'IDR',
                setup=plan['setup'], input=plan['input'], elapsed_us=record['elapsed_us'],
                flags=[name for bit, name in FLAGS.items() if record['flags'] & bit],
                firmware_status=int.from_bytes(status[4:8], 'little'),
                reported_type=int.from_bytes(status[16:18], 'little'),
                picture_index=int.from_bytes(status[0:4], 'little'),
                bits=int.from_bytes(status[8:12], 'little'),
                slices=int.from_bytes(status[18:20], 'little'),
                bitstream_bytes=len(packet), slice_nal_units=sum(kind in (1, 5) for kind in nal),
                nal_ref_idc=sorted({packet[m.end()] >> 5 for m in single.START_CODE.finditer(packet)}),
                sha256=hashlib.sha256(packet).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--fixtures', type=Path, required=True,
                        help='Directory written by prepare-nvenc-session.py')
    parser.add_argument('--parameter-sets', type=Path, required=True)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--min-plane-psnr', type=float, default=30.0)
    parser.add_argument('--log', type=Path, help='Also write the embedded log here')
    args = parser.parse_args()
    if not math.isfinite(args.min_plane_psnr) or args.min_plane_psnr <= 0:
        parser.error('--min-plane-psnr must be positive and finite')
    plan = json.loads((args.fixtures / 'SESSION.json').read_text())['frames']
    records, log = parse(single.read_bounded(args.capture, LIMIT))
    if args.log:
        args.log.write_text(log)
    headers = single.read_bounded(args.parameter_sets, 4096)
    if single.nal_types(headers) != [7, 8]:
        raise SystemExit('FAIL: parameter sets must hold one SPS and one PPS')
    inputs = [single.read_bounded(args.fixtures / f'input-{index}.nv12', single.FRAME_BYTES)
              for index in range(1 + max(frame['input'] for frame in plan))]
    report = dict(frames=[], recorded=len(records), planned=len(plan), failures=[])

    def judge(entry, decoded, source):
        scores = single.quality(decoded, inputs[source])
        entry['psnr_db'] = {name: score['psnr_db'] for name, score in scores.items()}
        entry['decoded_sha256'] = hashlib.sha256(decoded).hexdigest()
        low = [name for name, value in entry['psnr_db'].items()
               if value is not None and value < args.min_plane_psnr]
        if low:
            report['failures'].append(f'Frame {entry["frame"]} below {args.min_plane_psnr} dB: {low}')

    entries = {}
    for record in records:
        entry = describe(record, plan[record['frame']])
        entries[record['frame']] = entry
        report['frames'].append(entry)
        if record['flags']:
            report['failures'].append(f'Frame {record["frame"]} kernel flags {entry["flags"]}')
        if plan[record['frame']]['type'] == IDR and record['packet']:
            try:
                judge(entry, decode(args.ffmpeg, headers + record['packet'], 1)[0],
                      plan[record['frame']]['input'])
            except ValueError as error:
                report['failures'].append(f'Frame {record["frame"]}: {error}')
    # Each P chain starts at the IDR in the slot its first P frame references.
    p_frames = [n for n, frame in enumerate(plan) if frame['type'] == P]
    if p_frames:
        base = max(n for n in range(p_frames[0]) if plan[n]['type'] == IDR)
        chain = [base] + p_frames
        if all(n < len(records) and records[n]['packet'] for n in chain):
            try:
                decoded = decode(args.ffmpeg, headers + b''.join(records[n]['packet'] for n in chain),
                                 len(chain))
                for n, picture in zip(chain[1:], decoded[1:]):
                    judge(entries[n], picture, plan[n]['input'])
                report['p_chain'] = dict(frames=chain, decoded=len(decoded))
            except ValueError as error:
                report['failures'].append(f'P chain {chain}: {error}')
        else:
            report['failures'].append(f'P chain {chain} incomplete')
    if len(records) != len(plan):
        report['failures'].append(f'Recorded {len(records)} of {len(plan)} planned frames')
    report['status'] = 'FAIL' if report['failures'] else 'PASS'
    print(json.dumps(report, indent=2))
    if report['failures']:
        sys.exit(1)


if __name__ == '__main__':
    main()
