#!/usr/bin/python3
"""Optional Jellyfin adapter; selecting this path opts in. CPU fallback at startup."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
from hevc_adapter import FULL_FFMPEG,FULL_FFPROBE,route,single
def fallback(reason=None):
    if reason:print('Shield HEVC: '+reason+'; using installed CPU/default FFmpeg',file=sys.stderr)
    os.execv(FULL_FFMPEG,[FULL_FFMPEG]+sys.argv[1:])
def main():
    args=sys.argv[1:];source=single(args,('-i',))
    if os.environ.get('SHIELD_HEVC_DISABLE')=='1' or not source:fallback()
    source_path=source[1].removeprefix('file:');path=Path(source_path)
    if not path.is_absolute() or not path.is_file():fallback()
    profile=Path(__file__).resolve().parent.parent
    if os.uname().release!='7.3.3-shield-vic-test':fallback('kernel outside reviewed profile')
    try:
        manifest=json.loads((profile/'manifest.json').read_text())
        for name,expected in manifest['files'].items():
            with (profile/name).open('rb') as item:
                if hashlib.file_digest(item,'sha256').hexdigest()!=expected:raise ValueError('artifact changed: '+name)
        probe=subprocess.run([FULL_FFPROBE,'-v','error','-show_entries',
                              'stream=index,codec_type,codec_name,profile,pix_fmt,width,height,color_transfer,color_range,color_primaries,color_space,field_order,avg_frame_rate,r_frame_rate:stream_side_data',
                              '-of','json',str(path)],capture_output=True,text=True,timeout=10,check=True)
        streams=json.loads(probe.stdout)['streams']
        video=next((stream for stream in streams if stream['codec_type']=='video'),None)
        audio=[stream for stream in streams if stream['codec_type']=='audio']
        hdr10 = manifest.get('tonemapx') is True and manifest.get('pq_half_mode') is True
        choice=route(args,video,main10_vic=manifest.get('main10_vic_scaling') is True,
                     audio_streams=audio,hdr10=hdr10) if video else None
        if not choice:fallback()
        # Startup admission uses actual parser/driver support, not only ffprobe's
        # codec label. No output files, sample arrays or server credentials.
        env=dict(os.environ,LD_LIBRARY_PATH=str(profile/'lib')+':/usr/lib/jellyfin-ffmpeg/lib')
        env.setdefault('SHIELD_HEVC_DOWNLOAD_WORKERS','2')
        scale_mode = choice['scale_mode']
        if scale_mode:env.update(SHIELD_VIC_HALF_TEST='1',SHIELD_VIC_BILINEAR_TEST='1')
        if scale_mode == '2':env['SHIELD_HEVC_PQ_VIC_TEST']='1'
        binary=profile/'bin/ffmpeg-hevc'
        # Admit the same input seek as the actual transcode. Starting at zero
        # cannot establish that a requested random-access point is supported.
        seek=[]
        for option in ('-ss','-sseof'):
            value=single(args,(option,))
            if args.count(option)>1:fallback('ambiguous input seek')
            if value and value[0]<source[0]:seek += [option,value[1]]
        filters = ['-filter_threads','2','-vf',choice['preflight_filter']] if choice['preflight_filter'] else []
        preflight=subprocess.run([str(binary),'-nostdin','-hide_banner','-v','warning','-xerror','-threads','1','-shield_nvdec','1','-shield_max_frames','64',*(['-shield_scale1080',scale_mode] if scale_mode else []),*seek,'-i',str(path),*filters,'-an','-frames:v','1','-f','null','-'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=12)
        if preflight.returncode or b'Shield HEVC NVDEC active:' not in preflight.stderr:fallback('input not admitted by hardware runtime')
        print('Shield HEVC: '+choice['profile'],file=sys.stderr)
        os.execve(str(binary),[str(binary)]+choice['arguments'],env)
    except (OSError,ValueError,subprocess.SubprocessError,KeyError) as error:fallback(str(error))
if __name__=='__main__':main()
