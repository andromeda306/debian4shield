#!/usr/bin/env python3
"""Bounded live Jellyfin API acceptance. Reads private volatile auth; no setup.

Run only with --run-live-test under an outer timeout. Input JSON provides a
hash-pinned <=96MiB HEVC clip. Creates/removes only its temporary library.
"""
import base64,hashlib,json,pathlib,subprocess,sys,tempfile,time,urllib.request,urllib.error,threading
from urllib.parse import urlencode,urljoin
if sys.argv[1:]!=['--run-live-test']:raise SystemExit('Live API access requires --run-live-test')
P=pathlib.Path;request=json.load(sys.stdin);auth=json.loads(P('/run/shield-jellyfin-live/auth.json').read_text())
base='http://127.0.0.1:8096';device='shield-live-integration';uid=auth['user_id']
header={'Content-Type':'application/json','Authorization':'MediaBrowser Client="ShieldLiveIntegration", Device="Shield", DeviceId="'+device+'", Version="1", Token="'+auth['token']+'"'}
def call(path,data=None,method=None,raw=False,timeout=20):
 body=None if data is None else json.dumps(data).encode()
 try:r=urllib.request.urlopen(urllib.request.Request(base+path,data=body,headers=header,method=method),timeout=timeout)
 except urllib.error.HTTPError as error:raise RuntimeError(path.split('?',1)[0]+' '+str(error.code)+' '+error.read().decode()[:700])
 content=r.read();return content if raw else json.loads(content) if content else None
pid=subprocess.check_output(['systemctl','show','-p','MainPID','--value','jellyfin'],text=True).strip();assert int(pid)>0
cgroup=P('/sys/fs/cgroup/system.slice/jellyfin.service')
def events():return {k:int(v) for k,v in (line.split() for line in (cgroup/'memory.events').read_text().splitlines())}
pressure_before=events();sample_done=threading.Event();resource_samples=[]
def sample_resources():
 while not sample_done.is_set() and len(resource_samples)<360:
  row={'bytes':int((cgroup/'memory.current').read_text())};start=time.monotonic()
  try:
   with urllib.request.urlopen(base+'/System/Info/Public',timeout=2) as response:row['http']=response.status
  except Exception:row['http']=0
  row['http_seconds']=time.monotonic()-start;resource_samples.append(row);sample_done.wait(1)
