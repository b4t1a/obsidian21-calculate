#!/usr/bin/env bash
sleep 4
bluetoothctl connect 15:E1:F5:86:8C:CE >/dev/null 2>&1 || true
sleep 2
pactl set-card-profile bluez_card.15_E1_F5_86_8C_CE a2dp-sink 2>/dev/null || true
pactl set-default-sink bluez_output.15_E1_F5_86_8C_CE.1 2>/dev/null || true
