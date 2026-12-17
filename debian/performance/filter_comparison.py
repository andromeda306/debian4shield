#!/usr/bin/env python3
"""Attended equal-input CPU/GPU filter comparison; never enables drivers/clocks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import threading
import time


def cpu_command(ffmpeg, width, height, ow, oh, frames, threads, output):
    return [ffmpeg, '-v', 'error', '-nostdin', '-f', 'rawvideo', '-pixel_format', 'nv12',
            '-video_size', f'{width}x{height}', '-framerate', '24000/1001',
            '-color_range', 'tv', '-colorspace', 'bt709', '-i', 'pipe:0', '-an',
            '-frames:v', str(frames), '-filter_threads', str(threads), '-vf',
            f'scale=iw:ih:flags=neighbor:in_color_matrix=bt709:out_color_matrix=bt709:in_range=tv:out_range=pc,format=rgba,scale={ow}:{oh}:flags=neighbor',
            '-f', 'rawvideo', '-y', str(output)]


def compare_rgba(reference, candidate, tolerance=3):
    if len(reference) != len(candidate) or not reference:
        raise ValueError('Missing/wrong-size RGBA output')
    differences = [abs(a-b) for a, b in zip(reference, candidate)]
    # Full-frame comparison includes alpha and catches spatial/color errors.
    return {'bytes': len(reference), 'max_channel_error': max(differences),
            'mean_channel_error': sum(differences)/len(differences),
            'channels_over_tolerance': sum(d > tolerance for d in differences),
            'tolerance': tolerance,
            'passed': all(d <= tolerance for d in differences)}


def oracle_rgba(data, width, height, ow, oh):
    """Independent BT709 nearest pixel-center reference, not a timing baseline."""
    output = bytearray(ow*oh*4)
    for y in range(oh):
        sy = ((2*y+1)*height)//(2*oh)
        for x in range(ow):
            sx = ((2*x+1)*width)//(2*ow)
            offset = width*height+(sy//2)*width+(sx//2)*2
            luma = 1.16438356*(data[sy*width+sx]-16)
            u, v = data[offset]-128, data[offset+1]-128
            rgb = (luma+1.792741*v, luma-.2132486*u-.5329093*v, luma+2.1124018*u)
            pos = (y*ow+x)*4
            for channel, value in enumerate(rgb):
                output[pos+channel] = min(255, max(0, int(value+.5)))
            output[pos+3] = 255
    return output


def temperature():
    values = [int(p.read_text()) for p in Path('/sys/class/thermal').glob('thermal_zone*/temp')]
    if not values:
        raise RuntimeError('Thermal readings unavailable')
    return max(values)


def cpu_seconds():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime


def execute(command, data, frames, env, limit=30):
    peak, rss = temperature(), 0
    if peak >= 75000:
        raise RuntimeError('Initial temperature exceeds test cutoff')
    start, cpu_start = time.monotonic(), cpu_seconds()
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=env)
    failures = []

    def feed():
        try:
            for _ in range(frames):
                process.stdin.write(data)
            process.stdin.close()
        except (BrokenPipeError, OSError) as error:
            failures.append(str(error))

    writer = threading.Thread(target=feed, daemon=True)
    writer.start()
    try:
        while process.poll() is None:
            peak = max(peak, temperature())
            try:
                for line in Path(f'/proc/{process.pid}/status').read_text().splitlines():
                    if line.startswith('VmHWM:'):
                        rss = max(rss, int(line.split()[1]))
            except FileNotFoundError:
                pass
            if peak >= 75000 or time.monotonic()-start > limit:
                raise RuntimeError('Thermal/runtime cutoff')
            time.sleep(.05)
        writer.join(timeout=2)
        stdout, stderr = process.stdout.read(), process.stderr.read()
        if process.returncode or failures or writer.is_alive():
            raise RuntimeError(f'Filter failed ({process.returncode}): {stderr.decode()[-2000:]} {failures}')
        wall = time.monotonic()-start
        return {'frames': frames, 'seconds': wall, 'pipeline_fps': frames/wall,
                'cpu_seconds_including_feeder': cpu_seconds()-cpu_start,
                'peak_mC': peak, 'child_peak_rss_kib_sampled': rss,
                'stdout': stdout.decode(), 'stderr': stderr.decode()}
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render-node', required=True)
    parser.add_argument('--probe', required=True)
    parser.add_argument('--ffmpeg', default='/usr/lib/jellyfin-ffmpeg/ffmpeg')
    parser.add_argument('--media', type=Path, default=Path('/home/shield'))
    parser.add_argument('--frames', type=int, default=120, choices=range(1, 241))
    args = parser.parse_args()
    node = Path('/sys/class/drm') / Path(args.render_node).name / 'device/driver'
    if node.resolve().name != 'nouveau' or not node.exists():
        raise RuntimeError('Explicit Nouveau render node required; no driver loading')
    env = dict(os.environ, LD_LIBRARY_PATH='/opt/shield-gpu-test/lib',
               GBM_BACKENDS_PATH='/opt/shield-gpu-test/lib/gbm')
    for key in ('LIBGL_ALWAYS_SOFTWARE', 'GALLIUM_DRIVER'):
        env.pop(key, None)
    print(json.dumps({'scope': 'equal repeated NV12 frame, nearest BT709 limited to RGBA; CPU1/CPU4 vs GPU with readback; no codec/encode',
                      'kernel': os.uname().release, 'probe_sha256': hashlib.sha256(Path(args.probe).read_bytes()).hexdigest()}), flush=True)
    with tempfile.TemporaryDirectory(prefix='shield-filter-') as temporary:
        root = Path(temporary)
        for sample, width, height in [('1080p.mp4', 1920, 1080), ('4K.mp4', 3840, 2160)]:
            nv12, reference, candidate = (root / n for n in ('input.nv12', 'cpu.rgba', 'gpu.rgba'))
            subprocess.run([args.ffmpeg, '-v', 'error', '-nostdin', '-hwaccel', 'none',
                            '-threads', '4', '-i', str(args.media / sample), '-frames:v', '1',
                            '-an', '-pix_fmt', 'nv12', '-f', 'rawvideo', '-y', str(nv12)],
                           check=True, timeout=30)
            data = nv12.read_bytes()
            if len(data) != width*height*3//2:
                raise ValueError('Unexpected NV12 dimensions')
            gpu = [args.probe, args.render_node, str(width), str(height), '1920', '1080']
            execute(cpu_command(args.ffmpeg, width, height, 1920, 1080, 1, 1, reference), data, 1, os.environ)
            execute([*gpu, '1', '--stdin-nv12', '--dump-first-rgba', str(candidate)], data, 1, env)
            expected = oracle_rgba(data, width, height, 1920, 1080)
            cpu_pixels, gpu_pixels = reference.read_bytes(), candidate.read_bytes()
            correctness = {'cpu_vs_gpu': compare_rgba(cpu_pixels, gpu_pixels),
                           'gpu_vs_oracle': compare_rgba(expected, gpu_pixels, tolerance=2),
                           'cpu_vs_oracle': compare_rgba(expected, cpu_pixels, tolerance=6)}
            print(json.dumps({'sample': sample, 'correctness': correctness}), flush=True)
            # swscale uses fixed-point coefficients; retain its differences explicitly.
            # GPU must independently match the mathematical reference within2/255.
            if not correctness['gpu_vs_oracle']['passed'] or not correctness['cpu_vs_oracle']['passed']:
                raise RuntimeError('Pixel oracle failed: no speedup claim permitted')
            del expected, cpu_pixels, gpu_pixels
            reference.unlink(); candidate.unlink()
            # Warm each implementation once; alternate measured order to reduce bias.
            commands = {
                'cpu1': cpu_command(args.ffmpeg, width, height, 1920, 1080, args.frames, 1, '/dev/null'),
                'cpu4': cpu_command(args.ffmpeg, width, height, 1920, 1080, args.frames, 4, '/dev/null'),
                'gpu': [*gpu, str(args.frames), '--stdin-nv12']}
            for label, command in commands.items():
                execute(command, data, args.frames, env if label == 'gpu' else os.environ)
            for repeat in range(3):
                labels = ['cpu1', 'cpu4', 'gpu'] if repeat % 2 == 0 else ['gpu', 'cpu4', 'cpu1']
                for label in labels:
                    result = execute(commands[label], data, args.frames, env if label == 'gpu' else os.environ)
                    print(json.dumps({'sample': sample, 'method': label, 'repeat': repeat, **result}), flush=True)
            nv12.unlink()


if __name__ == '__main__':
    main()
