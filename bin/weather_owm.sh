#!/usr/bin/env python3
import os, json, math, subprocess
from datetime import datetime, timezone, timedelta
DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

KEY = "a7db5b75d424cba988b5824bdf19606a"
LAST = "/dev/shm/weather_owm.last"

def get(path, sec=20):
    u = "htt" + "ps://api.openweathermap.org/data/2.5/" + path + "&appid=" + KEY
    return json.loads(subprocess.check_output(["curl", "-4", "-s", "-m", str(sec), u]).decode("utf-8"))

def ico(wid):
    if wid == 800: return "☀️"
    if wid in (801, 802): return "⛅"
    if wid in (803, 804): return "🌥"
    if 200 <= wid < 300: return "⛈"
    if 300 <= wid < 600: return "🌧"
    if 600 <= wid < 700: return "🌨"
    if 700 <= wid < 800: return "🌫️"
    return "🌥"

def wdir(deg):
    if deg is None: return ""
    return ["↓С", "↙СВ", "←В", "↖ЮВ", "↑Ю", "↗ЮЗ", "→З", "↘СЗ"][int((deg + 22.5) / 45.0) % 8]

def moon(dt_utc):
    days = (dt_utc - datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)).total_seconds() / 86400.0
    ph = (days % 29.530588853) / 29.530588853
    illum = round((1.0 - math.cos(2.0 * math.pi * ph)) * 50.0)
    names = [("🌑","Новолуние"),("🌒","Растущий серп"),("🌓","Первая четверть"),("🌔","Растущая Луна"),("🌕","Полнолуние"),("🌖","Убывающая Луна"),("🌗","Последняя четверть"),("🌘","Убывающий серп")]
    ic, nm = names[int((ph * 8.0) + 0.5) % 8]
    return f"{ic} Луна: {nm} ({illum}%)"

