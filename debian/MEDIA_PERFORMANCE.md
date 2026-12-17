# Shield media performance — 2026-11-08

Measured on the actual Shield, Linux 7.3.3-shield-candidate, Debian 13,
Jellyfin FFmpeg 8.1.3, four normal CPU cores. GPU/video acceleration was explicitly
not used. No firmware, boot slot, clocks or thermal thresholds were changed.

Both supplied files are about 120 seconds, H.264 High, 8-bit yuv420p, SDR BT.709,
23.976 fps, with AAC-LC stereo. 1080p.mp4 is 1920×1080, 48,370,931 bytes,
3.22 Mb/s overall. 4K.mp4 is 3840×2160, 146,659,383 bytes, 9.77 Mb/s overall.
Input hashes and detailed JSON/progress are in the private build/performance/
receipts. The copied inputs and both HTTP downloads matched the originals.

| Test | Frames | Measured fps | Playback-rate multiple | Peak temperature |
|---|---:|---:|---:|---:|
| 1080p decode | 720 | 119.3 | 4.98× | 54°C |
| 4K decode | 720 | 31.1 | 1.30× | 56°C |
| 1080p → 1080p x264 | 240 | 25.1 | 1.05× | 56°C |
| 4K → 1080p x264 | 240 | 13.5 | 0.56× | 57°C |

Decode tests cover the first ~30 seconds; encoding tests cover ~10 seconds.
They exclude audio, subtitles, HDR conversion, client rendering and long soak.

## Surround sound

Jellyfin can send the original multichannel track by Direct Play or audio
stream copy. The Android TV client and HDMI audio chain determine which
formats actually reach the receiver. Check the AVR's input display for
5.1 or 7.1. Keep multichannel output enabled and use the app's passthrough
override only for formats the receiver and TV connection support.
[Jellyfin codec support](https://jellyfin.org/docs/general/clients/codec-support/),
[Android TV playback settings](https://jellyfin.org/posts/androidtv-v0.20.0/).

The dev5 candidate keeps the client's requested 5.1 or 7.1 AAC-LC output
while the Shield accelerates supported SDR HEVC video. Stereo requests
retain their negotiated channel count. AC-3 5.1 output is also supported
by the existing optimized binary. Decoding selected DTS or TrueHD tracks
for conversion falls back to the complete Jellyfin FFmpeg. Direct Play
remains the path for supported Atmos bitstreams. AAC and AC-3 conversion
preserve channel audio within the selected layout, without Atmos objects.

The candidate passed ARM64 FFmpeg tests with distinct tones in each
channel, including the LFE. Android TV receiver playback still needs
an attended check. The default `debian/appliance/full.json` dev5 build
assembles the updated adapter from source and uses the existing locked
media archive for its native binaries.
The x264 tests use veryfast, CRF 23, four threads and a null muxer; encoding
runs, but encoded output quality/client compatibility were not validated.
The 1080p transcode has very little headroom; 4K software transcoding is below
realtime. Decoding alone is a different and cheaper workload.

Each job had a 1.2 GiB memory ceiling, a 60-second benchmark wall-time limit,
75-second outer service limit and a conservative 75°C thermal abort. All four
finished normally; highest observed temperature was 57°C. Tests write no video
output. Input copies were held in RAM-backed /tmp, not on the Debian root disk.

## Network delivery

Full-file HTTP transfers from the Shield to the WSL host measured 93.1 Mb/s
(1080p) and 92.7 Mb/s (4K), with full length and SHA256 verification. This is
roughly 29×/9.5× the respective average file bitrates, not a concurrent-stream
capacity guarantee. The server was a temporary Python HTTP server reading RAM;
this does not measure SSD speed, Jellyfin seeking, HLS or client playback.

The Shield reported 1000 Mb/s/full duplex and zero RX/TX errors. A local HTTP
read on the Shield exceeded 4.6 Gb/s from RAM. The approximately 93 Mb/s host
path therefore suggests a separate ~100 Mb/s bottleneck (PC/switch/cable/WSL
path), not a proven server CPU or Shield PHY limit. Its exact location is unknown.

An initial HTTP run was stopped prematurely and failed its integrity check;
it is discarded. The separate rerun completed both transfers with matching
lengths/hashes. CPU transcodes were not run concurrently with the valid network
measurement. Browser diagnostic checks during that run were low-volume.

## What this establishes

These files are promising Direct Play inputs: serving compressed bytes has
comfortable measured average-bandwidth headroom. CPU decode kept up in the
tested segments, but that does not prove HDMI/browser playback or a complete
Jellyfin session. The live Jellyfin service remains diagnostic-masked; the new
headless image starts Jellyfin and passed its real HTTP API check in ARM64 QEMU.
Actual Shield Jellyfin/client playback is the next hardware acceptance step.

There was no side-by-side Pi4B benchmark. Raspberry Pi documents H.264 hardware
decode up to 1080p60, while its 4K decode capability is H.265. Thus this 4K H.264
file does not fit that advertised 4K hardware path; this is a plausible lead,
not a diagnosis of the user's Pi. The 1080p sample is within its advertised
H.264 resolution/rate, so its stutter needs a separate pipeline investigation.
See the [official Pi4 specification](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/specifications/?variant=raspberry-pi-4-model-b-2gb).
If the original live streams use different codecs/transports than these MP4
samples, the tests do not establish their behaviour.
