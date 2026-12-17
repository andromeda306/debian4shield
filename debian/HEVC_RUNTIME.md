# Optional HEVC implementation

The implementation is now stream-driven: FFmpeg parses ordinary MP4/HEVC
input and sends picture parameters, slices and references to a reusable Tegra
DRM runtime. No fixture data or picture arrays are embedded in this path.

The package is installed on the running Shield at `/opt/shield-hevc` through a
versioned symlink. System FFmpeg remains intact; the running Jellyfin service
now explicitly selects the adapter with user approval.
No reboot, recovery-slot operation or USB rewrite is needed for this userspace
package on the already-running matching VIC kernel.

## Use it

For a regular FFmpeg job with hardware HEVC decoding:

```bash
/opt/shield-hevc/bin/ffmpeg-direct -threads 1 -shield_nvdec 1 \
  -i /srv/media/input.mp4 -c:v libx264 -preset ultrafast -c:a aac \
  /srv/media/output.mp4
```

For SDR Main8 or capability-enabled Main10 3840x2160 to1920x1080, add `-shield_scale1080 1` **before `-i`**.
That runs NVDEC and VIC, downloads only1080p and returns normal FFmpeg frames.
Main10 requires a manifest with `main10_vic_scaling: true`; its explicit SDR
conversion truncates low2 significant bits before2-tap scaling to8-bit output.
Without the scaler, Main10 returns full-precision10-bit frames. No HDR tone map.
See MAIN10_SCALING.md for quality and full2878-frame35.712fps transcode evidence;
see RESOURCE_POLICY.md before enabling background image extraction.
Encoding is CPU x264; there is no NVENC claim. Use the external media filesystem
for full output files rather than the small root filesystem. Existing files
are not overwritten without FFmpeg's explicit `-y`.

`ffmpeg-direct` sets the private library path, reviewed VIC flags and fail-fast
`-xerror`. The decoder requires one thread. Ordinary CPU decoding is available
by omitting `-shield_nvdec`; private options are shown by
`ffmpeg-direct -h decoder=hevc`.

## Jellyfin adapter

Optional FFmpeg path: `/opt/shield-hevc/bin/ffmpeg`. Keep Jellyfin's hardware
acceleration setting at **None**: this adapter injects the custom decoder into
supported ordinary HEVC/libx264 jobs. It does not masquerade as standard VAAPI.

The adapter preserves Direct Play/remux and delegates queries, non-HEVC,
unsupported graphs/codecs and HDR/Dolby Vision to the installed FFmpeg. For
Main8 literal4K->1080p scale filters it selects VIC and removes only that CPU
scale operation; other filters remain. Main10 decode preserves10-bit precision;
its scale/conversion remains software. Common audio filters/encoders are
supported; subtitle burning/complex graphs retain the full installed binary.

A short parser/driver admission pass runs before creating output. Unsupported
startup inputs fall back to installed FFmpeg; errors after output starts fail
fast rather than restarting an already-served stream. A changed artifact or
unreviewed kernel also selects the installed path. `SHIELD_HEVC_DISABLE=1`
forces delegation; restoring Jellyfin's original FFmpeg path is the normal
rollback. No account, login key or machine identity is included.

The actual live Jellyfin service is now configured with user approval. Its HTTP
API served the original HEVC file byte-for-byte and forced 4K Main8 to1080p HLS
through NVDEC, VIC and CPU x264; the received segment independently probed as
H2641920x1080. A subsequent12-second real-footage clip passed96-frame HLS delivery and
forward8s/backward4s/restart sessions, with independent segment decoding and
zero remaining test workers after cancellation. This is still bounded evidence,
not long-session/concurrent production acceptance. The adapter recognizes Jellyfin's observed escaped aspect-preserving
1080p expression only for exact4K Main8 source geometry.

The diagnostic boot still carries systemd.mask=jellyfin.service; a runtime unit
in /run/systemd/system.control deliberately bypasses it until reboot. Persistent
server-profile deployment remains separate. Current live encoding uses HWA none,
x264 ultrafast/4 threads, no HDR. Startup uses shield-without-thp; the matching
service drop-in is staged in future images. No account or token is baked in.

