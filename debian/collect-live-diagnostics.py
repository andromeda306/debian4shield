#!/usr/bin/env python3
"""Read-only Shield evidence to stdout; no device ioctls, probes or stress tests.

Run as root over SSH. Output is PRIVATE: addresses, boot IDs and device metadata
are included, but passwords, keys, Wi-Fi profiles and media are not collected.
Never opens watchdog devices, MMIO, I2C or internal eMMC block devices.
"""
import base64
import glob
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time

LIMIT = 4 * 1024 * 1024


def read_file(name, binary=False):
    try:
        with open(name, "rb") as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            return {"error": "exceeds capture limit"}
        if binary:
            return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                    "base64": base64.b64encode(data).decode()}
        return data.decode(errors="replace")
    except OSError as error:
        return {"error": str(error)}


def command(args):
    try:
        result = subprocess.run(args, capture_output=True, timeout=20)
        return {"returncode": result.returncode,
                "stdout": result.stdout[:LIMIT].decode(errors="replace"),
                "stderr": result.stderr[:65536].decode(errors="replace"),
                "truncated": len(result.stdout) > LIMIT}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"error": str(error)}


def main():
    if os.geteuid() != 0:
        raise SystemExit("Run as root for readable kernel/thermal metadata; no hardware changes are made")
    commands = [
        ["uname", "-a"], ["findmnt", "--json"],
        ["lsblk", "--json", "--tree", "--bytes", "-o", "PATH,TYPE,MODEL,TRAN,SIZE,FSTYPE,LABEL,PARTLABEL,UUID,PARTUUID,MOUNTPOINTS,RO"],
        ["dmesg", "--color=never"], ["journalctl", "-b", "--no-pager", "-o", "short-monotonic"],
        ["journalctl", "--list-boots", "--no-pager"], ["journalctl", "--disk-usage"],
        ["systemctl", "--failed", "--no-pager"], ["systemctl", "list-jobs", "--no-pager"],
        ["systemctl", "show", "-p", "RuntimeWatchdogUSec", "-p", "RebootWatchdogUSec"],
        ["systemctl", "show", "darcy-thermal-guard", "ssh", "shield-web-console", "smbd", "jellyfin",
         "-p", "Id", "-p", "ActiveState", "-p", "SubState", "-p", "NRestarts", "-p", "MemoryCurrent"],
        ["systemctl", "cat", "systemd-networkd-wait-online.service"],
        ["systemd-analyze", "time"], ["systemd-analyze", "critical-chain"],
        ["ip", "-details", "-statistics", "link"], ["ip", "-brief", "address"],
        ["ip", "route", "show", "table", "all"], ["networkctl", "--no-pager", "list"],
        ["resolvectl", "status"], ["ethtool", "enp1s0"], ["ethtool", "-i", "enp1s0"],
        ["ethtool", "-S", "enp1s0"], ["iw", "dev"], ["rfkill", "list"],
        ["lspci", "-nnk"], ["lsusb", "-t"], ["lsmod"], ["df", "-h"], ["free", "-h"],
        ["ps", "-eo", "pid,comm,stat,etimes,pcpu,pmem,rss"],
        ["dpkg-query", "-W"],
    ]
    files = ["/proc/cmdline", "/proc/version", "/proc/uptime", "/proc/meminfo",
             "/proc/pressure/cpu", "/proc/pressure/memory", "/proc/pressure/io",
             "/proc/interrupts", "/proc/modules", "/proc/swaps", "/proc/sys/kernel/dmesg_restrict",
             "/etc/fstab", "/etc/os-release", "/proc/device-tree/model", "/proc/device-tree/compatible",
             "/etc/systemd/network/20-wired.network", "/etc/systemd/network/30-wifi.network",
             "/etc/systemd/journald.conf.d/10-bounded.conf", "/etc/systemd/system.conf.d/10-watchdog.conf"]
    patterns = [
        "/sys/class/thermal/thermal_zone*/type", "/sys/class/thermal/thermal_zone*/temp",
        "/sys/class/thermal/thermal_zone*/policy", "/sys/class/thermal/thermal_zone*/trip_point_*",
        "/sys/class/thermal/cooling_device*/type", "/sys/class/thermal/cooling_device*/cur_state",
        "/sys/class/thermal/cooling_device*/max_state", "/sys/class/hwmon/hwmon*/name",
        "/sys/class/hwmon/hwmon*/fan*_input", "/sys/class/hwmon/hwmon*/pwm[0-9]",
        "/sys/class/hwmon/hwmon*/pwm*_enable", "/sys/class/hwmon/hwmon*/temp*_input",
        "/sys/class/hwmon/hwmon*/in*_input", "/sys/class/hwmon/hwmon*/curr*_input",
        "/sys/class/watchdog/watchdog*/identity", "/sys/class/watchdog/watchdog*/timeout",
        "/sys/class/watchdog/watchdog*/state", "/sys/class/watchdog/watchdog*/bootstatus",
        "/sys/class/watchdog/watchdog*/nowayout",
        "/sys/devices/system/cpu/cpufreq/policy*/scaling_*",
        "/sys/devices/system/cpu/cpufreq/policy*/cpuinfo_*",
        "/sys/devices/system/cpu/cpu*/cpuidle/state*/name",
        "/sys/devices/system/cpu/cpu*/cpuidle/state*/disable",
        "/sys/devices/system/cpu/cpu*/cpuidle/state*/usage",
        "/sys/bus/usb/devices/*/power/control", "/sys/bus/usb/devices/*/power/runtime_status",
        "/sys/bus/usb/devices/*/idVendor", "/sys/bus/usb/devices/*/idProduct",
        "/sys/bus/pci/devices/*/power/control", "/sys/bus/pci/devices/*/power/runtime_status",
        "/sys/bus/pci/devices/*/current_link_speed", "/sys/bus/pci/devices/*/current_link_width",
        "/sys/bus/pci/devices/*/aer_dev_correctable", "/sys/bus/pci/devices/*/aer_dev_nonfatal",
    ]
    for pattern in patterns:
        files.extend(glob.glob(pattern))
    report = {"scope": "read-only live Shield; no hardware settings changed",
              "captured_unix_time": time.time(), "architecture": platform.machine(),
              "commands": {" ".join(args): command(args) for args in commands},
              "files": {name: read_file(name) for name in sorted(set(files))},
              "blobs": {name: read_file(name, binary=True) for name in ["/sys/firmware/fdt", "/proc/config.gz"]}}
    samples = []
    for index in range(3):
        sample = {name: read_file(name) for pattern in ["/sys/class/thermal/thermal_zone*/temp",
                  "/sys/class/hwmon/hwmon*/fan*_input", "/sys/class/hwmon/hwmon*/pwm[0-9]"] for name in glob.glob(pattern)}
        samples.append({"time": time.time(), "values": sample})
        if index < 2:
            time.sleep(3)
    report["idle_samples"] = samples
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
