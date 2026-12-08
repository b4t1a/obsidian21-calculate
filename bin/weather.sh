#!/usr/bin/env python3
import sys, os, json, math, time, subprocess
from datetime import datetime, timezone, timedelta
from itertools import islice

LAT, LON = 64.5401, 40.5433
OWM_KEY = "a7db5b75d424cba988b5824bdf19606a"
MODE_FILE = os.path.expanduser("~/.cache/weather_provider.mode")
SRC_ARG = sys.argv[sys.argv.index("--src") + 1] if "--src" in sys.argv and len(sys.argv) > sys.argv.index("--src") + 1 else None
CACHE_FILE = f"/dev/shm/weather_{SRC_ARG}.cache" if SRC_ARG else "/dev/shm/weather_genmon.cache"
os.makedirs(os.path.dirname(MODE_FILE), exist_ok=True)

if "--toggle" in sys.argv:
    cur = open(MODE_FILE).read().strip() if os.path.exists(MODE_FILE) else "yr"
    nxt = {"yr": "openmeteo", "openmeteo": "owm"}.get(cur, "yr")
    with open(MODE_FILE, "w") as f: f.write(nxt)
    if os.path.exists(CACHE_FILE): os.remove(CACHE_FILE)
    sys.exit(0)

if os.path.exists(CACHE_FILE) and (time.time() - os.path.getmtime(CACHE_FILE) < 900):
    print(open(CACHE_FILE, encoding="utf-8").read(), end="")
    sys.exit(0)

DAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

def http_get(url):
    return subprocess.check_output(["curl", "-4", "-sS", "-L", "--compressed", "-m", "15", "-A", "ConkyWeatherReporter/2.1 (contact: testweather@gmail.com)", url], stderr=subprocess.PIPE).decode("utf-8")

def yr_icon(sym):
    b = sym.split("_")[0] if sym else ""
    for k, v in [("thunder","⛈"),("heavyrain","🌧"),("rainshowers","🌦"),("lightrain","🌦"),("rain","🌧"),("heavysnow","❄"),("snow","🌨"),("sleet","🌨"),("fog","🌫"),("partlycloudy","⛅"),("fair","🌤"),("clearsky","☀️")]:
        if k in b: return v
    return "🌥"

def wmo_icon(c):
    if c == 0: return "☀️"
    if c == 1: return "🌤"
    if c == 2: return "⛅"
    if c == 3: return "🌥"
    if c in (45,48): return "🌫"
    if c in (51,53,55,56,57,80,81): return "🌦"
    if c in (61,63,65,66,67,82): return "🌧"
    if c in (71,73,75,77,85,86): return "🌨"
    if c in (95,96,99): return "⛈"
    return "🌥"

def owm_icon(wid):
    if wid == 800: return "☀️"
    if wid in (801, 802): return "⛅"
    if wid in (803, 804): return "🌥"
    if 200 <= wid < 300: return "⛈"
    if 300 <= wid < 600: return "🌧"
    if 600 <= wid < 700: return "🌨"
    if 700 <= wid < 800: return "🌫"
    return "🌥"

def wind_dir_ru(deg):
    if deg is None: return ""
    return ["↓С", "↙СВ", "←В", "↖ЮВ", "↑Ю", "↗ЮЗ", "→З", "↘СЗ"][int((deg + 22.5) / 45.0) % 8]

def calc_moon(dt_utc):
    days = (dt_utc - datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)).total_seconds() / 86400.0
    phase = (days % 29.530588853) / 29.530588853
    illum = round((1.0 - math.cos(2.0 * math.pi * phase)) * 50.0)
    phases = [("🌑","Новолуние"),("🌒","Растущий серп"),("🌓","Первая четверть"),("🌔","Растущая Луна"),("🌕","Полнолуние"),("🌖","Убывающая Луна"),("🌗","Последняя четверть"),("🌘","Убывающий серп")]
    ico, name = phases[int((phase * 8.0) + 0.5) % 8]
    return f"{ico} Луна: {name} ({illum}%)"