## Scope and resource policy

Current kernel: `7.3.3-shield-vic-test`, Tegra210, existing render node/firmware.
The package never loads drivers or changes clocks, firmware or boot configuration.

Implemented: Main/Main10 4:2:0, one base-layer VCL slice per picture, short-term
before/after/following RPS retention, I/P/B handling, SAO, WPP and deblocking.
Up to4 retained short-term pictures for Main8 or Main10 are admitted. The
five-surface pool is checked against the unchanged128MiB surface budget;
4K P010 uses124723200 bytes.
Tiles, custom scaling lists, PCM, long-term references, multilayer/range/SCC
extensions, midstream dimensions/depth changes and unsupported profiles refuse
explicitly. The adapter keeps a CPU startup fallback for those cases.

The runtime reuses a bounded surface pool, <=4MiB bitstream buffer, <=32MiB
scratch and the existing allocation budget. Each submission has a2s fence
wait and fault latch; successful frames do not create per-frame logs. Sessions
are no longer tied to sample frame counts. `-shield_max_frames N` is an optional
diagnostic limit; default0 uses per-job resource bounds. Old driver/experiment
caps remain unchanged. Long-session/concurrent production acceptance is pending.

Hardware evidence for this implementation:

- Main8 ordinary MP4,8 I/P frames: every planar CPU-reference byte equal.
- Main10 ordinary MP4,8 reference frames: all10-bit CPU-reference bytes equal.
- Main8 B/WPP/SAO/deblocking input,8 frames: CPU-exact display-order output.
- Main8 ordinary4K MP4 with VIC1080p: correct output geometry, CPU-area PSNR
  54.46dB Y/40.22dB UV. This is not byte-exact scaling or sustained throughput.
- Installed adapter HLS output: GPU routing confirmed and output independently
  decoded/probed; temporary output removed and kernel log unchanged.

## Build and next-image integration

```bash
python3 debian/build-ffmpeg-hevc.py build/<fresh-ffmpeg-output>
python3 debian/prepare-hevc-runtime-addon.py \
  --build build/<fresh-ffmpeg-output> --output build/<fresh-addon-output>
```

The builder uses the cached hash-pinned FFmpeg8.1.3 archive, NVIDIA public MIT
picture header, reviewed mainline GEM code and signed/pinned Debian ARM64 x264
inputs. No NVIDIA account/download or proprietary L4T userspace is needed.
Internal FFmpeg hooks are version-specific and fail on changed source anchors.
The adapter delegates functionality outside its supported build to the full
installed FFmpeg, rather than replacing that system binary.

For an image build, set:

```bash
export DEBIAN_HEVC_RUNTIME_ADDON="$PWD/build/hevc-long-20261117/addon-audio/shield-hevc-runtime.tar.gz"
export DEBIAN_HEVC_USE_FOR_JELLYFIN=yes
```

The ordinary runtime staging hook then installs only optional `/opt` assets and
selects the adapter in the staged `/etc/default/jellyfin`. It refuses to replace
an existing custom FFmpeg selection. With the second variable omitted it stages
assets only. With explicit Jellyfin selection, staging also writes the tested
CPU x264 ultrafast/4-thread, HWA-none/no-HDR configuration and a tegra_drm module
load file. It never loads drivers on the host. Build the opt-in server payload
with `bash debian/build-boot.sh supported-vic-server`: it removes only the
Jellyfin mask and tegra_drm modprobe blacklist from the reviewed VIC test tree.
`python3 debian/check-vic-server-payload.py` validates the paired payload.
Neither command flashes hardware. Other boot defaults remain unchanged. Use the
matching reviewed VIC kernel/modules for acceleration; other kernels retain
CPU fallback. Staging is not a new hardware-boot acceptance result.

For a live package install, `install-hevc-runtime-ssh.py --install-on-shield`
uses authenticated SSH, root-headroom checks, payload hashes and a new versioned
`/opt` directory. Replacing the managed symlink requires the exact previous
archive SHA256 via `--replace-link-from`; old versions are preserved. It does
not alter Jellyfin settings or the default FFmpeg.

