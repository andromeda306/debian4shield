#!/usr/bin/env bash
# Configure only a staged filesystem. Live deployment is a separate action.
set -euo pipefail
target=$(realpath "${1:?staged root required}")
[[ $target != / && -f $target/etc/debian_version ]] || { echo 'Refuse non-staged root' >&2; exit 1; }
mkdir -p "$target/etc/systemd/system/timers.target.wants"
timer=../shield-storage-guard.timer
if [[ -f $target/usr/lib/systemd/system/shield-storage-guard.timer ]]; then
  timer=/usr/lib/systemd/system/shield-storage-guard.timer
fi
ln -sf "$timer" "$target/etc/systemd/system/timers.target.wants/shield-storage-guard.timer"
# Debian keeps legacy login-accounting stanzas in the main config. Add a
# size trigger there rather than introducing duplicate logrotate definitions.
python3 - "$target/etc" <<'PY_ACCOUNTING'
import re, sys
from pathlib import Path
etc = Path(sys.argv[1])
paths = [etc / 'logrotate.conf', *sorted((etc / 'logrotate.d').glob('*'))]
for path in paths:
    if not path.is_file():
        continue
    text = path.read_text()
    for name in ('wtmp', 'btmp', 'alternatives.log', 'wtmp.db'):
        pattern = r'(/var/log/' + re.escape(name) + r'\s*\{)([^}]*)(\})'
        def bound(match):
            body = re.sub(r'^\s*(?:maxsize|rotate)\s+[^\n]+', '', match[2], flags=re.M)
            limit = '8M' if name == 'wtmp.db' else '1M'
            return match[1] + body.rstrip() + '\n    maxsize ' + limit + '\n    rotate 2\n' + match[3]
        text = re.sub(pattern, bound, text)
    path.write_text(text)
PY_ACCOUNTING
# Vendor package defaults may change: replace their logrotate paths, not add
# duplicate definitions. Keep this service independent of optional packages.
if [[ -f $target/etc/jellyfin/logging.json ]]; then
  python3 - "$target/etc/jellyfin/logging.json" <<'PY'
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
config = json.loads(path.read_text())
# Official Jellyfin setting: avoid retaining24 full-resolution thumbnail frames.
# logging.json participates in application configuration with live reload.
# Preserve an operator's explicit setting.
if not any(key.casefold() == 'ffmpeg:imgextractperftradeoff' for key in config):
    section = next((key for key in config if key.casefold() == 'ffmpeg'), 'FFmpeg')
    options = config.setdefault(section, {})
    if not isinstance(options, dict):
        raise ValueError('FFmpeg configuration must be an object')
    if not any(key.casefold() == 'imgextractperftradeoff' for key in options):
        options['imgExtractPerfTradeoff'] = True
def visit(value):
    if isinstance(value, list):
        for item in value: visit(item)
    elif isinstance(value, dict):
        if value.get('Name') == 'File':
            value.setdefault('Args', {}).update(fileSizeLimitBytes=8388608,
                rollOnFileSizeLimit=True, retainedFileCountLimit=3)
        for item in value.values(): visit(item)
visit(config)
path.write_text(json.dumps(config, indent=2) + '\n')
PY
fi
if [[ -d $target/etc/jellyfin ]]; then
  python3 - "$target/etc/jellyfin/encoding.xml" <<'PY'
import os, sys
from pathlib import Path
import xml.etree.ElementTree as ET
path = Path(sys.argv[1])
tree = ET.parse(path) if path.exists() else ET.ElementTree(ET.Element('EncodingOptions'))
element = tree.getroot().find('TranscodingTempPath')
if element is None:
    element = ET.SubElement(tree.getroot(), 'TranscodingTempPath')
if not (element.text or '').strip():
    element.text = '/var/cache/jellyfin/transcodes'
    tree.write(path, encoding='utf-8', xml_declaration=True)
    identity = (path.parent / 'logging.json').stat() if (path.parent / 'logging.json').exists() else path.parent.stat()
    os.chown(path, identity.st_uid, identity.st_gid)
    os.chmod(path, 0o640)
elif element.text != '/var/cache/jellyfin/transcodes':
    print('Existing custom transcoding path preserved; review its separate storage limits', file=sys.stderr)
PY
fi
