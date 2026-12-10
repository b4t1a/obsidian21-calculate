#!/usr/bin/env bash
MAC="15:E1:F5:86:8C:CE"
SINK="bluez_output.15_E1_F5_86_8C_CE.1"

if ! pgrep -x pipewire >/dev/null; then
    setsid -f /usr/bin/pipewire >/dev/null 2>&1
    sleep 0.4
    setsid -f /usr/bin/wireplumber >/dev/null 2>&1
    setsid -f /usr/bin/pipewire-pulse >/dev/null 2>&1
    sleep 1
fi

bluetoothctl connect "$MAC" >/dev/null 2>&1 || true
sleep 1.5

if pactl list short sinks | grep -q "$SINK"; then
    pactl set-default-sink "$SINK" 2>/dev/null
    pactl set-sink-mute "$SINK" 0 2>/dev/null
    pactl set-sink-volume "$SINK" 90% 2>/dev/null
    for id in $(pactl list short sink-inputs | awk '{print $1}'); do
        pactl move-sink-input "$id" "$SINK" 2>/dev/null
    done
fi
