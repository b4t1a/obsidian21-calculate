#!/usr/bin/env python3
import os, json, time, subprocess
from datetime import datetime, timezone, timedelta

CACHE = "/dev/shm/weather_vostok.cache"
if os.path.exists(CACHE) and (time.time() - os.path.getmtime(CACHE) < 900):
    print(open(CACHE, encoding="utf-8").read(), end="")
    raise SystemExit(0)

DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

def ico(c):
    if c == 0: return "☀️"
    if c in (1, 2): return "🌤"
    if c == 3: return "🌥"
    if c in (45, 48): return "🌫"
    if c in (71, 73, 75, 77, 85, 86): return "🌨"
    return "❄"

def wdir(deg):
    if deg is None: return ""
    return ["↓С", "↙СВ", "←В", "↖ЮВ", "↑Ю", "↗ЮЗ", "→З", "↘СЗ"][int((deg + 22.5) / 45.0) % 8]

try:
    u = "https://api.open-meteo.com/v1/forecast?latitude=-78.4645&longitude=106.8340&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,wind_speed_10m_max&wind_speed_unit=ms&timezone=Antarctica%2FVostok&forecast_days=5"
    raw = subprocess.check_output(["curl", "-4", "-sS", "-m", "6", u]).decode("utf-8")
    d = json.loads(raw)
    c, dd = d["current"], d["daily"]
    t = round(c["temperature_2m"])
    tf = round(c["apparent_temperature"])
    w = round(c["wind_speed_10m"])
    g = round(c.get("wind_gusts_10m") or w)
    p = round(c["surface_pressure"] * 0.750062)
    ic = ico(c.get("weather_code", 0))
    wd = wdir(c.get("wind_direction_10m"))

    d_lines = []
    for i, ds in enumerate(dd["time"]):
        dt = datetime.strptime(ds, "%Y-%m-%d")
        lbl = "Сегодня" if i == 0 else f"{DAYS[dt.weekday()]} {dt.strftime('%d.%m')}"
        t1, t2 = round(dd["temperature_2m_min"][i]), round(dd["temperature_2m_max"][i])
        d_lines.append(f"  {lbl:<8} {ico(dd['weather_code'][i])}  {t1}°..{t2}°C  |  💨 {round(dd['wind_speed_10m_max'][i])} м/с")

    out = "\n".join([
        f"<txt>{ic} {t}°C  {w} м/с  {p} мм</txt>",
        "<tool>" + "\n".join([
            f"<span foreground='#ffffff' weight='bold'>🐧 Станция Восток (Антарктида, 3488 м) — {ic} {t}°C</span>",
            f"<span foreground='#e6eaee'>🥶 Ощущается как: {tf}°C  |  💧 Влажность: {round(c.get('relative_humidity_2m', 0))}%</span>",
            f"<span foreground='#e6eaee'>💨 Ветер: {w} м/с {wd} (порывы {g} м/с)  |  ⏲ Давление: {p} мм рт. ст.</span>",
            f"<span foreground='#9ee7dc'>🧭 Координаты: 78°27′ ю.ш. 106°50′ в.д. (Полюс холода Земли)</span>",
            "",
            "<span foreground='#ffffff' weight='bold'>📅 Прогноз на 5 дней:</span>",
            f"<span foreground='#e6eaee'>{chr(10).join(d_lines)}</span>"
        ]) + "</tool>"
    ]) + "\n"
    with open(CACHE, "w", encoding="utf-8") as f: f.write(out)
    print(out, end="")
except Exception as e:
    print(f"<txt>🐧 нет связи</txt>\n<tool>{e}</tool>")
