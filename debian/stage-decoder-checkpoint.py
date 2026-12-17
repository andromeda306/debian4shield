#!/usr/bin/env python3
"""Stage reviewed inert decoder libraries into an offline build tree only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
from shield_build.integrity import digest, require

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', type=Path)
    p.add_argument('manifest', type=Path)
    p.add_argument('output_manifest', type=Path)
    a = p.parse_args()
    stage = a.stage.resolve(strict=True)
    require(stage.is_relative_to(ROOT/'build') and (stage/'etc/debian_version').is_file(), 'Offline build root required')
    output = a.output_manifest.resolve()
    require(output.is_relative_to(ROOT/'build'), 'Manifest must remain under build/')
    research = ROOT/'build/decoder-research'
    drivers = [
        ('vaapi-contract-guarded', 'opt/shield-decoder-test/tegra_drv_video.so',
         '2b21078397c14402c88d9eba058fac8e0850626214da0a1a62737516124560d6'),
        ('vaapi-cpu-detile-parallel-final', 'opt/shield-decoder-experiments/h264-download/tegra_drv_video.so',
         '8a705db0fdf170807d3219498f9c711aba258703c62642f2acbed09602e5704f'),
    ]
    manifest = json.loads(a.manifest.read_text())
    for directory, name, expected in drivers:
        source = research/directory/'tegra_drv_video.so'
        require(digest(source) == expected, 'Reviewed driver changed: '+directory)
        target = stage/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o644)
        manifest['files'][name] = {'sha256': expected, 'bytes': target.stat().st_size}
    docs = stage/'usr/share/doc/shield-decoder-checkpoint'
    docs.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT/'debian/H264_STATUS.md', docs/'H264_STATUS.md')
    metadata = {
        'source_commit': subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'date': datetime.now(timezone.utc).isoformat(),
        'default_driver': 'MPEG2 contract guarded; H264 refused',
        'h264_driver': drivers[1][1],
        'automatic_acceleration': False,
        'experimental_environment': {'SHIELD_CPU_DETILE':'1','SHIELD_CPU_DETILE_THREADS':'2'},
        'h264_scope': 'Single-stream bounded High8-bit progressive tests; not general production support',
        'vic_clock_patch_included': False,
    }
    (docs/'checkpoint.json').write_text(json.dumps(metadata,indent=2)+'\n')
    for f in docs.iterdir():
        f.chmod(0o644)
        manifest['files'][str(f.relative_to(stage))] = {'sha256':digest(f),'bytes':f.stat().st_size}
    manifest['scope'] = 'Offline staged checkpoint; drivers inert until explicit attended tests'
    output.write_text(json.dumps(manifest,indent=2)+'\n')


if __name__ == '__main__':
    main()
