# Media transfers and persistent logs

The bring-up image includes Debian Samba, with one authenticated share:
`\\<Shield-IP>\Media`, username/password `shield` / `shield`. Open this path
directly in Windows Explorer; network discovery is not required. SMB2/3 uses
TCP 445. NetBIOS, printer sharing and the AD controller are disabled. Samba's
password is separate from the Linux password; change it with
`sudo smbpasswd shield`. The initial password seed is root-only and deleted
after first-boot account creation. Reusable images contain no Samba SID/passdb
or SSH host/login keys. Production builds can provide `DEBIAN_SAMBA_PASSWORD`
explicitly; key-only mode has no implicit Samba password.

## Register the media filesystem

**The share stays unavailable until a separate ext4 filesystem is registered.**
The Debian root filesystem, including a bind mount of it, is refused. This may
be an SSD or a separate partition on the same physical drive. A directory on
the root filesystem is insufficient. Formatting/repartitioning a physical drive
requires its own review and approval; none of these helpers formats a drive.

Inspect `lsblk -f` and identify the intended existing ext4 partition carefully.
After mounting that partition at `/srv/media`, run:

```sh
sudo shield-configure-media --uuid <UUID-of-the-mounted-media-filesystem>
```

This checks the mounted UUID, block-device identity and separation from root,
creates `/srv/media/library` if needed, sets **only that directory** to
`root:media`, mode 2770, and enables its UUID-pinned mount and Samba service.
Use `/srv/media/library` as the Jellyfin library path. The `shield` and
`jellyfin` accounts share the `media` group. Existing nested files are not
recursively changed; review their permissions if importing existing media.

The web console's media panel shows the filesystem source, actual/registered
UUID, physical parent drive(s), model, transport, capacity and free space.
Missing or unregistered storage is shown explicitly. CLI equivalent:
`python3 /usr/local/lib/shield/media_storage.py`.

Samba checks storage before startup and before accepting each share connection.
It binds its lifetime to `srv-media.mount`. The root disk's underlying
`/srv/media` directory has mode 00000, and contains no fallback library. If the
SSD is absent, the mount job times out after ten seconds while Debian continues
booting. Samba stays unavailable. Never unplug mounted storage as a normal
workflow: stop transfers, then `sudo systemctl stop srv-media.mount`. That also
stops Samba. After reconnecting a registered drive, start `srv-media.mount`.

For a previously deployed Debian Shield system, the standalone add-on installer
is `sudo bash install-samba.sh --install` after extracting the verified add-on.
It installs signed Debian packages and prompts for a Samba password. Run it
before mounting media so the root directory can be protected; an unprotected
already-mounted directory is deliberately refused. The updated image already
includes the configuration and needs no add-on installation.

## Previous-boot evidence

Journald stores logs persistently on the USB root: maximum 128 MiB, 16 MiB per
journal file, with 512 MiB disk free-space reservation. Age-based deletion is
disabled during bring-up: the actual RTC starts far in the past, and NTP's large
forward jump could otherwise age out early evidence. Size caps remain in force.
Runtime journals are capped at 32 MiB. Normal sync interval is five seconds; the
supported-terminal diagnostic additionally flushes/syncs every second. Limits
apply to journald, not every application's independent log files; this does not
replace disk-space monitoring. Samba sends logs to the journal.

`shield-capture-boot.service` also preserves the kernel ring buffer after root
mount and module loading. Current/previous snapshots are limited to 2 MiB each
under `/var/lib/shield-bootlogs/`. Read them with sudo. They complement the
journal but cannot record a failure before root mounts. The initial diagnostic
kernel snapshot was recovered live through `sudo dmesg --color=never`.

The authenticated web console offers **Download boot log** and **Previous boot
log** (last 1,500 entries). For complete evidence over SSH/local console:

```sh
sudo journalctl --list-boots
sudo journalctl -b -1 --no-pager > previous-boot.log
sudo journalctl -k -b -1 --no-pager > previous-kernel.log
sudo journalctl --disk-usage
```

Preserve the current physical USB journals and `/var/lib/systemd/pstore` before
reimaging it. An abrupt journal ending does not prove shutdown or its cause;
USB/power loss can prevent the final messages from reaching disk. Capture the
next boot over serial if a verified physical UART connection is available.
Shield UART pad access/voltage is not established here. The PC USB-A cable is
not a serial console. Keep thermal/fan/watchdog protection enabled.

Local ARM64 QEMU tests prove authenticated SMB transfers, Jellyfin read access,
wrong-password rejection, mount-removal shutdown, missing-drive boot behavior
and previous-boot journal retention. They do not establish physical Shield
Ethernet, SSD hotplug, power stability or unattended recovery.
