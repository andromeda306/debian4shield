# Live debugging after deployment

SSH is the main live diagnostic channel once Linux networking works. The initial
image permits password SSH and console login as shield/shield with sudo. It is
CLI-only; Jellyfin has its own web interface. A desktop is not necessary for
SSH, headless EGL or compute, but actual GPU access must still be tested.

## Ordinary live checks

```bash
ssh shield@SHIELD_IP
sudo systemctl --failed
sudo journalctl -b -p warning
sudo journalctl -k -b -f
sudo journalctl -u jellyfin -f
sudo journalctl -u iwd -u systemd-networkd -b
ip -brief address
networkctl status
sudo iwctl device list
findmnt /
df -h /
free -h
```

Run `bash debian/inspect-running.sh` from a copied checkout for a general
snapshot. `bash debian/gpu-inspect.sh` inventories optional GPU APIs. It does
not establish acceleration or install software. Some optional commands may be
absent. Capture evidence privately: logs can contain IPs, SSIDs and device IDs.

Persistent journal is configured with 128 MiB storage and 14-day retention.
Use `sudo journalctl --list-boots` and `sudo journalctl -b -1` after a failed
boot. Journals may not capture a hang before root mounts, or a sudden power loss.
Avoid `/sys/kernel/debug/powergate` (known upstream oops). Do not use raw register
tools or manually force thermal guard thresholds during initial debugging.

## Which failures each channel covers

| Channel | Useful for | Limitation |
|---|---|---|
| SSH over Ethernet | Running system, services, logs and controlled experiments | Requires functional wired driver/link/network |
| SSH over Wi-Fi | Alternate route if Ethernet fails | Requires firmware, association, valid MAC and network |
| HDMI + USB keyboard | Local login and visible boot/U-Boot output | HDMI/kernel faults can remove output; photograph logs |
| Persistent journal | Previous userspace/kernel logs after root was mounted | Early failures and power loss may leave no record |
| ramoops/pstore + U-Boot log display | Previous kernel panic after warm reset | Needs actual reserved-memory/cboot validation; not reliable after power loss |
| Native Windows Fastboot/menu | Boot partition restoration using verified stock images | Not a shell into Linux and not a filesystem/Android backup |
| Physical UART | Potential future early-console route | Upstream has no established accessible serial port; do not assume availability |

Kernel config includes pstore/ramoops, kallsyms and debugfs. The project DTB
reserves ramoops memory and U-Boot can display the prior log. None of this was
validated on this a04 board by the VM. Netconsole is not enabled/configured;
kdump/kgdb and a remote early-boot console are not provided. Changing these
requires explicit configuration and hardware validation, not just another port.

Keep network administration available during GPU experiments and record the
baseline boot image/modules. A kernel/GPU hang may also kill SSH; it is not an
out-of-band recovery channel. The inherited watchdog path can stop in Fastboot
and currently cannot guarantee unattended return to Jellyfin.
