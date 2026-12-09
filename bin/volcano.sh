#!/usr/bin/env python3
import html, json, subprocess
from datetime import datetime, timezone, timedelta

MSK = timezone(timedelta(hours=3))
S = chr(47)
URL_ALL = f"https:{S}{S}earthquake.usgs.gov{S}earthquakes{S}feed{S}v1.0{S}summary{S}all_day.geojson"

VOLC_KEYS = ("volcano", "kamchatka", "kuril", "yellowstone", "kilauea", "mauna", "etna", "iceland", "reykjanes", "aleutian", "tongariro", "taupo", "aso", "sakurajima", "merapi", "popocatepetl")

try:
    raw = subprocess.check_output(["curl", "-4", "-sSL", "-m", "12", "-A", "void-xfce-genmon/1.0", URL_ALL], timeout=14).decode("utf-8")
    feats = json.loads(raw).get("features", [])
    ys_events = []
    volc_events = []
    for f in feats:
        p = f.get("properties", {})
        c = f.get("geometry", {}).get("coordinates", [])
        mag = p.get("mag")
        place = str(p.get("place") or "")
        ts = p.get("time")
        if mag is None or ts is None or len(c) < 2:
            continue
        lon, lat = float(c[0]), float(c[1])
        dt_s = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc).astimezone(MSK).strftime("%H:%M")
        # Кальдера Йеллоустоуна: 44.1..45.1 N, -111.3..-109.8 W
        if 44.1 <= lat <= 45.1 and -111.3 <= lon <= -109.8 or "yellowstone" in place.lower():
            ys_events.append((mag, dt_s, html.escape(place)))
        elif mag >= 1.5 and any(k in place.lower() for k in VOLC_KEYS):
            volc_events.append((mag, dt_s, html.escape(place)))

    ys_max = max((x[0] for x in ys_events), default=0.0)
    if ys_max >= 4.0:
        ys_short = f"Йеллоустоун: M{ys_max:.1f}!"
        col = "#ff5555"
    elif ys_events:
        ys_short = f"Йеллоустоун: {len(ys_events)} (M{ys_max:.1f})"
        col = "#50fa7b"
    else:
        ys_short = "Йеллоустоун: тихо"
        col = "#50fa7b"

    print(f"<txt>🌋 <span foreground='{col}'>{ys_short}</span> | очаги: {len(volc_events)} </txt>")
    lines = [
        "🌋 ВУЛКАНЫ И СУПЕРВУЛКАНЫ (мониторинг USGS за 24 ч):",
        f"  {'🔴' if ys_max >= 4.0 else '🟢'} Супервулкан Йеллоустоун: толчков за сутки — {len(ys_events)}" + (f" (макс. M {ys_max:.1f})" if ys_events else " (полный покой)"),
    ]
    for m, t, pl in sorted(ys_events, reverse=True)[:3]:
        lines.append(f"     • {t} МСК | M {m:.1f} — {pl}")
    lines.append("Активность в вулканических поясах Земли (M ≥ 1.5):")
    if volc_events:
        for m, t, pl in sorted(volc_events, reverse=True)[:6]:
            mark = "🔴" if m >= 5.0 else ("🟠" if m >= 4.0 else "🟡")
            lines.append(f"  {mark} {t} МСК | M {m:.1f} — {pl}")
    else:
        lines.append("  • Значимых вулканических толчков за 24 ч не отмечено")
    print(f"<tool>{chr(10).join(lines)}</tool>")
except Exception as e:
    print("<txt>🌋 Вулканы: нет связи </txt>")
    print(f"<tool>Ошибка USGS: {html.escape(str(e))}</tool>")
