"""Check the repeated-IDR record format without a GPU or FFmpeg dependency."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'check-nvenc-repeat.py'
SPEC = importlib.util.spec_from_file_location('nvenc_repeat_check', SCRIPT)
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)

SLICE = b'\x00\x00\x01\x65\x80'


def status(packet, slices=2, errors=2):
    value = bytearray(128)
    struct.pack_into('<3I', value, 0, 1, errors, len(packet) * 8)
    struct.pack_into('<2H', value, 16, 3, slices)
    struct.pack_into('<2I', value, 32, 0, len(packet) - 1)
    return bytes(value)


def record(frame, packet, elapsed=900, completion=None):
    return (struct.pack('<4sIII', b'NVR1', frame, elapsed, len(packet)) +
            (completion or status(packet)) + packet)


class NvencRepeatCaptureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.capture = self.root / 'nvenc-repeat.bin'
        self.headers = self.root / 'params.264'
        self.headers.write_bytes(b'\x00\x00\x00\x01\x67\x42\x00\x00\x00\x01\x68\xce')
        self.packet = SLICE * 2

    def run_check(self, blob, *extra, decoded=None):
        self.capture.write_bytes(blob)
        argv = [str(SCRIPT), str(self.capture), '--parameter-sets', str(self.headers),
                '--allow-t210-status-2', *extra]
        output, error = io.StringIO(), io.StringIO()
        frames = iter(decoded or [bytes(check.single.FRAME_BYTES)] * 64)
        with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(output), \
                contextlib.redirect_stderr(error), \
                patch.object(check.single, 'software_decode', side_effect=lambda *_: next(frames)):
            try:
                check.main()
            except SystemExit as exit_:
                return exit_.code, error.getvalue()
        return 0, json.loads(output.getvalue())

    def test_series_reports_identical_frames_and_timing(self):
        blob = b''.join(record(n, self.packet, 800 + n) for n in range(1, 9))
        code, result = self.run_check(blob)
        self.assertEqual(code, 0, result)
        self.assertEqual(result['frames'], 8)
        self.assertEqual(result['identical_bitstreams'], 8)
        self.assertEqual(result['elapsed_us']['min'], 801)
        self.assertEqual(result['elapsed_us']['max'], 808)
        self.assertEqual(result['per_frame'][0]['idr_slice_nal_units'], 2)

    def test_differing_frames_are_reported_not_rejected(self):
        other = SLICE + b'\x00\x00\x01\x65\x81'
        blob = record(1, self.packet) + record(2, other)
        code, result = self.run_check(blob, '--expected-frames', '2')
        self.assertEqual(code, 0, result)
        self.assertEqual(result['identical_bitstreams'], 1)
        self.assertEqual(result['distinct_bitstreams'], 2)

    def test_rejects_malformed_series(self):
        good = record(1, self.packet)
        cases = {
            'magic': b'NVR2' + good[4:],
            'frame number': record(2, self.packet),
            'truncated': good[:-1],
            'out of range': good[:12] + struct.pack('<I', 0) + good[16:],
            'count': good,
        }
        for name, blob in cases.items():
            with self.subTest(name):
                code, message = self.run_check(blob)
                self.assertEqual(code, 1)
                self.assertIn('FAIL', message)

    def test_rejects_completion_and_nal_mismatches(self):
        wrong_slices = record(1, self.packet, completion=status(self.packet, slices=3))
        code, message = self.run_check(wrong_slices, '--expected-frames', '1')
        self.assertEqual(code, 1)
        self.assertIn('exactly 3 IDR slice', message)
        poisoned = bytearray(record(1, self.packet))
        poisoned[16:20] = b'\xa5' * 4
        code, message = self.run_check(bytes(poisoned), '--expected-frames', '1')
        self.assertEqual(code, 1)
        self.assertIn('out-of-bounds', message)

    def test_quality_floor_applies_to_every_frame(self):
        reference = self.root / 'input.nv12'
        reference.write_bytes(bytes(check.single.FRAME_BYTES))
        blob = record(1, self.packet) + record(2, self.packet)
        bad = bytes([255]) * check.single.FRAME_BYTES
        code, message = self.run_check(blob, '--expected-frames', '2', '--reference-nv12',
                                       str(reference), '--min-plane-psnr', '30',
                                       decoded=[bytes(check.single.FRAME_BYTES), bad])
        self.assertEqual(code, 1)
        self.assertIn('Frame 2 Y plane PSNR', message)


if __name__ == '__main__':
    unittest.main()
