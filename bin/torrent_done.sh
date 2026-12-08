#!/bin/sh
NAME="${TR_TORRENT_NAME:-Торрент}"
DIR="${TR_TORRENT_DIR:-/mnt/data/Torrents/Downloads}"

# Всплывающее уведомление в XFCE с нашей иконкой Obsidian21
notify-send -u normal -i /home/aaw/.local/share/icons/obsidian-torrent.png \
    "Obsidian21 :: Закачка завершена" "$NAME\nСохранено в: $DIR"

# Мягкий системный звук (если есть paplay или aplay)
if command -v paplay >/dev/null 2>&1 && [ -f /usr/share/sounds/freedesktop/stereo/complete.oga ]; then
    paplay /usr/share/sounds/freedesktop/stereo/complete.oga >/dev/null 2>&1 &
fi
