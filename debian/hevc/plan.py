"""Host-only T210 HEVC bring-up planning. Does not allocate or submit GPU jobs.

Workspace arithmetic follows the 2024-05-30 nvtegra HEVC patch by averne:
https://ffmpeg.org/pipermail/ffmpeg-devel/2024-May/328564.html
This is an independent bounded planner, not firmware acceptance evidence.
"""
import hashlib

def align(value, boundary):
    return (value + boundary - 1) // boundary * boundary

def workspace(width, height):
    if type(width) is not int or type(height) is not int:
        raise ValueError('Integer dimensions required')
    if not 144 <= width <= 3840 or not 144 <= height <= 2160 or width % 8 or height % 8:
        raise ValueError('Outside reviewed 8-bit dimension envelope')
    w, h = align(width, 64), align(height, 64)
    # Seventeen co-located slots: sixteen reference surfaces plus current frame.
    per_slot = w * h // 16
    coloc = 17 * per_slot
    filter_offset = align(coloc, 256)
    sao, bsd = 480 * h, (480 + 3840) * h
    filter_bytes = (480 + 3840 + 60) * h
    total = align(filter_offset + filter_bytes, 4096)
    if total > 32 * 1024 * 1024:
        raise ValueError('Scratch budget exceeded')
    return dict(aligned_width=w, aligned_height=h, coloc_bytes=coloc,
                coloc_slot_bytes=per_slot, coloc_slot_units=per_slot // 256,
                filter_offset=filter_offset, filter_bytes=filter_bytes,
                sao_offset=sao, sao_units=sao // 256,
                bsd_offset=bsd, bsd_units=bsd // 256, total_bytes=total)

def first_idr_payload(data):
    """Extract exactly one base-layer IDR from a small Annex-B access unit.

Only NAL-envelope validation: SPS/PPS semantics and slice-header skip length
still require the separate translation gate. No claim of full HEVC parsing.
"""
    if not 6 <= len(data) <= 4*1024*1024:
        raise ValueError('Bounded access unit required')
    starts = []
    i = 0
    while i < len(data) - 2:
        if data[i:i+4] == b'\0\0\0\1':
            starts.append((i, 4)); i += 4
        elif data[i:i+3] == b'\0\0\1':
            starts.append((i, 3)); i += 3
        else:
            i += 1
    if not starts or starts[0][0] != 0:
        raise ValueError('Expected Annex-B start code')
    types, slices = [], []
    for index, (start, size) in enumerate(starts):
        end = starts[index+1][0] if index+1 < len(starts) else len(data)
        nal = data[start+size:end]
        if len(nal) < 3 or nal[0] & 0x80 or not (nal[1] & 7):
            raise ValueError('Invalid or truncated NAL header')
        kind = (nal[0] >> 1) & 63
        layer = ((nal[0] & 1) << 5) | (nal[1] >> 3)
        if layer or (nal[1] & 7) != 1:
            raise ValueError('Only base layer and temporal ID zero reviewed')
        types.append(kind)
        if kind < 32:
            if kind not in (19, 20) or not nal[2] & 0x80:
                raise ValueError('Only a first-slice IDR is reviewed')
            slices.append(b'\0\0\0\1' + nal)
        elif kind not in (32, 33, 34, 35, 39, 40):
            raise ValueError('Unreviewed non-VCL NAL')
    if len(slices) != 1:
        raise ValueError('Exactly one IDR slice required')
    return slices[0], dict(nal_types=types, slice_count=1,
                          payload_bytes=len(slices[0]),
                          payload_sha256=hashlib.sha256(slices[0]).hexdigest())
