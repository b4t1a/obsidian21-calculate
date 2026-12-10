#!/usr/bin/env python3
import html, math, os, subprocess, time
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

LAT_ARH, LON_ARH = 64.5401, 40.5433
TLE_URL = "https://celestrak.org" + "/NORAD/elements/gp.php?CATNR=25544&FORMAT=TLE"
ROS_RSS = "https://www." + "roscosmos.ru/rss/"
TLE_CACHE = os.path.expanduser("~/.cache/iss_tle.txt")
RSS_CACHE = os.path.expanduser("~/.cache/roscosmos_rss.txt")

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def get_tle():
    os.makedirs(os.path.dirname(TLE_CACHE), exist_ok=True)
    need_fetch = True
    if os.path.exists(TLE_CACHE) and (time.time() - os.path.getmtime(TLE_CACHE) < 21600):
        need_fetch = False
    if need_fetch:
        try:
            raw = subprocess.check_output(["curl", "-sSL", "-m", "10", "-A", "Mozilla/5.0", TLE_URL], timeout=12).decode("utf-8")
            lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
            if len(lines) >= 2 and lines[-2].startswith("1 ") and lines[-1].startswith("2 "):
                open(TLE_CACHE, "w").write("\n".join(lines[-2:]) + "\n")
        except Exception:
            pass
    if os.path.exists(TLE_CACHE):
        lines = [ln.strip() for ln in open(TLE_CACHE).readlines() if ln.strip()]
        if len(lines) >= 2:
            return lines[-2], lines[-1]
    return None

def propagate_iss(l1, l2):
    epoch_yr = int(l1[18:20])
    year = 2000 + epoch_yr if epoch_yr < 57 else 1900 + epoch_yr
    epoch_day = float(l1[20:32])
    t0 = datetime(year, 1, 1, tzinfo=timezone.utc).timestamp() + (epoch_day - 1.0) * 86400.0
    now_ts = time.time()
    dt_days = (now_ts - t0) / 86400.0

    inc = math.radians(float(l2[8:16]))
    raan0 = math.radians(float(l2[17:25]))
    ecc = float("0." + l2[26:33].strip())
    argp0 = math.radians(float(l2[34:42]))
    m0 = math.radians(float(l2[43:51]))
    n_rev = float(l2[52:63])

    mu = 398600.4418
    re = 6378.137
    j2 = 0.00108263
    n_rad_s = n_rev * 2.0 * math.pi / 86400.0
    a = (mu / (n_rad_s ** 2)) ** (1.0 / 3.0)
    p = a * (1.0 - ecc ** 2)

    # Вековая прецессия узла и перигея от сжатия Земли (J2)
    raan_dot = -1.5 * n_rad_s * j2 * ((re / p) ** 2) * math.cos(inc)
    argp_dot = 0.75 * n_rad_s * j2 * ((re / p) ** 2) * (5.0 * (math.cos(inc) ** 2) - 1.0)

    dt_s = now_ts - t0
    raan = raan0 + raan_dot * dt_s
    argp = argp0 + argp_dot * dt_s
    M = (m0 + n_rad_s * dt_s) % (2.0 * math.pi)

    E = M
    for _ in range(5):
        E = M + ecc * math.sin(E)
    nu = 2.0 * math.atan2(math.sqrt(1.0 + ecc) * math.sin(E / 2.0), math.sqrt(1.0 - ecc) * math.cos(E / 2.0))
    r = a * (1.0 - ecc * math.cos(E))
    u = argp + nu

    x_orb, y_orb = r * math.cos(u), r * math.sin(u)
    x_eci = x_orb * math.cos(raan) - y_orb * math.cos(inc) * math.sin(raan)
    y_eci = x_orb * math.sin(raan) + y_orb * math.cos(inc) * math.cos(raan)
    z_eci = y_orb * math.sin(inc)

    # Звёздное время Гринвича (GMST)
    jd = now_ts / 86400.0 + 2440587.5
    gmst = math.radians((280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360.0)
    x_ecef = x_eci * math.cos(gmst) + y_eci * math.sin(gmst)
    y_ecef = -x_eci * math.sin(gmst) + y_eci * math.cos(gmst)

    lat = math.degrees(math.atan2(z_eci, math.hypot(x_ecef, y_ecef)))
    lon = math.degrees(math.atan2(y_ecef, x_ecef))
    alt = round(r - 6371.0)
    vel = round(math.sqrt(mu * (2.0 / r - 1.0 / a)) * 3600.0)
    return lat, lon, alt, vel

def get_roscosmos():
    if not os.path.exists(RSS_CACHE) or (time.time() - os.path.getmtime(RSS_CACHE) > 1800):
        try:
            raw_rss = subprocess.check_output(["curl", "-sSL", "-m", "8", "-A", "Mozilla/5.0", ROS_RSS], timeout=10).decode("utf-8", errors="replace")
            root = ET.fromstring(raw_rss)
            titles = []
            for it in root.findall(".//item")[:4]:
                t = html.escape((it.findtext("title") or "").strip())
                if t: titles.append(f"  • {t}")
            if titles:
                open(RSS_CACHE, "w").write("\n".join(titles))
        except Exception:
            pass
    return open(RSS_CACHE).read().splitlines() if os.path.exists(RSS_CACHE) else []

tle = get_tle()
if tle:
    ilat, ilon, ialt, ivel = propagate_iss(*tle)
    dist = round(haversine_km(LAT_ARH, LON_ARH, ilat, ilon))
    near = dist <= 2200
    col = "#50fa7b" if near else "#8be9fd"
    tag = " НАД СЕВЕРОМ!" if near else ""
    print(f"<txt>🚀 <span foreground='{col}'>МКС: {dist} км</span> ({ialt} км){tag} </txt>")

    lines = [
        "🚀 ОРБИТА МКС (TLE/J2) И ЗАПУСКИ РОСКОСМОСА:",
        f"  🛰 МКС сейчас: {ilat:+.1f}°, {ilon:+.1f}° | выс. {ialt} км | {ivel} км/ч",
        f"  📍 Расстояние от Архангельска: {dist} км{tag}",
    ]
    news = get_roscosmos()
    if news:
        lines.append("Сводка Роскосмоса:")
        lines.extend(news)
    print(f"<tool>{chr(10).join(lines)}</tool>")
else:
    print("<txt>🚀 Орбита: нет TLE </txt>")
    print("<tool>Не удалось загрузить орбитальные элементы TLE с Celestrak</tool>")