def calc_sun(dt_local, lat, lon, tz_offset):
    n = dt_local.timetuple().tm_yday
    lat_r = math.radians(lat)
    decl = math.radians(23.44) * math.sin(math.radians(360.0 / 365.0 * (n - 81)))
    cos_h = (math.cos(math.radians(90.833)) - math.sin(lat_r) * math.sin(decl)) / (math.cos(lat_r) * math.cos(decl))
    if cos_h > 1: return "полярная ночь", "—", "0 ч"
    if cos_h < -1: return "полярный день", "—", "24 ч"
    h_deg = math.degrees(math.acos(cos_h))
    eq_t = 9.87 * math.sin(2 * math.radians(360.0 / 365.0 * (n - 81))) - 7.53 * math.cos(math.radians(360.0 / 365.0 * (n - 81))) - 1.5 * math.sin(math.radians(360.0 / 365.0 * (n - 81)))
    noon = 12.0 + tz_offset - (lon / 15.0) - (eq_t / 60.0)
    sr, ss = noon - (h_deg / 15.0), noon + (h_deg / 15.0)
    dur = (ss - sr) * 60.0
    def fmt(v):
        v %= 24; hh, mm = int(v), int(round((v - int(v)) * 60))
        if mm == 60: hh, mm = (hh + 1) % 24, 0
        return f"{hh:02d}:{mm:02d}"
    return fmt(sr), fmt(ss), f"{int(dur // 60)} ч {int(round(dur % 60)):02d} мин"

