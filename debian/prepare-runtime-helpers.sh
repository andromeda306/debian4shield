#!/usr/bin/env bash
# Build one tiny ARM64 process launcher; never changes the running host policy.
source "$(dirname "$0")/lib.sh"
need python3 sha256sum
out="$ROOT/build/runtime-helpers"
src="$DEBIAN_DIR/runtime/without-thp.c"
if [[ -f $out/BUILD-METADATA.json ]]; then
  python3 - "$src" "$out" <<'PY'
import hashlib, json, sys
from pathlib import Path
source, out = map(Path, sys.argv[1:])
metadata = json.loads((out / 'BUILD-METADATA.json').read_text())
for path, key in [(source, 'source_sha256'), (out / 'shield-without-thp', 'binary_sha256')]:
    if hashlib.sha256(path.read_bytes()).hexdigest() != metadata[key]:
        raise SystemExit('Runtime helper changed; preserve the cache before rebuilding')
PY
  (cd "$out" && sha256sum -c SHA256SUMS >/dev/null)
  exit 0
fi
[[ ! -e $out ]] || die "partial runtime helper cache exists; preserve it before retrying"
mkdir -p "$out"
compiler=aarch64-linux-gnu-gcc
if [[ $(uname -m) == aarch64 ]]; then compiler=cc; fi
need "$compiler"
"$compiler" -Os -Wall -Wextra -Werror -Wl,--build-id=none -s "$src" -o "$out/shield-without-thp"
python3 - "$src" "$out" <<'PY'
import hashlib, json, struct, sys
from pathlib import Path
source, out = map(Path, sys.argv[1:])
binary = (out / 'shield-without-thp').read_bytes()
assert binary[:4] == b'\x7fELF' and struct.unpack_from('<H', binary, 18)[0] == 183, 'Need AArch64 helper'
metadata = {'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'binary_sha256': hashlib.sha256(binary).hexdigest(),
            'architecture': 'aarch64', 'scope': 'per-process THP flag only; exec preserves PID/environment/fds'}
(out / 'BUILD-METADATA.json').write_text(json.dumps(metadata, indent=2) + '\n')
PY
(cd "$out" && sha256sum shield-without-thp BUILD-METADATA.json > SHA256SUMS)
