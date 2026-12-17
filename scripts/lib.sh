# Shared helpers for scripts/*.sh. Source it; don't run it.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=../config.sh
source "$ROOT/config.sh"
# Your own settings go on top, in config.local.sh, which git ignores. It's
# shell, trusted like config.sh.
if [[ -f $ROOT/config.local.sh ]]; then
  source "$ROOT/config.local.sh"
fi
log()  { printf '\033[1;34m==>\033[0m %s\n' "$*" >&2; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

# Explicit build profiles may override defaults without changing config.local.sh.
# This is trusted shell, just like config.local.sh.
SHIELD_CONFIG_OVERRIDE=${SHIELD_CONFIG_OVERRIDE:-$ROOT/debian/config.sh}
if [[ -n $SHIELD_CONFIG_OVERRIDE ]]; then
  [[ -f $SHIELD_CONFIG_OVERRIDE ]] || die "missing build profile: $SHIELD_CONFIG_OVERRIDE"
  source "$SHIELD_CONFIG_OVERRIDE"
fi

need() {
  local c
  for c in "$@"; do
    command -v "$c" >/dev/null || die "missing command '$c' (run debian/host-setup.sh)"
  done
}

# The commit config.sh pins for source $1
source_commit() {
  local entry name url commit
  for entry in "${SOURCES[@]}"; do
    IFS='|' read -r name url commit <<<"$entry"
    if [[ $name == "$1" ]]; then
      echo "$commit"
      return
    fi
  done
  die "no source named '$1' in config.sh"
}
