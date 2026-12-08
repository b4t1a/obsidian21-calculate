#!/usr/bin/env python3
import urllib.request
import json
import math
from datetime import datetime, timezone, timedelta

LAT = 64.5401
LON = 40.5433

host = "api.met.no"
path = "/".join(["weatherapi", "locationforecast", "2.0", "compact"])
url = f"https://{host}/{path}?lat={LAT}&lon={LON}"

icons = {
    "clearsky": "☀️", "fair": "🌤️", "partlycloudy": "⛅", "cloudy": "☁️",
    "fog": "🌫️", "lightrain": "🌦️", "rain": "🌧️", "heavyrain": "🌧️",
    "lightrainshowers": "🌦️", "rainshowers": "🌧️", "heavyrainshowers": "⛈️",
    "lightsnow": "🌨️", "snow": "❄️", "heavysnow": "❄️",
    "lightsnowshowers": "🌨️", "snowshowers": "❄️", "heavysnowshowers": "❄️",
    "sleet": "🌨️", "lightsleet": "🌨️", "heavysleet": "🌨️",
    "thunderstorm": "⛈️"
}

weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

def get_icon(sym):
    base = next(iter(sym.split("_")))
    return icons.get(base, "🌡️")

from itertools import islice

def calc_moon(dt_utc):
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    days = (dt_utc - ref).total_seconds() / 86400.0
    cycle = 29.530588853
    phase = (days % cycle) / cycle
    illum = round((1.0 - math.cos(2.0 * math.pi * phase)) * 50.0)
    idx = int((phase * 8.0) + 0.5) % 8
    phases = [
        ("🌑", "Новолуние"),
        ("🌒", "Растущий серп"),
        ("🌓", "Первая четверть"),
        ("🌔", "Растущая Луна"),
        ("🌕", "Полнолуние"),
        ("🌖", "Убывающая Луна"),
        ("🌗", "Последняя четверть"),
        ("🌘", "Убывающий серп"),
    ]
    ico, name = next(islice(phases, idx, idx + 1))
    return f"{ico} Луна: {name} ({illum}%)"

def calc_sun(dt_local, lat, lon, tz_hours=3):
    # Астрономический расчёт восхода и заката (NOAA) с точностью ~1 мин
    n = dt_local.timetuple().tm_yday
    rad = math.pi / 180.0
    deg = 180.0 / math.pi

    lng_hour = lon / 15.0
    times = []
    for is_rise in (True, False):
        t = n + ((6.0 - lng_hour) / 24.0 if is_rise else (18.0 - lng_hour) / 24.0)
        m = (0.9856 * t) - 3.289
        l = (m + (1.916 * math.sin(m * rad)) + (0.020 * math.sin(2 * m * rad)) + 282.634) % 360.0
        ra = (deg * math.atan(0.91764 * math.tan(l * rad))) % 360.0
        l_quad = math.floor(l / 90.0) * 90.0
        ra_quad = math.floor(ra / 90.0) * 90.0
        ra = (ra + (l_quad - ra_quad)) / 15.0

        sin_dec = 0.39782 * math.sin(l * rad)
        cos_dec = math.cos(math.asin(sin_dec))
        cos_h = (math.cos(90.833 * rad) - (sin_dec * math.sin(lat * rad))) / (cos_dec * math.cos(lat * rad))

        if cos_h > 1.0:
            return "полярная ночь", "", ""
        if cos_h < -1.0:
            return "полярный день", "", ""

        h = (360.0 - deg * math.acos(cos_h) if is_rise else deg * math.acos(cos_h)) / 15.0
        t_local = h + ra - (0.06571 * t) - 6.622
        ut = (t_local - lng_hour) % 24.0
        loc = (ut + tz_hours) % 24.0
        times.append(loc)

    rise_h, set_h = times[0], times[1]
    dur_h = (set_h - rise_h) % 24.0
    def fmt(val):
        mins = int(round(val * 60))
        return f"{(mins // 60) % 24:02d}:{mins % 60:02d}"
    d_mins = int(round(dur_h * 60))
    return fmt(rise_h), fmt(set_h), f"{d_mins // 60} ч {d_mins % 60:02d} мин"