sampler=threading.Thread(target=sample_resources,daemon=True);sampler.start()
before=subprocess.check_output(['dmesg','--color=never']);folder='Shield HEVC Integration';session='hevc-live-'+str(int(time.time()));created=False;result={};logs={}
def mounted(code):return subprocess.check_output(['nsenter','-t',pid,'-m','python3','-c',code],text=True,timeout=10)
prior=set(json.loads(mounted("import pathlib,json;print(json.dumps([x.name for x in pathlib.Path('/var/log/jellyfin').glob('*FFmpeg*')]))")))
with tempfile.TemporaryDirectory(prefix='shield-hevc-live-',dir='/var/lib') as temporary:
 media=P(temporary);media.chmod(0o755);source=media/'HEVC Live Integration.mp4';data=base64.b64decode(request['clip'],validate=True);assert len(data)<=96*1024*1024 and hashlib.sha256(data).hexdigest()==request['sha256'];source.write_bytes(data);source.chmod(0o644)
 subtitle=request.get('subtitle')
 if subtitle is not None:
  assert isinstance(subtitle,str) and len(subtitle.encode())<=8192
  sidecar=source.with_suffix('.eng.srt');sidecar.write_text(subtitle);sidecar.chmod(0o644)
 try:
  assert not any(x['Name']==folder for x in call('/Library/VirtualFolders'))
  # Mark ownership before mutation: a response timeout can follow server success.
  created=True
  images=bool(request.get('enable_image_extraction'))
  image_policy={'Type':'Movie','ImageFetchers':['Screen Grabber'] if images else [],'ImageFetcherOrder':['Screen Grabber'] if images else [],'DisabledImageFetchers':['Embedded Image Extractor'] if images else ['Embedded Image Extractor','Screen Grabber'],'ImageOptions':[{'Type':'Primary','Limit':1 if images else 0},{'Type':'Backdrop','Limit':0},{'Type':'Thumb','Limit':0}]}
  call('/Library/VirtualFolders?'+urlencode({'name':folder,'collectionType':'movies','refreshLibrary':'true','paths':str(media)}),{'LibraryOptions':{'TypeOptions':[image_policy],'EnableInternetProviders':False,'EnableRealtimeMonitor':False,'SaveLocalMetadata':False,'EnableChapterImageExtraction':False,'EnableTrickplayImageExtraction':False,'PathInfos':[{'Path':str(media)}]}},'POST',timeout=60)
  for attempt in range(60):
   if attempt==5:call('/Library/Refresh',{},'POST')
   items=call('/Items?'+urlencode({'Recursive':'true','Fields':'Path,MediaSources,MediaStreams','Limit':100+attempt,'UserId':uid}))['Items']
   match=[x for x in items if x.get('Path')==str(source)]
   if match:
    item=match[0];streams=item.get('MediaStreams') or (item.get('MediaSources') or [{}])[0].get('MediaStreams',[])
    if any(x.get('Type')=='Video' and x.get('Codec')=='hevc' for x in streams) and (not request.get('expect_audio') or any(x.get('Type')=='Audio' for x in streams)) and (subtitle is None or any(x.get('Type')=='Subtitle' for x in streams)):break
   time.sleep(2)
  else:raise RuntimeError('Live library did not expose complete video metadata')
  print('LIVE_SOURCE_INDEXED',flush=True)
  item_id=item['Id'];source_id=item['MediaSources'][0]['Id']
  static=call('/Videos/'+item_id+'/stream.mp4?'+urlencode({'Static':'true','MediaSourceId':source_id,'DeviceId':device}),raw=True)
  assert hashlib.sha256(static).hexdigest()==request['sha256'];result['direct_play_byte_identical']=True
  audio=[x for x in streams if x.get('Type')=='Audio'];text_subtitles=[x for x in streams if x.get('Type')=='Subtitle' and x.get('Codec') in ('subrip','srt')]
  if request.get('expect_audio'):assert audio,'Expected source audio stream'
  if subtitle is not None:
   assert text_subtitles,'Expected indexed text subtitle'
   subtitle_path='/Videos/'+item_id+'/'+source_id+'/Subtitles/'+str(text_subtitles[0]['Index'])+'/0/Stream.vtt'
   delivered=call(subtitle_path,raw=True).decode()
   assert delivered.startswith('WEBVTT') and 'Shield subtitle validation' in delivered
   result['external_subtitle_delivered']=True
  query=urlencode({'api_key':auth['token'],'UserId':uid,'MediaSourceId':source_id,'DeviceId':device,'PlaySessionId':session,'VideoCodec':'h264','VideoBitrate':20000000,'Width':1920,'Height':1080,'MaxWidth':1920,'MaxHeight':1080,'AllowVideoStreamCopy':'false','EnableAutoStreamCopy':'false','SegmentContainer':'ts','SegmentLength':4,'MinSegments':1,'AudioCodec':'aac','MaxAudioChannels':2,'SubtitleMethod':'External','TranscodeReasons':'VideoResolutionNotSupported'})
  master_url=base+'/Videos/'+item_id+'/master.m3u8?'+query
  master=call(master_url.removeprefix(base),raw=True).decode();entry=next(x for x in master.splitlines() if x and not x.startswith('#'))
  playlist_url=urljoin(master_url,entry);playlist=call(playlist_url.removeprefix(base),raw=True).decode();segments=[x for x in playlist.splitlines() if x and not x.startswith('#')];assert segments
  encoded=call(urljoin(playlist_url,segments[0]).removeprefix(base),raw=True);assert len(encoded)>10000
  with tempfile.TemporaryDirectory(prefix='hevc-live-received-',dir='/tmp') as received:
   target=P(received)/'received.ts';target.write_bytes(encoded)
   probe=json.loads(subprocess.check_output(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_read_frames','-of','json',str(target)],text=True,timeout=15))['streams'][0]
   if request.get('expect_audio'):
    av=json.loads(subprocess.check_output(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-show_streams','-show_entries','stream=codec_type,codec_name,start_time,duration,sample_rate,channels','-of','json',str(target)],text=True,timeout=15))['streams']
    video=next(x for x in av if x['codec_type']=='video');audio_output=next(x for x in av if x['codec_type']=='audio')
    delta=abs(float(video['start_time'])-float(audio_output['start_time']))
    assert audio_output['codec_name']=='aac' and delta<.150,(audio_output,delta)
    result['audio']=dict(codec='aac',channels=audio_output['channels'],sample_rate=audio_output['sample_rate'],initial_av_offset_seconds=delta)
    subprocess.run(['/usr/lib/jellyfin-ffmpeg/ffmpeg','-nostdin','-v','error','-xerror','-i',str(target),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
  assert probe['codec_name']=='h264' and probe['width']==1920 and probe['height']==1080 and int(probe['nb_read_frames'])>=1,probe
  result.update(hls_segment_bytes=len(encoded),output=probe)
  def workers():
   found=[]
   for process in P('/proc').glob('[0-9]*'):
    try:args=(process/'cmdline').read_bytes().split(b'\0')
    except (OSError,ProcessLookupError):continue
    if args and b'ffmpeg' in args[0] and any(str(source).encode() in arg for arg in args[1:]):found.append(process.name)
   return found
  def wait_stopped():
   for attempt in range(50):
    if not workers():return
    time.sleep(.1)
   raise RuntimeError('Test transcode worker remained after cancellation')
  seeks=[]
  for offset in request.get('seek_seconds',[]):
   assert 0<=offset<=120
   call('/Videos/ActiveEncodings?'+urlencode({'DeviceId':device,'PlaySessionId':session}),method='DELETE')
   wait_stopped()
   # Dynamic HLS seeking selects a playlist segment, not StartTimeTicks.
   seek_query=query
   seek_master=base+'/Videos/'+item_id+'/master.m3u8?'+seek_query
   content=call(seek_master.removeprefix(base),raw=True).decode()
   child_url=urljoin(seek_master,next(x for x in content.splitlines() if x and not x.startswith('#')))
   content=call(child_url.removeprefix(base),raw=True).decode()
   segment_entries=[x for x in content.splitlines() if x and not x.startswith('#')]
   index=int(offset//4);assert index<len(segment_entries)
   segment_url=urljoin(child_url,segment_entries[index])
   payload=call(segment_url.removeprefix(base),raw=True)
   with tempfile.TemporaryDirectory(prefix='hevc-live-seek-',dir='/tmp') as received:
    target=P(received)/'received.ts';target.write_bytes(payload)
    # Decode every received frame, not just metadata/header inspection.
    subprocess.run(['/usr/lib/jellyfin-ffmpeg/ffmpeg','-nostdin','-v','error','-xerror','-i',str(target),'-map','0:v:0','-map','0:a?','-f','null','-'],check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
   seeks.append({'offset_seconds':offset,'segment_bytes':len(payload),'independently_decoded':True,'workers_before_next_session_checked':True})
  result['seek_sessions']=seeks
  if images:
   artwork=call('/Items/'+item_id+'/Images')
   result['primary_image_generated']=any(x.get('ImageType')=='Primary' for x in artwork)
   assert result['primary_image_generated'],'Image extraction was enabled but no primary image was generated'
 finally:
  print('LIVE_LOAD_STOP',flush=True)
  try:call('/Videos/ActiveEncodings?'+urlencode({'DeviceId':device,'PlaySessionId':session}),method='DELETE')
  except Exception as error:result['stop_error']=str(error)
  if 'wait_stopped' in locals():wait_stopped();result['workers_after_stop']=0
  if created:call('/Library/VirtualFolders?'+urlencode({'name':folder,'refreshLibrary':'false'}),method='DELETE',timeout=60)
  new_files=set(json.loads(mounted("import pathlib,json;print(json.dumps([x.name for x in pathlib.Path('/var/log/jellyfin').glob('*FFmpeg*')]))")))-prior
  for name in sorted(new_files):
   text=mounted("import pathlib;print(pathlib.Path('/var/log/jellyfin',"+repr(name)+").read_text(errors='replace')[-50000:])")
   logs[name]=text.replace(auth['token'],'REDACTED')
sample_done.set();sampler.join(timeout=3);pressure_after=events()
result['resource_health']={'samples':len(resource_samples),'peak_cgroup_bytes':max((x['bytes'] for x in resource_samples),default=0),'max_public_http_seconds':max((x['http_seconds'] for x in resource_samples),default=0),'http_failures':sum(x['http']!=200 for x in resource_samples),'memory_high_events':pressure_after['high']-pressure_before['high'],'oom_kills':pressure_after['oom_kill']-pressure_before['oom_kill']}
if request.get('require_no_memory_throttle'):
 assert result['resource_health']['samples']>=2 and result['resource_health']['memory_high_events']==0 and result['resource_health']['oom_kills']==0 and result['resource_health']['http_failures']==0,result['resource_health']
result.update(kernel_unchanged=subprocess.check_output(['dmesg','--color=never'])==before,media_removed=not P(temporary).exists(),service_active=subprocess.run(['systemctl','is-active','--quiet','jellyfin']).returncode==0,logs=logs)
result['gpu_routed']=any('Shield HEVC NVDEC active:' in text for text in logs.values());result['vic_profile']='Main10 VIC1080p' if request.get('expect_main10_vic') else 'Main8 VIC1080p';result['vic_routed']=any(result['vic_profile'] in text for text in logs.values())
assert result['gpu_routed'] and result['vic_routed'],'Live Jellyfin did not route both NVDEC and VIC; inspect new transcode logs'
result['status']='PASS_LIVE_JELLYFIN_DIRECT_PLAY_AND_HEVC_HLS';print('LIVE_RESULT='+json.dumps(result),flush=True)
