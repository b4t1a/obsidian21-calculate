#!/usr/bin/env bash
python3 /home/aaw/.local/bin/weather.sh --toggle
rm -f /dev/shm/weather_genmon.cache
python3 /home/aaw/.local/bin/weather.sh >/dev/null 2>&1
