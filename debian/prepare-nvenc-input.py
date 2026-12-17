#!/usr/bin/env python3
"""Prepare a synthetic host-only NV12 input fixture, not an encoder payload."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from shield_build.nvenc_buffers import h264_outputs, pad_nv12, tile_nv12


def main():
    build = Path(__file__).resolve().parents[1] / 'build'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=build / 'nvenc-research/input-fixture')
    parser.add_argument('--width', type=int, default=130)
    parser.add_argument('--height', type=int, default=74)
    options = parser.parse_args()
    output = options.output.resolve()
    if not output.is_relative_to(build):
        parser.error('Fixture output must stay under build/')
    width, height = options.width, options.height
    bounds = h264_outputs(width, height)
    # Refuse to replace previous evidence; no device paths are accepted.
    output.mkdir(parents=True, exist_ok=False)
    # Distinct luma rows and U/V channels expose pitch and chroma swaps.
    frame = bytes((x + y * 3) % 220 + 16
                  for y in range(height) for x in range(width))
    frame += bytes(value for y in range(height // 2) for x in range(width // 2)
                   for value in (64 + x % 64, 128 + y % 64))
    surface, padded = pad_nv12(width, height, frame)
    tiled_surface, tiled = tile_nv12(width, height, frame)
    files = {'input-tight.nv12': frame, 'input-padded.nv12': padded,
             'input-surface.bin': surface.descriptor(),
             'input-tiled.nv12': tiled, 'input-tiled-surface.bin': tiled_surface.descriptor()}
    for name, contents in files.items():
        (output / name).write_bytes(contents)
    receipt = {
        'scope': 'Host fixtures and allocation bounds; no commands, DMA or encoding',
        'surface': asdict(surface),
        'h264_output_bounds': asdict(bounds),
        'padding': 'Replicate final luma sample, UV pair and active row',
        'files': {name: {'size': len(contents),
                         'sha256': hashlib.sha256(contents).hexdigest()}
                  for name, contents in files.items()},
        'hardware_tested': False,
    }
    (output / 'INPUT.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
