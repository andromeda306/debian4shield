"""Exercise benchmark completion/thermal abort using tiny fake executables."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('media_benchmark', ROOT / 'debian/performance/benchmark.py')
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class MediaBenchmarkTests(unittest.TestCase):
    def test_success_parses_progress_without_claiming_playback(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'ffmpeg'
            executable.write_text('#!/bin/sh\nprintf "frame=240\\nprogress=end\\n"\n')
            executable.chmod(0o755)
            with patch.object(benchmark, 'FFMPEG', str(executable)), patch.object(
                    benchmark, 'temperatures', return_value={'cpu': 44}):
                result = benchmark.run(Path('fixture.mp4'), 240)
            self.assertTrue(result['complete'])
            self.assertEqual(result['frames'], 240)
            self.assertIn('no audio/client playback', result['scope'])

    def test_hot_reading_terminates_and_reaps_actual_child(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'ffmpeg'
            executable.write_text('#!/bin/sh\nexec sleep 30\n')
            executable.chmod(0o755)
            with patch.object(benchmark, 'FFMPEG', str(executable)), patch.object(
                    benchmark, 'temperatures', return_value={'cpu': 76}):
                result = benchmark.run(Path('fixture.mp4'), 240)
            self.assertFalse(result['complete'])
            self.assertIn('75 C', result['stop_reason'])
            self.assertLess(result['elapsed_seconds'], 3)
            self.assertNotEqual(result['returncode'], 0)