## Real-footage delivery checkpoint (2026-11-17)

A host-encoded12-second section of the user's moving4K sample exercises Main8,
B pictures, open GOP/CRA entry, WPP and references (ultrafast disables SAO;
separate short SAO acceptance remains recorded). All24 full-resolution
hardware frame hashes equal CPU decoding. Full288-frame VIC output completed
cleanly; a48-frame4.004-second seek exactly matches continuous frames96–143.
The CRA fix skips only unavailable ST_FOLL placeholders, never unavailable
current prediction references. Startup admission now reproduces the input seek.

Cached chroma download avoids byte-wise reads from WC/GEM memory. All288
optimized frames equal the prior VIC output; elapsed15.387s ->11.671s,
24.678fps including hashing versus18.717fps previously. This short clip clears
its source24fps decode/scale rate narrowly; A separate288-frame NVDEC/VIC plus CPU x264 run completed in10.354s
(27.815fps),277557248 peak cgroup bytes and40C. That run outputs to null;
live HLS delivery/seek separately passed, but long-session throughput, arbitrary
HEVC encodes and concurrent production use retain separate acceptance. No general4K30/60 or HDR claim.

Bounded commands (explicit `--run-on-shield` required):
`debian/benchmark-hevc-ssh.py` measures decode/VIC/CPU or VIC+x264 using the
installed optional package. `--hash-frames` streams hashes with bounded memory;
`--encode` adds the observed Jellyfin x264 options. `debian/jellyfin/hevc-api-client.py`
requires `--run-live-test`, hash-pinned input on stdin and a private volatile
API token; it creates/removes only its test library and checks worker teardown.
Do not put tokens in command-line arguments or reusable images.

`debian/backup-jellyfin-ssh.py --backup-live` creates a private online SQLite and
configuration backup under a fresh build directory, then checks extraction and
SQLite integrity in a disposable restore tree. It does not stop the service or
restore over live state. Configuration must stay unchanged during collection;
multiple databases do not constitute one atomic cross-database snapshot. Backup
archives contain account/session/device state and must stay out of images/git.

## Longer stream and Android TV preparation (2026-11-17)

Full unlooped120.036583s real footage, locally re-encoded Main8 and SDR Main10
with SAO/WPP/B2/ref2/open GOP, both completed2878 hardware-decoded frames.
Main8 NVDEC/VIC/CPUx264 to null:28.948fps,~281MiB peak/45C. Main10 full4K10-bit
decode/download only:9.349fps,~373MiB/43.5C with stable post-warmup memory.
Both depths'24-frame mid/end seek output equals CPU references; Main10 first24
frames and significant low bits also match. Source footage was8-bit H264, so
this is not native10-bit-camera/HDR coverage or broad HEVC conformance.

Actual Jellyfin audio+text compatibility:1080p H264/stereoAAC48kHz HLS,
initial A/V timestamp offset21.3ms, external SRT->VTT and24s/8s/restart segments
independently decoded, no workers afterward. Jellyfin's bitrate-only stereo
libfdk_aac request maps narrowly to the built native AAC encoder so video stays
NVDEC/VIC. FDK private/VBR/HE/ELD modes and unreviewed channel counts retain CPU
fallback. AAC encoder output is not bit-identical to FDK. Human lip-sync and
subtitle rendering in the actual Android TV client remain separate.

Concurrency passed one GPU-assisted transcode plus two LAN Direct Play range
streams:323601004 byte-exact bytes/88 requests/~48s. Maximum sampled API114ms,
web34ms,SSH414ms. This is a bounded mixed workload, not a Gigabit saturation or
24-hour guarantee. VM media tests separately passed SMB upload/download and
missing-drive refusal; physical media/Wi-Fi and attended deployment remain open.

Main10 GPU scaling is now explicitly high priority: review Tegra210 VIC format/
layout support for P010 and SDR conversion before prototype jobs. Current VIC
wrapper only implements NV12/ARGB input; Main8 success alone establishes no
P010 capability. Goal: avoid full4K10-bit CPU readback, then measure4K->1080p.
HDR tone mapping, Dolby Vision and hardware encoding remain separate.
