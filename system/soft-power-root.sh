#!/usr/bin/env bash
ACTION="$1"

date -u +"%Y-%m-%d %H:%M:%S" > /var/lib/last-good-time

for iface in $(ls /sys/class/net/ | grep -E "^(enp.*u|usb|enx|eth1|wwan)"); do
    nmcli device disconnect "$iface" >/dev/null 2>&1
    ip link set "$iface" down >/dev/null 2>&1
done

for dev in /sys/bus/usb/devices/*; do
    if [ -f "$dev/idVendor" ] && [ "$(cat "$dev/idVendor" 2>/dev/null)" = "15a9" ] && [ "$(cat "$dev/idProduct" 2>/dev/null)" = "002d" ]; then
        echo 0 > "$dev/authorized" 2>/dev/null
    fi
done
rmmod cdc_ether usbnet 2>/dev/null
sleep 0.4

sync
for mp in $(lsblk -no MOUNTPOINT | grep -E "^/(media|mnt)/"); do
    umount -l "$mp" 2>/dev/null
done
sync
sleep 0.2

if [ "$ACTION" = "reboot" ]; then
    /sbin/reboot
else
    /sbin/poweroff
fi
