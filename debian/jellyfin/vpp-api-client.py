"""Private-namespace client supplied by the explicit hardware harness."""
import urllib.request,json,time,secrets,subprocess,pathlib,hashlib
base='http://127.0.0.1:8096'
header={'Content-Type':'application/json','Authorization':'MediaBrowser Client="ShieldLab", Device="PrivateLab", DeviceId="isolated-vpp", Version="1"'}
def call(path,data=None,method=None):
 raw=None if data is None else json.dumps(data).encode()
 try:
  r=urllib.request.urlopen(urllib.request.Request(base+path,data=raw,headers=header,method=method),timeout=15)
  b=r.read();return json.loads(b) if b else None
 except urllib.error.HTTPError as e:raise RuntimeError(str(e)+' '+e.read().decode()[:1000])
call('/Startup/Configuration',{'ServerName':'Shield VPP lab','UICulture':'en-US','MetadataCountryCode':'US','PreferredMetadataLanguage':'en'},'POST')
password=secrets.token_urlsafe(24)
call('/Startup/User',{'Name':'LabAdmin','Password':password},'POST')
call('/Startup/Complete',{},'POST')
a=call('/Users/AuthenticateByName',{'Username':'LabAdmin','Pw':password},'POST')
header['Authorization']+=', Token="'+a['AccessToken']+'"';uid=a['User']['Id']
print('LAB_AUTH=true',flush=True)
from urllib.parse import quote
call('/Library/VirtualFolders?name=VppLab&collectionType=movies&refreshLibrary=true&paths='+quote(MEDIA,safe=''),{'LibraryOptions':{'EnableInternetProviders':False,'EnableRealtimeMonitor':False,'PathInfos':[{'Path':MEDIA}]}},'POST')
print('LAB_FOLDERS='+json.dumps(call('/Library/VirtualFolders')),flush=True)
for i in range(60):
 if i==5:call('/Library/Refresh',{},'POST')
 all_items=call('/Items?Recursive=true&Fields=Path,MediaSources,MediaStreams&Limit='+str(100+i)+'&UserId='+uid)['Items']
 items=[x for x in all_items if x.get('Path','').endswith('/VIC Performance Fixture.mp4')]
 if items and lab_video_ready(items[0]):
  print('LAB_ITEMS='+json.dumps(items),flush=True);break
 time.sleep(2)
else:raise RuntimeError('source item or stream metadata not ready: '+json.dumps(all_items))
encoding=call('/System/Configuration/encoding')
encoding.update({'HardwareAccelerationType':'vaapi','VaapiDevice':'/dev/dri/renderD128','EnableHardwareEncoding':False,'HardwareDecodingCodecs':['h264'],'EncoderPreset':'ultrafast','EncodingThreadCount':4,'EnableTonemapping':False,'EnableVppTonemapping':False,'TranscodingTempPath':TRANSCODES})
call('/System/Configuration/encoding',encoding,'POST')
item=items[0];itemid=item['Id'];source=item['MediaSources'][0]['Id']
from urllib.parse import urlencode,urljoin
def encoding_workers():
 workers=subprocess.run(['pgrep','-P',str(SERVER_PID),'-x','ffmpeg'],capture_output=True,text=True)
 assert workers.returncode in (0,1),workers.stderr
 active=[]
 for worker in workers.stdout.split():
  try:arguments=pathlib.Path('/proc',worker,'cmdline').read_bytes()
  except FileNotFoundError:continue
  if TRANSCODES.encode() in arguments:active.append(worker)
 return active
def stop_encoding(play_session):
 before=len(encoding_workers())
 call('/Videos/ActiveEncodings?'+urlencode({'DeviceId':'isolated-vpp','PlaySessionId':play_session}),method='DELETE')
 for wait in range(20):
  if not encoding_workers():return before
  time.sleep(0.25)
 raise RuntimeError('FFmpeg remained after encoding stop')
