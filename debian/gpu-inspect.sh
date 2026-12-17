#!/usr/bin/env bash
# Run on Linux for inventory only. Does not install packages, change clocks,
# load drivers, mount debugfs, access MMIO, or configure Jellyfin acceleration.
set -u
probe() {
  local program=$1
  shift
  printf '\n=== %s ===\n' "$program"
  if command -v "$program" >/dev/null 2>&1; then
    timeout 25 "$program" "$@" 2>&1 || printf 'Probe failed or timed out: %s\n' "$program"
  else
    printf 'Unavailable: %s\n' "$program"
  fi
}
printf 'GPU inventory only; advertised APIs/codecs do not prove hardware execution.\n'
uname -a
for file in /proc/device-tree/model /proc/device-tree/compatible; do
  if [[ -r $file ]]; then tr '\0' '\n' < "$file"; fi
done
printf '\n=== DRM devices ===\n'
for node in /sys/class/drm/card[0-9] /sys/class/drm/renderD*; do
  [[ -e $node ]] || continue
  printf '%s driver=%s\n' "$node" "$(readlink -f "$node/device/driver" 2>/dev/null)"
done
probe lsmod
probe eglinfo -B
probe vulkaninfo --summary
probe clinfo -l
ffmpeg=/usr/lib/jellyfin-ffmpeg/ffmpeg
if [[ -x $ffmpeg ]]; then
  probe "$ffmpeg" -hide_banner -hwaccels
else
  probe ffmpeg -hide_banner -hwaccels
fi
printf '\n=== Relevant kernel logs (permissions may restrict access) ===\n'
journalctl -k -b --no-pager -n 1200 2>/dev/null |
  grep -Ei 'nouveau|tegra.*drm|nvdec|nvenc|host1x|iommu|firmware|gpu.*fault' || true
printf '\nSoftware renderers such as llvmpipe/softpipe/lavapipe do not count as Shield GPU acceleration.\n'
printf 'No hardware video decode/encode or compute correctness test was performed.\n'
