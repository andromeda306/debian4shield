#!/usr/bin/env python3
"""Prepare the consolidated NVENC session fixtures: inputs, picture setups, frame plan.

Every picture setup comes from the pinned R32.7.6 vendor feed stage replayed in
emulated RAM. Unlike the strict IDR replay, this maps the whole code segment so
the P-picture helpers run. Each feed must still finish at the stage end without
calling any imported function or writing outside the setup and the emulated stack.
Session values select the picture kind, QP, references, frame_num and POC.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn import UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE
from unicorn.arm64_const import (
    UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X1, UC_ARM64_REG_X2,
    UC_ARM64_REG_X22, UC_ARM64_REG_X25, UC_ARM64_REG_X26, UC_ARM64_REG_X27, UC_ARM64_REG_X28,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shield_build.nvenc_buffers import tile_nv12, validate_h264_idr_picture  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    'nvenc_replay', Path(__file__).resolve().parent / 'replay-nvenc-init-tables.py')
replay = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(replay)

WIDTH = HEIGHT = 256
SETUP_STRIDE = 8192
INPUT_BYTES = 262144
SETUP_SLOTS = 8
PLT = (0x3740, 0x3D10)
TEXT_BYTES, DATA_FILE, DATA_ADDRESS, DATA_BYTES = 0x7B2C4, 0x7BCB0, 0x8BCB0, 0x5258
MAX_SLICE_OFFSET = 368
SINGLE_SLICE_LIMIT = 100864  # The whole bitstream allocation.
IDR, P = 3, 0

# Kernel frame plan: kind, setup, input, picture index, current slot, reference
# slot, ME predictor ping-pong index. Keep in step with debian/nvenc-idr-submit.c.
FRAMES = (
    (IDR, 0, 0, 1, 0, -1, 0),
    (IDR, 1, 0, 1, 0, -1, 0),
    (IDR, 2, 1, 1, 0, -1, 0),
    (IDR, 0, 1, 1, 0, -1, 0),
    (IDR, 3, 1, 1, 0, -1, 0),
    (IDR, 0, 2, 1, 0, -1, 0),
    (P, 4, 3, 2, 1, 0, 0),
    (P, 5, 4, 3, 1, 0, 1),
)


def feed(library, setup, session, *, qp, kind, retain=True, patches=()):
    """Run feed stage 0x2D4AC..0x2E41C for one picture; return the setup bytes."""
    start, end = 0x2D4AC, 0x2E41C
    parameter, picture, settings = 0x120000, 0x121000, 0x123000
    stack_base, stack = 0x200000, 0x20C000
    luma, chroma = picture + 0x200, picture + 0x240
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0, 0x7C000, UC_PROT_READ | UC_PROT_EXEC)
    arm.mem_write(0, library[:TEXT_BYTES])
    arm.mem_map(0x8B000, 0x6000, UC_PROT_READ)
    arm.mem_write(DATA_ADDRESS, library[DATA_FILE:DATA_FILE + DATA_BYTES])
    arm.mem_map(replay.SETUP, 0x2000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_map(replay.SESSION, 0x4000, UC_PROT_READ)
    arm.mem_map(parameter, 0x2000, UC_PROT_READ)
    arm.mem_map(settings, 0x1000, UC_PROT_READ)
    arm.mem_map(stack_base, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_write(0x8BF80, struct.pack('<Q', picture + 128))
    arm.mem_write(picture + 128, struct.pack('<I', 6))  # Tegra210.
    arm.mem_write(replay.SETUP, setup)
    arm.mem_write(replay.SESSION, session)
    arm.mem_write(parameter + 2489, b'\x01\x01')  # Static slices, one slice.
    arm.mem_write(settings + 3698, b'\x01' if retain else b'\x00')
    arm.mem_write(picture, struct.pack('<I', kind + 1))  # Vendor kind = type + 1.
    arm.mem_write(luma + 16, struct.pack('<2I', 2, 256))
    arm.mem_write(chroma + 8, struct.pack('<I8xI', 16, 256))
    values = [(312, struct.pack('<3I', qp, qp, qp)),
              (296, struct.pack('<I', replay.RATE_MODE_SELECTOR)),
              (336, struct.pack('<3I', 51, 51, 51)), (368, struct.pack('<I', 30)),
              (10664, struct.pack('<2I', 256, 1))]
    values += [(offset, b'\xff' * 4) for offset in (*range(14580, 14636, 8),
                                                    *range(14716, 14772, 8))]
    for offset, data in (*values, *patches):
        arm.mem_write(replay.SESSION + offset, data)
    arm.mem_write(stack + 104, struct.pack('<4Q', parameter, settings, 0, luma))
    for register, value in ((UC_ARM64_REG_SP, stack), (UC_ARM64_REG_X1, luma),
                            (UC_ARM64_REG_X2, chroma), (UC_ARM64_REG_X22, picture),
                            (UC_ARM64_REG_X25, replay.SESSION),
                            (UC_ARM64_REG_X26, replay.SETUP + 0x400),
                            (UC_ARM64_REG_X27, replay.SETUP + 0x200),
                            (UC_ARM64_REG_X28, replay.SETUP)):
        arm.reg_write(register, value)
    faults = []

    def imported(emu, address, _size, _data):
        faults.append(f'Imported call at {address:#x} from {emu.reg_read(UC_ARM64_REG_LR):#x}')
        emu.emu_stop()

    def write(emu, _access, address, size, _value, _data):
        if not (replay.SETUP <= address and address + size <= replay.SETUP + len(setup)
                or stack_base <= address and address + size <= stack_base + 0x10000):
            faults.append(f'Write outside setup and stack at {address:#x}')
            emu.emu_stop()

    arm.hook_add(UC_HOOK_CODE, imported, begin=PLT[0], end=PLT[1] - 1)
    arm.hook_add(UC_HOOK_MEM_WRITE, write)
    arm.emu_start(start, end, timeout=2_000_000, count=200_000)
    if faults or arm.reg_read(UC_ARM64_REG_PC) != end:
        raise RuntimeError(f'Feed stage did not finish cleanly: {faults}')
    return bytes(arm.mem_read(replay.SETUP, len(setup)))


def p_patches(*, frame_num, poc, ref_poc=0):
    """Session state for one P picture predicting from DPB slot 0."""
    current = 0x3C00  # Spare session bytes hold the current-picture record.
    return ((12372, struct.pack('<i', 0)),               # l0[0]: slot 0, frame.
            (12672 + 4, struct.pack('<I', 1)),           # DPB slot 0 in use.
            (12672 + 32, struct.pack('<i', ref_poc)),    # Its frame POC.
            (14856, struct.pack('<Q', replay.SESSION + current)),
            (current + 40, struct.pack('<i', poc)),      # Current POC.
            (current + 68, struct.pack('<i', 1)),        # Current slot 1.
            (10888, struct.pack('<I', frame_num)),
            (10904, struct.pack('<I', poc)))


def check_p_setup(p_setup, idr_setup, *, frame_num, poc, temporal, reference):
    allowed = {200, 216, 380, 382, 424} | set(range(232, 360))
    changed = {offset for offset in range(len(p_setup)) if p_setup[offset] != idr_setup[offset]}
    if not changed <= allowed:
        raise RuntimeError(f'P setup changed unexpected bytes: {sorted(changed - allowed)}')
    if (p_setup[200] != 0 or p_setup[216] != temporal
            or struct.unpack_from('<2H', p_setup, 380) != (frame_num, poc)
            or p_setup[424] != (0x30 if reference else 0x20)):
        raise RuntimeError('Unexpected P reference list, distance, frame_num, POC or flags')


def picture(kind, shift=(0, 0)):
    """Deterministic 256x256 NV12 test content."""
    dx, dy = shift
    if kind == 'detail':
        state, noise = 0x1234567, []
        for _ in range(WIDTH * HEIGHT):
            state = (state * 1103515245 + 12345) & 0x7FFFFFFF
            noise.append(state >> 27)
        luma = bytes(
            min(235, 16 + (180 if ((x >> 3) + (y >> 3)) & 1 else 40)
                + ((x + 2 * y) % 24) + noise[y * WIDTH + x])
            for y in range(HEIGHT) for x in range(WIDTH))
        chroma = bytes(value for y in range(HEIGHT // 2) for x in range(WIDTH // 2)
                       for value in (96 + (x * 5) % 64, 160 - (y * 3) % 64))
        return luma + chroma

    def scene(x, y):
        x, y = x - dx, y - dy
        ring = ((x - 128) ** 2 + (y - 120) ** 2) // 256
        box = 60 if 40 <= x % 160 < 100 and 50 <= y % 170 < 110 else 0
        return min(235, 30 + (ring * 7) % 120 + box + ((x // 4 + y // 8) % 16))
    luma = bytes(scene(x, y) for y in range(HEIGHT) for x in range(WIDTH))
    chroma = bytes(value for y in range(HEIGHT // 2) for x in range(WIDTH // 2)
                   for value in (128 + ((2 * x - dx) // 4) % 40 - 20,
                                 128 + ((2 * y - dy) // 4) % 40 - 20))
    return luma + chroma


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('vendor_library', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--first-input', type=Path,
                        default=ROOT / 'build/nvenc-research/first-frame-test/input-tight.nv12')
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / 'build'):
        parser.error('Output must stay under build/')
    library = args.vendor_library.read_bytes()
    if hashlib.sha256(library).hexdigest() != replay.LIBRARY_SHA256:
        parser.error('Unexpected vendor library')

    setup, session = replay.replay(library)
    idr28 = feed(library, setup, session, qp=28, kind=IDR)
    if idr28 != replay.replay_feed_tables(library, setup, session, qp=28):
        raise RuntimeError('Whole-segment feed differs from the strict IDR replay')
    single = bytearray(idr28)
    struct.pack_into('<I', single, MAX_SLICE_OFFSET, SINGLE_SLICE_LIMIT)
    setups = [idr28, bytes(single)]
    for qp in (20, 36):
        variant = feed(library, setup, session, qp=qp, kind=IDR)
        validate_h264_idr_picture(variant, qp=qp)
        setups.append(variant)
    for frame_num, poc, temporal, reference in ((1, 2, 1, False), (1, 4, 2, False)):
        p_setup = feed(library, setup, session, qp=28, kind=P, retain=reference,
                       patches=p_patches(frame_num=frame_num, poc=poc))
        check_p_setup(p_setup, idr28, frame_num=frame_num, poc=poc,
                      temporal=temporal, reference=reference)
        setups.append(p_setup)

    tight = [args.first_input.read_bytes(), picture('detail'), picture('scene'),
             picture('scene', (4, 2)), picture('scene', (8, 4))]
    if len(tight[0]) != WIDTH * HEIGHT * 3 // 2:
        parser.error('First input must be one 256x256 NV12 frame')
    tiled = [tile_nv12(WIDTH, HEIGHT, frame)[1] for frame in tight]
    first_tiled = args.first_input.with_name('input-tiled.nv12')
    if first_tiled.exists() and first_tiled.read_bytes() != tiled[0]:
        raise RuntimeError('Tiling no longer reproduces the hardware-tested input')
    if any(len(item) != INPUT_BYTES for item in tiled) or len(setups) > SETUP_SLOTS:
        raise RuntimeError('Unexpected fixture sizes')
    for kind, setup_index, input_index, *_ in FRAMES:
        if setup_index >= len(setups) or input_index >= len(tiled):
            raise RuntimeError('Frame plan references a missing fixture')
        if (setups[setup_index][424] >> 2 & 3) != kind:
            raise RuntimeError('Frame plan kind differs from its setup')

    output.mkdir(parents=True, exist_ok=False)
    files = {
        'nvenc-session-setups.bin': b''.join(item.ljust(SETUP_STRIDE, b'\0') for item in setups)
                                    .ljust(SETUP_SLOTS * SETUP_STRIDE, b'\0'),
        'nvenc-session-inputs.bin': b''.join(tiled),
    }
    files.update({f'input-{index}.nv12': frame for index, frame in enumerate(tight)})
    for name, data in files.items():
        (output / name).write_bytes(data)
    receipt = dict(
        scope='Vendor-replayed picture setups and synthetic inputs for one RAM-only session',
        vendor_sha256=replay.LIBRARY_SHA256,
        frames=[dict(zip(('type', 'setup', 'input', 'picture_index', 'slot', 'reference_slot',
                          'mepred'), frame)) for frame in FRAMES],
        setups=[dict(sha256=hashlib.sha256(item).hexdigest(),
                     max_slice_size=struct.unpack_from('<I', item, MAX_SLICE_OFFSET)[0],
                     flags=item[424], frame_num_poc=struct.unpack_from('<2H', item, 380))
                for item in setups],
        files={name: dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
               for name, data in files.items()},
        hardware_tested=False)
    (output / 'SESSION.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt['setups'], indent=2))


if __name__ == '__main__':
    main()
