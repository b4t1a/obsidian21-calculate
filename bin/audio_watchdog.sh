#!/usr/bin/env bash
while true; do
    if ! pgrep -x pipewire >/dev/null || ! pgrep -x wireplumber >/dev/null || ! pgrep -x pipewire-pulse >/dev/null; then
        killall -9 pipewire wireplumber pipewire-pulse gentoo-pipewire-launcher 2>/dev/null
        sleep 0.3
        setsid -f /usr/bin/pipewire >/dev/null 2>&1
        sleep 0.4
        setsid -f /usr/bin/wireplumber >/dev/null 2>&1
        setsid -f /usr/bin/pipewire-pulse >/dev/null 2>&1
        sleep 3
    fi
    sleep 10
done
