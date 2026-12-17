#!/usr/bin/env python3
"""Bounded CPU media test; never enables GPU drivers or writes video output."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

FFMPEG = '/usr/lib/jellyfin-ffmpeg/ffmpeg'


def temperatures():
    result = {}
    for zone in Path('/sys/class/thermal').glob('thermal_zone*'):
        try:
            result[(zone / 'type').read_text().strip()] = int((zone / 'temp').read_text()) / 1000
        except (OSError, ValueError):
            pass
    return result


def run(path, frames, encode=False):
    command = [FFMPEG, '-nostdin', '-hide_banner', '-loglevel', 'warning', '-nostats',
               '-threads', '4', '-hwaccel', 'none', '-i', str(path), '-map', '0:v:0',
               '-an', '-sn', '-dn', '-frames:v', str(frames)]
    if encode:
        command += ['-vf', 'scale=1920:-2', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '23', '-threads', '4']
    command += ['-benchmark', '-progress', 'pipe:1', '-f', 'null', '-']
    samples, reason, peak_rss = [], None, 0
    start = time.monotonic()
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            while proc.poll() is None:
                values = temperatures()
                samples.append(values)
                if not values:
                    reason = 'Thermal readings unavailable'
                elif max(values.values()) >= 75:
                    reason = 'Conservative 75 C test cutoff'
                elif time.monotonic() - start >= 60:
                    reason = '60-second wall-time limit'
                elif log.tell() > 2 * 1024 * 1024:
                    reason = 'Diagnostic log limit'
                try:
                    status = Path(f'/proc/{proc.pid}/status').read_text()
                    rss = next(int(line.split()[1]) for line in status.splitlines() if line.startswith('VmRSS:'))
                    peak_rss = max(peak_rss, rss)
                except (OSError, StopIteration, ValueError):
                    pass
                if reason:
                    proc.terminate()
                    break
                time.sleep(0.5)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        elapsed = time.monotonic() - start
        log.seek(0)
        output = log.read(2 * 1024 * 1024).decode(errors='replace')
    progress = {}
    for line in output.splitlines():
        if '=' in line:
            key, value = line.split('=', 1)
            if key in {'frame', 'fps', 'speed', 'out_time_us', 'progress'}:
                progress[key] = value.strip()
    decoded = int(progress.get('frame', '0'))
    return {'file': path.name, 'mode': 'cpu-1080p-x264-veryfast' if encode else 'cpu-decode',
            'requested_frames': frames, 'frames': decoded, 'elapsed_seconds': elapsed,
            'observed_fps': decoded / elapsed, 'progress': progress,
            'sampled_peak_rss_kib': peak_rss,
            'peak_temperature_c': max((max(s.values()) for s in samples if s), default=None),
            'start_temperatures': samples[0] if samples else {},
            'end_temperatures': temperatures(), 'stop_reason': reason,
            'returncode': proc.returncode, 'complete': proc.returncode == 0 and decoded >= frames,
            'scope': 'CPU video only; no audio/client playback/GPU or long-soak proof',
            'diagnostic_output': output[-12000:]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--frames', type=int, default=240)
    parser.add_argument('--encode', action='store_true')
    args = parser.parse_args()
    if not args.file.is_file() or not 1 <= args.frames <= 1440:
        parser.error('Need a regular input file and 1..1440 frames')
    if not temperatures() or max(temperatures().values()) >= 65:
        parser.error('Need working sensors and a cool baseline below 65 C')
    print(json.dumps(run(args.file, args.frames, args.encode), indent=2))
