# Standard VAAPI processing checkpoint — 2026-11-16

PASS: the installed Jellyfin FFmpeg now runs its normal scale_vaapi filter with
an isolated opt-in userspace driver. No custom FFmpeg executable,filter change,
kernel change,firmware change or global installation is required for this test.
This is a bounded driver prototype,not production Jellyfin enablement.

## Interface and supported subset

The separate backend exposes VAProfileNone/VAEntrypointVideoProc only when
SHIELD_VIC_VPP_TEST=1,SHIELD_VIC_HALF_TEST=1 andSHIELD_VIC_BILINEAR_TEST=1.
It accepts one complete progressive NV12 surface3840x2160 to1920x1080,
default/fast bilinear filtering and unchanged colour/range/chroma properties.
Crops,rotation,mirroring,blends,reference processing,HDR metadata,additional
outputs,other filters,sizes and colour conversion are rejected before VIC work.
The advertised input/output dimensions and format reflect those limits.

Processing uses the existing reviewed VIC command path,tiled decoder input and
linear VPP output. Successful completion updates the output's layout state;
NVDEC refuses writing tiled data into that linear surface. Parameter rectangles
are consumed at RenderPicture,not retained as caller pointers. Source/target
allocations are held by shared references,then checked again at EndPicture.
Malformed/repeated batches and removed/mapped surfaces fail before submission.
The existing decoder codec,allocation,fault/status and2400-job guards remain;
VPP retains a2304-output per-context ceiling. Long movies are not supported by
this diagnostic contract. Advanced capability/query completeness and broader
codec/geometry conformance remain separate gates.

The normal FFmpeg chain is:

```text
-hwaccel vaapi -hwaccel_output_format vaapi
-vf scale_vaapi=w=1920:h=1080:format=nv12:mode=fast,hwdownload,format=nv12
-c:v libx264 -preset ultrafast -crf 23
```

Encoding here is CPU x264,not NVENC. VPP does not add an encode entrypoint.

## Readback investigation

The first standard path worked but measured25.8fps hybrid vs21.0fps CPU control.
A first attempt copied linear output through two workers into a CPU shadow while
still allocating a GPU VAImage for each download. Pixels were exact,but results
showed no improvement:25.1fps hybrid,23.4fps without encode. That experiment is
preserved as negative evidence;do not describe it as a successful optimization.

FFmpeg creates/destroys a VAImage for each readback. The final fast option also
makes those1080p images CPU-backed at CreateImage,so it avoids the unnecessary
GPU image allocation/mapping/lifetime. The image's bounded,padded CPU storage
has a payload-budget lease;at most2workers copy visible rows from the completed
linear VPP surface. Padding stays initialized. Normal MapBuffer/UnmapBuffer and
DestroyImage lifetimes are retained. The default legacy image path is unchanged.

Enable only with SHIELD_VIC_VPP_FAST_DOWNLOAD=1. Diagnostic
SHIELD_VIC_VPP_TRACE=1 emits a per-frame cpu_image=1 marker;the bounded hardware
harness requires those markers to prove it exercised this path. Captured stderr
is stored on the development host,not an unbounded service log on the Shield.
The fast mode is restricted to the standard pipeline,not scale_shield.

## Hardware evidence

Installed FFmpeg SHA256:
8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1.
Final candidate SHA256:
ceb0e22aedf8118db24bf6acfa91c179758a0240f837e909d65243d6fe534743.

Both standard readback versions produced8frames byte-exact to the previous
bilinear baseline:24,883,200bytes,SHA25695c48e77ed6d92dc0221e0359675f25df72942765c3e0ecceff1b611a549e967.
The final96-frame Matroska file independently decoded as H2641920x1080,
24000/1001fps,all96frames present. Short-file rate27.245fps,6,071,326bytes.
Lossy encoder visual quality and a target bandwidth were not acceptance tests.

480-frame nonrepeated section near40s,installed FFmpeg,final CPU-image candidate:

| Path | Overall fps |
|---|---:|
|GPU decode + standard VIC scale + CPU download|33.293|
|Same + CPU x264 ultrafast CRF23|31.234|
|CPU decode + area scale + CPU x264 control|21.045|

