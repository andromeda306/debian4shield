#!/usr/bin/env bash
set -euo pipefail
DEBIAN_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export SHIELD_CONFIG_OVERRIDE="$DEBIAN_DIR/config.sh"
source "$DEBIAN_DIR/../scripts/lib.sh"
