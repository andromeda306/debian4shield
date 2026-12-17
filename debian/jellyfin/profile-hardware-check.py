"""Private mount-namespace acceptance of a prepared add-on; no global install."""
import base64,hashlib,json,os,pathlib,shutil,subprocess,sys,tarfile,tempfile,time
P=pathlib.Path;request=json.load(sys.stdin)
assert set(request)=={'archive','clip'} and all(isinstance(v,str) and len(v)<45*1024*1024 for v in request.values())
assert os.uname().release=='7.3.3-shield-vic-test'
assert subprocess.check_output(['findmnt','-n','-o','FSTYPE','/tmp'],text=True).strip()=='tmpfs'
def guard():
 for name in ('darcy-thermal-guard','shield-storage-guard.timer'):assert subprocess.run(['systemctl','is-active','--quiet',name]).returncode==0
 temperatures=[int(x.read_text()) for x in P('/sys/class/thermal').glob('thermal_zone*/temp')];assert temperatures and max(temperatures)<70000
 return max(temperatures)
before=subprocess.check_output(['dmesg','--color=never']);peak=guard();units=[];results=[]
with tempfile.TemporaryDirectory(prefix='vpp-profile-',dir='/tmp') as temporary:
 p=P(temporary);p.chmod(0o755);archive=p/'addon.tar.gz';clip=p/'clip.mp4'
 archive.write_bytes(base64.b64decode(request['archive'],validate=True));clip.write_bytes(base64.b64decode(request['clip'],validate=True));clip.chmod(0o644)
 malformed=p/'malformed.mp4';malformed.write_bytes(b'not a media container\n');malformed.chmod(0o644)
 assert archive.stat().st_size<=8*1024*1024 and clip.stat().st_size<=32*1024*1024
 with tarfile.open(archive) as tar:
  members=tar.getmembers();assert len(members)<64 and sum(x.size for x in members)<=8*1024*1024
  for item in members:
   name=pathlib.PurePosixPath(item.name)
   assert not name.is_absolute() and '..' not in name.parts and (item.isfile() or item.isdir()) and not item.mode&0o7000
   assert item.name in ('opt','opt/shield-vpp-lab') or item.name.startswith('opt/shield-vpp-lab/')
  tar.extractall(p/'root',filter='data')
 profile=p/'root/opt/shield-vpp-lab';manifest=json.loads((profile/'manifest.json').read_text());assert manifest['quiet_proof'] and not manifest['default_service_changed']
 for name,sha in manifest['files'].items():assert hashlib.sha256((profile/name).read_bytes()).hexdigest()==sha
 script=r'''
import json,pathlib,subprocess,sys
clip=CLIP;case=CASE
command=['/opt/shield-vpp-lab/bin/ffmpeg','-nostdin','-hide_banner','-v','warning','-nostats','-threads','1','-hwaccel','vaapi','-hwaccel_output_format','vaapi','-i','file:'+clip,'-an','-vf','setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale_vaapi=w=1920:h=1080:format=nv12:extra_hw_frames=24,hwmap,format=nv12','-frames:v','96','-threads','4','-c:v','libx264','-preset','ultrafast','-crf','23','-maxrate','10625332','-bufsize','21250664','-force_key_frames','expr:gte(t,n_forced*4)','-sc_threshold','0','-f','hls','-hls_time','4','-hls_segment_type','mpegts','-hls_segment_filename','/var/cache/jellyfin/transcodes/test%d.ts','-hls_playlist_type','vod','-hls_list_size','0','-y','/var/cache/jellyfin/transcodes/test.m3u8']
expected=None
if case=='unbounded-storage-refused':expected='bounded RAM storage/headroom missing'
elif case=='duplicate-acceleration-refused':
 command[1:1]=['-hwaccel','none']
 expected='single unqualified hardware acceleration option'
elif case=='implicit-gpu-refused':
 index=command.index('-hwaccel');del command[index:index+2]
 expected='GPU filters require explicit reviewed VAAPI decoding'
elif case=='malformed-input-refused':
 command[command.index('-i')+1]='file:'+MALFORMED
 expected='Experimental VPP refused:'
elif case=='output-escape-refused':
 command[command.index('-hls_segment_filename')+1]='/tmp/escaped%d.ts'
 expected='Output must stay inside the bounded transcode directory'
elif case=='unsupported-filter-refused':
 command[command.index('-vf')+1]=command[command.index('-vf')+1].replace('w=1920:h=1080','w=1280:h=720')
 expected='Unreviewed Jellyfin VPP geometry/filter chain'
result=subprocess.run(command,capture_output=True,text=True,timeout=45)
if expected:
 assert result.returncode!=0 and expected in result.stderr,result.stderr
 assert 'Tegra VIC/NVDEC Driver initializing' not in result.stderr
 print('PROFILE_ROW='+json.dumps({'case':case,'before_driver_load':True}),flush=True)
else:
 assert result.returncode==0,result.stderr
 assert 'Tegra VIC/NVDEC Driver initializing' in result.stderr,result.stderr
 assert not any(x in result.stderr for x in ('H264_PROOF','NVDEC_STATUS','VPP_FAST_DOWNLOAD')),result.stderr
 probe=subprocess.check_output(['/usr/lib/jellyfin-ffmpeg/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_read_frames','-of','json','/var/cache/jellyfin/transcodes/test.m3u8'],text=True,timeout=20)
 stream=json.loads(probe)['streams'][0]
 assert stream['codec_name']=='h264' and stream['width']==1920 and stream['height']==1080 and int(stream['nb_read_frames'])==96,stream
 print('PROFILE_ROW='+json.dumps({'case':'bounded-profile-hls','decoded':stream,'stderr_bytes':len(result.stderr.encode()),'per_frame_trace':False}),flush=True)
'''
 try:
  for case in ('unbounded-storage-refused','duplicate-acceleration-refused','implicit-gpu-refused','malformed-input-refused','output-escape-refused','unsupported-filter-refused','bounded-profile-hls'):
   negative=case=='unbounded-storage-refused'
   unit='shield-profile-'+p.name.rsplit('-',1)[-1]+'-'+case;units.append(unit)
   tmpfs='/opt:rw,size=1M,mode=755 /var/cache/jellyfin/transcodes:rw,size='+('1G' if negative else '256M')+',mode=1777 /var/log/jellyfin:rw,size=32M,mode=1777'
   command=['systemd-run','--wait','--pipe','--collect','--unit='+unit,'--property=User=jellyfin','--property=SupplementaryGroups=video render','--property=NoNewPrivileges=yes','--property=PrivateNetwork=yes','--property=MemoryMax=1200M','--property=MemorySwapMax=0','--property=TasksMax=256','--property=RuntimeMaxSec=90','--property=TimeoutStopSec=10','--property=LimitCORE=0','--property=TemporaryFileSystem='+tmpfs,'--property=BindReadOnlyPaths='+str(profile)+':/opt/shield-vpp-lab','python3','-u','-c',script.replace('CLIP',repr(str(clip))).replace('CASE',repr(case)).replace('MALFORMED',repr(str(malformed)))]
   child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True);started=time.monotonic()
   try:
    while True:
     try:out,err=child.communicate(timeout=2);break
     except subprocess.TimeoutExpired:peak=max(peak,guard());assert time.monotonic()-started<105,'namespace test deadline'
    print(out+err,flush=True);assert child.returncode==0,'namespace test failed'
   finally:
    if child.poll() is None:child.kill();child.communicate()
   rows=[json.loads(x.split('=',1)[1]) for x in out.splitlines() if x.startswith('PROFILE_ROW=')];assert len(rows)==1;results+=rows
 finally:
  for unit in units:subprocess.run(['systemctl','stop',unit],capture_output=True)
 after=subprocess.check_output(['dmesg','--color=never']);assert after==before,'new kernel messages during profile acceptance'
print('PROFILE_RESULT='+json.dumps({'status':'PASS_PRIVATE_NAMESPACE','rows':results,'peak_millicelsius':peak,'temporary_directory_removed':not P(temporary).exists(),'global_install':False}),flush=True)
