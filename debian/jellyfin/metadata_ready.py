"""Readiness for this bounded H264 lab, separate from mere library-item existence."""
def lab_video_ready(item):
 streams=item.get('MediaStreams') or (item.get('MediaSources') or [{}])[0].get('MediaStreams',[])
 return any(stream.get('Type')=='Video' and stream.get('Codec')=='h264' and stream.get('Width')==3840 and stream.get('Height')==2160 for stream in streams)
