#!/usr/bin/env python3
"""Check a single 256×256 H.264 IDR with an independent software decoder."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from shield_build.nvenc_buffers import h264_bitstream_window, h264_outputs

WIDTH = HEIGHT = 256
LUMA_BYTES = WIDTH * HEIGHT
FRAME_BYTES = LUMA_BYTES * 3 // 2
CAPACITY = h264_outputs(WIDTH, HEIGHT).bitstream_bytes
START_CODE = re.compile(rb'\x00\x00\x00?\x01')


def read_bounded(path, limit):
    with path.open('rb') as source:
        content = source.read(limit + 1)
    if not 0 < len(content) <= limit:
        raise ValueError(f'{path.name} is empty or exceeds {limit} bytes')
    return content


def nal_types(packet):
    markers = list(START_CODE.finditer(packet))
    if not markers or any(packet[:markers[0].start()]):
        raise ValueError('Expected an Annex B H.264 stream')
    kinds = []
    for marker, end in zip(markers, [item.start() for item in markers[1:]] + [len(packet)]):
        if marker.end() >= end or packet[marker.end()] & 0x80:
            raise ValueError('Invalid H.264 NAL header')
        kinds.append(packet[marker.end()] & 0x1f)
    return kinds


def check_syntax(packet, idr_slices=1):
    kinds = nal_types(packet)
    if ([kind for kind in kinds if kind not in (6, 7, 8, 9, 10, 11, 12)] != [5] * idr_slices
            or [kind for kind in kinds if kind in (7, 8)] != [7, 8]
            or kinds.index(8) > kinds.index(5)):
        raise ValueError(f'Expected SPS and PPS before exactly {idr_slices} IDR slice NAL units')
    return kinds


def software_decode(ffmpeg, packet):
    result = subprocess.run(
        [ffmpeg, '-hide_banner', '-loglevel', 'error', '-xerror', '-err_detect', 'explode',
         '-hwaccel', 'none', '-threads', '1', '-max_pixels', str(LUMA_BYTES),
         '-c:v', 'h264', '-f', 'h264', '-i', 'pipe:0',
         '-map', '0:v:0', '-frames:v', '2', '-pix_fmt', 'yuv420p',
         '-f', 'yuv4mpegpipe', 'pipe:1'],
        input=packet, capture_output=True, timeout=20)
    if result.returncode or result.stderr:
        raise ValueError('Software decoder rejected the stream: ' +
                         result.stderr.decode(errors='replace').strip())
    header, _, body = result.stdout.partition(b'\n')
    tags = header.split()
    if not tags or tags[0] != b'YUV4MPEG2' or not {b'W256', b'H256', b'Ip'}.issubset(tags):
        raise ValueError('Expected progressive 256x256 software decoder output')
    frame_header, _, frame = body.partition(b'\n')
    if frame_header.split()[:1] != [b'FRAME'] or len(frame) != FRAME_BYTES:
        raise ValueError('Expected exactly one decoded frame')
    return frame


def quality(frame, nv12):
    if len(nv12) != FRAME_BYTES:
        raise ValueError('Expected exactly one 256x256 NV12 reference frame')
    chroma = nv12[LUMA_BYTES:]
    reference_planes = (nv12[:LUMA_BYTES], chroma[::2], chroma[1::2])
    quarter = LUMA_BYTES // 4
    decoded_planes = (frame[:LUMA_BYTES], frame[LUMA_BYTES:LUMA_BYTES + quarter],
                      frame[LUMA_BYTES + quarter:])
    scores = {}
    for name, reference, decoded in zip(('Y', 'U', 'V'), reference_planes, decoded_planes):
        mse = sum((a - b) ** 2 for a, b in zip(reference, decoded)) / len(reference)
        scores[name] = dict(mse=round(mse, 4),
                            psnr_db=round(10 * math.log10(255 ** 2 / mse), 3) if mse else None)
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bitstream', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--reference-nv12', type=Path)
    parser.add_argument('--parameter-sets', type=Path,
                        help='Separate Annex B SPS/PPS for an encoder that emits only the slice')
    parser.add_argument('--status', type=Path,
                        help='Optional raw NVENC completion record for the same picture')
    parser.add_argument('--allow-t210-status-2', action='store_true',
                        help='Admit Tegra210 low status 2. Requires --status.')
    parser.add_argument('--allow-t210-slice-field', action='store_true',
                        help='Admit 1..256 reported slices; the stream must then carry exactly that '
                             'many IDR slice NAL units. Requires --status.')
    parser.add_argument('--raw-allocation', action='store_true',
                        help='Input is the entire bitstream allocation. Requires --status.')
    parser.add_argument('--min-plane-psnr', type=float, metavar='DB',
                        help='Reject a decoded plane below this PSNR. Requires --reference-nv12.')
    parser.add_argument('--picture-index', type=int, default=1)
    args = parser.parse_args()
    if args.status is None:
        if args.raw_allocation:
            parser.error('--raw-allocation requires --status')
        if args.allow_t210_status_2:
            parser.error('--allow-t210-status-2 requires --status')
        if args.allow_t210_slice_field:
            parser.error('--allow-t210-slice-field requires --status')
    if args.min_plane_psnr is not None and (
            args.reference_nv12 is None or not math.isfinite(args.min_plane_psnr)
            or args.min_plane_psnr <= 0):
        parser.error('--min-plane-psnr requires --reference-nv12 and a positive, finite value')
    try:
        packet = read_bounded(args.bitstream, CAPACITY)
        capture_bytes = len(packet)
        if args.raw_allocation and capture_bytes != CAPACITY:
            raise ValueError(f'Raw bitstream allocation must contain exactly {CAPACITY} bytes')
        if args.status is not None:
            status = read_bounded(args.status, h264_outputs(WIDTH, HEIGHT).status_bytes)
            window = h264_bitstream_window(status, picture_index=args.picture_index,
                                           start=0, capacity=CAPACITY,
                                           allow_t210_status_2=args.allow_t210_status_2,
                                           max_slice_field=(LUMA_BYTES // 256
                                                            if args.allow_t210_slice_field else 1))
            if args.raw_allocation:
                packet = packet[window[0]:window[1]]
            elif window != (0, len(packet)):
                raise ValueError('Status byte range does not match the supplied bitstream')
        headers = b''
        if args.parameter_sets is not None:
            headers = read_bounded(args.parameter_sets, 4096)
            if nal_types(headers) != [7, 8]:
                raise ValueError('Separate parameter sets must contain one SPS and one PPS')
        idr_slices = 1
        if args.allow_t210_slice_field:
            idr_slices = int.from_bytes(status[18:20], 'little')
        stream = headers + packet
        kinds = check_syntax(stream, idr_slices)
        frame = software_decode(args.ffmpeg, stream)
        result = dict(status='PASS', width=WIDTH, height=HEIGHT, nal_types=kinds,
                      bitstream_bytes=len(packet), sha256=hashlib.sha256(packet).hexdigest(),
                      separate_parameter_sets_bytes=len(headers),
                      decoded_yuv420p_sha256=hashlib.sha256(frame).hexdigest(),
                      completion_status_checked=args.status is not None)
        if args.raw_allocation:
            result['raw_allocation_bytes'] = capture_bytes
        if args.reference_nv12 is not None:
            scores = quality(frame, read_bounded(args.reference_nv12, FRAME_BYTES))
            if args.min_plane_psnr is not None:
                for plane, score in scores.items():
                    value = score['psnr_db']
                    if value is not None and value < args.min_plane_psnr:
                        raise ValueError(f'{plane} plane PSNR {value:g} dB is below the '
                                         f'{args.min_plane_psnr:g} dB minimum')
                result['min_plane_psnr_db'] = args.min_plane_psnr
            result['reference_quality'] = scores
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f'{error}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
