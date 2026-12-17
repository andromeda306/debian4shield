"""Check the NVS1 session capture parser and verdicts without FFmpeg."""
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

SCRIPT = Path(__file__).resolve().parents[1] / 'check-nvenc-session.py'
SPEC = importlib.util.spec_from_file_location('nvenc_session_check', SCRIPT)
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)

PLAN = [dict(type=3, setup=0, input=0), dict(type=3, setup=1, input=1),
        dict(type=0, setup=2, input=2), dict(type=0, setup=3, input=3)]
FRAME = check.single.FRAME_BYTES


def record(n, packet, flags=0, kind=3):
    status = bytearray(128)
    struct.pack_into('<3I', status, 0, 1, 2, len(packet) * 8)
    struct.pack_into('<2H', status, 16, kind, 2)
    return struct.pack('<4sIIII', b'NVR2', n, 400 + n, len(packet), flags) + bytes(status) + packet


def session(records, log=b'log line\n'):
    body = b''.join(records)
    return b'NVS1' + struct.pack('<II', len(body), len(log)) + body + log


class NvencSessionCaptureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / 'SESSION.json').write_text(json.dumps(dict(frames=PLAN)))
        for index in range(4):
            (self.root / f'input-{index}.nv12').write_bytes(bytes(FRAME))
        self.params = self.root / 'params.264'
        self.params.write_bytes(b'\x00\x00\x00\x01\x67\x42\x00\x00\x00\x01\x68\xce')
        self.idr = b'\x00\x00\x01\x65\x88' * 2
        self.p = b'\x00\x00\x01\x41\x9a'

    def run_check(self, blob, decoded=None):
        capture = self.root / 'nvenc-session.bin'
        capture.write_bytes(blob)
        argv = [str(SCRIPT), str(capture), '--fixtures', str(self.root),
                '--parameter-sets', str(self.params), '--log', str(self.root / 'log.txt')]
        calls = []

        def fake_decode(_ffmpeg, stream, count):
            calls.append((stream, count))
            return [decoded or bytes(FRAME)] * count
        output = io.StringIO()
        with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(output), \
                patch.object(check, 'decode', side_effect=fake_decode):
            try:
                check.main()
                code = 0
            except SystemExit as exit_:
                code = exit_.code
        return code, json.loads(output.getvalue()), calls

    def test_complete_session_passes_and_decodes_p_chain_after_its_idr(self):
        blob = session([record(0, self.idr), record(1, self.idr),
                        record(2, self.p, kind=0), record(3, self.p, kind=0)])
        code, report, calls = self.run_check(blob)
        self.assertEqual(code, 0, report)
        self.assertEqual(report['p_chain'], dict(frames=[1, 2, 3], decoded=3))
        self.assertEqual(calls[-1], (self.params.read_bytes() + self.idr + self.p + self.p, 3))
        self.assertEqual(report['frames'][2]['type'], 'P')
        self.assertEqual(report['frames'][0]['slice_nal_units'], 2)
        self.assertEqual((self.root / 'log.txt').read_text(), 'log line\n')

    def test_flags_missing_frames_and_quality_fail(self):
        code, report, _ = self.run_check(session([record(0, self.idr, flags=2)]))
        self.assertEqual(code, 1)
        self.assertTrue(any('kernel flags' in item for item in report['failures']))
        self.assertTrue(any('incomplete' in item for item in report['failures']))
        self.assertTrue(any('Recorded 1 of 4' in item for item in report['failures']))
        blob = session([record(0, self.idr), record(1, self.idr),
                        record(2, self.p, kind=0), record(3, self.p, kind=0)])
        code, report, _ = self.run_check(blob, decoded=bytes([255]) * FRAME)
        self.assertEqual(code, 1)
        self.assertTrue(any('below 30.0 dB' in item for item in report['failures']))

    def test_rejects_malformed_container(self):
        good = session([record(0, self.idr)])
        for blob in (b'NVS2' + good[4:], good[:-1], good[:12] + b'NVR1' + good[16:]):
            with self.subTest(blob=blob[:16]), self.assertRaises(ValueError):
                check.parse(blob)


if __name__ == '__main__':
    unittest.main()
