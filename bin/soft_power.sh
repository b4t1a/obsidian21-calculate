#!/usr/bin/env bash
ACTION="$1"

if command -v yad >/dev/null 2>&1; then
    yad --undecorated --center --no-buttons --timeout=2 --borders=20 \
        --text="<span font='13' foreground='#e6eaee'><b>А теперь можешь выкинуть меня на помойку...</b></span>" &
fi

mpc stop >/dev/null 2>&1
pkill -TERM -u "$USER" -f "mpd|mpv|mpd_desklet|clock_cal_desklet|picom|flameshot" 2>/dev/null
sleep 0.3

exec sudo /usr/local/bin/soft-power-root.sh "$ACTION"
