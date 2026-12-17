"""Host-only MPEG2 intra basis-vector experiment, not a conformance encoder.

Fixed progressive 128x80, 8-bit 4:2:0, frame DCT. Baseline uses linear
qscale=2 and uniform matrix=8; selected variants isolate picture flags and
quantization. Inverse DC stays1024 at every tested precision. No device access.
Syntax cross-check: FFmpeg libavcodec/mpeg12{enc,dec,data}.c.
"""
import math
from functools import lru_cache

WIDTH, HEIGHT, FRAMES = 128, 80, 8
LEVELS = (16, -16, 63, -63)


def zigzag():
    result = []
    for diagonal in range(15):
        rows = range(max(0, diagonal - 7), min(7, diagonal) + 1)
        if diagonal % 2 == 0:
            rows = reversed(rows)
        result.extend(8 * row + diagonal - row for row in rows)
    return tuple(result)


SCAN = zigzag()
ALTERNATE_SCAN = (
     0, 8,16,24, 1, 9, 2,10,17,25,32,40,48,56,57,49,
    41,33,26,18, 3,11, 4,12,19,27,34,42,50,58,35,43,
    51,59,20,28, 5,13, 6,14,21,29,36,44,52,60,37,45,
    53,61,22,30, 7,15,23,31,38,46,54,62,39,47,55,63,
)
MODES = ('baseline', 'nonuniform', 'nonlinear', 'alternate', 'dc-precision', 'intra-vlc')


def settings(mode):
    if mode not in MODES:
        raise ValueError('unsupported experiment mode')
    return dict(matrix=tuple(8+i%8+8*((i//8)%2) if mode == 'nonuniform' else 8
                             for i in range(64)),
                quantizer_code=4 if mode == 'nonlinear' else 1,
                # H.262 nonlinear code4 maps to scale4; linear code1 to scale2.
                quantizer_scale=4 if mode == 'nonlinear' else 2,
                nonlinear=mode == 'nonlinear', alternate=mode == 'alternate',
                dc_precision=3 if mode == 'dc-precision' else 0,
                intra_vlc=mode == 'intra-vlc')


class Bits:
    def __init__(self):
        self.bits = []

    def put(self, size, value):
        if not 0 <= value < 1 << size:
            raise ValueError('bit field out of range')
        self.bits.extend((value >> shift) & 1 for shift in range(size - 1, -1, -1))

    def code(self, code):
        self.bits.extend(int(bit) for bit in code)

    def align(self):
        self.bits.extend([0] * (-len(self.bits) % 8))

    def start(self, code):
        self.align()
        self.put(32, 0x100 | code)

    def data(self):
        self.align()
        return bytes(sum(self.bits[i + j] << (7 - j) for j in range(8))
                     for i in range(0, len(self.bits), 8))


def basis(index, dc_only=False):
    if dc_only:
        return 0, 0
    return 1 + index % 63, LEVELS[(index // 63) % len(LEVELS)]


def coefficients(position, level, mode='baseline'):
    if not (position == 0 and level == 0 or 1 <= position <= 63 and level in LEVELS):
        raise ValueError('unsupported basis vector')
    values = [0] * 64
    values[0] = 1024
    config = settings(mode)
    if position:
        raster = (ALTERNATE_SCAN if config['alternate'] else SCAN)[position]
        # Intra inverse quantization truncates magnitude before restoring sign.
        magnitude = abs(level) * config['quantizer_scale'] * config['matrix'][raster] // 16
        values[raster] = -magnitude if level < 0 else magnitude
    # MPEG2 mismatch control: coefficient sum must be odd.
    if sum(values) % 2 == 0:
        values[63] ^= 1
    return tuple(values)


@lru_cache(maxsize=253 * len(MODES))
def ideal_block(position, level, mode='baseline'):
    """Double-precision mathematical IDCT; diagnostic, not Annex A certification."""
    nonzero = [(i // 8, i % 8, value) for i, value in
               enumerate(coefficients(position, level, mode)) if value]
    return tuple(sum((1 / math.sqrt(2) if u == 0 else 1) *
                     (1 / math.sqrt(2) if v == 0 else 1) * value *
                     math.cos((2 * x + 1) * u * math.pi / 16) *
                     math.cos((2 * y + 1) * v * math.pi / 16)
                     for v, u, value in nonzero) / 4
                 for y in range(8) for x in range(8))


def stream(dc_only=False, mode='baseline'):
    config = settings(mode)
    b = Bits()
    b.start(0xb3)
    for size, value in ((12, WIDTH), (12, HEIGHT), (4, 1), (4, 3),
                        (18, 4000), (1, 1), (10, 112), (1, 0), (1, 1)):
        b.put(size, value)
    # Sequence matrix serialization always uses standard zigzag, even when
    # picture alternate_scan changes the coefficient scan order.
    for raster in SCAN:
        b.put(8, config['matrix'][raster])
    b.put(1, 0)
    b.start(0xb5)
    for size, value in ((4, 1), (8, 0x48), (1, 1), (2, 1), (2, 0),
                        (2, 0), (12, 0), (1, 1), (8, 0), (1, 1), (2, 0), (5, 0)):
        b.put(size, value)
    index = 0
    for frame in range(FRAMES):
        b.start(0)
        for size, value in ((10, frame), (3, 1), (16, 0xffff), (1, 0)):
            b.put(size, value)
        b.start(0xb5)
        for size, value in ((4, 8), (16, 0xffff), (2, config['dc_precision']), (2, 3),
                            (1, 0), (1, 1), (1, 0), (1, config['nonlinear']),
                            (1, config['intra_vlc']), (1, config['alternate']),
                            (1, 0), (1, 1), (1, 1), (1, 0)):
            b.put(size, value)
        for row in range(HEIGHT // 16):
            b.start(row + 1)
            b.put(5, config['quantizer_code'])
            b.put(1, 0)
            for _ in range(WIDTH // 16):
                b.code('11')  # address increment1; I macroblock type intra
                for block in range(6):
                    b.code('100' if block < 4 else '00')  # DC difference0
                    position, level = basis(index, dc_only)
                    if position:
                        b.code('000001')
                        b.put(6, position - 1)
                        b.put(12, level & 0xfff)
                    b.code('0110' if config['intra_vlc'] else '10')
                    index += 1
    b.start(0xb7)
    return b.data()


def ideal_nv12(dc_only=False, mode='baseline'):
    """Rounded IDCT samples in NV12 order, independent of decoded pixels."""
    output = bytearray()
    index = 0
    for _ in range(FRAMES):
        planes = [bytearray(WIDTH * HEIGHT), bytearray(WIDTH * HEIGHT // 4),
                  bytearray(WIDTH * HEIGHT // 4)]
        for my in range(HEIGHT // 16):
            for mx in range(WIDTH // 16):
                for block in range(6):
                    plane = 0 if block < 4 else block - 3
                    pitch = WIDTH if plane == 0 else WIDTH // 2
                    x = mx * (16 if plane == 0 else 8) + (block % 2) * 8 * (plane == 0)
                    y = my * (16 if plane == 0 else 8) + (block // 2) * 8 * (plane == 0)
                    samples = ideal_block(*basis(index, dc_only), mode)
                    for dy in range(8):
                        for dx in range(8):
                            value = math.floor(samples[dy * 8 + dx] + 0.5)
                            if not 0 <= value <= 255:
                                raise ValueError('fixture unexpectedly clips')
                            planes[plane][(y + dy) * pitch + x + dx] = value
                    index += 1
        output.extend(planes[0])
        output.extend(value for pair in zip(planes[1], planes[2]) for value in pair)
    return bytes(output)
