#!/bin/sh
MASK=$(xset -q | awk '/LED mask:/ {print $NF}')
STATE=$(( 0x$MASK & 0x1000 ))

if [ "$STATE" -ne 0 ]; then
    echo "<img>/home/aaw/.local/share/xfce4/xkb/flags/ru.png</img>"
    echo "<click>xdotool key ISO_Next_Group</click>"
    echo "<tool>Раскладка: RU</tool>"
else
    echo "<img>/home/aaw/.local/share/xfce4/xkb/flags/us.png</img>"
    echo "<click>xdotool key ISO_Next_Group</click>"
    echo "<tool>Раскладка: US</tool>"
fi
