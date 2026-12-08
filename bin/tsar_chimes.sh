#!/usr/bin/env bash
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
DIR="$HOME/.config/awesome/tsar_sound"
HOUR=$(date +%H)

if [ "$HOUR" = "12" ] || [ "$HOUR" = "21" ]; then
    TRACK=$(find "$DIR" -type f -name "*.mp3" ! -name "clock_boom.mp3" ! -name "church-bell*" ! -name "198843*" | shuf -n 1)
    VOL=85
else
    TRACK="$DIR/clock_boom.mp3"
    VOL=75
fi

[ -f "$TRACK" ] && mpv --no-video --volume="$VOL" "$TRACK" >/dev/null 2>&1
