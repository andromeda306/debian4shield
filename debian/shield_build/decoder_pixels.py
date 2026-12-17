"""Bounded offline comparison of tightly packed, even-sized 8-bit NV12 frames.

Pixel differences are diagnostics, not an MPEG-2 conformance criterion.
No driver, subprocess or hardware access is performed by this module.
"""
from collections import Counter
import hashlib
import math
import os
from pathlib import Path
import stat

MAX_BYTES = 64 * 1024 * 1024


def dimensions(width, height, frames):
    if any(type(value) is not int for value in (width, height, frames)):
        raise ValueError('Dimensions and frame count must be integers')
    if not (2 <= width <= 4096 and 2 <= height <= 4096):
        raise ValueError('Dimensions must be between 2 and 4096')
    if width % 2 or height % 2:
        raise ValueError('Only even-sized, tightly packed NV12 is supported')
    if not 1 <= frames <= 256:
        raise ValueError('Frame count must be between 1 and 256')
    frame_bytes = width * height * 3 // 2
    if frame_bytes * frames > MAX_BYTES:
        raise ValueError('Capture exceeds the 64 MiB per-input limit')
    return frame_bytes


def summary(histogram):
    count = sum(histogram.values())
    squared = sum(error * error * amount for error, amount in histogram.items())
    return {
        'samples': count,
        'different_samples': count - histogram.get(0, 0),
        'max_absolute_error': max(map(abs, histogram), default=0),
        'mean_absolute_error': sum(abs(e) * n for e, n in histogram.items()) / count,
        'mean_signed_error': sum(e * n for e, n in histogram.items()) / count,
        'rmse': math.sqrt(squared / count),
        # JSON null denotes zero error (infinite PSNR), never a non-JSON Infinity.
        'psnr_db': 10 * math.log10(255 * 255 * count / squared) if squared else None,
        'signed_error_histogram': {str(e): n for e, n in sorted(histogram.items())},
    }


def open_capture(path, size):
    # Nonblocking prevents hanging on a FIFO before we can reject its type.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        metadata = os.fstat(fd)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size != size:
            raise ValueError('Capture must be a regular file of exactly the declared size')
        return os.fdopen(fd, 'rb')
    except BaseException:
        os.close(fd)
        raise


def compare(reference, candidate, width, height, frames):
    frame_bytes = dimensions(width, height, frames)
    total_bytes = frame_bytes * frames
    y_bytes = width * height
    totals = {plane: Counter() for plane in ('Y', 'U', 'V')}
    hashes = [hashlib.sha256(), hashlib.sha256()]
    rows = []
    with open_capture(reference, total_bytes) as left, open_capture(candidate, total_bytes) as right:
        for index in range(frames):
            cpu, actual = left.read(frame_bytes), right.read(frame_bytes)
            if len(cpu) != frame_bytes or len(actual) != frame_bytes:
                raise ValueError('Capture changed or was truncated during comparison')
            hashes[0].update(cpu)
            hashes[1].update(actual)
            planes = {}
            for name, start, stop, step in (
                ('Y', 0, y_bytes, 1),
                ('U', y_bytes, frame_bytes, 2),
                ('V', y_bytes + 1, frame_bytes, 2),
            ):
                histogram = Counter(actual[i] - cpu[i] for i in range(start, stop, step))
                totals[name].update(histogram)
                planes[name] = summary(histogram)
            rows.append({'index': index, 'exact_match': cpu == actual,
                         'reference_sha256': hashlib.sha256(cpu).hexdigest(),
                         'candidate_sha256': hashlib.sha256(actual).hexdigest(),
                         'planes': planes})
        if left.read(1) or right.read(1):
            raise ValueError('Capture grew during comparison')
    exact = all(row['exact_match'] for row in rows)
    return {
        'schema_version': 1,
        'scope': 'Offline raw-pixel diagnostics; no codec conformance or hardware certification',
        'format': 'nv12', 'width': width, 'height': height,
        'frame_count': frames, 'bytes_per_frame': frame_bytes,
        'reference': str(Path(reference)), 'candidate': str(Path(candidate)),
        'reference_sha256': hashes[0].hexdigest(), 'candidate_sha256': hashes[1].hexdigest(),
        'exact_match': exact, 'exact_hash_gate': 'PASS' if exact else 'FAIL',
        'conformance_verified': False, 'hardware_verified_by_this_tool': False,
        'planes': {plane: summary(hist) for plane, hist in totals.items()},
        'frames': rows,
    }
