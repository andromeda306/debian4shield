#!/usr/bin/env python3
"""Check every record of a repeated 256×256 NVENC IDR capture.

The RAM-only diagnostic serves ``nvenc-repeat.bin``: one record per frame,
each a 16-byte header (``NVR1``, frame number, elapsed microseconds,
bitstream bytes), the 128-byte completion and the bitstream. Every frame
must pass the same completion, NAL and strict software-decode checks as
``check-nvenc-idr.py``. Byte-identical repeats are reported, not required.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shield_build.nvenc_buffers import h264_bitstream_window  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    'nvenc_idr_check', Path(__file__).resolve().parent / 'check-nvenc-idr.py')
single = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(single)

MAGIC = b'NVR1'
HEADER = 16
STATUS = 128
LIMIT = 256 * 1024
MAX_FRAMES = 64


def parse_records(blob):
    if not 0 < len(blob) <= LIMIT:
        raise ValueError(f'Repeat capture is empty or exceeds {LIMIT} bytes')
    records, offset = [], 0
    while offset < len(blob):
        if len(blob) - offset < HEADER + STATUS:
            raise ValueError(f'Truncated record header at byte {offset}')
        magic, frame, elapsed_us, size = struct.unpack_from('<4sIII', blob, offset)
        if magic != MAGIC:
            raise ValueError(f'Bad record magic at byte {offset}')
        if frame != len(records) + 1 or frame > MAX_FRAMES:
            raise ValueError(f'Unexpected frame number {frame} at byte {offset}')
        if not 0 < size <= single.CAPACITY or len(blob) - offset - HEADER - STATUS < size:
            raise ValueError(f'Frame {frame} bitstream size {size} is out of range')
        status = blob[offset + HEADER:offset + HEADER + STATUS]
        packet = blob[offset + HEADER + STATUS:offset + HEADER + STATUS + size]
        records.append(dict(frame=frame, elapsed_us=elapsed_us, status=status, packet=packet))
        offset += HEADER + STATUS + size
    return records


def check_record(record, args, headers, reference):
    status, packet = record['status'], record['packet']
    window = h264_bitstream_window(status, picture_index=args.picture_index, start=0,
                                   capacity=single.CAPACITY,
                                   allow_t210_status_2=args.allow_t210_status_2,
                                   max_slice_field=single.LUMA_BYTES // 256)
    if window != (0, len(packet)):
        raise ValueError(f'Frame {record["frame"]} completion range does not match its record')
    slices = int.from_bytes(status[18:20], 'little')
    kinds = single.check_syntax(headers + packet, slices)
    frame = single.software_decode(args.ffmpeg, headers + packet)
    result = dict(frame=record['frame'], elapsed_us=record['elapsed_us'],
                  bitstream_bytes=len(packet), slices=slices,
                  idr_slice_nal_units=kinds.count(5),
                  firmware_status=int.from_bytes(status[4:8], 'little'),
                  bits=int.from_bytes(status[8:12], 'little'),
                  sha256=hashlib.sha256(packet).hexdigest(),
                  decoded_yuv420p_sha256=hashlib.sha256(frame).hexdigest())
    if reference is not None:
        scores = single.quality(frame, reference)
        result['reference_quality'] = scores
        if args.min_plane_psnr is not None:
            for name, score in scores.items():
                if score['psnr_db'] is not None and score['psnr_db'] < args.min_plane_psnr:
                    raise ValueError(f'Frame {record["frame"]} {name} plane PSNR '
                                     f'{score["psnr_db"]} dB is below {args.min_plane_psnr} dB')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--parameter-sets', type=Path, required=True,
                        help='Annex B SPS/PPS, for example from make-nvenc-parameter-sets.py')
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--reference-nv12', type=Path)
    parser.add_argument('--min-plane-psnr', type=float, metavar='DB')
    parser.add_argument('--expected-frames', type=int, default=8)
    parser.add_argument('--picture-index', type=int, default=1)
    parser.add_argument('--allow-t210-status-2', action='store_true')
    args = parser.parse_args()
    if args.min_plane_psnr is not None and (
            args.reference_nv12 is None or not math.isfinite(args.min_plane_psnr)
            or args.min_plane_psnr <= 0):
        parser.error('--min-plane-psnr requires --reference-nv12 and a positive, finite value')
    if not 0 < args.expected_frames <= MAX_FRAMES:
        parser.error(f'--expected-frames must be 1..{MAX_FRAMES}')
    try:
        records = parse_records(single.read_bounded(args.capture, LIMIT))
        if len(records) != args.expected_frames:
            raise ValueError(f'Expected {args.expected_frames} frames, found {len(records)}')
        headers = single.read_bounded(args.parameter_sets, 4096)
        if single.nal_types(headers) != [7, 8]:
            raise ValueError('Separate parameter sets must contain one SPS and one PPS')
        reference = None
        if args.reference_nv12 is not None:
            reference = single.read_bounded(args.reference_nv12, single.FRAME_BYTES)
        frames = [check_record(record, args, headers, reference) for record in records]
    except (OSError, ValueError, KeyError) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        raise SystemExit(1)
    times = [frame['elapsed_us'] for frame in frames]
    first = frames[0]['sha256']
    summary = dict(status='PASS', frames=len(frames),
                   identical_bitstreams=sum(frame['sha256'] == first for frame in frames),
                   distinct_bitstreams=len({frame['sha256'] for frame in frames}),
                   identical_decodes=sum(frame['decoded_yuv420p_sha256'] ==
                                         frames[0]['decoded_yuv420p_sha256'] for frame in frames),
                   elapsed_us=dict(min=min(times), max=max(times),
                                   median=statistics.median(times),
                                   mean=round(statistics.fmean(times), 1)),
                   separate_parameter_sets_bytes=len(headers),
                   min_plane_psnr_db=args.min_plane_psnr,
                   per_frame=frames)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
