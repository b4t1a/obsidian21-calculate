#!/usr/bin/env bash

is_cam_active() {
    ls /dev/video* >/dev/null 2>&1 || ls -d /sys/bus/usb/drivers/uvcvideo/*:* >/dev/null 2>&1
}

if [ "$1" = "--toggle" ]; then
    if is_cam_active; then
        sudo -n /usr/local/bin/cam-hardware-switch.sh off
        if ! is_cam_active; then
            notify-send -u normal -i security-high "🛡️ ПАРАНОЙЯ ПЕПЕЛАЦА" "Веб-камера аппаратно отрезана от ядра (OFF)"
        else
            notify-send -u critical -i dialog-warning "⚠️ ОШИБКА" "Не удалось отвязать камеру!"
        fi
    else
        sudo -n /usr/local/bin/cam-hardware-switch.sh on
        sleep 0.3
        notify-send -u critical -i camera-web "🔴 ВНИМАНИЕ НА БОРТУ" "Веб-камера возвращена в строй (ON)"
    fi
    for p in $(xfconf-query -c xfce4-panel -l | grep -E "genmon-[0-9]+$" | awk -F'/' '{print $NF}'); do
        xfce4-panel --plugin-event="$p:refresh:bool:true" 2>/dev/null || true
    done
    exit 0
fi

if is_cam_active; then
    echo "<img>/home/aaw/.local/share/icons/ussm_guards/cam_on.png</img>"
    echo "<click>/home/aaw/.local/bin/cam_guard.sh --toggle</click>"
    echo "<tool>🎥 ВНИМАНИЕ НА БОРТУ: веб-камера активна!&#10;Клик или Ctrl+Alt+C — аппаратно отрезать камеру</tool>"
else
    echo "<img>/home/aaw/.local/share/icons/ussm_guards/cam_off.png</img>"
    echo "<click>/home/aaw/.local/bin/cam_guard.sh --toggle</click>"
    echo "<tool>🛡️ ПАРАНОЙЯ ПЕПЕЛАЦА: камера аппаратно отрезана от ядра&#10;Клик или Ctrl+Alt+C — вернуть камеру</tool>"
fi
