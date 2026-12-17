"""Route simple Jellyfin HEVC transcodes to the optional DRM implementation.

Ordinary queries, Direct Play/remux, other codecs and unsupported filter graphs
retain the installed FFmpeg path. No user files or server settings are edited.
"""
import re
from fractions import Fraction
from pathlib import Path
FULL_FFMPEG='/usr/lib/jellyfin-ffmpeg/ffmpeg'
FULL_FFPROBE='/usr/lib/jellyfin-ffmpeg/ffprobe'
AUDIO_DECODERS = {'aac', 'ac3', 'eac3', 'flac', 'mp3', 'opus'}
# Actual Jellyfin12.4 software sizing expression; for3840x2160 this is1920x1080.
JELLYFIN_1080P_SCALE=r'scale=trunc(min(max(iw\,ih*a)\,min(1920\,1080*a))/2)*2:trunc(min(max(iw/a\,ih)\,min(1920/a\,1080))/2)*2'
HDR10_TAGS = 'setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc'
HDR10_TONEMAP = 'tonemapx=tonemap=hable:desat=0:peak=100:t=bt709:m=bt709:p=bt709:format=yuv420p'
STATIC_HDR_METADATA = {'mastering display metadata', 'content light level metadata'}
def single(arguments,names):
    matches=[i for i,value in enumerate(arguments) if value in names]
    if len(matches)!=1 or matches[0]+1>=len(arguments):return None
    return matches[0],arguments[matches[0]+1]
def split_filters(chain):
    result=[];part=[];quote=None;escaped=False
    for char in chain:
        if escaped:part.append(char);escaped=False;continue
        if char=='\\':part.append(char);escaped=True;continue
        if char in ("'",'"'):
            if quote==char:quote=None
            elif quote is None:quote=char
        if char==',' and quote is None:result.append(''.join(part));part=[]
        else:part.append(char)
    if escaped or quote is not None:raise ValueError('Unterminated filter quoting')
    result.append(''.join(part));return result

def selected_audio(args, streams):
    """Resolve Jellyfin's numeric maps. Check all tracks for other syntax."""
    maps = [args[i + 1].removesuffix('?') for i, value in enumerate(args[:-1])
            if value == '-map']
    if maps and all(re.fullmatch(r'0:[0-9]+', value) for value in maps):
        indices = {int(value.split(':')[1]) for value in maps}
        return [stream for stream in streams if stream['index'] in indices]
    return streams


def hdr10_filter(filters, stream):
    if (stream.get('color_range'), stream.get('color_primaries'), stream.get('color_space')) != (
            'tv', 'bt2020', 'bt2020nc'):
        return None
    # Container durations can round nominal 24 fps slightly upward.
    for key, limit in (('r_frame_rate', 24), ('avg_frame_rate', Fraction(603,25))):
        try:
            if not 0 < Fraction(stream[key]) <= limit:
                return None
        except (ValueError, KeyError, TypeError, ZeroDivisionError):
            return None
    if any(item.get('side_data_type', '').lower() not in STATIC_HDR_METADATA
           for item in stream.get('side_data_list', [])):
        return None
    if filters and filters[0] == HDR10_TAGS:
        filters = filters[1:]
    if (len(filters) != 2 or filters[0] not in (JELLYFIN_1080P_SCALE, 'scale=1920:1080')
            or filters[1] not in (HDR10_TONEMAP, HDR10_TONEMAP + ':range=tv')):
        return None
    return HDR10_TONEMAP + ':range=limited:apply_dovi=0'


