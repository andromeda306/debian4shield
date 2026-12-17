# Remaining attended validation and operational soak

Current sequential queue: AGENT/VALIDATION_QUEUE.md. Local tests/VM acceptance
and live userspace evidence are distinct from a new Shield boot. Device flash,
physical USB writes and power cycles require separate approval and user action.

## Android TV client

On the current running server, the temporary **Shield Validation** library has
Main8/AAC and Main10 SDR/AAC clips with external English SRT subtitles. They use
about32MiB of explicitly bounded test space under
`/var/lib/shield-client-validation`; they are not in the reusable image. The
manifest in that directory identifies the two test files. Preserve other media;
remove the test library and only this directory after client acceptance.

Connect the Android TV app to the running Jellyfin server on port8096, using the
approved temporary bring-up Jellyfin account. Test Main8 at original quality,
then select1080p/4Mbps to request server conversion. Check visible playback,
lip-sync, seek near the end and back, and English subtitle on/off. Observe the
session's negotiated Direct Play/remux/transcode mode through the server. The
agent must not send remote playback controls or interrupt another session.

Check Main10 SDR first at original quality. A client with native HEVC Main10
support may Direct Play; this depends on the actual Android TV device and app.
The current packaged runtime supports reviewed Main10 SDR4K-to-1080p VIC
scaling; full-stream decode/scaling plus CPUx264 completed at34.25fps on the
new image. Full-resolution10-bit download remains slower; HDR tone mapping
remains unsupported. Verify original quality and1080p conversion separately. No Dolby Vision/HDR/Atmos guarantee follows from this
SDR/AAC test. Audio timestamp alignment/decode checks are not perceptual lip-sync
or actual-client rendering acceptance.

## Deployment gate

Preserve current logs and a verified current USB-root backup. Use the latest
bundle's read-only Windows verifier. The whole USB image and the separate
recovery boot image have different roles; follow HEVC_SERVER_SESSION.md. A
fresh image creates new host keys/machine ID and a fresh Jellyfin setup, with
no login keys or live database. Verify the new SSH fingerprint before access.
Linux service autostart is separate from cboot/default boot selection: the
candidate does not alter Android boot or establish unattended Debian re-entry.
Do not infer device-write approval from a verifier or VM result. No agent-run
Windows device tools, fastboot boot, DTB/internal Android/low-level writes.

## Attended shutdown/start and filesystem health

Before shutdown, download the boot log and verify:

```sh
uname -r
systemctl --failed --no-pager
systemctl is-active shield-shutdown-capture darcy-thermal-guard
systemctl show systemd-fsck-root -p ConditionResult -p Result
findmnt /
```

When the attended power-off is explicitly approved, use
`sudo systemctl poweroff` once and record elapsed time and physical behaviour.
SSH loss, HDMI darkness or a single LED alone cannot establish final filesystem
teardown or electrical power-off. Do not repeatedly force shutdown, write PMIC
registers or automate power-loss tests. If it hangs, preserve console/serial
output where available and note whether power had to be removed.

After the next boot preserve `/var/lib/shield-shutdown/latest.log`, previous
journal (`sudo journalctl -b -1` where retained), current kernel log, pstore if
present, and the root-fsck result. The pre-shutdown capture precedes final
teardown; it is not proof that final unmount completed. Never run repair/fsck on
the mounted root. Inspect a raw backup offline for filesystem/GPT problems.
Windows raw USB inspection needs elevated PowerShell and fresh disk identity;
never assume a previous disk number remains correct. A healthy GPT must not be
"repaired" speculatively.

## Permanent media and Wi-Fi

Samba must stay unavailable while `/srv/media` is missing. Prepare/register an
already-mounted separate ext4 SSD by its verified UUID, using
`sudo shield-configure-media --uuid UUID`; this helper does not format drives.
Formatting/partitioning/mount changes require their own review. Check
`sudo shield-media-check`, the physical backing drive on the dashboard and share
access. Test missing-drive behaviour by a clean attended unmount/removal, never
by pulling a mounted writable drive. Root or bind-mounted root must be refused.
The exact candidate passed registered-media SMB transfer and missing-drive
refusal in a disposable ARM64 VM; physical SSD/SMART/USB behaviour remains open.

Keep wired Ethernet connected for initial Wi-Fi association. Use
`sudo iwctl device list`, then `sudo iwctl station wlan0 connect "SSID"`, entering
the password interactively rather than in chat or reusable images. Inspect
`networkctl status wlan0`, `iw dev wlan0 link` and `ip route`. Current route
metrics prefer Ethernet100 over Wi-Fi600. Verify access through the Wi-Fi address
before an attended Ethernet disconnect; association and actual failover are
separate acceptance gates. No credentials or successful Wi-Fi association are
currently established by repository fixtures.

##24/72-hour host-side monitor

Start after deployment/client/media configuration, while the host stays awake.
Use an individually verified host-key file and private login key outside git:

```sh
python3 debian/monitor-shield-ssh.py \
  --host 'shield@ADDRESS' --identity '/path/to/private-key' \
  --known-hosts '/path/to/verified-known-hosts' \
  --output build/soak-24h-FRESH --hours 24 --monitor-shield
```

Use a new output directory and `--hours 72` for the longer run. This is a read-only
host sampler; it does not start stress/media jobs, reboot, repair, reconnect
Wi-Fi or restart services. Sampling is once per minute, duration is bounded and
host evidence has a20MiB cap. Samples include a private hashed boot token for
reboot detection. The host must stay powered/networked; interruption or sampling
gaps cannot produce a soak pass. Two-sample `--smoke-check` only validates the
collector and explicitly cannot claim soak acceptance.

Health checks cover2GiB root restart reserve, temperatures below65C, active
media/access/guard services, service restart counters, failed units, journal
budget, kernel GPU fault messages and Jellyfin HTTP. The normal on-device
journal/transcode/log caps remain in effect. Inspect alerts and RESULT.json;
never turn a short clean run or a missing result into24/72-hour acceptance.
