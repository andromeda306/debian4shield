#!/usr/bin/env bash
# Run on the Shield after an approved boot. Read-only diagnostics only.
set -u
echo '=== Operating system and kernel ==='
cat /etc/os-release
uname -a
echo '=== Root storage ==='
findmnt -no SOURCE,FSTYPE,OPTIONS /
lsblk -o NAME,TRAN,SIZE,FSTYPE,LABEL,PARTLABEL,MOUNTPOINTS
echo '=== Services ==='
systemctl --failed --no-pager
systemctl is-active ssh systemd-networkd systemd-resolved systemd-timesyncd \
  darcy-thermal-guard jellyfin
echo '=== Network ==='
ip -brief address
ip route
networkctl --no-pager list
for interface in /sys/class/net/*; do
  name=${interface##*/}
  [[ $name == lo ]] || ethtool "$name" 2>/dev/null
done
echo '=== Thermal and watchdog ==='
for zone in /sys/class/thermal/thermal_zone*; do
  [[ -r $zone/type && -r $zone/temp ]] || continue
  printf '%s: %s milli-Celsius\n' "$(cat "$zone/type")" "$(cat "$zone/temp")"
done
systemctl show -p RuntimeWatchdogUSec
echo '=== Fan and cooling state (read-only; PWM 255 means off on this board) ==='
for file in /sys/class/hwmon/hwmon*/fan*_input /sys/class/hwmon/hwmon*/pwm[0-9]; do
  [[ -r $file ]] || continue
  printf '%s: %s\n' "$file" "$(cat "$file")"
done
for device in /sys/class/thermal/cooling_device*; do
  [[ -r $device/type && -r $device/cur_state ]] || continue
  printf '%s: %s/%s\n' "$(cat "$device/type")" "$(cat "$device/cur_state")" "$(cat "$device/max_state")"
done
echo '=== Memory and listening services ==='
free -h
ss -lnt
echo '=== Recent kernel warnings ==='
# dmesg retains early boot even if a clock jump caused old journals to vanish.
dmesg --color=never --level=emerg,alert,crit,err,warn 2>/dev/null | tail -n 60