def route(arguments,stream,main10_vic=False,*,audio_streams=(),hdr10=False):
    args=list(arguments)
    if any(value in args for value in ('-hwaccel','-init_hw_device','-filter_hw_device','-filter_complex','-lavfi')):
        return None
    source=single(args,('-i',));encoder=single(args,('-c:v','-codec:v','-c:v:0','-codec:v:0'))
    if not source or not encoder or encoder[1]!='libx264':return None
    if stream.get('codec_name')!='hevc' or stream.get('profile') not in ('Main','Main 10'):return None
    bits=10 if stream.get('pix_fmt')=='yuv420p10le' else 8 if stream.get('pix_fmt')=='yuv420p' else 0
    if not bits or stream.get('profile')!=('Main 10' if bits==10 else 'Main'):return None
    width,height=stream.get('width',0),stream.get('height',0)
    if not isinstance(width,int) or not isinstance(height,int) or not (144<=width<=3840 and 144<=height<=2160) or (width|height)&7:return None
    pq = stream.get('color_transfer') == 'smpte2084'
    if pq:
        output = single(args,('-f',))
        if not (hdr10 and main10_vic and bits==10 and (width,height)==(3840,2160)
                and output and output[1]=='hls'):
            return None
    elif stream.get('color_transfer') not in (None,'unknown','bt709') or stream.get('side_data_list'):return None
    if stream.get('field_order') not in (None,'unknown','progressive'):return None
    audio_encoders = set()
    for index,value in enumerate(args):
        if not value.startswith(('-c:a','-codec:a')):continue
        if index+1>=len(args):return None
        if args[index+1]=='libfdk_aac':
            # Jellyfin prefers FDK. For bitrate-only AAC-LC jobs, keep
            # the channel count that Jellyfin negotiated with the client.
            bitrate=single(args,('-ab','-b:a','-b:a:0'))
            channels=single(args,('-ac','-ac:a','-ac:a:0'))
            profile=single(args,('-profile:a','-profile:a:0'))
            private=('-vbr','-afterburner','-signaling','-latm','-eld_sbr','-eld_v2','-header_period')
            if any(arg.split(':',1)[0] in private for arg in args):return None
            if not channels or channels[1] not in ('1','2','6','8') or (profile and profile[1]!='aac_low'):return None
            ceiling = 640000 if channels[1] in ('6', '8') else 512000
            if not bitrate or not bitrate[1].isdigit() or not 48000<=int(bitrate[1])<=ceiling:return None
            args[index+1]='aac'
        if args[index+1] not in ('aac','copy','ac3','flac','pcm_s16le'):return None
        audio_encoders.add(args[index+1])
    # The small HEVC binary does not have every audio decoder. Leave jobs
    # decoding unsupported tracks to the complete Jellyfin FFmpeg.
    if '-an' not in args and audio_encoders != {'copy'}:
        if any(track.get('codec_name') not in AUDIO_DECODERS
               for track in selected_audio(args, audio_streams)):
            return None
    # Preserve the requested graph except for an explicitly reviewed scale.
    vf=single(args,('-vf','-filter:v','-filter:v:0'))
    if sum(value in ('-vf','-filter:v','-filter:v:0') for value in args)>1:return None
    allowed={'scale','format','setparams','setsar','fps','setpts','trim','null'}
    try:filters=split_filters(vf[1]) if vf else []
    except ValueError:return None
    if not pq and any(value.split('=',1)[0] not in allowed for value in filters):return None
    af=single(args,('-af','-filter:a','-filter:a:0'))
    if sum(value in ('-af','-filter:a','-filter:a:0') for value in args)>1:return None
    try:audio_filters=split_filters(af[1]) if af else []
    except ValueError:return None
    if any(value.split('=',1)[0] not in {'volume','aformat','asetpts','apad','atrim','aresample','anull'} for value in audio_filters):return None
    scale_mode = preflight_filter = None
    profile = 'Main10 decode' if bits==10 else 'Main8 decode'
    if pq:
        mapped = hdr10_filter(filters, stream)
        if not mapped:
            return None
        args[vf[0]+1] = mapped
        preflight_filter = mapped
        # The benchmarked filter uses two workers. Keep an explicit user setting.
        if '-filter_threads' not in args:
            args[:0] = ['-filter_threads','2']
            source = source[0]+2, source[1]
        scale_mode, profile = '2', 'HDR10 to 1080p SDR'
    elif (bits==8 or main10_vic and 'format=yuv420p' in filters) and (width,height)==(3840,2160) and vf:
        scale=[i for i,value in enumerate(filters) if value==JELLYFIN_1080P_SCALE or re.fullmatch(r'scale=(?:w=)?1920:(?:h=)?1080(?::flags=(?:bilinear|fast_bilinear|area|bicubic))?',value)]
        if len(scale)==1:
            # Other scale operations may rely on the original dimensions.
            if sum(value.startswith('scale=') for value in filters)!=1:return None
            del filters[scale[0]];args[vf[0]+1]=','.join(filters) if filters else 'null'
            scale_mode, profile = '1', ('Main10' if bits==10 else 'Main8')+' VIC1080p SDR'
    args[source[0]:source[0]]=['-xerror','-threads','1','-max_pixels','8388608','-shield_nvdec','1']+(['-shield_scale1080',scale_mode] if scale_mode else [])
    return dict(arguments=args,scale1080=bool(scale_mode),scale_mode=scale_mode,
                preflight_filter=preflight_filter,profile=profile)