def fetch_astro_yr(now_msk, lat, lon):
    try:
        ds = now_msk.strftime("%Y-%m-%d")
        u_sun = f"https://met.no{lat}&lon={lon}&date={ds}&offset=+03:00"
        u_moon = f"https://met.no{lat}&lon={lon}&date={ds}&offset=+03:00"
        js = json.loads(http_get(u_sun)).get("properties", {})
        jm = json.loads(http_get(u_moon)).get("properties", {})
        sr_raw = js.get("sunrise", {}).get("time", "")
        ss_raw = js.get("sunset", {}).get("time", "")
        mr_raw = jm.get("moonrise", {}).get("time", "")
        ms_raw = jm.get("moonset", {}).get("time", "")
        sr = sr_raw[11:16] if len(sr_raw) >= 16 else None
        ss = ss_raw[11:16] if len(ss_raw) >= 16 else None
        mr = mr_raw[11:16] if len(mr_raw) >= 16 else "—"
        ms = ms_raw[11:16] if len(ms_raw) >= 16 else "—"
        if sr and ss:
            t1 = datetime.strptime(sr, "%H:%M")
            t2 = datetime.strptime(ss, "%H:%M")
            mins = int((t2 - t1).total_seconds() // 60)
            dl = f"{mins // 60} ч {mins % 60:02d} мин"
            return sr, ss, dl, f"🌘 Восход Луны: {mr}  |  Закат Луны: {ms}"
    except Exception:
        pass
    sr, ss, dl = calc_sun(now_msk, lat, lon, 3)
    return sr, ss, dl, ""

def fetch_yr(now_msk):
    u = "htt" + "ps://api.met.no/weatherapi/locationforecast/2.0/compact?lat=" + str(LAT) + "&lon=" + str(LON)
    ts = json.loads(http_get(u)).get("properties", {}).get("timeseries", [])
    cur = ts[0]
    det, n1 = cur["data"]["instant"]["details"], cur["data"].get("next_1_hours", {})
    msk = timezone(timedelta(hours=3))
    h_items, daily = [], {}
    for item in ts[1:25]:
        dt = datetime.fromisoformat(item["time"].replace("Z", "+00:00")).astimezone(msk)
        dd, dn = item["data"]["instant"]["details"], item["data"].get("next_1_hours", {})
        ht, hp = round(dd.get("air_temperature", 0)), dn.get("details", {}).get("precipitation_amount", 0.0)
        h_items.append(f"{dt.day:02d} {DAYS_RU[dt.weekday()]} {dt.strftime('%H:%M')} {yr_icon(dn.get('summary',{}).get('symbol_code',''))}{'+'+str(ht) if ht>0 else ht}°{' 💧'+str(round(hp,1))+'мм' if hp and hp>0 else '':<7}")
    for item in ts:
        dt = datetime.fromisoformat(item["time"].replace("Z", "+00:00")).astimezone(msk)
        dk, dd = dt.date(), item["data"]["instant"]["details"]
        n1d, n6d = item["data"].get("next_1_hours", {}), item["data"].get("next_6_hours", {})
        pv = (n1d.get("details",{}).get("precipitation_amount",0.0) or 0.0) if n1d else ((n6d.get("details",{}).get("precipitation_amount",0.0) or 0.0)/6.0 if n6d else 0.0)
        sd = (n1d or n6d or item["data"].get("next_12_hours",{})).get("summary",{}).get("symbol_code","")
        rec = daily.setdefault(dk, {"t":[], "w":[], "d":[], "p":0.0, "s":[]})
        if dd.get("air_temperature") is not None: rec["t"].append(dd["air_temperature"])
        rec["w"].append(dd.get("wind_speed", 0))
        if dd.get("wind_from_direction") is not None: rec["d"].append(wind_dir_ru(dd["wind_from_direction"]))
        rec["p"] += pv
        if sd and (9 <= dt.hour <= 18 or not rec["s"]): rec["s"].append(sd)
    d_lines = []
    for dk in list(sorted(daily.keys()))[:10]:
        inf = daily[dk]
        if not inf["t"]: continue
        t1, t2 = round(min(inf["t"])), round(max(inf["t"]))
        dom = max(set(inf["d"]), key=inf["d"].count) if inf["d"] else ""
        bs = next((s for s in inf["s"] if any(x in s for x in ("rain","snow","sleet","thunder"))), next((s for s in inf["s"] if any(x in s for x in ("clear","fair","partly"))), next(iter(inf["s"]), "")))
        lbl = "Сегодня" if dk == now_msk.date() else f"{DAYS_RU[dk.weekday()]} {dk.strftime('%d.%m')}"
        d_lines.append(f"  {lbl:<8} {yr_icon(bs)}  {'+'+str(t1) if t1>0 else t1}°..{'+'+str(t2) if t2>0 else t2}°C  |  💨 {round(max(inf['w']))} м/с{' '+dom if dom else ''}{' | 💧 '+str(round(inf['p'],1))+' мм' if inf['p']>=0.2 else ''}")
    return ("Yr.no", yr_icon(n1.get("summary",{}).get("symbol_code","")), round(det.get("air_temperature",0)), round(det.get("wind_speed",0)), det.get("wind_speed_of_gust"), wind_dir_ru(det.get("wind_from_direction")), round(det.get("relative_humidity",0)), det.get("dew_point_temperature"), det.get("cloud_area_fraction"), round(det.get("air_pressure_at_sea_level",1013)*0.750062), n1.get("details",{}).get("precipitation_amount",0.0), h_items, d_lines)

def fetch_openmeteo(now_msk):
    u = "https://api.open-meteo.com/v1/forecast?latitude=64.5401&longitude=40.5433&current=temperature_2m,relative_humidity_2m,dew_point_2m,precipitation,weather_code,cloud_cover,surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m&hourly=temperature_2m,precipitation,weather_code&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,wind_direction_10m_dominant&wind_speed_unit=ms&timezone=Europe%2FMoscow&forecast_days=10"
    data = json.loads(http_get(u))
    cur, hd, dd = data["current"], data["hourly"], data["daily"]
    ht_l = hd["time"]
    si = next((i for i, t in enumerate(ht_l) if t >= now_msk.strftime("%Y-%m-%dT%H:00")), 0)
    h_items = [f"{datetime.strptime(ht_l[i],'%Y-%m-%dT%H:%M').day:02d} {DAYS_RU[datetime.strptime(ht_l[i],'%Y-%m-%dT%H:%M').weekday()]} {ht_l[i].split('T')[1]} {wmo_icon(hd['weather_code'][i])}{'+'+str(round(hd['temperature_2m'][i])) if round(hd['temperature_2m'][i])>0 else round(hd['temperature_2m'][i])}°{' 💧'+str(round(hd['precipitation'][i],1))+'мм' if hd['precipitation'][i] and hd['precipitation'][i]>0 else '':<7}" for i in range(si+1, min(si+25, len(ht_l)))]
    d_lines = []
    for i, d_str in enumerate(dd["time"]):
        dt_d = datetime.strptime(d_str, "%Y-%m-%d")
        lbl = "Сегодня" if d_str == now_msk.strftime("%Y-%m-%d") else f"{DAYS_RU[dt_d.weekday()]} {dt_d.strftime('%d.%m')}"
        t1, t2 = round(dd["temperature_2m_min"][i]), round(dd["temperature_2m_max"][i])
        wd, pr = wind_dir_ru(dd["wind_direction_10m_dominant"][i]), dd["precipitation_sum"][i]
        d_lines.append(f"  {lbl:<8} {wmo_icon(dd['weather_code'][i])}  {'+'+str(t1) if t1>0 else t1}°..{'+'+str(t2) if t2>0 else t2}°C  |  💨 {round(dd['wind_speed_10m_max'][i])} м/с{' '+wd if wd else ''}{' | 💧 '+str(round(pr,1))+' мм' if pr and pr>=0.2 else ''}")
    return ("Open-Meteo", wmo_icon(cur.get("weather_code",3)), round(cur.get("temperature_2m",0)), round(cur.get("wind_speed_10m",0)), cur.get("wind_gusts_10m"), wind_dir_ru(cur.get("wind_direction_10m")), round(cur.get("relative_humidity_2m",0)), cur.get("dew_point_2m"), cur.get("cloud_cover"), round(cur.get("surface_pressure",1013)*0.750062), cur.get("precipitation",0.0), h_items, d_lines)

def fetch_owm(now_msk):
    base = "api.openweathermap.org/data/2.5"
    cur = json.loads(http_get("htt" + "ps://api.openweathermap.org/data/2.5/weather?q=Arkhangelsk&units=metric&lang=ru&appid=" + OWM_KEY))
    w0, m0, wnd = (cur.get("weather") or [{}]), cur.get("main", {}), cur.get("wind", {})
    prec = (cur.get("rain", {}).get("1h") or cur.get("snow", {}).get("1h") or 0.0)
    _, _, _, _, _, _, _, _, _, _, _, h_items, d_lines = fetch_openmeteo(now_msk)
    return ("OpenWeather", owm_icon(w0.get("id",804)), round(m0.get("temp",0)), round(wnd.get("speed",0)), wnd.get("gust"), wind_dir_ru(wnd.get("deg")), round(m0.get("humidity",0)), None, cur.get("clouds",{}).get("all"), round(m0.get("pressure",1013)*0.750062), prec, h_items, d_lines)

preferred = SRC_ARG if SRC_ARG else "yr"
now_msk = datetime.now(timezone(timedelta(hours=3)))
res, errs = None, []
fn = {"yr": fetch_yr, "openmeteo": fetch_openmeteo, "owm": fetch_owm}.get(preferred, fetch_yr)
try:
    res = fn(now_msk)
except Exception as e:
    errs.append(f"{fn.__name__}: {e}")

if res:
    src, ico, temp, wind, gust, wd, hum, dew, cloud, press, prec, h_items, d_lines = res
    ts = f"+{temp}" if temp > 0 else f"{temp}"
    sr, ss, dl, moon_rs = fetch_astro_yr(now_msk, LAT, LON)
    moon_line = calc_moon(datetime.now(timezone.utc)) + (f"  |  {moon_rs}" if moon_rs else "")
    it_h = iter(h_items)
    h_rows = ["  " + "  |  ".join(r) for r in (list(islice(it_h, 3)) for _ in range(8)) if r]
    out_str = "\n".join([
        f"<txt>{ico} {ts}°C  {wind} м/с  {press} мм </txt>",
        
        "<tool>" + "\n".join([
            f"<span foreground='#ffffff' weight='bold'>📍 Архангельск [{src}] — {ico} {ts}°C ({'осадки '+str(round(prec,1))+' мм' if prec and prec>0 else 'без осадков'})</span>",
            f"<span foreground='#e6eaee'>💨 Ветер: {wind} м/с{' '+wd if wd else ''}{' (порывы '+str(round(gust))+' м/с)' if gust and round(gust)>wind else ''}  |  💧 Влажность: {hum}%{f', точка росы {dew:+.1f}°C' if dew is not None else ''}</span>",
            f"<span foreground='#e6eaee'>⏲ Давление: {press} мм рт. ст.{f', облачность {round(cloud)}%' if cloud is not None else ''}</span>",
            f"<span foreground='#9ee7dc'>🌅 Восход: {sr}  |  🌇 Закат: {ss}  |  ☀ День: {dl}</span>",
            f"<span foreground='#9ee7dc'>{moon_line}</span>", "",
            "<span foreground='#ffffff' weight='bold'>⏱ Почасовой прогноз (24 ч):</span>", f"<span foreground='#e6eaee'>{chr(10).join(h_rows)}</span>", "",
            "<span foreground='#ffffff' weight='bold'>📅 Прогноз на 10 дней:</span>", f"<span foreground='#e6eaee'>{chr(10).join(d_lines)}</span>", "",
            ""
        ]) + "</tool>"
    ]) + "\n"
    with open(CACHE_FILE, "w", encoding="utf-8") as cf: cf.write(out_str)
    print(out_str, end="")
else:
    print(f"<txt>☁ Погода: нет связи </txt>\n<tool>{chr(10).join(errs)}</tool>")