play_session=secrets.token_hex(12)
for label,offset in ([('cancel',0),('start',0),('forward',12),('backward',4),('restart',0)] if SESSION_TEST else [('start',0)]):
 if label=='restart':play_session=secrets.token_hex(12)
 query=urlencode({'api_key':a['AccessToken'],'UserId':uid,'MediaSourceId':source,'DeviceId':'isolated-vpp','PlaySessionId':play_session,'VideoCodec':'h264','VideoBitrate':20000000,'Width':1920,'Height':1080,'MaxWidth':1920,'MaxHeight':1080,'AllowVideoStreamCopy':'false','EnableAutoStreamCopy':'false','SegmentContainer':'ts','SegmentLength':4,'MinSegments':1,'TranscodeReasons':'VideoResolutionNotSupported'})
 url=base+'/Videos/'+itemid+'/master.m3u8?'+query
 playlist=urllib.request.urlopen(urllib.request.Request(url,headers=header),timeout=30).read().decode()
 print('LAB_MASTER='+playlist.replace(a['AccessToken'],'REDACTED'),flush=True)
 media=next(x for x in playlist.splitlines() if x and not x.startswith('#'))
 mediaurl=urljoin(url,media)
 playlist=urllib.request.urlopen(urllib.request.Request(mediaurl,headers=header),timeout=30).read().decode()
 print('LAB_PLAYLIST='+playlist.replace(a['AccessToken'],'REDACTED'),flush=True)
 segments=[x for x in playlist.splitlines() if x and not x.startswith('#')]
 assert segments,'no HLS segments'
 selected=segments[offset//4:offset//4+(1 if label=='cancel' else 2)]
 assert len(selected)==(1 if label=='cancel' else 2),'seek segment count'
 before_stop=None
 for segment in selected:
  content=urllib.request.urlopen(urllib.request.Request(urljoin(mediaurl,segment),headers=header),timeout=30).read()
  assert len(content)>10000
  print('LAB_SEGMENT_BYTES='+str(len(content)),flush=True)
  destination=pathlib.Path(TRANSCODES).parent/'received.ts';destination.write_bytes(content)
  if label=='cancel':
   before_stop=stop_encoding(play_session);assert before_stop>0,'cancellation did not observe an active encoder'
  probe=subprocess.check_output(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_read_frames','-of','json',str(destination)],text=True,timeout=20)
  stream=json.loads(probe)['streams'][0]
  assert stream['codec_name']=='h264' and stream['width']==1920 and stream['height']==1080 and int(stream['nb_read_frames'])>0,stream
  print('LAB_PROBE='+json.dumps(stream),flush=True)
  destination.unlink()
 if SESSION_TEST:
  if before_stop is None:before_stop=stop_encoding(play_session)
  print('LAB_SESSION='+json.dumps({'event':label,'offset_seconds':offset,'segments':len(selected),'workers_before_stop':before_stop,'workers_after_stop':0}),flush=True)
  for temporary in pathlib.Path(TRANSCODES).iterdir():
   if temporary.is_file() and not temporary.is_symlink():temporary.unlink()
print('LAB_HLS_RECEIVED=true',flush=True)


if HEVC_EXPECTED:
 stop_encoding(play_session)
 for fixture in HEVC_EXPECTED:
  bits=fixture['bits'];filename='HEVC Main'+str(bits)+' Fixture.mp4'
  for retry in range(20):
   listing=call('/Items?Recursive=true&Fields=Path,MediaSources&Limit='+str(200+retry)+'&UserId='+uid)['Items']
   matching=[x for x in listing if x.get('Path','').endswith('/'+filename)]
   if matching:break
   time.sleep(1)
  else:raise RuntimeError('HEVC fixture not indexed')
  item=matching[0];query=urlencode({'Static':'true','MediaSourceId':item['Id'],'DeviceId':'isolated-vpp'})
  address=base+'/Videos/'+item['Id']+'/stream.mp4?'+query
  whole=urllib.request.urlopen(urllib.request.Request(address,headers=header),timeout=15).read(1024*1024+1)
  assert hashlib.sha256(whole).hexdigest()==fixture['video_sha256'],'static HEVC delivery changed file'
  response=urllib.request.urlopen(urllib.request.Request(address,headers=dict(header,Range='bytes=0-255')),timeout=15)
  partial=response.read(257)
  assert response.status==206 and response.headers['Content-Range'].startswith('bytes 0-255/') and partial==whole[:256]
  assert not encoding_workers(),'HEVC static delivery spawned an encoder'
  print('LAB_HEVC_DELIVERY='+json.dumps({'bits':bits,'bytes':len(whole),'sha256':hashlib.sha256(whole).hexdigest(),'range_status':response.status,'encoding_workers':0,'scope':'byte-identical file delivery, not client playback or hardware decode'}),flush=True)