Both GPU runs validated482NVDEC submissions and481CPU-image download markers.
No new kernel faults;peak56.5C. These are one configured~20s source section,
null-muxer processing benchmarks. CPU area/VIC bilinear outputs are close but
not identical;no exhaustive CPU tuning,network throughput,long-term or arbitrary
file claim. This is distinct from the earlier custom-filter37.1fps checkpoint.

Postcheck:zero failed units,guards active,CPU43.5C,/tmpempty,2.5GiB rootfree,
VIC idle clock-gated and original installed8a705db0... driverunchanged. No worker
or monitoring process remains. Jellyfin/global libraries/config remain unchanged.

## Local verification and reproduction

PASS168 local tests46.068s. Actual ARM64 backend API test uses allocation/VIC
mocks only:capabilities,invalid-operation rejection,layout state,rectangle
lifetime,buffer mapping/destruction and CPU VAImage creation without any GEM
allocation. ARM64 memory tests cover padded planes,disjoint ranges,short buffers,
invalid worker counts and untouched padding/guards. Mocks never go to hardware.
The source adapter checks exact anchors in the preserved candidate and fails
when they change. Generated source reproduction and recorded hashes PASS.

```bash
python3 debian/build-decoder-vpp.py build/vic-research/<fresh-output>
```

Matching baseline inputs must remain intact;no build installs or loads anything.
The first adaptation rejected an ambiguous anchor before compilation;it was
changed to a scoped function anchor and rebuilt. Keep failed artifacts as evidence.

Explicit hardware test,after verified kernel/manual DRM activation and host-key
trust (no automatic Flash/Fastboot/device-disk action):

```bash
python3 debian/test-ffmpeg-vic-ssh.py --run-on-shield \
 --host shield@<address> --identity <private-key-path> \
 --known-hosts <authenticated-known-hosts> \
 --pipeline standard --fast-download \
 --driver build/vic-research/vpp-20261116/driver-cpu-image/tegra_drv_video.so \
 --clip build/vic-research/profile-20261116/section40.h264 \
 --stage encode --output build/vic-research/<fresh-receipt>
```

Use --stage benchmark for480-frame controls. All established thermal/time/frame/
file-size/space limits apply. --pipeline bridge still requires its explicit
private --ffmpeg input;the standard pipeline uses the installed executable and
records its hash. The binary hash is captured before temporary cleanup for both
modes. No reusable image includes keys or these new candidates yet.

Private evidence:build/vic-research/vpp-20261116/SUMMARY.json,driver-cpu-image/
BUILD.json,quality-cpu.log,encode-cpu-image/RESULT.json,benchmark-cpu-image/
RESULT.json,api-cpu-image.log,copy-cpu-image.log,local-tests-cpu-image.log and
postcheck.log. Older benchmark-fast is the unsuccessful shadow-only experiment.

Next:review remaining VPP capability/lifecycle completeness,then test Jellyfin's
actual generated command in an isolated instance. Do not enable acceleration
system-wide:other resolutions,HDR,HEVC,encoding,crash recovery and movie-length
runs are unproven and the diagnostic job caps deliberately remain.

## VPP configuration-query review — 2026-11-16

PASS: added the missing opt-in VideoProc QueryConfigAttributes response
(VAProfileNone, VideoProc, YUV420). Null outputs and disabled flags fail closed;
decoder configuration behavior is unchanged. ARM64 mocked API checks include
an untouched output sentinel. Fresh candidate SHA256
cfa801e8319a94db24402c66789f928c0337d7a3b2b9ad1d62508f9809b15d6c.
PASS 168 local tests (39.137s). PASS real installed-FFmpeg 96-frame GPU
scale/download plus CPU x264, independently decoded output; this short run is
regression evidence, not a new performance comparison. No global install.
Isolated Jellyfin initial probe: public info HTTP200 while startup API HTTP503.
That is NOT application readiness; lab was removed. Setup-API readiness and
actual Jellyfin-generated transcode acceptance remain in progress.
Private receipts: build/jellyfin-vpp-20261116/.
