#!/usr/bin/env bash
BIN="$HOME/.local/bin/caret-flag"

if [ "$1" != "--start" ] && pgrep -x "caret-flag" >/dev/null 2>&1; then
    pkill -x "caret-flag" 2>/dev/null || true
    notify-send -u normal -i input-keyboard "⌨ ФЛАЖОК КАРЕТКИ ВЫКЛЮЧЕН" "Индикатор раскладки у поля ввода остановлен"
else
    pgrep -x "caret-flag" >/dev/null 2>&1 || setsid -f "$BIN" >/dev/null 2>&1
    [ "$1" != "--start" ] && notify-send -u normal -i input-keyboard "⌨ ФЛАЖОК КАРЕТКИ В СТРОЮ" "Горит у вертикальной черты в поле ввода (RU/EN)"
fi
