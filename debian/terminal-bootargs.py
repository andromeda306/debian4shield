#!/usr/bin/env python3
"""Encode a runtime logging unit for systemd 257; no rootfs changes/network."""
import base64
from pathlib import Path

unit = Path(__file__).resolve().parent / "diagnostic/shield-log-sync.service"
credential = base64.b64encode(unit.read_bytes()).decode("ascii")
print("systemd.wants=shield-log-sync.service "
      "systemd.set_credential_binary=systemd.extra-unit.shield-log-sync.service:" + credential)
