#!/usr/bin/env bash
# Add the inspected Wi-Fi triplet to a clean reusable archive. No device access.
source "$(dirname "$0")/lib.sh"
need fakeroot python3 tar
out="$ROOT/build/debian"
[[ -f $out/rootfs.tar && ! -e $out/rootfs-wifi.tar ]] || die "need clean rootfs.tar and no rootfs-wifi.tar"
python3 - "$DEBIAN_WIFI_FIRMWARE_DIR" <<'PY'
import hashlib, json, pathlib, sys
root=pathlib.Path(sys.argv[1])
manifest=json.loads((root/'manifest.json').read_text())
for entry in manifest['files']:
    with (root/entry['name']).open('rb') as stream:
        actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if actual != entry['sha256']: raise SystemExit('Wi-Fi firmware checksum mismatch')
PY
export DEBIAN_FW_ROOT="$ROOT"
export DEBIAN_FW_SOURCE="$DEBIAN_WIFI_FIRMWARE_DIR"
fakeroot bash -euo pipefail -c '
  root=$DEBIAN_FW_ROOT
  source_dir=$DEBIAN_FW_SOURCE
  stage=$(mktemp -d "$root/build/debian/wifi-stage.XXXXXX")
  trap '\''rm -rf "$stage"'\'' EXIT
  tar --numeric-owner -xpf "$root/build/debian/rootfs.tar" -C "$stage"
  # Keep Debian-owned generic firmware intact. Darcy-specific overrides live
  # under board names; only its unowned generic NVRAM needs a generic file.
  if [[ -f $root/build/shield-wifi-layer/layer.tar ]]; then
    tar --numeric-owner -xpf "$root/build/shield-wifi-layer/layer.tar" -C "$stage" \
      --wildcards "usr/lib/firmware/*"
  fi
  while IFS="|" read -r name destination; do
    if [[ ! -e $stage/usr/lib/firmware/$destination && ! -L $stage/usr/lib/firmware/$destination ]]; then
      install -D -m 644 "$source_dir/$name" "$stage/usr/lib/firmware/$destination"
    fi
    for board in nvidia,p2894-0050-a04 nvidia,p2894-0050-a08; do
      install -D -m 644 "$source_dir/$name" "$stage/usr/lib/firmware/${destination%.*}.$board.${destination##*.}"
    done
  done <<EOF
fw_bcmdhd.bin|brcm/brcmfmac4354-sdio.bin
nvram_darcy_a00.txt|brcm/brcmfmac4354-sdio.txt
bcmdhd_clm_darcy.blob|brcm/brcmfmac4354-sdio.clm_blob
EOF
  install -m 644 "$source_dir/manifest.json" "$stage/usr/share/shield-build/wifi-firmware-manifest.json"
  printf "%s\n" "Darcy firmware/NVRAM/CLM supplied from inspected official 9.2.1 reference. Radio association and MAC identity require hardware validation." > "$stage/etc/shield/wifi-status"
  tar --numeric-owner -C "$stage" -cpf "$root/build/debian/rootfs-wifi.tar.partial" .
  mv "$root/build/debian/rootfs-wifi.tar.partial" "$root/build/debian/rootfs-wifi.tar"
'
echo "Prepared build/debian/rootfs-wifi.tar; input archive unchanged."
