#!/usr/bin/env bash

is_mic_muted() {
    if command -v pactl >/dev/null 2>&1; then
        pactl get-source-mute @DEFAULT_SOURCE@ 2>/dev/null | grep -q "yes" && return 0
    fi
    amixer get Capture 2>/dev/null | grep -q '\[off\]' && return 0
    return 1
}

if [ "$1" = "--toggle" ]; then
    if is_mic_muted; then
        pactl set-source-mute @DEFAULT_SOURCE@ 0 2>/dev/null || true
        amixer set Capture cap >/dev/null 2>&1 || true
        notify-send -u critical -i audio-input-microphone "🎙️ МИКРОФОН В ЭФИРЕ" "Акустический щит снят — микрофон слушает!"
    else
        pactl set-source-mute @DEFAULT_SOURCE@ 1 2>/dev/null || true
        amixer set Capture nocap >/dev/null 2>&1 || true
        notify-send -u normal -i microphone-sensitivity-muted "🛡️ АКУСТИЧЕСКИЙ ЩИТ" "Микрофон намертво заглушен (PipeWire + ALSA)"
    fi
    for p in $(xfconf-query -c xfce4-panel -l | grep -E "genmon-[0-9]+$" | awk -F'/' '{print $NF}'); do
        xfce4-panel --plugin-event="$p:refresh:bool:true" 2>/dev/null || true
    done
    exit 0
fi

if is_mic_muted; then
    echo "<img>/home/aaw/.local/share/icons/ussm_guards/mic_off.png</img>"
    echo "<click>/home/aaw/.local/bin/mic_guard.sh --toggle</click>"
    echo "<tool>🛡️ АКУСТИЧЕСКИЙ ЩИТ: микрофон заглушен&#10;Клик или Ctrl+Alt+M — включить микрофон</tool>"
else
    echo "<img>/home/aaw/.local/share/icons/ussm_guards/mic_on.png</img>"
    echo "<click>/home/aaw/.local/bin/mic_guard.sh --toggle</click>"
    echo "<tool>🎙️ ВНИМАНИЕ: микрофон открыт в эфир!&#10;Клик или Ctrl+Alt+M — заглушить микрофон</tool>"
fi