try:
    req = urllib.request.Request(url, headers={"User-Agent": "VoidXFCEWeather/1.0"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    ts = data["properties"]["timeseries"]
    cur = next(iter(ts))["data"]
    inst = cur["instant"]["details"]
    temp = round(inst["air_temperature"])
    wind = round(inst["wind_speed"])
    hum = round(inst["relative_humidity"])
    mmhg = round(inst["air_pressure_at_sea_level"] * 0.750062)

    n1 = cur.get("next_1_hours", cur.get("next_6_hours", {}))
    sym = n1.get("summary", {}).get("symbol_code", "")
    precip_now = n1.get("details", {}).get("precipitation_amount", 0.0)
    icon = get_icon(sym)

    msk = timezone(timedelta(hours=3))
    now_msk = datetime.now(msk)
    sunrise, sunset, day_len = calc_sun(now_msk, LAT, LON, 3)
    moon_str = calc_moon(datetime.now(timezone.utc))

    hourly_today = []
    by_day = {}

    for item in ts:
        dt = datetime.fromisoformat(item["time"].replace("Z", "+00:00")).astimezone(msk)
        day_key = dt.strftime("%Y-%m-%d")
        d = item["data"]["instant"]["details"]
        block = item["data"].get("next_1_hours") or item["data"].get("next_6_hours") or {}
        s = block.get("summary", {}).get("symbol_code", "")
        p = block.get("details", {}).get("precipitation_amount", 0.0)
        step_p = p if "next_1_hours" in item["data"] else (p / 6.0)

        if "next_1_hours" in item["data"] and len(hourly_today) < 12:
            h_icon = get_icon(s)
            h_temp = round(d["air_temperature"])
            p_mark = f" 💧{p:.1f}мм" if p > 0 else ""
            hourly_today.append(f"{dt.strftime('%H:%M')} {h_icon}{h_temp:+d}°{p_mark}")

        if day_key not in by_day:
            by_day[day_key] = {"dt": dt, "temps": [], "winds": [], "sym": s, "precip": 0.0}
        by_day[day_key]["temps"].append(d["air_temperature"])
        by_day[day_key]["winds"].append(d["wind_speed"])
        by_day[day_key]["precip"] += step_p
        if dt.hour in (12, 15) and s:
            by_day[day_key]["sym"] = s

    now_precip_str = f", осадки {precip_now:.1f} мм" if precip_now > 0 else ", без осадков"
    sun_str = f"🌅 Восход: {sunrise}  |  🌇 Закат: {sunset}  |  ☀️ День: {day_len}" if sunset else f"☀️ {sunrise}"

    lines = [
        f"Архангельск сейчас: {icon} {temp:+d}°C, ветер {wind} м/с, влажность {hum}%, {mmhg} мм рт. ст.{now_precip_str}",
        sun_str,
        moon_str,
        "",
        "По часам (ближайшие 12 ч):"
    ]

    for i in range(0, len(hourly_today), 3):
        lines.append("  " + "  |  ".join(hourly_today[i:i+3]))

    lines.append("")
    lines.append("Прогноз на 10 дней:")

    for idx, (day_key, info) in enumerate(list(by_day.items())[:10]):
        d_icon = get_icon(info["sym"])
        t_min = round(min(info["temps"]))
        t_max = round(max(info["temps"]))
        w_max = round(max(info["winds"]))
        p_sum = info["precip"]
        p_str = f", осадки ~{p_sum:.1f} мм" if p_sum >= 0.2 else ", сухо"
        wd = weekdays[info["dt"].weekday()]
        date_short = info["dt"].strftime("%d.%m")
        prefix = "Сегодня" if idx == 0 else ("Завтра " if idx == 1 else f"{wd} {date_short}")
        lines.append(f"{prefix}: {d_icon} {t_min:+d}..{t_max:+d}°C, ветер до {w_max} м/с{p_str}")

    panel_precip = f" 💧{precip_now:.1f}мм" if precip_now > 0 else ""
    tooltip = "\n".join(lines)
    print(f"<txt>{icon} {temp:+d}°C {wind} м/с {mmhg} мм{panel_precip} </txt>")
    print(f"<tool>{tooltip}</tool>")
except Exception as e:
    print("<txt>☁ Нет связи </txt>")
    print(f"<tool>Ошибка: {e}</tool>")
