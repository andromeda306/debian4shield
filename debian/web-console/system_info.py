"""Cached read-only system information, independent of HTTP/authentication."""
import asyncio
import json
import os
from pathlib import Path
import platform
import socket
import time

import media_storage
import network_info
from console_process import command, read_text


def appliance_identity(path=Path('/usr/lib/shield/appliance-release.json'), kernel=None):
    """Read bounded package-declared identity; never infer updater/slot health."""
    try:
        with path.open('rb') as source:
            raw=source.read(4097)
        if len(raw)>4096:
            raise ValueError('Oversized release metadata')
        data=json.loads(raw)
        if type(data.get('schema')) is not int or data['schema']!=1 or data.get('product')!='debian-shield':
            raise ValueError('Unsupported release metadata')
        fields=('version','suite','architecture','board','kernel')
        if any(not isinstance(data.get(name),str) or not 0<len(data[name])<=128 or not data[name].isprintable() for name in fields):
            raise ValueError('Invalid release field')
        return dict(status='package-declared',**{name:data[name] for name in fields},
                    kernel_matches=data['kernel']==(kernel or platform.release()),
                    update_status='not-implemented')
    except FileNotFoundError:
        return {'status':'unmanaged','update_status':'not-implemented'}
    except (OSError,ValueError,TypeError,AttributeError):
        return {'status':'invalid','update_status':'not-implemented'}


async def system_snapshot(username):
    memory = {}
    for line in read_text("/proc/meminfo").splitlines():
        key, value = line.split(":", 1)
        memory[key] = int(value.strip().split()[0]) * 1024
    disk = os.statvfs("/")
    temperatures = []
    for zone in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):
        try:
            temperatures.append({"name": read_text(zone / "type"),
                                 "celsius": int(read_text(zone / "temp")) / 1000})
        except ValueError:
            continue
    services = ["ssh", "systemd-networkd", "darcy-thermal-guard", "jellyfin", "smbd"]
    network, states, media, clients = await asyncio.gather(
        command("ip", "-j", "address"),
        command("systemctl", "show", "--no-pager", "--property=Id,ActiveState,LoadState,SubState,Result",
                *(s + ".service" for s in services), accept_failure=True),
        asyncio.to_thread(media_storage.inspect), network_info.snapshot())
    service_states = {}
    service_details = {}
    for block in states.strip().split("\n\n"):
        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if "Id" in fields:
            service_states[fields["Id"].removesuffix(".service")] = fields.get("ActiveState", "unknown")
            service_details[fields['Id'].removesuffix('.service')] = fields
    try:
        interfaces = [{"name": n["ifname"], "state": n.get("operstate", "UNKNOWN"),
                       "addresses": [a["local"] for a in n.get("addr_info", [])],
                       **network_info.link_details(n['ifname'])}
                      for n in json.loads(network or "[]")]
    except (ValueError, KeyError):
        interfaces = []
    return {
        "hostname": socket.gethostname(), "kernel": platform.release(),
        "appliance": appliance_identity(),
        "architecture": platform.machine(), "username": username,
        "uptime_seconds": float(read_text("/proc/uptime", "0").split()[0]),
        "load": list(os.getloadavg()),
        "memory": {"total": memory.get("MemTotal", 0), "available": memory.get("MemAvailable", 0)},
        "disk": {"total": disk.f_blocks * disk.f_frsize, "available": disk.f_bavail * disk.f_frsize,
                 "low_space": disk.f_bavail * disk.f_frsize < 805306368,
                 "media_processing_stopped": Path('/run/shield-storage-guard/low-space').exists()},
        "temperatures": temperatures, "interfaces": interfaces,
        "services": {s: service_states.get(s, "unknown") for s in services},
        "service_details": service_details,
        "jellyfin_diagnostic_mask": 'systemd.mask=jellyfin.service' in read_text('/proc/cmdline').split(),
        "network": clients,
        "media": media,
    }


class SystemInfo:
    """Coalesce all browser polls into one bounded snapshot per five seconds."""
    def __init__(self, username, load=None):
        self.username = username
        self.load = load or (lambda: system_snapshot(username))
        self.value = None
        self.updated = 0
        self.lock = asyncio.Lock()

    async def get(self):
        async with self.lock:
            if self.value is None or time.monotonic() - self.updated >= 5:
                self.value = await self.load()
                self.updated = time.monotonic()
            return self.value

