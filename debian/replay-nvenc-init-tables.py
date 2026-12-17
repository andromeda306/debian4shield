#!/usr/bin/env python3
"""Replay the pinned Tegra210 vendor H.264 table initializer in emulated RAM."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn import UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE
from unicorn.arm64_const import (
    UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1,
    UC_ARM64_REG_X2, UC_ARM64_REG_X3,
    UC_ARM64_REG_X4, UC_ARM64_REG_X5, UC_ARM64_REG_X6,
    UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X22, UC_ARM64_REG_X23,
    UC_ARM64_REG_X24, UC_ARM64_REG_X25, UC_ARM64_REG_X26, UC_ARM64_REG_X27, UC_ARM64_REG_X28,
)

from shield_build.nvenc_buffers import (
    DmaWindow, aligned, h264_idr_dma_bindings, h264_idr_host1x_gather, h264_outputs,
    tegra210_nvenc_syncpoint_prefix, validate_h264_idr_picture,
)

ROOT = Path(__file__).resolve().parents[1]
LIBRARY_SHA256 = 'db8f49f52d74032207cc3c9f456da88408def79de8631d29ca93cdb18b339980'
START, STOP = 0x310F8, 0x317F0
ME_BRANCH_START, ME_BRANCH_END = 0x31B9C, 0x31C18
SETUP, SESSION = 0x100000, 0x110000
RATE_MODE_SELECTOR, IDR_CONTROL = 1, 0x00001903
TABLES = {'motion_estimation': (0x200, 192), 'mode_decision': (0x300, 128),
          'slice': (0x400, 128), 'quantization': (0x1400, 192)}


def replay(library):
    # Text uses matching VAs/file offsets. The second pinned LOAD segment
    # (VA 0x8bcb0, file 0x7bcb0) holds two required relative relocations.
    if hashlib.sha256(library).hexdigest() != LIBRARY_SHA256:
        raise ValueError('Unexpected R32.7.6 libnvtvmr.so SHA256')
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x31000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
    arm.mem_write(START, library[START:STOP])
    arm.mem_write(ME_BRANCH_START, library[ME_BRANCH_START:ME_BRANCH_END])
    arm.mem_write(0x31D74, library[0x31D74:0x31DB8])
    arm.mem_map(0x8B000, 0x1000, UC_PROT_READ)
    arm.mem_map(0x90000, 0x1000, UC_PROT_READ)
    for slot, source, size in ((0x8BF48, 0x90C08, 320), (0x8BF78, 0x90E08, 196)):
        arm.mem_write(slot, struct.pack('<Q', source))
        arm.mem_write(source, library[source - 0x10000:source - 0x10000 + size])
    arm.mem_map(SETUP, 0x2000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_map(SESSION, 0x4000, UC_PROT_READ | UC_PROT_WRITE)
    slots = 0x120000
    arm.mem_map(slots, 0x1000, UC_PROT_READ)
    arm.mem_write(0x8BF80, struct.pack('<Q', slots + 8))
    arm.mem_write(slots, struct.pack('<QI', SETUP, 6))
    arm.mem_write(slots + 0x108, struct.pack('<4Q', SETUP + 0x200, SETUP + 0x400,
                                             SETUP + 0x300, SETUP + 0x1400))
    arm.mem_write(SESSION + 9816, struct.pack('<Q', slots + 0x200))
    arm.mem_write(slots + 0x210, struct.pack('<2Q', slots + 0x300, slots + 0x400))
    arm.mem_write(slots + 0x310, struct.pack('<Q', slots + 0x500))
    arm.mem_write(slots + 0x410, struct.pack('<Q', slots + 0x600))
    arm.mem_write(slots + 0x514, struct.pack('<H', 256))
    arm.mem_write(slots + 0x614, struct.pack('<H6xI', 256, 131072))
    arm.mem_write(SESSION + 8, struct.pack('<2H', 256, 256))
    arm.mem_write(SESSION + 110, struct.pack('<3H', 16, 16, 256))
    arm.mem_write(SESSION + 168, bytes((21, 66)))  # Level 2.1, Baseline.
    arm.mem_write(SESSION + 10780, struct.pack('<I', 1))  # Chroma format 4:2:0.
    arm.mem_write(SESSION + 10788, struct.pack('<I', 4))  # 8-bit POC LSB.
    arm.mem_write(SESSION + 16260, struct.pack('<I', h264_outputs(256, 256).bitstream_bytes))
    for register, value in ((UC_ARM64_REG_X19, 0),
                            (UC_ARM64_REG_X20, slots),
                            (UC_ARM64_REG_X21, 0x8B000),
                            (UC_ARM64_REG_X23, slots),
                            (UC_ARM64_REG_X24, SESSION),
                            (UC_ARM64_REG_X27, slots + 0x100),
                            (UC_ARM64_REG_X28, SETUP + 0x1400)):
        arm.reg_write(register, value)
    faults = []

    def check_code(emu, address, _size, _data):
        if not (START <= address < STOP or ME_BRANCH_START <= address < ME_BRANCH_END
                or 0x31D74 <= address < 0x31DB8):
            faults.append(f'Unexpected instruction at {address:#x}')
            emu.emu_stop()

    def check_write(emu, _access, address, size, _value, _data):
        if not (SETUP <= address and address + size <= SETUP + 0x1500
                or SESSION <= address and address + size <= SESSION + 0x4000):
            faults.append(f'Write outside emulated buffers at {address:#x}')
            emu.emu_stop()

    arm.hook_add(UC_HOOK_CODE, check_code)
    arm.hook_add(UC_HOOK_MEM_WRITE, check_write)
    try:
        arm.emu_start(START, STOP, timeout=1_000_000, count=1000)
    except UcError as error:
        raise RuntimeError(f'Creation replay failed at {arm.reg_read(UC_ARM64_REG_PC):#x}') from error
    if faults or arm.reg_read(UC_ARM64_REG_PC) != STOP:
        raise RuntimeError(f'Initializer did not finish: {faults}')
    return bytes(arm.mem_read(SETUP, 0x1500)), bytes(arm.mem_read(SESSION, 0x4000))


def replay_feed_tables(library, setup, session, qp):
    """Replay picture setup and frame table writes for a synthetic static IDR."""
    start, end = 0x2D4AC, 0x2E41C
    parameter, picture, stack = 0x120000, 0x121000, 0x122000
    settings, luma, chroma = 0x123000, picture + 0x200, picture + 0x240
    ranges = ((start, end), (0x2EAF8, 0x2EC10), (0x2ECA4, 0x2ECC8),
              (0x2EF0C, 0x2EF18), (0x2FA8C, 0x2FA9C), (0x34E88, 0x34F6C))
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x2D000, 0x3000, UC_PROT_READ | UC_PROT_EXEC)
    arm.mem_map(0x34000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
    for first, last in ranges:
        arm.mem_write(first, library[first:last])
    arm.mem_map(0x8B000, 0x1000, UC_PROT_READ)
    arm.mem_map(SETUP, 0x2000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_map(SESSION, 0x4000, UC_PROT_READ)
    arm.mem_map(parameter, 0x2000, UC_PROT_READ)
    arm.mem_map(stack, 0x1000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_map(settings, 0x1000, UC_PROT_READ)
    arm.mem_write(0x8BF80, struct.pack('<Q', picture + 128))
    arm.mem_write(picture + 128, struct.pack('<I', 6))
    arm.mem_write(SETUP, setup)
    arm.mem_write(SESSION, session)
    arm.mem_write(parameter + 2489, b'\x01\x01')  # Static slices, one slice.
    arm.mem_write(settings + 3698, b'\x01')  # Retain the IDR reconstruction.
    arm.mem_write(picture, struct.pack('<I', 4))  # Vendor IDR.
    arm.mem_write(luma + 16, struct.pack('<2I', 2, 256))
    arm.mem_write(chroma + 8, struct.pack('<I8xI', 16, 256))
    arm.mem_write(SESSION + 312, struct.pack('<3I', qp, qp, qp))
    arm.mem_write(SESSION + 296, struct.pack('<I', RATE_MODE_SELECTOR))
    arm.mem_write(SESSION + 336, struct.pack('<3I', 51, 51, 51))
    arm.mem_write(SESSION + 368, struct.pack('<I', 30))
    arm.mem_write(SESSION + 10664, struct.pack('<2I', 256, 1))
    for offset in (*range(14580, 14636, 8), *range(14716, 14772, 8)):
        arm.mem_write(SESSION + offset, b'\xff' * 4)  # Empty reference lists.
    arm.mem_write(stack + 104, struct.pack('<4Q', parameter, settings, 0, luma))
    for register, value in ((UC_ARM64_REG_SP, stack),
                            (UC_ARM64_REG_X1, luma),
                            (UC_ARM64_REG_X2, chroma),
                            (UC_ARM64_REG_X22, picture),
                            (UC_ARM64_REG_X25, SESSION),
                            (UC_ARM64_REG_X26, SETUP + 0x400),
                            (UC_ARM64_REG_X27, SETUP + 0x200),
                            (UC_ARM64_REG_X28, SETUP)):
        arm.reg_write(register, value)
    faults = []

    def check_instruction(emu, address, size, _data):
        instruction, = struct.unpack('<I', emu.mem_read(address, size))
        if (not any(first <= address < last for first, last in ranges)
                or instruction & 0xFC000000 == 0x94000000 and address != 0x2D948):
            faults.append(f'Unexpected instruction or call at {address:#x}')
            emu.emu_stop()

    def check_write(emu, _access, address, size, _value, _data):
        if not (SETUP <= address and address + size <= SETUP + 512
                or stack <= address and address + size <= stack + 0x1000
                or any(SETUP + offset <= address and address + size <= SETUP + offset + length
                       for offset, length in TABLES.values())):
            faults.append(f'Unexpected table-stage write at {address:#x}')
            emu.emu_stop()

    arm.hook_add(UC_HOOK_CODE, check_instruction)
    arm.hook_add(UC_HOOK_MEM_WRITE, check_write)
    try:
        arm.emu_start(start, end, timeout=1_000_000, count=1000)
    except UcError as error:
        raise RuntimeError(f'Feed replay failed at {arm.reg_read(UC_ARM64_REG_PC):#x}') from error
    if faults or arm.reg_read(UC_ARM64_REG_PC) != end:
        raise RuntimeError(f'Feed table stage did not finish: {faults}')
    result = bytes(arm.mem_read(SETUP, len(setup)))
    validate_h264_idr_picture(result, qp=qp)
    if (struct.unpack_from('<I', result, 0x400)[0] != (256 | (qp << 19))
            or struct.unpack_from('<H', result, 0x200 + 144)[0] & 0x1ff != 110):
        raise RuntimeError('Unexpected slice QP or Tegra210 ME field')
    return result


def replay_motion_relocations(library):
    selector, alternate = 0x2E6EC, 0x2F534
    end = 0x2E75C
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x2E000, 0x2000, UC_PROT_READ | UC_PROT_EXEC)
    arm.mem_write(selector, library[selector:0x2E704])
    arm.mem_write(0x2E890, library[0x2E890:0x2E8F4])
    arm.mem_write(alternate, library[alternate:0x2F594])
    arm.mem_map(SESSION, 0x4000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_map(SETUP, 0x1000, UC_PROT_READ)
    # Frame kind 2 takes the ordinary motion-buffer branch. The split-scale
    # control at session +128 and ping-pong index at +9788 start at zero.
    arm.mem_write(SETUP, struct.pack('<I', 2))
    arm.mem_write(SESSION + 10704, struct.pack('<2I', 10, 11))
    # IDR's reconstruction slot and its separate motion allocation handle.
    arm.mem_write(SESSION + 14856, struct.pack('<Q', SETUP + 0x100))
    arm.mem_write(SESSION + 10456, struct.pack('<I', 12))
    methods = []

    def record_call(emu, address, _size, _data):
        if address in (0x2F554, 0x2F580, 0x2E8F0):
            method, handle, offset, shift, kind = (emu.reg_read(register) for register in
                (UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4,
                 UC_ARM64_REG_X5, UC_ARM64_REG_X6))
            methods.append(dict(word_method=method, handle=handle, offset=offset,
                                shift=shift, relocation_type=kind))
            emu.reg_write(UC_ARM64_REG_X0, 0)  # Unused stream cursor.
            emu.reg_write(UC_ARM64_REG_PC, address + 4)
        elif not (selector <= address < 0x2E704 or alternate <= address < 0x2F594
                  or 0x2E890 <= address < 0x2E8F4):
            raise RuntimeError(f'Unexpected relocation instruction at {address:#x}')

    arm.hook_add(UC_HOOK_CODE, record_call)
    frames = []
    for index in (0, 1):
        arm.reg_write(UC_ARM64_REG_X22, SETUP)
        arm.reg_write(UC_ARM64_REG_X23, 0)
        arm.reg_write(UC_ARM64_REG_X25, SESSION)
        arm.emu_start(selector, end, timeout=1_000_000, count=100)
        next_index, = struct.unpack('<I', arm.mem_read(SESSION + 9788, 4))
        expected = [dict(word_method=method, handle=handle, offset=0, shift=8,
                         relocation_type=0)
                    for method, handle in zip((0x1CE, 0x1CF), (10 + index, 11 - index))]
        if arm.reg_read(UC_ARM64_REG_PC) != end or methods != expected or next_index != 1 - index:
            raise RuntimeError('Unexpected ordering or encoding of motion relocations')
        frames.append(dict(index=index, next_index=next_index, relocations=methods.copy()))
        methods.clear()
    # Feed writes (kind - 1) to the firmware picture type field. Kind 4
    # therefore reaches the firmware IDR type of 3 and bypasses the pair.
    arm.mem_write(SETUP, struct.pack('<I', 4))
    idr_end = 0x2E8F4
    arm.emu_start(selector, idr_end, timeout=1_000_000, count=100)
    expected_idr = [dict(word_method=0x1CB, handle=12, offset=0, shift=8, relocation_type=0)]
    if (arm.reg_read(UC_ARM64_REG_PC) != idr_end or methods != expected_idr
            or arm.mem_read(SESSION + 9788, 4) != bytes(4)):
        raise RuntimeError('Unexpected motion relocation for the initial IDR')
    return dict(inter=frames, initial_idr=methods)


def replay_reference_motion_allocations(library):
    # Stop before the zeroing logic. At the allocation call, record only
    # alignment, byte count, and how the returned handle is stored.
    start, call, end = 0x30DB0, 0x30E14, 0x30E1C
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x30000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
    arm.mem_write(start, library[start:end])
    arm.mem_map(SESSION, 0x4000, UC_PROT_READ | UC_PROT_WRITE)
    allocations = []

    def record_allocation(emu, address, _size, _data):
        if address == call:
            allocations.append((emu.reg_read(UC_ARM64_REG_X1), emu.reg_read(UC_ARM64_REG_X2)))
            emu.reg_write(UC_ARM64_REG_X0, 12)
            emu.reg_write(UC_ARM64_REG_PC, address + 4)
        elif not start <= address < end:
            raise RuntimeError(f'Unexpected allocation instruction at {address:#x}')

    arm.hook_add(UC_HOOK_CODE, record_allocation)
    results = []
    for width, height in ((256, 256), (130, 74)):
        arm.mem_write(SESSION + 110, struct.pack('<2H', (width + 15) // 16, (height + 15) // 16))
        arm.reg_write(UC_ARM64_REG_X24, SESSION)
        arm.emu_start(start, end, timeout=1_000_000, count=100)
        expected = h264_outputs(width, height).reference_motion_bytes
        if (arm.reg_read(UC_ARM64_REG_PC) != end or allocations != [(256, expected)]
                or arm.mem_read(SESSION + 10456, 4) != struct.pack('<I', 12)):
            raise RuntimeError('Vendor reference-motion allocation differs from the host plan')
        results.append(dict(width=width, height=height, bytes=expected, alignment=256))
        allocations.clear()
    return results


def replay_bitstream_capacity(library):
    start, end = 0x310A4, 0x310C4
    ranges = ((start, end), (0x31B78, 0x31B9C))
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x31000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
    for first, last in ranges:
        arm.mem_write(first, library[first:last])

    def check_instruction(_emu, address, _size, _data):
        if not any(first <= address < last for first, last in ranges):
            raise RuntimeError(f'Unexpected bitstream allocation instruction at {address:#x}')

    arm.hook_add(UC_HOOK_CODE, check_instruction)
    results = []
    for width, height in ((256, 256), (130, 74), (192, 112)):
        macroblocks = ((width + 15) // 16) * ((height + 15) // 16)
        arm.reg_write(UC_ARM64_REG_X0, macroblocks)
        arm.reg_write(UC_ARM64_REG_X2, 1)  # 4:2:0.
        arm.emu_start(start, end, timeout=1_000_000, count=32)
        capacity = arm.reg_read(UC_ARM64_REG_X28)
        if (arm.reg_read(UC_ARM64_REG_PC) != end
                or capacity != h264_outputs(width, height).bitstream_bytes):
            raise RuntimeError('Vendor 4:2:0 bitstream capacity differs from the host plan')
        results.append(dict(width=width, height=height, bytes=capacity))
    return results


def replay_idr_syncpoint_prefix(library):
    """Run the Tegra210 syncpoint word setup and the gather prefix stores."""
    ranges = ((0x2CF00, 0x2CF20), (0x2D0A0, 0x2D0AC), (0x2E498, 0x2E4C0))
    stack = 0x120000
    context, words, chip = SETUP, SETUP + 0x100, SETUP + 0x200
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x2C000, 0x3000, UC_PROT_READ | UC_PROT_EXEC)
    for first, last in ranges:
        arm.mem_write(first, library[first:last])
    arm.mem_map(0x8B000, 0x1000, UC_PROT_READ)
    for address in (SETUP, SESSION, stack):
        arm.mem_map(address, 0x1000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_write(0x8BF80, struct.pack('<Q', chip))
    arm.mem_write(chip, struct.pack('<I', 6))  # Tegra210 branch
    for reg, value in ((UC_ARM64_REG_SP, stack), (UC_ARM64_REG_X25, SESSION)):
        arm.reg_write(reg, value)

    records = []
    for syncpoint, selector in ((1, 0), (17, 1), (191, 0xff)):
        arm.mem_write(SESSION + 121, bytes([selector]))
        arm.reg_write(UC_ARM64_REG_X19, syncpoint)
        arm.emu_start(0x2CF00, 0x2CF20, timeout=1_000_000, count=20)
        if arm.reg_read(UC_ARM64_REG_PC) != 0x2CF20:
            raise RuntimeError('Vendor syncpoint selection did not finish')
        arm.reg_write(UC_ARM64_REG_X0, context)
        arm.reg_write(UC_ARM64_REG_X4, words)
        arm.emu_start(0x2E498, 0x2E4C0, timeout=1_000_000, count=20)
        prefix = struct.unpack('<2I', arm.mem_read(words, 8))
        next_word, = struct.unpack('<Q', arm.mem_read(context + 88, 8))
        if (arm.reg_read(UC_ARM64_REG_PC) != 0x2E4C0 or next_word != words + 8
                or prefix != tegra210_nvenc_syncpoint_prefix(syncpoint, selector)):
            raise RuntimeError('Tegra210 syncpoint prefix differs from vendor stores')
        records.append(dict(syncpoint=syncpoint, selector=selector, words=prefix))
    return records


def replay_idr_methods(library, syncpoint_prefix):
    start, end = 0x2E4A8, 0x2E9B8
    ranges = ((start, end), (0x2EC78, 0x2ECA4), (0x30294, 0x302BC))
    stack, frame = 0x120000, 0x121000
    encoder_slot, picture, surface = SETUP + 0x800, SETUP + 0xA00, SETUP + 0xB00
    push_context, push_words = SETUP + 0xC00, SETUP + 0xD00
    arm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    arm.mem_map(0x2E000, 0x3000, UC_PROT_READ | UC_PROT_EXEC)
    for first, last in ranges:
        arm.mem_write(first, library[first:last])
    for address, size in ((0x8B000, 0x1000), (SESSION, 0x4000),
                          (stack, 0x1000), (frame, 0x1000)):
        arm.mem_map(address, size, UC_PROT_READ)
    arm.mem_map(SETUP, 0x1000, UC_PROT_READ | UC_PROT_WRITE)
    arm.mem_write(0x8BF80, struct.pack('<Q', frame + 4))
    arm.mem_write(frame, struct.pack('<2I', 4, 6))  # IDR, Tegra210.
    # An NV12 input uses one allocation, with the same UV descriptor for
    # both chroma methods. The output picture uses its own tiled allocation.
    for pointer, handle, offset in ((SETUP, 30, 0), (SETUP + 64, 30, 131072),
                                    (SETUP + 128, 31, 0)):
        arm.mem_write(pointer + 16, struct.pack('<4I', 2, 0, handle, offset))
    for offset, handle in ((80, 20), (120, 21), (104, 22), (152, 23)):
        arm.mem_write(encoder_slot + offset, struct.pack('<I', handle))
    for offset, handle in ((9764, 1), (10456, 25), (10768, 24)):
        arm.mem_write(SESSION + offset, struct.pack('<I', handle))
    arm.mem_write(SESSION + 14856, struct.pack('<Q', picture))
    arm.mem_write(SESSION + 9816, struct.pack('<Q', surface))
    arm.mem_write(surface + 16, struct.pack('<Q', surface + 64))
    arm.mem_write(surface + 80, struct.pack('<Q', SETUP + 128))
    arm.mem_write(push_context + 88, struct.pack('<Q', push_words))
    arm.mem_write(stack + 104, struct.pack('<6Q', frame, frame, 0, SETUP, SETUP + 64, SETUP + 64))
    for register, value in ((UC_ARM64_REG_SP, stack), (UC_ARM64_REG_X0, push_context),
                            (UC_ARM64_REG_X1, push_words),
                            (UC_ARM64_REG_X3, RATE_MODE_SELECTOR),
                            (UC_ARM64_REG_X4, push_words), (UC_ARM64_REG_X5, 0x100B0001),
                            (UC_ARM64_REG_X22, frame),
                            (UC_ARM64_REG_X24, encoder_slot), (UC_ARM64_REG_X25, SESSION)):
        arm.reg_write(register, value)
    commands = []
    immediate_calls = (0x2E580, 0x2E594, 0x2E5A8, 0x2E9B4)
    relocation_calls = (0x2EC94, 0x2E5F0, 0x2E610, 0x2E630, 0x2E650,
                        0x2E690, 0x2E6BC, 0x2E6E8, 0x2E8F0, 0x2E9A0)

    def record_call(emu, address, _size, _data):
        method, value = (emu.reg_read(register) for register in (UC_ARM64_REG_X2, UC_ARM64_REG_X3))
        if address in immediate_calls:
            commands.append(dict(word_method=method, value=value))
        elif address in relocation_calls:
            offset, shift, kind = (emu.reg_read(register) for register in
                                   (UC_ARM64_REG_X4, UC_ARM64_REG_X5, UC_ARM64_REG_X6))
            commands.append(dict(word_method=method, handle=value, offset=offset,
                                 shift=shift, relocation_type=kind))
        else:
            instruction, = struct.unpack('<I', emu.mem_read(address, 4))
            if (not any(first <= address < last for first, last in ranges)
                    or instruction & 0xFC000000 == 0x94000000):
                raise RuntimeError(f'Unexpected instruction or call at {address:#x}')
            return
        emu.reg_write(UC_ARM64_REG_X0, 0)
        emu.reg_write(UC_ARM64_REG_PC, address + 4)

    arm.hook_add(UC_HOOK_CODE, record_call)
    arm.emu_start(start, end, timeout=1_000_000, count=1000)
    methods = [command['word_method'] for command in commands]
    if arm.reg_read(UC_ARM64_REG_PC) != end or methods != [
        0x1C0, 0x1C1, 0x80, 0x1C4, 0x1C6, 0x1C7, 0x1C8, 0x1C9,
        0x1CD, 0x1D0, 0x1D1, 0x1CB, 0x1CC, 0xC0,
    ]:
        raise RuntimeError('Unexpected method list for the constrained IDR')
    if [command['value'] for command in commands if 'value' in command] != [IDR_CONTROL, 1, 1, 0x100]:
        raise RuntimeError('Unexpected IDR control, picture, application or execute value')
    relocations = [command for command in commands if 'handle' in command]
    if any(command['shift'] != 8 or command['offset'] % 256
           or command['relocation_type'] != (command['handle'] >= 30)
           for command in relocations):
        raise RuntimeError('Unexpected relocation type or shift')
    plan = h264_outputs(256, 256)
    outputs = {
        'picture_setup': (20 << 20, plan.picture_setup_bytes),
        'status': (21 << 20, plan.status_bytes),
        'bitstream': (22 << 20, plan.bitstream_bytes),
        'history': (23 << 20, plan.history_bytes),
        'rate_process': (24 << 20, plan.rate_process_bytes),
        'reference_motion': (25 << 20, plan.reference_motion_bytes),
        'reconstruction': (31 << 20, plan.reconstruction.allocation_size),
    }
    expected_bindings = h264_idr_dma_bindings(
        256, 256, (30 << 20, plan.reconstruction.allocation_size), outputs)
    if {command['word_method']: ((command['handle'] << 20) + command['offset']) // 256
        for command in relocations} != expected_bindings:
        raise RuntimeError('Replayed relocations differ from the host DMA bindings')
    expected_words = tuple(word for command in commands for word in (
        0x10100002, command['word_method'],
        command['value'] if 'value' in command else expected_bindings[command['word_method']],
    ))
    access = {'picture_setup': 'r', 'status': 'w', 'bitstream': 'w'}
    windows = {
        role: DmaWindow(base, aligned(size, 4096), access.get(role, 'rw'))
        for role, (base, size) in outputs.items()
    }
    windows['input'] = DmaWindow(30 << 20, plan.reconstruction.allocation_size, 'r')
    gather = h264_idr_host1x_gather(windows, syncpoint_id=syncpoint_prefix['syncpoint'],
                                   selector=syncpoint_prefix['selector'], picture_index=1)
    if gather != syncpoint_prefix['words'] + expected_words:
        raise RuntimeError('Host gather differs from the replayed vendor prefix or methods')
    return commands, gather


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('vendor_library', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / 'build'):
        parser.error('Output must stay under build/')
    library = args.vendor_library.read_bytes()
    setup, session = replay(library)
    frame_tables = replay_feed_tables(library, setup, session, qp=28)
    alternate_qp = replay_feed_tables(library, setup, session, qp=27)
    if [offset for offset, (left, right) in enumerate(zip(frame_tables, alternate_qp))
            if left != right] != [113, 114, 115, 0x402]:
        raise RuntimeError('Changing QP unexpectedly changed other feed table bytes')
    motion_relocations = replay_motion_relocations(library)
    reference_motion_allocations = replay_reference_motion_allocations(library)
    bitstream_allocations = replay_bitstream_capacity(library)
    idr_syncpoint_prefix = replay_idr_syncpoint_prefix(library)
    idr_methods, idr_gather = replay_idr_methods(library, idr_syncpoint_prefix[1])
    if struct.unpack_from('<7I', setup, 396) != (0x400, 0x200, 0x300, 0x1400, 52224, 100864, 0):
        raise RuntimeError('Initializer produced unexpected table or buffer bounds')
    if struct.unpack_from('<I', setup, 0x400)[0] != (256 | (28 << 19)):
        raise RuntimeError('Initializer produced unexpected slice dimensions or QP')
    output.mkdir(parents=True, exist_ok=False)
    (output / 'feed-picture-setup.bin').write_bytes(frame_tables)
    tables, feed_tables = {}, {}
    for name, (offset, size) in TABLES.items():
        record = setup[offset:offset + size]
        (output / (name + '.bin')).write_bytes(record)
        tables[name] = dict(offset=offset, size=size, sha256=hashlib.sha256(record).hexdigest())
        frame_record = frame_tables[offset:offset + size]
        (output / ('feed-' + name + '.bin')).write_bytes(frame_record)
        feed_tables[name] = dict(sha256=hashlib.sha256(frame_record).hexdigest(),
                                 changed_bytes=sum(a != b for a, b in zip(record, frame_record)))
    receipt = dict(scope='Vendor initialization, feed tables and IDR methods with synthetic state',
                   vendor_sha256=LIBRARY_SHA256, tables=tables,
                   feed_tables=feed_tables, feed_qp=28, rate_control='constant_qp',
                   feed_picture_setup_sha256=hashlib.sha256(frame_tables).hexdigest(),
                   motion_relocations=motion_relocations,
                   idr_methods=idr_methods,
                   idr_syncpoint_prefix=idr_syncpoint_prefix,
                   idr_gather=dict(host1x_class=0x21, mock_iova=True, words=idr_gather),
                   reference_motion_allocations=reference_motion_allocations,
                   bitstream_allocations=bitstream_allocations,
                   hardware_tested=False, submitted=False)
    (output / 'REPLAY.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
