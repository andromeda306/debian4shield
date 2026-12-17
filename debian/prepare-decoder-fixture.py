#!/usr/bin/env python3
"""Prepare and CPU-check a packet-bounded fixture in build/; never uses hardware."""
import argparse,json,resource,shutil,subprocess
from pathlib import Path
from shield_build.decoder_fixture import MAX_BYTES,review
from shield_build.integrity import digest
ROOT=Path(__file__).resolve().parents[1]

def limits():
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_BYTES,MAX_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--frames',type=int,default=8)
    parser.add_argument('--codec',choices=('mpeg2video','h264'),default='mpeg2video',
                        help='host preparation only; does not enable hardware execution')
    parser.add_argument('--rootfs',type=Path,help='explicit staged ARM64 root for QEMU CPU tools')
    args=parser.parse_args()
    if not 1<=args.frames<=16:parser.error('frames must be 1..16')
    source=args.input.resolve(strict=True);out=args.output.resolve()
    if not source.is_file() or not 0<source.stat().st_size<=MAX_BYTES:parser.error('Need regular input <=2MiB')
    if not out.is_relative_to(ROOT/'build') or out.exists():parser.error('Need fresh output under build/')
    if args.rootfs:
        stage=args.rootfs.resolve(strict=True)
        if not (stage/'etc/debian_version').is_file():parser.error('Need explicit staged Debian root')
        runner=['qemu-aarch64','-L',str(stage),'-E','LD_LIBRARY_PATH='+str(stage/'usr/lib/jellyfin-ffmpeg/lib')+':'+str(stage/'usr/lib/aarch64-linux-gnu')]
        ffmpeg=str(stage/'usr/lib/jellyfin-ffmpeg/ffmpeg');ffprobe=str(stage/'usr/lib/jellyfin-ffmpeg/ffprobe')
    else:
        runner=[];ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
        if not ffmpeg or not ffprobe:parser.error('Need host FFmpeg tools or --rootfs')
    out.mkdir(parents=True);commands=[];before=digest(source)
    def run(command):
        commands.append(command)
        result=subprocess.run(command,capture_output=True,text=True,timeout=20,preexec_fn=limits)
        if result.returncode:raise RuntimeError('CPU command failed: '+result.stderr[-8192:])
        return result.stdout
    fixture=out/('fixture.h264' if args.codec=='h264' else 'fixture.m2v');cpu=out/'cpu.nv12'
    run(runner+[ffmpeg,'-nostdin','-hide_banner','-v','error','-xerror','-n','-i',str(source),'-map','0:v:0','-an','-c:v','copy','-frames:v',str(args.frames),'-f',args.codec,str(fixture)])
    metadata=json.loads(run(runner+[ffprobe,'-v','error','-count_packets','-count_frames','-show_streams','-show_frames','-of','json',str(fixture)]))
    checked=review(metadata,args.frames,args.codec)
    run(runner+[ffmpeg,'-nostdin','-hide_banner','-v','error','-xerror','-n','-threads','1','-filter_threads','1','-hwaccel','none','-i',str(fixture),'-an','-vf','format=nv12','-f','rawvideo',str(cpu)])
    if cpu.stat().st_size!=checked['raw_bytes'] or digest(source)!=before:
        raise ValueError('Unexpected whole-input decode size or changed source')
    result=dict(status='PASS',scope='Host demux/full CPU decode only; not hardware/conformance proof',
                source_sha256=before,fixture_sha256=digest(fixture),cpu_sha256=digest(cpu),
                hardware_tested=False,commands=commands,**checked)
    (out/'PROBE.json').write_text(json.dumps(metadata,indent=2)+'\n')
    (out/'FIXTURE.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
