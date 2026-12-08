#!/usr/bin/env python3
import json, urllib.request
from datetime import datetime, timezone, timedelta
from itertools import islice

HOST = "earthquake.usgs.gov"
PATH = "/".join(["earthquakes", "feed", "v1.0", "summary", "4.5_day.geojson"])
URL = f"https://{HOST}/{PATH}"

msk = timezone(timedelta(hours=3))

try:
    req = urllib.request.Request(URL, headers={"User-Agent": "void-xfce-genmon/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    feats = data.get("features", [])
    events = []
    for f in feats:
        props = f.get("properties", {})
        geom = f.get("geometry", {})
        coords = geom.get("coordinates", [])
        mag = props.get("mag")
        place = props.get("place", "Неизвестный регион")
        ts_ms = props.get("time")
        if mag is None or ts_ms is None:
            continue
        dt_m = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).astimezone(msk)
        depth = round(next(islice(coords, 2, 3), 0))
        events.append((mag, dt_m, depth, place))

    if not events:
        print("<txt>🌍 Сейсмо: тихо </txt>")
        print("<tool>За последние 24 часа толчков магнитудой ≥ 4.5 не зафиксировано</tool>")
        raise SystemExit(0)

    max_ev = max(events, key=lambda x: next(iter(x)))
    max_mag = next(iter(max_ev))
    max_dt = next(islice(max_ev, 1, 2))
    max_place = next(islice(max_ev, 3, 4))
    color = "#ff5555" if max_mag >= 6.0 else ("#ffb86c" if max_mag >= 5.0 else "#8be9fd")
    panel_txt = f"🌍 <span foreground='{color}'>M{max_mag:.1f}</span> ({len(events)}) "

    lines = [
        f"🌍 СЕЙСМОАКТИВНОСТЬ В МИРЕ (за 24 ч, M ≥ 4.5 — всего {len(events)}):",
        f"Максимум суток: M {max_mag:.1f} — {max_place} ({max_dt.strftime('%H:%M')})",
        "",
        "Последние значимые толчки (время МСК):",
    ]

    for mag, dt_m, depth, place in islice(events, 7):
        mark = "🔴" if mag >= 6.0 else ("🟠" if mag >= 5.0 else "🟡")
        lines.append(f"  {mark} {dt_m.strftime('%d.%m %H:%M')} | M {mag:.1f} (глуб. {depth} км) — {place}")

    print(f"<txt>{panel_txt}</txt>")
    print("<txtclick>/home/aaw/.local/bin/quakes_map.py</txtclick>")
    print(f"<tool>{chr(10).join(lines)}</tool>")
except Exception as e:
    print("<txt>🌍 Сейсмо: нет связи </txt>")
    print(f"<tool>Ошибка загрузки USGS: {e}</tool>")
