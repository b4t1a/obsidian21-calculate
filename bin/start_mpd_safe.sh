#!/bin/sh
i=0
while [ $i -lt 30 ]; do
    if wpctl status 2>/dev/null | grep -q "Sinks:"; then
        sleep 1
        break
    fi
    sleep 1
    i=$((i + 1))
done

pkill -x mpd 2>/dev/null || true
mpd "$HOME/.config/mpd/mpd.conf"
