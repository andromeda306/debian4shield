"""Check the first-IDR capture contract without a GPU or FFmpeg dependency."""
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


SCRIPT = Path(__file__).resolve().parents[1] / 'check-nvenc-idr.py'
SPEC = importlib.util.spec_from_file_location('nvenc_idr_check', SCRIPT)
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


class NvencIdrCaptureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.raw = root / 'bitstream.bin'
        self.status = root / 'status.bin'
        self.reference = root / 'input.nv12'
        self.packet = b'\x00\x00\x01\x67\x80\x00\x00\x01\x68\x80\x00\x00\x01\x65\x80'
        self.raw.write_bytes(self.packet.ljust(check.CAPACITY, b'\xa5'))
        status = bytearray(128)
        struct.pack_into('<3I', status, 0, 1, 0, len(self.packet) * 8)
        struct.pack_into('<2H', status, 16, 3, 1)
        struct.pack_into('<2I', status, 32, 0, len(self.packet) - 1)
        self.status.write_bytes(status)
        self.reference.write_bytes(bytes(check.FRAME_BYTES))

    def args(self):
        return [str(SCRIPT), str(self.raw), '--raw-allocation',
                '--status', str(self.status)]

    def test_raw_readback_decodes_only_the_reported_window(self):
        output = io.StringIO()
        with patch.object(sys, 'argv', self.args()), contextlib.redirect_stdout(output):
            with patch.object(check, 'software_decode', return_value=bytes(check.FRAME_BYTES)) as decode:
                check.main()
        decode.assert_called_once_with('ffmpeg', self.packet)
        result = json.loads(output.getvalue())
        self.assertEqual(result['raw_allocation_bytes'], check.CAPACITY)
        self.assertEqual(result['bitstream_bytes'], len(self.packet))
        self.assertTrue(result['completion_status_checked'])

    def test_rejects_truncated_allocation_and_out_of_range_completion(self):
        saved = self.raw.read_bytes()
        self.raw.write_bytes(saved[:-1])
        self.reject(self.args(), 'exactly')
        self.raw.write_bytes(saved)
        status = bytearray(self.status.read_bytes())
        struct.pack_into('<I', status, 36, check.CAPACITY)
        self.status.write_bytes(status)
        self.reject(self.args(), 'out-of-bounds')

    def test_quality_gate_rejects_wrong_frame(self):
        args = self.args() + ['--reference-nv12', str(self.reference), '--min-plane-psnr', '30']
        self.reject(args, 'Y plane PSNR', bytes([255]) * check.FRAME_BYTES)
        with patch.object(sys, 'argv', args), contextlib.redirect_stdout(io.StringIO()):
            with patch.object(check, 'software_decode', return_value=bytes(check.FRAME_BYTES)):
                check.main()

    def test_new_switches_require_their_evidence(self):
        self.reject([str(SCRIPT), str(self.raw), '--raw-allocation'], 'requires --status')
        self.reject(self.args() + ['--min-plane-psnr', '30'], 'requires --reference-nv12')
        self.reject(self.args() + ['--reference-nv12', str(self.reference), '--min-plane-psnr', 'nan'],
                    'positive, finite value')

    def test_slice_field_requires_explicit_tegra210_opt_in(self):
        status = bytearray(self.status.read_bytes())
        struct.pack_into('<H', status, 18, 2)
        self.status.write_bytes(status)
        self.reject(self.args(), 'out-of-bounds')
        self.reject(self.args() + ['--allow-t210-slice-field'], 'exactly 2 IDR slice')
        self.packet += b'\x00\x00\x01\x65\x80'
        self.raw.write_bytes(self.packet.ljust(check.CAPACITY, b'\xa5'))
        struct.pack_into('<I', status, 8, len(self.packet) * 8)
        struct.pack_into('<I', status, 36, len(self.packet) - 1)
        self.status.write_bytes(status)
        self.reject(self.args(), 'out-of-bounds')
        with patch.object(sys, 'argv', self.args() + ['--allow-t210-slice-field']), \
                contextlib.redirect_stdout(io.StringIO()):
            with patch.object(check, 'software_decode', return_value=bytes(check.FRAME_BYTES)):
                check.main()
        self.reject([str(SCRIPT), str(self.raw), '--allow-t210-slice-field'], 'requires --status')

    def reject(self, args, expected, decoded=b''):
        error = io.StringIO()
        with patch.object(sys, 'argv', args), contextlib.redirect_stderr(error):
            with patch.object(check, 'software_decode', return_value=decoded):
                with self.assertRaises(SystemExit):
                    check.main()
        self.assertIn(expected, error.getvalue())
