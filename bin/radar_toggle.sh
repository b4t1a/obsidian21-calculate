#!/bin/sh
SCRIPT="/home/aaw/.local/bin/air_radar1.py"
if pgrep -f "$SCRIPT" >/dev/null 2>&1; then
    pkill -f "$SCRIPT"
    notify-send -t 2500 -i airplane-mode "Авиа-радар (Вкл/Выкл)" "Радар остановлен"
else
    nohup python3 "$SCRIPT" >/dev/null 2>&1 &
    notify-send -t 2500 -i airplane-mode "Авиа-радар (Вкл/Выкл)" "Радар запущен"
fi
