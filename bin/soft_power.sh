#!/usr/bin/env bash
ACTION="$1"

if command -v yad >/dev/null 2>&1; then
    yad --undecorated --center --no-buttons --timeout=2 --borders=20 \
        --text="<span font='13' foreground='#e6eaee'><b>А теперь можешь выкинуть меня на помойку...</b></span>" &
fi

date -u +"%Y-%m-%d %H:%M:%S" | sudo tee /var/lib/last-good-time >/dev/null

# 1. Мягко останавливаем плеер и пользовательские виджеты
mpc stop >/dev/null 2>&1
pkill -TERM -u "$USER" -f "mpd|mpv|mpd_desklet|clock_cal_desklet|picom|flameshot" 2>/dev/null
sleep 0.3

# 2. Освобождаем DHCP-аренду внутри прошивки модема Yota и гасим интерфейс
for iface in $(ls /sys/class/net/ | grep -E '^(enp.*u|usb|enx|eth1|wwan)'); do
    sudo dhcpcd -k "$iface" 2>/dev/null
    sudo ip addr flush dev "$iface" 2>/dev/null
    sudo ip link set "$iface" down 2>/dev/null
done

# 3. Обесточиваем порт USB модема Gemtek WLTUBA-107 (15a9:002d) и выгружаем драйверы
for dev in /sys/bus/usb/devices/*; do
    if [ -f "$dev/idVendor" ] && [ "$(cat "$dev/idVendor" 2>/dev/null)" = "15a9" ] && [ "$(cat "$dev/idProduct" 2>/dev/null)" = "002d" ]; then
        echo 0 | sudo tee "$dev/authorized" >/dev/null 2>&1
    fi
done
sudo rmmod cdc_ether usbnet 2>/dev/null
sleep 0.5

# 4. Сбрасываем буферы дисков и размонтируем внешние разделы
sync
for mp in $(lsblk -no MOUNTPOINT | grep -E '^/(media|mnt)/'); do
    sudo umount -l "$mp" 2>/dev/null
done
sync
sleep 0.3

# 5. Мягкое выключение (Ctrl+Alt+X) или перезагрузка (Ctrl+Alt+R)
if [ "$ACTION" = "reboot" ]; then
    sudo reboot
else
    sudo poweroff
fi
