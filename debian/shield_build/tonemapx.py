"""Apply the ARM64 software tonemapx portions of Jellyfin FFmpeg v8.1.3-2."""
from pathlib import Path
import re
import subprocess

from shield_build.integrity import digest

PATCHES = {
    '0004-add-cuda-tonemap-impl.patch':
        '867aed327e23e7c3e3ae954f995a16db3587e78f1f4ead3411d6f3ae676c414f',
    '0053-add-simd-optimized-tonemapx-filter.patch':
        'f137ab8e19a2c5b79c4509af657fc7b89b03d69b0c35b34068279d6d10d1bdbb',
}
COLORSPACE = {'libavfilter/colorspace.c', 'libavfilter/colorspace.h'}
TONEMAPX = COLORSPACE | {
    'libavfilter/aarch64/Makefile',
    'libavfilter/aarch64/vf_tonemapx_intrin_neon.c',
    'libavfilter/aarch64/vf_tonemapx_intrin_neon.h',
    'libavfilter/vf_tonemapx.c',
    'libavfilter/vf_tonemapx.h',
}


def apply(source: Path, directory: Path) -> list[Path]:
    inputs = [directory / name for name in PATCHES]
    for path in inputs:
        if digest(path) != PATCHES[path.name]:
            raise ValueError(f'Jellyfin patch hash mismatch: {path.name}')
    for path, wanted in zip(inputs, (COLORSPACE, TONEMAPX)):
        sections = {}
        for block in re.split(r'(?m)(?=^Index: FFmpeg/)', path.read_text())[1:]:
            name = block.splitlines()[0].removeprefix('Index: FFmpeg/')
            if name in wanted:
                if name in sections:
                    raise ValueError(f'Duplicate patch section: {name}')
                sections[name] = block
        if set(sections) != wanted:
            raise ValueError(f'Missing tonemapx source sections in {path.name}')
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1'], cwd=source,
                       input=''.join(sections.values()), text=True,
                       check=True, timeout=30)

    # The Jellyfin registry hunks include CUDA and OpenCL context. Register
    # only the software filter against the pinned upstream FFmpeg source.
    for name, anchor, addition in (
        ('configure', 'tonemap_filter_deps="const_nan"',
         'tonemapx_filter_deps="const_nan"'),
        ('libavfilter/Makefile', 'OBJS-$(CONFIG_TONEMAP_FILTER)                += vf_tonemap.o',
         'OBJS-$(CONFIG_TONEMAPX_FILTER)               += vf_tonemapx.o'),
        ('libavfilter/allfilters.c', 'extern const FFFilter ff_vf_tonemap;',
         'extern const FFFilter ff_vf_tonemapx;'),
    ):
        file = source / name
        text = file.read_text()
        if text.count(anchor) != 1:
            raise ValueError(f'FFmpeg tonemapx registry anchor changed: {name}')
        file.write_text(text.replace(anchor, anchor + '\n' + addition))
    return inputs
