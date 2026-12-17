import importlib.util
from pathlib import Path
import unittest
import argparse
import contextlib
import io
import json
import os
import subprocess
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('decoder_smoke',ROOT/'debian/decoder-smoke.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class DecoderSmokeTests(unittest.TestCase):
    def test_frame_comparison_ignores_timestamps_but_keeps_size_and_hash(self):
        rows='\n'.join(f'0, {n}, {n}, 1, 13824, abc{n}' for n in range(8))
        result=module.frames('# header\n'+rows)
        self.assertEqual(len(result),8)
        self.assertEqual(result[0],(13824,'abc0'))
        with self.assertRaises(ValueError):module.frames(rows.splitlines()[0])
        with self.assertRaises(ValueError):module.frames('bad,row')

    def test_hardware_mismatch_retains_evidence_and_never_reports_success(self):
        expected='\n'.join(f'0, {n}, {n}, 1, 13824, reference{n}' for n in range(8))
        actual=expected.replace('reference3','different3')
        with tempfile.TemporaryDirectory() as temporary:
            fixture=Path(temporary)
            (fixture/'mpeg2-smoke-cpu.framemd5').write_text(expected)
            args=SimpleNamespace(mode='vaapi',fixture_directory=fixture,
                                 device=Path('/dev/dri/renderD128'),ffmpeg='/test/ffmpeg')
            completed=subprocess.CompletedProcess([],0,actual,'test driver initialized')
            captured=io.StringIO()
            environment=dict(os.environ)
            with patch.object(argparse.ArgumentParser,'parse_args',return_value=args), \
                 patch.object(module.os,'uname',return_value=SimpleNamespace(release='7.3.3-shield-decoder')), \
                 patch.object(Path,'glob',return_value=[]), \
                 patch.object(Path,'is_char_device',return_value=True), \
                 patch.object(module.subprocess,'run',return_value=completed) as run, \
                 contextlib.redirect_stdout(captured):
                with self.assertRaisesRegex(ValueError,'do not match'):
                    module.main()
            result=json.loads(captured.getvalue())
            self.assertEqual(result['status'],'FAIL')
            self.assertFalse(result['hardware_verified'])
            self.assertEqual(result['actual'][3],[13824,'different3'])
            self.assertEqual(result['expected'][3],[13824,'reference3'])
            self.assertEqual(result['stderr'],'test driver initialized')
            self.assertIn('hwdownload,format=nv12',run.call_args.args[0])
            self.assertIn('LD_PRELOAD',run.call_args.kwargs['env'])
            self.assertEqual(dict(os.environ),environment)
