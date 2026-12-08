#!/bin/sh
BEFORE=$(free -m | awk '/^Mem:/ {print $3}')
AVAIL_BEFORE=$(free -m | awk '/^Mem:/ {print $7}')

sync
echo 3 | sudo /usr/bin/tee /proc/sys/vm/drop_caches >/dev/null
rm -rf "$HOME/.cache/thumbnails/fail/"* 2>/dev/null || true

AFTER=$(free -m | awk '/^Mem:/ {print $3}')
AVAIL_AFTER=$(free -m | awk '/^Mem:/ {print $7}')
FREED=$((AVAIL_AFTER - AVAIL_BEFORE))
[ "$FREED" -lt 0 ] && FREED=0

notify-send -t 10000 -i system-run "🧹 ОЗУ очищена (2 ГБ RAM)" \
"Занято: ${BEFORE} МБ → ${AFTER} МБ\nДоступно: ${AVAIL_AFTER} МБ (+${FREED} МБ)"
