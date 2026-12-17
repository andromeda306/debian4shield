"""Host-only packet-bounded progressive fixture policy; no codec activation."""
MAX_BYTES=2*1024*1024

def review(metadata,frames=8,codec='mpeg2video'):
    if codec not in ('mpeg2video','h264'):raise ValueError('Unsupported fixture codec')
    if type(frames) is not int or not 1<=frames<=16:raise ValueError('Frame budget must be 1..16')
    streams=metadata.get('streams',[])
    if len(streams)!=1:raise ValueError('Require a single video stream')
    stream=streams[0]
    if stream.get('codec_name')!=codec or stream.get('pix_fmt')!='yuv420p' or stream.get('field_order')!='progressive':
        raise ValueError('Require selected progressive 8-bit 4:2:0 codec subset')
    if codec=='h264' and stream.get('profile') not in ('Constrained Baseline','Baseline','Main','High'):
        raise ValueError('Unsupported H264 profile for host fixture review')
    width,height=stream.get('width',0),stream.get('height',0)
    if not isinstance(width,int) or not isinstance(height,int) or not 0<width<=1024 or not 0<height<=1024 or width%2 or height%2:
        raise ValueError('Require bounded even dimensions <=1024; not a hardware capability claim')
    def count(value):
        if type(value) is int:return value
        if isinstance(value,str) and value.isdecimal():return int(value)
        raise ValueError('Missing or malformed whole-input count')
    if count(stream.get('nb_read_packets'))!=frames or count(stream.get('nb_read_frames'))!=frames:
        raise ValueError('Whole-input packet and decoded-frame counts must match budget')
    pictures=metadata.get('frames',[])
    if len(pictures)!=frames or not pictures or pictures[0].get('key_frame')!=1:
        raise ValueError('Require complete frame metadata beginning with a keyframe')
    for picture in pictures:
        if (picture.get('width'),picture.get('height'))!=(width,height) or picture.get('interlaced_frame')!=0 or picture.get('repeat_pict')!=0 or picture.get('pict_type') not in ('I','P','B'):
            raise ValueError('Unsupported changing, interlaced, repeated or unknown picture')
    raw_bytes=width*height*3//2*frames
    if raw_bytes>MAX_BYTES:raise ValueError('Raw capture exceeds 2 MiB budget')
    return dict(codec=codec,width=width,height=height,frames=frames,packets=frames,raw_bytes=raw_bytes,
                expected_macroblocks=((width+15)//16)*((height+15)//16))
