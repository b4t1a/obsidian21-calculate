#!/usr/bin/env bash
PROJ="/home/aaw/Projects/monolith_project"

if [ "$1" != "--start" ] && pgrep -f "caret_flag_daemon.py" >/dev/null 2>&1; then
    pkill -f "caret_flag_daemon.py" 2>/dev/null || true
    pkill -f "qml.*укротитель.qml" 2>/dev/null || true
    notify-send -u normal -i input-keyboard "⌨️ ФЛАЖОК КАРЕТКИ ВЫКЛЮЧЕН" "Индикатор раскладки у поля ввода остановлен"
else
    pgrep -f "caret_flag_daemon.py" >/dev/null 2>&1 || setsid -f python3 ~/.local/bin/caret_flag_daemon.py >/dev/null 2>&1
    pgrep -f "qml.*укротитель.qml" >/dev/null 2>&1 || QML_XHR_ALLOW_FILE_READ=1 setsid -f /usr/bin/qml "$PROJ/укротитель.qml" >/dev/null 2>&1
    [ "$1" != "--start" ] && notify-send -u normal -i input-keyboard "⌨️ ФЛАЖОК КАРЕТКИ В СТРОЮ" "Горит у вертикальной черты в поле ввода (RU/EN)"
fi
