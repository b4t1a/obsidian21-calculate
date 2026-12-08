#!/usr/bin/env python3
import html, json, math, subprocess
import xml.etree.ElementTree as ET

LAT_ARH, LON_ARH = 64.5401, 40.5433
ISS_URL = "https://api." + "wheretheiss.at/v1/satellites/25544"
ROS_RSS = "https://www." + "roscosmos.ru/rss/"

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

try:
    raw_iss = subprocess.check_output(["curl", "-4", "-sSL", "-m", "8", "-A", "void-xfce-genmon/1.0", ISS_URL], timeout=10).decode("utf-8")
    iss = json.loads(raw_iss)
    ilat = float(iss.get("latitude", 0))
    ilon = float(iss.get("longitude", 0))
    ialt = round(float(iss.get("altitude", 418)))
    ivel = round(float(iss.get("velocity", 27600)))
    vis = "на солнце ☀️" if iss.get("visibility") == "daylight" else "в тени Земли 🌑"
    dist = round(haversine_km(LAT_ARH, LON_ARH, ilat, ilon))
    near = dist <= 2200
    col = "#50fa7b" if near else "#8be9fd"
    tag = " НАД СЕВЕРОМ!" if near else ""
    print(f"<txt>🚀 <span foreground='{col}'>МКС: {dist} км</span> ({ialt} км){tag} </txt>")

    lines = [
        "🚀 ОРБИТА МКС И ЗАПУСКИ РОСКОСМОСА:",
        f"  🛰️ МКС сейчас: {ilat:+.1f}°, {ilon:+.1f}° | выс. {ialt} км | {ivel} км/ч ({vis})",
        f"  📍 Расстояние от Архангельска: {dist} км{tag}",
    ]
    try:
        raw_rss = subprocess.check_output(["curl", "-4", "-sSL", "-m", "8", "-A", "Mozilla/5.0", ROS_RSS], timeout=10).decode("utf-8", errors="replace")
        root = ET.fromstring(raw_rss)
        items = root.findall(".//item")[:4]
        if items:
            lines.append("Сводка Роскосмоса:")
            for it in items:
                title = html.escape((it.findtext("title") or "").strip())
                if title:
                    lines.append(f"  • {title}")
    except Exception:
        pass

    print(f"<tool>{chr(10).join(lines)}</tool>")
except Exception as e:
    print("<txt>🚀 Орбита: нет связи </txt>")
    print(f"<tool>Ошибка трекера МКС: {html.escape(str(e))}</tool>")
