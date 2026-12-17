# Main10 performance: next GPU-assisted processing task

User explicitly prioritized this after the longer-stream acceptance. Main10
hardware decode is correct on the tested two-minute SDR stream, but full4K
10-bit download/planar output is only9.349fps. Main8 can scale through VIC before
download and includes CPUx264 at28.948fps. These different paths motivate this
work; they do not by themselves isolate every stage's cost.

## Verified starting point

- Four retained reference pictures and current output fit five4K P010 surfaces:
  124723200 bytes, below the existing128MiB surface budget. No overclock or budget
  relaxation is needed for that accepted decode path.
- Current VIC wrapper implements NV12 and ARGB input only. Adding a P010 fourcc
  name alone would not establish correct hardware format, pitch, plane addresses
  or precision.
- Reviewed the user-provided Tegra X1 TRM DP-07225-001 v1.3p, sec15.3.12/Table51
  (pp704–706) and the pixel-format register enumeration around Table56/p721.
  These document8-bit YUV and packed10-bit RGB formats, but no P010/P016 or planar
  10-bit YUV entry was found. That is a concrete obstacle to a direct VIC P010
  submission, not proof that every GPU-assisted route is impossible. Do not
  invent an undocumented format number or assume later Tegra support applies.
- Extracted chapter/pages are private local research under
  build/main10-vic-research-20261117/, not vendored/copied into git. No new GPU
  command, kernel change or firmware write was performed for this investigation.

## Work through these gates

1. Measure NVDEC wait, tiled download and10-bit planar conversion separately
   with bounded summary counters. Confirm how much time can actually be saved.
2. Find primary evidence for a compatible pre-scaling conversion route. Options
   to assess include documented NVDEC display conversion, a proven format bridge
   into VIC, or a separate GPU conversion stage. Packed10-bit RGB support does
   not establish P010 support, nor a free conversion between those layouts.
3. As a near-term fallback, benchmark bounded multiworker tiled download and
   vectorized P010 unpacking while retaining full10-bit CPU-reference equality.
   This improves the implemented path even if direct VIC input is unavailable.
4. Prototype SDR4K Main10 ->1080p with an isolated opt-in implementation. Require
   exact decode references, range/plane/stride correctness, stated rounding or
   dithering policy and quantified conversion/scaling quality. Do not truncate
   samples accidentally or silently reinterpret P010 as NV12.
5. Measure real-content throughput, memory, temperatures and clean cancellation,
   then add conservative Jellyfin admission/fallback and package/image staging.

Keep the accepted decoder/CPU fallback usable throughout. A new3D/shader driver
profile, if needed, needs its own review and hardware gates. HDR transfer/gamut
conversion, HDR tone mapping, Dolby Vision and NVENC remain separate projects;
SDR10->8 conversion alone would not implement them.

Implementation caution: Table51's format-support "new index" values differ from
the actual PIXEL_FORMAT register enumeration in Table56. Use the register/ABI
value with primary-source cross-checks; do not copy a support-table index into
SlotPixelFormat. Existing tested NV12 value67 matches the register table.

## Implemented SDR byte-plane bridge — 2026-11-17

The register-format obstacle is bypassed with documented packed byte views,
not native P010 support. Build explicitly with `build-ffmpeg-hevc.py OUTPUT
--vic-main10`. Luma treats each P010 word as L8A8 and selects its high byte;
chroma treats each U/V pair as RGBA8 and selects the two high-byte channels
into RG8. Two separate VIC submissions scale these planes to1080p. Input BOs
and all full-precision NVDEC reference pictures remain unchanged.

Conversion policy is explicit: discard the low2 significant bits, then apply
VIC two-tap scaling. Output is8-bit SDR, with range/color metadata retained;
this is not dithering, HDR tone mapping, gamut conversion or native P010 VIC.
Packed format codes6/34 and output1/7 are the Table56 register enumeration.
Private fourcc markers never substitute for hardware register values.

Hardware evidence (`build/main10-performance-20261117/`):

- Identity luma/UV probes byte-exact; synthetic half-size planes differ by at
  most1 code value from CPU area scaling.
- Eight consecutive real Main10 frames: minimum52.956dB Y/57.483dB UV against
  independently CPU-decoded, high-byte-truncated and rounded2x2-area output.
- Twenty-four scaled frames after4.004s seek exactly match continuous output.
- Complete2878-frame unlooped Main10 SDR:28.066fps decode/VIC;35.712fps including
  CPUx264 ultrafast encoding;444551168 peak cgroup bytes and46.5C in encode run.
  Jobs include startup and use ordinary CPU frequency scaling, so these are
  observed whole-job rates, not isolated-engine comparisons or guaranteed rates.
- Main8 single-frame VIC hash unchanged;209 local regression tests PASS.

The optional manifest advertises `main10_vic_scaling` only for this build.
Jellyfin selects it only for admitted SDR Main10, exact3840x2160->1920x1080
and explicit `format=yuv420p`; other Main10 jobs retain full-precision decode
and software filtering. Startup admission tests the same scaling/seek path.
Installed system FFmpeg remains the unsupported-job/startup-failure fallback.
Actual Android TV visual/audio acceptance and HDR remain separate gates.
