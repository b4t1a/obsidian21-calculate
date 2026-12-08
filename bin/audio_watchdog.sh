#!/usr/bin/env bash
while true; do
    if ! pgrep -x pipewire >/dev/null || ! pgrep -x wireplumber >/dev/null; then
        pkill -9 -x pipewire 2>/dev/null
        pkill -9 -x wireplumber 2>/dev/null
        sleep 0.5
        if command -v gentoo-pipewire-launcher >/dev/null 2>&1; then
            setsid -f gentoo-pipewire-launcher >/dev/null 2>&1
        else
            nohup pipewire >/dev/null 2>&1 &
            sleep 0.5
            nohup wireplumber >/dev/null 2>&1 &
            nohup pipewire-pulse >/dev/null 2>&1 &
        fi
        sleep 3
    fi
    sleep 10
done
