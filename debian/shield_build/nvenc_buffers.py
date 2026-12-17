"""Host-only Tegra210 NVENC 5.0 surface and output bounds.

Field definitions: NVIDIA open-gpu-doc 97c510e, nvenc_drv.h,
nvenc_h264_surface_cfg_s and nvenc_pic_stat_s. The reconstruction and
output allocation rules come from L4T R32.7.6. No device mappings or jobs.
"""
from dataclasses import dataclass
import struct


def aligned(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def surface_descriptor(width, height, pitch, chroma_offset, tiled=False):
    return struct.pack('<6H5I', width - 1, height - 1, pitch, pitch, 0, 0,
                       0, 0, chroma_offset // 256, 0, 0x80 if tiled else 0)


@dataclass(frozen=True)
class InputSurface:
    width: int
    height: int
    pitch: int
    padded_height: int
    chroma_offset: int
    allocation_size: int

    def descriptor(self):
        # Frame format, no transforms, linear semi-planar NV12, reserved zero.
        return surface_descriptor(self.width, self.height, self.pitch,
                                  self.chroma_offset)


def linear_input(width, height):
    """Plan an even-sized, <=4096 input; pad all macroblock pixels explicitly."""
    if any(type(value) is not int for value in (width, height)):
        raise ValueError('Dimensions must be integers')
    if not (2 <= width <= 4096 and 2 <= height <= 4096):
        raise ValueError('Dimensions outside the documented surface field range')
    if width % 2 or height % 2:
        raise ValueError('This initial NV12 planner supports even dimensions only')
    pitch = aligned(width, 256)  # conservative host allocation policy
    padded_height = aligned(height, 16)
    chroma = pitch * padded_height
    total = chroma + pitch * (padded_height // 2)
    return InputSurface(width, height, pitch, padded_height, chroma, total)


def address_units(base, offset, length, allocation_size):
    """Validate a 256-byte-unit address and the entire referenced buffer range.

    This defines a conservative 32-bit shifted-address test envelope, not the
    device's proven DMA aperture or a command-method encoding.
    """
    values = (base, offset, length, allocation_size)
    if any(type(value) is not int for value in values):
        raise ValueError('Address values must be integers')
    if base < 0 or offset < 0 or length <= 0 or allocation_size <= 0:
        raise ValueError('Invalid buffer range')
    if offset > allocation_size or length > allocation_size - offset:
        raise ValueError('Buffer reference exceeds allocation')
    address = base + offset
    if address % 256:
        raise ValueError('Address must be 256-byte aligned')
    if address + length > (1 << 40):
        raise ValueError('Range exceeds the conservative shifted-address envelope')
    return address // 256


@dataclass(frozen=True)
class ReconstructionSurface:
    width: int
    height: int
    pitch: int
    luma_bytes: int
    chroma_bytes: int
    chroma_offset: int
    allocation_size: int

    def descriptor(self):
        # One base relocation for the tiled Tegra210 reconstruction surface.
        # Firmware uses the descriptor's relative chroma offset.
        return surface_descriptor(aligned(self.width, 16), aligned(self.height, 16), self.pitch,
                                  self.chroma_offset, tiled=True)


@dataclass(frozen=True)
class H264Outputs:
    reconstruction: ReconstructionSurface
    bitstream_bytes: int
    status_bytes: int
    history_bytes: int
    rate_process_bytes: int
    picture_setup_bytes: int
    reference_motion_bytes: int
    inter_predictor_bytes_per_buffer: int


def h264_outputs(width, height):
    """Derive observed progressive 8-bit 4:2:0 allocation bounds."""
    # Use the shared format and dimension checks. Vendor count is uint16_t.
    padded_height = linear_input(width, height).padded_height
    mb_width = aligned(width, 16) // 16
    mb_height = padded_height // 16
    macroblocks = mb_width * mb_height
    if macroblocks > 0xffff:
        raise ValueError('Macroblock count exceeds the vendor H.264 allocation path')
    pitch = aligned(width, 64)
    luma = pitch * padded_height
    chroma = pitch * aligned(padded_height // 2, 16)
    chroma_offset = aligned(luma, 128 * 1024)
    reconstruction = ReconstructionSurface(
        width, height, pitch, luma, chroma, chroma_offset,
        chroma_offset + aligned(chroma, 128 * 1024))
    # Chroma-format 1 uses the vendor's aligned 394-byte-per-MB bitstream
    # allocation. It keeps a 128-byte status header and
    # accommodates a 16-byte record per macroblock, rounded to 256 bytes.
    predictor_entries = aligned(mb_width, 4) * (mb_height + 1)
    return H264Outputs(
        reconstruction, max(32 * 1024, aligned(394 * macroblocks, 256)),
        128 + aligned(16 * macroblocks, 256),
        aligned(192 * mb_width * (mb_height + 1), 256), 256, 0x1500,
        aligned(64 * mb_width * aligned(mb_height, 2), 256),
        aligned(4 * predictor_entries, 256))


def tegra210_address_units(base, offset, length, allocation_size):
    """Fit the complete mapped allocation into the Tegra SMMU 32-bit aperture."""
    units = address_units(base, offset, length, allocation_size)
    if base % 256 or base + allocation_size > 1 << 32:
        raise ValueError('Allocation exceeds the Tegra210 SMMU aperture or alignment')
    return units


def h264_output_lengths(plan):
    return {
        'reconstruction': plan.reconstruction.allocation_size,
        'bitstream': plan.bitstream_bytes,
        'status': plan.status_bytes,
        'history': plan.history_bytes,
        'rate_process': plan.rate_process_bytes,
        'picture_setup': plan.picture_setup_bytes,
        'reference_motion': plan.reference_motion_bytes,
    }


def validate_h264_output_mappings(width, height, mappings):
    """Check non-aliasing IOVA allocations for the observed initial IDR branch.

    Each mapping is (base, mapped length). Method 0x1cb uses the current
    reconstruction slot's motion allocation.
    """
    plan = h264_outputs(width, height)
    required = h264_output_lengths(plan)
    if mappings.keys() != required.keys():
        raise ValueError('Expected exactly the known H.264 core mappings')
    intervals = []
    for name, minimum in required.items():
        base, size = mappings[name]
        tegra210_address_units(base, 0, minimum, size)
        intervals.append((base, base + size))
    intervals.sort()
    if any(end > next_start for (_, end), (next_start, _) in zip(intervals, intervals[1:])):
        raise ValueError('H.264 core mappings overlap')
    base, size = mappings['reconstruction']
    recon = plan.reconstruction
    tegra210_address_units(base, recon.chroma_offset, recon.chroma_bytes, size)


def h264_idr_dma_bindings(width, height, input_mapping, output_mappings):
    """Resolve the observed static IDR relocations against host-side ranges."""
    validate_h264_output_mappings(width, height, output_mappings)
    plan = h264_outputs(width, height)
    surface = plan.reconstruction
    base, size = input_mapping
    luma = tegra210_address_units(base, 0, surface.allocation_size, size)
    chroma = tegra210_address_units(base, surface.chroma_offset, surface.chroma_bytes, size)
    if any(base < other + length and other < base + size
           for other, length in output_mappings.values()):
        raise ValueError('H.264 input overlaps an output or workspace mapping')
    bindings = {0x1cd: luma, 0x1d0: chroma, 0x1d1: chroma}
    # The output validator has already admitted these complete mapped ranges.
    for method, role in ((0x1c4, 'picture_setup'), (0x1c6, 'status'),
                         (0x1c7, 'bitstream'), (0x1c8, 'history'),
                         (0x1c9, 'rate_process'), (0x1cb, 'reference_motion'),
                         (0x1cc, 'reconstruction')):
        bindings[method] = output_mappings[role][0] // 256
    return bindings


def h264_idr_falcon_words(input_mapping, output_mappings, *, picture_index):
    """Build the offline Falcon method body for the fixed Tegra210 IDR."""
    if type(picture_index) is not int or not 0 < picture_index <= 0xffffffff:
        raise ValueError('Invalid H.264 picture index')
    bindings = h264_idr_dma_bindings(256, 256, input_mapping, output_mappings)
    commands = [(0x1c0, 0x1903), (0x1c1, picture_index), (0x80, 1)]
    commands.extend((method, bindings[method]) for method in
                    (0x1c4, 0x1c6, 0x1c7, 0x1c8, 0x1c9, 0x1cd, 0x1d0, 0x1d1, 0x1cb, 0x1cc))
    commands.append((0xc0, 0x100))
    # Host1x INCR from word 0x10 writes both Falcon method offset and data.
    return tuple(word for method, value in commands for word in (0x10100002, method, value))


@dataclass(frozen=True)
class DmaWindow:
    base: int
    size: int
    access: str


def tegra210_nvenc_syncpoint_prefix(syncpoint_id, selector):
    """Encode the two vendor prefix words, without asserting fence semantics."""
    if type(syncpoint_id) is not int or not 0 <= syncpoint_id < 192:
        raise ValueError('Syncpoint ID is outside the Tegra210 Host1x range')
    if type(selector) is not int or not 0 <= selector <= 0xff:
        raise ValueError('Syncpoint selector must be one byte')
    return 0x100b0001, selector << 8 | syncpoint_id


def h264_idr_host1x_gather(windows, *, syncpoint_id, selector, picture_index):
    """Plan a constrained gather for class 0x21 with proposed DMA permissions.

    Each engine mapping owns one unmapped 4 KiB page on either side. The
    Host1x command buffer is separate. This checks addresses and permissions
    in an allocation plan, not the live IOMMU page tables or completion fence.
    """
    prefix = tegra210_nvenc_syncpoint_prefix(syncpoint_id, selector)
    if syncpoint_id == 0:
        raise ValueError('Syncpoint zero is reserved by Host1x')
    page = 4096
    lengths = h264_output_lengths(h264_outputs(256, 256))
    lengths['input'] = lengths['reconstruction']
    access = {'input': 'r', 'picture_setup': 'r', 'bitstream': 'w', 'status': 'w',
              'history': 'rw', 'rate_process': 'rw', 'reference_motion': 'rw',
              'reconstruction': 'rw'}
    if windows.keys() != lengths.keys():
        raise ValueError('Expected exactly the static IDR DMA windows')
    reserved = []
    for role, window in windows.items():
        if window.access != access[role]:
            raise ValueError(f'Unexpected DMA access for {role}')
        if (window.base % page or window.size != aligned(lengths[role], page)
                or window.base < page or window.base + window.size + page > 1 << 32):
            raise ValueError(f'Invalid mapped or guard range for {role}')
        reserved.append((window.base - page, window.base + window.size + page))
    reserved.sort()
    if any(end > start for (_, end), (start, _) in zip(reserved, reserved[1:])):
        raise ValueError('DMA windows or their guard pages overlap')

    mapped = {role: (window.base, window.size) for role, window in windows.items()}
    source = mapped.pop('input')
    return prefix + h264_idr_falcon_words(source, mapped, picture_index=picture_index)


def validate_h264_setup_ranges(setup, width, height):
    """Check the firmware-declared core ranges for the fixed one-slice IDR profile."""
    plan = h264_outputs(width, height)
    if len(setup) != plan.picture_setup_bytes or struct.unpack_from('<I', setup)[0] != 0xd0b70006:
        raise ValueError('Invalid Tegra210 H.264 setup envelope')
    # The four count fields use count-minus-one encoding.
    if any(setup[392:396]):
        raise ValueError('Initial H.264 submission requires one entry per setup array')
    arrays = struct.unpack_from('<4I', setup, 396)
    if arrays != (0x400, 0x200, 0x300, 0x1400):
        raise ValueError('Invalid H.264 setup array offsets')
    history, capacity, start = struct.unpack_from('<3I', setup, 412)
    if (history, capacity, start) != (plan.history_bytes, plan.bitstream_bytes, 0):
        raise ValueError('Invalid H.264 setup buffer limits')
    if setup[424] & 0x2f != 0x2c:
        raise ValueError('Expected a progressive IDR picture with static slices')
    slice_word, _, _, selectors, features = struct.unpack_from('<5I', setup, arrays[0])
    macroblocks = (aligned(width, 16) // 16) * (aligned(height, 16) // 16)
    if slice_word & 0x7ffff != macroblocks:
        raise ValueError('Single H.264 slice must cover the complete coded picture')
    # The three referenced parameter arrays have exactly one entry each.
    if selectors & 0xfff00000:
        raise ValueError('H.264 slice selects a parameter record outside its array')
    if features & ((1 << 4) | (0xf << 25)):
        raise ValueError('Initial H.264 IDR excludes ROI and nonzero weight-table selectors')


def validate_h264_idr_picture(setup, *, qp):
    """Check the complete 256×256 Baseline constant-QP diagnostic fixture."""
    validate_h264_setup_ranges(setup, 256, 256)
    if type(qp) is not int or not 0 <= qp <= 51:
        raise ValueError('Invalid H.264 quantizer')
    plan = h264_outputs(256, 256)
    reference = plan.reconstruction.descriptor()
    # Input methods already carry their respective luma/chroma addresses.
    input_surface = surface_descriptor(256, 256, 256, 0, tiled=True)
    if setup[4:100] != reference + input_surface + reference:
        raise ValueError('Unexpected H.264 input or reference surface descriptor')
    if struct.unpack_from('<3I', setup, 100) != (0x14011542, 0, 0x40):
        raise ValueError('Expected progressive Baseline 4:2:0 SPS/PPS fields')
    if (setup[424] != 0x3c or any(setup[380:392]) or any(setup[430:448])
            or setup[200:232] != bytes([0xfe] * 16 + [0xff] * 16)):
        raise ValueError('Expected an initial reference IDR with empty reference lists')
    rc = setup[112:200]
    if (rc[0:12] != bytes((0, qp, qp, qp, 0, 0, 0, 51, 51, 51, 6, 3))
            or any(rc[12:24])
            or struct.unpack_from('<8I', rc, 24) != (30, 0, 0, 0, 0, 0, 4095, 0)
            or struct.unpack_from('<8I', rc, 56) != (0, 0, 0, 0, 0x10000, 0x10200, 0, 0)):
        raise ValueError('Unexpected rate-control state for the constant-QP IDR')
    if (struct.unpack_from('<I', setup, 0x400)[0] >> 19) != qp:
        raise ValueError('Slice QP does not match the picture rate-control state')


def h264_bitstream_window(status, *, picture_index, start, capacity, allow_t210_status_2=False,
                          max_slice_field=1):
    """Validate an IDR completion before exposing any bytes to a caller.

    Returns a half-open byte range for a single initial IDR. Hardware completion
    and cache synchronization must already have been established by the caller.
    """
    if (not isinstance(status, (bytes, bytearray, memoryview)) or len(status) < 128 or
            any(type(value) is not int for value in (picture_index, start, capacity)) or
            not (0 < picture_index <= 0xffffffff and 0 <= start < capacity <= 0xffffffff)):
        raise ValueError('Invalid status record or configured bitstream range')
    index, errors, bits = struct.unpack_from('<3I', status)
    picture_type, slices = struct.unpack_from('<2H', status, 16)
    first, last = struct.unpack_from('<2I', status, 32)
    allowed_status = (0, 2) if allow_t210_status_2 else (0,)
    if (index != picture_index or errors not in allowed_status or picture_type != 3 or
            not (type(max_slice_field) is int and 1 <= max_slice_field <= 0xffff) or
            not 1 <= slices <= max_slice_field or
            not bits or first != start or not first <= last < capacity or
            (bits + 7) // 8 > last - first + 1):
        raise ValueError('Invalid H.264 IDR completion or out-of-bounds bitstream')
    return first, last + 1


def pad_nv12(width, height, frame):
    """Copy one tightly packed frame into a fully initialized host allocation.

    Edge replication covers all macroblock and pitch padding. UV pairs stay
    interleaved. This returns ordinary bytes, never a device/DMA allocation.
    """
    surface = linear_input(width, height)
    if not isinstance(frame, (bytes, bytearray)):
        raise ValueError('Frame must be raw bytes')
    if len(frame) != width * height * 3 // 2:
        raise ValueError('Expected exactly one tightly packed NV12 frame')
    result = bytearray(surface.allocation_size)
    for source_start, target_start, rows, padded_rows, sample_bytes in (
        (0, 0, height, surface.padded_height, 1),
        (width * height, surface.chroma_offset,
         height // 2, surface.padded_height // 2, 2),
    ):
        for row in range(padded_rows):
            start = source_start + min(row, rows - 1) * width
            active = frame[start:start + width]
            padded = active + active[-sample_bytes:] * (
                (surface.pitch - width) // sample_bytes)
            target = target_start + row * surface.pitch
            result[target:target + surface.pitch] = padded
    return surface, bytes(result)


def tile_nv12(width, height, frame):
    """Build the two-plane tiled input fixture for the observed Tegra210 layout."""
    tiled = h264_outputs(width, height).reconstruction
    linear, padded = pad_nv12(width, height, frame)
    result = bytearray(tiled.allocation_size)
    for source_start, destination_start, rows, padded_rows in (
        (0, 0, linear.padded_height, linear.padded_height),
        (linear.chroma_offset, tiled.chroma_offset,
         linear.padded_height // 2, tiled.chroma_bytes // tiled.pitch),
    ):
        for row in range(padded_rows):
            src = source_start + min(row, rows - 1) * linear.pitch
            tile_row = destination_start + (row // 16) * tiled.pitch * 16 + (row % 16) * 16
            for x in range(0, tiled.pitch, 16):
                dst = tile_row + x * 16
                result[dst:dst + 16] = padded[src + x:src + x + 16]
    return tiled, bytes(result)
