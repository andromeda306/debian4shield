from dataclasses import replace
import struct
import unittest

from shield_build.nvenc_buffers import (
    DmaWindow, address_units, aligned, h264_bitstream_window, h264_idr_dma_bindings,
    h264_idr_falcon_words, h264_idr_host1x_gather, h264_output_lengths, h264_outputs,
    linear_input, pad_nv12, tegra210_address_units, tegra210_nvenc_syncpoint_prefix,
    tile_nv12, validate_h264_idr_picture,
    validate_h264_output_mappings, validate_h264_setup_ranges,
)


class NvencBufferTests(unittest.TestCase):
    def test_static_idr_gather_requires_directional_guarded_windows(self):
        lengths = h264_output_lengths(h264_outputs(256, 256))
        lengths['input'] = lengths['reconstruction']
        access = {'input': 'r', 'picture_setup': 'r', 'status': 'w', 'bitstream': 'w'}
        windows = {
            role: DmaWindow(index << 20, aligned(length, 4096), access.get(role, 'rw'))
            for index, (role, length) in enumerate(lengths.items(), start=1)
        }

        def build(mappings):
            return h264_idr_host1x_gather(mappings, syncpoint_id=17, selector=1,
                                          picture_index=19)

        words = build(windows)
        self.assertEqual(len(words), 44)
        self.assertEqual(words[:2], (0x100b0001, 0x111))
        self.assertEqual(words[2::3], (0x10100002,) * 14)
        self.assertEqual(words[-3:], (0x10100002, 0xc0, 0x100))
        relocations = dict(zip(words[3::3], words[4::3]))
        self.assertEqual(relocations[0x1c4], windows['picture_setup'].base >> 8)
        self.assertEqual(relocations[0x1d0], relocations[0x1d1])
        self.assertEqual(relocations[0x1d0], (windows['input'].base + 131072) >> 8)

        tests = (
            ('input', dict(access='rw'), 'DMA access'),
            ('status', dict(access='r'), 'DMA access'),
            ('bitstream', dict(size=4096), 'mapped or guard range'),
            ('rate_process', dict(base=0), 'mapped or guard range'),
            ('rate_process', dict(base=0xfffff000), 'mapped or guard range'),
            ('rate_process', dict(base=windows['status'].base + 256), 'mapped or guard range'),
            ('rate_process', dict(base=windows['status'].base + windows['status'].size + 4096),
             'guard pages overlap'),
        )
        for role, change, error in tests:
            with self.subTest(role=role, change=change), self.assertRaisesRegex(ValueError, error):
                build(windows | {role: replace(windows[role], **change)})
        with self.assertRaisesRegex(ValueError, 'exactly'):
            build({role: window for role, window in windows.items() if role != 'history'})
        with self.assertRaisesRegex(ValueError, 'reserved'):
            h264_idr_host1x_gather(windows, syncpoint_id=0, selector=1, picture_index=19)

    def test_tegra210_syncpoint_prefix_checks_field_widths(self):
        self.assertEqual(tegra210_nvenc_syncpoint_prefix(1, 0), (0x100b0001, 1))
        self.assertEqual(tegra210_nvenc_syncpoint_prefix(191, 255), (0x100b0001, 0xffbf))
        for syncpoint, selector in ((-1, 0), (192, 0), (17, -1), (17, 256), (True, 1)):
            with self.subTest(syncpoint=syncpoint, selector=selector), self.assertRaises(ValueError):
                tegra210_nvenc_syncpoint_prefix(syncpoint, selector)

    def test_tiled_input_preserves_plane_coordinates_and_padding(self):
        width, height = 34, 22
        frame = bytes((i * 7 + 5) % 251 for i in range(width * height * 3 // 2))
        surface, tiled = tile_nv12(width, height, frame)
        self.assertEqual(surface.pitch, 64)
        for plane, start, height_in_plane, written in (
                (0, 0, height, surface.luma_bytes),
                (1, surface.chroma_offset, height // 2, surface.chroma_bytes)):
            src = width * height if plane else 0
            # Check every byte in tile traversal order, including copied edges.
            expected = bytearray()
            for tile_y in range(0, written // surface.pitch, 16):
                for tile_x in range(0, surface.pitch, 16):
                    for y in range(tile_y, tile_y + 16):
                        for x in range(tile_x, tile_x + 16):
                            sx = min(x, width - 1)
                            if plane and x >= width:
                                sx = width - 2 + x % 2
                            expected.append(frame[src + min(y, height_in_plane - 1) * width + sx])
            self.assertEqual(tiled[start:start + written], expected)
        self.assertFalse(any(tiled[surface.luma_bytes:surface.chroma_offset]))
        self.assertFalse(any(tiled[surface.chroma_offset + surface.chroma_bytes:]))
    def test_tiled_reconstruction_reserves_each_plane_independently(self):
        outputs = h264_outputs(256, 256)
        recon = outputs.reconstruction
        self.assertEqual((recon.pitch, recon.luma_bytes, recon.chroma_bytes),
                         (256, 65536, 32768))
        self.assertEqual((recon.chroma_offset, recon.allocation_size),
                         (131072, 262144))
        self.assertEqual(struct.unpack_from('<4H', recon.descriptor()), (255, 255, 256, 256))
        self.assertEqual(struct.unpack_from('<I', recon.descriptor(), 20)[0], 512)
        self.assertEqual(struct.unpack_from('<I', recon.descriptor(), 28)[0], 0x80)
        self.assertEqual((outputs.bitstream_bytes, outputs.status_bytes,
                          outputs.history_bytes, outputs.rate_process_bytes,
                          outputs.picture_setup_bytes), (100864, 4224, 52224, 256, 5376))
        self.assertEqual(outputs.inter_predictor_bytes_per_buffer, 1280)
        self.assertEqual(outputs.reference_motion_bytes, 16384)

    def test_reconstruction_pads_edges_and_rejects_macroblock_overflow(self):
        outputs = h264_outputs(130, 74)
        recon = outputs.reconstruction
        self.assertEqual((recon.pitch, recon.luma_bytes, recon.chroma_bytes),
                         (192, 15360, 9216))
        self.assertEqual(struct.unpack_from('<2H', recon.descriptor()), (143, 79))
        self.assertEqual(outputs.bitstream_bytes, 32768)
        self.assertEqual(outputs.inter_predictor_bytes_per_buffer, 512)
        self.assertEqual(outputs.reference_motion_bytes, 3584)
        self.assertEqual(h264_outputs(16, 16).bitstream_bytes, 32768)
        self.assertEqual(h264_outputs(192, 112).bitstream_bytes, 33280)
        with self.assertRaisesRegex(ValueError, 'Macroblock count'):
            h264_outputs(4096, 4096)

    def test_tegra210_mapping_rejects_allocation_crossing_four_gib(self):
        self.assertEqual(tegra210_address_units(0xfffff000, 256, 3840, 4096),
                         0xfffff1)
        for base, offset, length, allocation in (
                (0xfffff000, 0, 256, 4097), (0, 256, 257, 512), (1, 255, 1, 256)):
            with self.subTest(base=base, offset=offset), self.assertRaises(ValueError):
                tegra210_address_units(base, offset, length, allocation)

    def test_completion_validates_the_inclusive_final_byte(self):
        def status(index=7, errors=0, bits=256, kind=3, slices=1, start=64, last=95):
            value = bytearray(128)
            struct.pack_into('<3I', value, 0, index, errors, bits)
            struct.pack_into('<2H', value, 16, kind, slices)
            struct.pack_into('<2I', value, 32, start, last)
            return value

        expected = dict(picture_index=7, start=64, capacity=96)
        self.assertEqual(h264_bitstream_window(status(), **expected), (64, 96))
        self.assertEqual(h264_bitstream_window(status(errors=2), **expected,
                                              allow_t210_status_2=True), (64, 96))
        for word in (1, 3, 4, 6):
            with self.subTest(extended_status=word), self.assertRaises(ValueError):
                h264_bitstream_window(status(errors=word), **expected, allow_t210_status_2=True)
        for fields in (dict(index=8), dict(errors=2), dict(errors=1 << 31), dict(kind=2),
                       dict(slices=0), dict(slices=2), dict(start=63),
                       dict(last=96), dict(last=63),
                       dict(bits=0), dict(bits=257)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                h264_bitstream_window(status(**fields), **expected)
        self.assertEqual(h264_bitstream_window(status(slices=28), **expected,
                                              max_slice_field=256), (64, 96))
        for fields in (dict(slices=0), dict(slices=257)):
            with self.subTest(widened=fields), self.assertRaises(ValueError):
                h264_bitstream_window(status(**fields), **expected, max_slice_field=256)
        for bound in (0, 0x10000, True, 1.0):
            with self.subTest(bound=bound), self.assertRaises(ValueError):
                h264_bitstream_window(status(), **expected, max_slice_field=bound)
        with self.assertRaises(ValueError):
            h264_bitstream_window(status()[:127], **expected)

    def test_core_mappings_reject_aliases_and_incomplete_allocations(self):
        mappings = {
            'reconstruction': (0x100000, 262144),
            'bitstream': (0x140000, 196608),
            'status': (0x170000, 8192),
            'history': (0x172000, 53248),
            'rate_process': (0x17f000, 4096),
            'picture_setup': (0x180000, 8192),
            'reference_motion': (0x182000, 16384),
        }
        validate_h264_output_mappings(256, 256, mappings)
        for name, replacement in (('bitstream', (0x130000, 196608)),
                                  ('status', (0x170000, 4223)),
                                  ('history', (0xfffff000, 53248)),
                                  ('reference_motion', (0x181000, 16384)),
                                  ('reference_motion', (0x182000, 16383))):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_h264_output_mappings(256, 256, mappings | {name: replacement})
        with self.assertRaisesRegex(ValueError, 'exactly'):
            validate_h264_output_mappings(256, 256, {'status': mappings['status']})
        with self.assertRaisesRegex(ValueError, 'exactly'):
            validate_h264_output_mappings(256, 256, mappings | {'inter_predictor_0': (0x186000, 1280)})
        inputs = h264_idr_dma_bindings(256, 256, (0x200000, 262144), mappings)
        self.assertEqual(inputs, {0x1c4: 0x1800, 0x1c6: 0x1700, 0x1c7: 0x1400,
                                  0x1c8: 0x1720, 0x1c9: 0x17f0, 0x1cb: 0x1820,
                                  0x1cc: 0x1000, 0x1cd: 0x2000, 0x1d0: 0x2200,
                                  0x1d1: 0x2200})
        with self.assertRaisesRegex(ValueError, 'input overlaps'):
            h264_idr_dma_bindings(256, 256, (0x100000, 262144), mappings)
        with self.assertRaisesRegex(ValueError, 'exceeds allocation'):
            h264_idr_dma_bindings(256, 256, (0x200000, 262143), mappings)
        words = h264_idr_falcon_words((0x200000, 262144), mappings, picture_index=19)
        self.assertEqual(len(words), 42)
        self.assertEqual(words[::3], (0x10100002,) * 14)
        self.assertEqual(words[:9], (0x10100002, 0x1c0, 0x1903, 0x10100002, 0x1c1, 19,
                                    0x10100002, 0x80, 1))
        self.assertEqual(words[-3:], (0x10100002, 0xc0, 0x100))
        with self.assertRaisesRegex(ValueError, 'picture index'):
            h264_idr_falcon_words((0x200000, 262144), mappings, picture_index=0)

    def test_firmware_setup_must_keep_array_and_buffer_ranges(self):
        setup = bytearray(5376)
        struct.pack_into('<I', setup, 0, 0xd0b70006)
        struct.pack_into('<4I', setup, 396, 1024, 512, 768, 5120)
        struct.pack_into('<3I', setup, 412, 52224, 100864, 0)
        setup[424] = 0x2c
        struct.pack_into('<I', setup, 0x400, 256 | (26 << 19))
        validate_h264_setup_ranges(setup, 256, 256)
        for offset in (0, 392, 395, 396, 408, 412, 416, 420, 424):
            invalid = bytearray(setup)
            invalid[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                validate_h264_setup_ranges(invalid, 256, 256)
        with self.assertRaises(ValueError):
            validate_h264_setup_ranges(setup[:-1], 256, 256)
        dynamic = bytearray(setup)
        dynamic[424] &= ~0x20
        with self.assertRaisesRegex(ValueError, 'static slices'):
            validate_h264_setup_ranges(dynamic, 256, 256)
        for word, bit in ((0, 0), (3, 20), (3, 24), (3, 28), (4, 4), (4, 25)):
            invalid = bytearray(setup)
            offset = 0x400 + word * 4
            value, = struct.unpack_from('<I', invalid, offset)
            struct.pack_into('<I', invalid, offset, value ^ (1 << bit))
            with self.subTest(word=word, bit=bit), self.assertRaises(ValueError):
                validate_h264_setup_ranges(invalid, 256, 256)

    def test_idr_rejects_inconsistent_header_and_rate_control(self):
        setup = bytearray(5376)
        struct.pack_into('<I', setup, 0, 0xd0b70006)
        for offset, uv in ((4, 512), (36, 0), (68, 512)):
            struct.pack_into('<6H5I', setup, offset, 255, 255, 256, 256, 0, 0,
                             0, 0, uv, 0, 0x80)
        struct.pack_into('<3I', setup, 100, 0x14011542, 0, 0x40)
        setup[112:124] = bytes((0, 28, 28, 28, 0, 0, 0, 51, 51, 51, 6, 3))
        struct.pack_into('<I', setup, 136, 30)
        struct.pack_into('<I', setup, 160, 4095)
        struct.pack_into('<2I', setup, 184, 0x10000, 0x10200)
        setup[200:232] = b'\xfe' * 16 + b'\xff' * 16
        struct.pack_into('<7I', setup, 396, 1024, 512, 768, 5120, 52224, 100864, 0)
        setup[424] = 0x3c
        struct.pack_into('<I', setup, 0x400, 256 | (28 << 19))
        validate_h264_idr_picture(setup, qp=28)
        for offset, error in ((56, 'surface'), (102, 'SPS/PPS'), (108, 'SPS/PPS'),
                              (113, 'rate-control'), (149, 'rate-control'), (184, 'rate-control'),
                              (380, 'reference'), (0x402, 'Slice QP')):
            invalid = bytearray(setup)
            invalid[offset] ^= 8
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, error):
                validate_h264_idr_picture(invalid, qp=28)

    def test_padding_preserves_pixels_and_repeats_edges_without_swapping_uv(self):
        # Independent explicit 4x2 NV12 example, one padded macroblock row.
        frame = bytes([1, 2, 3, 4, 5, 6, 7, 8, 31, 91, 32, 92])
        surface, padded = pad_nv12(4, 2, frame)
        self.assertEqual(len(padded), surface.allocation_size)
        self.assertEqual(padded[:256], bytes([1, 2, 3, 4]) + bytes([4]) * 252)
        for row in range(1, 16):
            self.assertEqual(padded[row * 256:(row + 1) * 256],
                             bytes([5, 6, 7, 8]) + bytes([8]) * 252)
        chroma = bytes([31, 91, 32, 92]) + bytes([32, 92]) * 126
        self.assertEqual(padded[4096:], chroma * 8)

    def test_padding_preserves_each_active_row_for_unaligned_frame(self):
        width, height = 130, 74
        frame = bytes(i % 251 for i in range(width * height * 3 // 2))
        surface, padded = pad_nv12(width, height, frame)
        for source, target, rows in ((0, 0, height),
                                    (width * height, surface.chroma_offset, height // 2)):
            for row in range(rows):
                self.assertEqual(padded[target + row * surface.pitch:
                                        target + row * surface.pitch + width],
                                 frame[source + row * width:source + (row + 1) * width])

    def test_padding_rejects_incomplete_and_extra_frames(self):
        for frame in (b'', bytes(11), bytes(13), bytes(24), 'not bytes'):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                pad_nv12(4, 2, frame)

    def test_descriptor_matches_pinned_header_field_offsets(self):
        surface = linear_input(130, 74)
        self.assertEqual((surface.pitch, surface.padded_height), (256, 80))
        self.assertEqual(surface.chroma_offset, 20480)
        self.assertEqual(surface.allocation_size, 30720)
        descriptor = surface.descriptor()
        self.assertEqual(len(descriptor), 32)
        self.assertEqual(struct.unpack_from('<4H', descriptor), (129, 73, 256, 256))
        self.assertEqual(struct.unpack_from('<I', descriptor, 20)[0], 80)
        self.assertEqual(descriptor[8:20], bytes(12))
        self.assertEqual(descriptor[24:], bytes(8))

    def test_macroblock_padding_covers_luma_and_chroma(self):
        for width, height in ((2, 2), (128, 72), (130, 74), (4096, 4096)):
            surface = linear_input(width, height)
            self.assertGreaterEqual(surface.pitch, ((width + 15) // 16) * 16)
            self.assertGreaterEqual(surface.padded_height, height)
            self.assertEqual(surface.chroma_offset % 256, 0)
            self.assertEqual(surface.allocation_size - surface.chroma_offset,
                             surface.pitch * surface.padded_height // 2)

    def test_reject_unsupported_or_truncating_dimensions(self):
        for dimensions in ((0, 2), (2, 0), (4098, 2), (2, 4098),
                           (129, 72), (128, 73), (True, 2), (2.0, 2)):
            with self.subTest(dimensions=dimensions), self.assertRaises(ValueError):
                linear_input(*dimensions)

    def test_reference_must_fit_allocation(self):
        self.assertEqual(address_units(0x1000, 256, 256, 512), 0x11)
        for values in ((0x1000, 256, 257, 512), (0, 513, 1, 512),
                       (0, -256, 1, 512), (0, 0, 0, 512)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                address_units(*values)

    def test_alignment_and_shifted_address_overflow(self):
        self.assertEqual(address_units((1 << 40) - 256, 0, 256, 256), 0xffffffff)
        for values in ((1, 0, 256, 256), (0, 1, 256, 512),
                       (1 << 40, 0, 256, 256), ((1 << 40) - 256, 0, 257, 512),
                       (-256, 0, 1, 256), (True, 0, 1, 256)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                address_units(*values)