try:
    msk = timezone(timedelta(hours=3))
    now_msk = datetime.now(msk)
    cur = get("weather?q=Arkhangelsk&units=metric&lang=ru", 15)
    w0 = next(iter(cur.get("weather") or []), {})
    m0, wnd, sys0 = cur.get("main", {}), cur.get("wind", {}), cur.get("sys", {})
    prec = (cur.get("rain", {}).get("1h") or cur.get("snow", {}).get("1h") or 0.0)

    t, fl = round(m0.get("temp", 0)), round(m0.get("feels_like", 0))
    ts, fls = f"{t:+d}" if t else "0", f"{fl:+d}" if fl else "0"
    ws, wg = round(wnd.get("speed", 0)), wnd.get("gust")
    pr = round(m0.get("pressure", 1013) * 0.750062)
    vis = round(cur.get("visibility", 10000) / 1000, 1)

    sr_dt = datetime.fromtimestamp(sys0.get("sunrise", 0), tz=msk)
    ss_dt = datetime.fromtimestamp(sys0.get("sunset", 0), tz=msk)
    dur_m = int((ss_dt - sr_dt).total_seconds() // 60)
    dl = f"{dur_m // 60} ч {dur_m % 60:02d} мин"

    air_line = ""
    try:
        ap = next(iter(get("air_pollution?lat=64.5401&lon=40.5433", 4).get("list") or []), {})
        aqi = ap.get("main", {}).get("aqi", 0)
        cmp = ap.get("components", {})
        lbl = {1:"🟢 Отлично", 2:"🟡 Хорошо", 3:"🟠 Умеренно", 4:"🔴 Плохо", 5:"🟣 Опасно"}.get(aqi, "—")
        if aqi:
            air_line = f"<span foreground='#9ee7dc'>🍃 Воздух: {lbl} (AQI {aqi}/5)  |  PM2.5: {cmp.get('pm2_5',0)} | PM10: {cmp.get('pm10',0)} | CO: {round(cmp.get('co',0))} | O₃: {round(cmp.get('o3',0))} мкг/м³</span>"
    except Exception:
        pass

    d_lines = []
    try:
        fc = get("forecast?q=Arkhangelsk&units=metric&lang=ru", 10).get("list", [])
        daily = {}
        for item in fc:
            dt = datetime.fromtimestamp(item.get("dt", 0), tz=msk)
            rec = daily.setdefault(dt.date(), {"t": [], "w": [], "d": [], "p": 0.0, "ids": []})
            im, iw = item.get("main", {}), item.get("wind", {})
            if im.get("temp") is not None: rec["t"].append(im["temp"])
            rec["w"].append(iw.get("speed", 0))
            if iw.get("deg") is not None: rec["d"].append(wdir(iw["deg"]))
            rec["p"] += (item.get("rain", {}).get("3h") or 0.0) + (item.get("snow", {}).get("3h") or 0.0)
            wid = next(iter(item.get("weather") or []), {}).get("id")
            if wid and (9 <= dt.hour <= 18 or not rec["ids"]): rec["ids"].append(wid)
        for dk in sorted(daily.keys())[:5]:
            inf = daily[dk]
            if not inf["t"]: continue
            t1, t2 = round(min(inf["t"])), round(max(inf["t"]))
            s1, s2 = (f"+{t1}" if t1 > 0 else f"{t1}"), (f"+{t2}" if t2 > 0 else f"{t2}")
            dom = max(set(inf["d"]), key=inf["d"].count) if inf["d"] else ""
            bad = next((x for x in inf["ids"] if 200 <= x < 700), next(iter(inf["ids"]), 804))
            lbl = "Сегодня" if dk == now_msk.date() else f"{DAYS[dk.weekday()]} {dk.strftime('%d.%m')}"
            d_lines.append(f"  {lbl:<8} {ico(bad)}  {s1}°..{s2}°C  |  💨 {round(max(inf['w']))} м/с{' '+dom if dom else ''}{' | 💧 '+str(round(inf['p'],1))+' мм' if inf['p']>=0.2 else ''}")
    except Exception:
        pass
    out = "\n".join([
        f"<txt>{ico(w0.get('id',804))} {ts}°C  {ws} м/с  {pr} мм </txt>",
        "<tool>" + "\n".join([
            f"<span foreground='#ffffff' weight='bold'>📍 Архангельск [OpenWeather] — {ico(w0.get('id',804))} {ts}°C (ощущается {fls}°C, {w0.get('description','')})</span>",
            f"<span foreground='#e6eaee'>💨 Ветер: {ws} м/с {wdir(wnd.get('deg'))}{' (порывы '+str(round(wg))+' м/с)' if wg and round(wg)>ws else ''}  |  💧 Влажность: {m0.get('humidity',0)}%  |  👁 Видимость: {vis} км</span>",
            f"<span foreground='#e6eaee'>⏲ Давление: {pr} мм рт. ст.  |  ☁ Облачность: {cur.get('clouds',{}).get('all',0)}%  |  🌧 Осадки (1ч): {prec} мм</span>",
            f"<span foreground='#9ee7dc'>🌅 Восход: {sr_dt.strftime('%H:%M')}  |  🌇 Закат: {ss_dt.strftime('%H:%M')}  |  ☀ День: {dl}</span>",
            f"<span foreground='#9ee7dc'>{moon(datetime.now(timezone.utc))}</span>",
            *([air_line] if air_line else []),
            *(["", "<span foreground='#ffffff' weight='bold'>📅 Прогноз на 5 дней:</span>", f"<span foreground='#e6eaee'>{chr(10).join(d_lines)}</span>"] if d_lines else [])
        ]) + "</tool>"
    ])
    open(LAST, "w", encoding="utf-8").write(out)
    print(out)
except Exception as e:
    if os.path.exists(LAST):
        print(open(LAST, encoding="utf-8").read())
    else:
        print(f"<txt>☁ OWM: офлайн </txt>\n<tool>{e}</tool>")
