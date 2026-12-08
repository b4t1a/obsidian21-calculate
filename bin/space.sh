#!/usr/bin/env python3
import html, json, math, os, subprocess, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from itertools import islice

LAT_ARH, LON_ARH = 64.5401, 40.5433
CACHE_FILE = os.path.expanduser("~/.cache/space_cache.json")

def load_cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_cache(data):
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass

def fetch_json(host, parts, timeout=10, ua="void-xfce-genmon/1.0"):
    url = f"https://{host}/" + "/".join(parts)
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

cache = load_cache()

# 1. Индекс Kp (NOAA SWPC)
try:
    kp_data = fetch_json("services.swpc.noaa.gov", ["json", "planetary_k_index_1m.json"])
    if kp_data:
        last_kp = list(kp_data).pop()
        cache["kp"] = float(last_kp.get("estimated_kp", last_kp.get("kp_index", 0)))
except Exception:
    pass

# 2. Солнечный ветер (DSCOVR rtsw_wind_1m.json)
try:
    pl_data = fetch_json("services.swpc.noaa.gov", ["json", "rtsw", "rtsw_wind_1m.json"])
    for row in reversed(list(pl_data)):
        if isinstance(row, dict) and row.get("proton_speed") is not None:
            cache["sw_speed"] = float(row.get("proton_speed"))
            cache["sw_dens"] = float(row.get("proton_density") or 0)
            break
except Exception:
    pass

# 3. Координаты МКС
try:
    iss = fetch_json("api.wheretheiss.at", ["v1", "satellites", "25544"])
    ilat = float(iss.get("latitude", 0))
    ilon = float(iss.get("longitude", 0))
    ialt = round(float(iss.get("altitude", 418)))
    ivel = round(float(iss.get("velocity", 27600)))
    vis = "на солнце ☀️" if iss.get("visibility") == "daylight" else "в тени Земли 🌑"
    dist = round(haversine_km(LAT_ARH, LON_ARH, ilat, ilon))
    near_tag = " (В ЗОНЕ ВИДИМОСТИ НАД СЕВЕРОМ!)" if dist <= 2200 else ""
    cache["iss"] = f"  🛰️ МКС: {ilat:+.1f}°, {ilon:+.1f}° | выс. {ialt} км | {ivel} км/ч ({vis})\n     Расстояние от Архангельска: {dist} км{near_tag}"
except Exception:
    pass

# 4. Ближайшие астероиды (NASA JPL CAD API)
try:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    end_str = (datetime.now(timezone.utc) + timedelta(days=14)).strftime("%Y-%m-%d")
    cad = fetch_json("ssd-api.jpl.nasa.gov", [f"cad.api?date-min={now_str}&date-max={end_str}&dist-max=0.05&sort=dist"])
    rows = cad.get("data", [])
    ast_tmp = []
    for r in islice(rows, 3):
        it = iter(r)
        name = next(it, "?")
        next(it, None); next(it, None)
        cd = next(it, "?")
        dist_au = float(next(it, 0))
        next(it, None); next(it, None)
        v_rel = float(next(it, 0))
        dist_ld = dist_au * 389.17
        ast_tmp.append(f"  ☄️ {name}: {cd} | {dist_ld:.1f} LD ({round(dist_au * 149597870 / 1000)} тыс. км) | {v_rel:.1f} км/с")
    if ast_tmp:
        cache["ast"] = ast_tmp
except Exception:
    pass

# 5. Радиотелескопы дальней космической связи (NASA DSN)
try:
    dsn_url = "https://eyes.nasa.gov/dsn/data/dsn.xml"
    xml_raw = subprocess.check_output(["curl", "-4", "-sSL", "-m", "10", "-A", "Mozilla/5.0", dsn_url], timeout=12).decode("utf-8")
    root = ET.fromstring(xml_raw)
    st_names = {"gdscc": "Голдстоун", "mdscc": "Мадрид", "cdscc": "Канберра"}
    sc_names = {
        "VGR1": "Вояджер-1", "VGR2": "Вояджер-2", "JWST": "Джеймс Уэбб",
        "M20": "Perseverance", "MSL": "Curiosity", "JNO": "Юнона", "BEPI": "BepiColombo", "RST": "Телескоп Роман", "IMAP": "IMAP",
        "NHPC": "New Horizons", "LRO": "LRO (Луна)", "MRO": "MRO (Марс)",
        "PSY": "Психея", "EURC": "Europa Clipper", "LUCY": "Люси",
        "CHDR": "Чандра", "SOHO": "SOHO", "ACE": "ACE", "DSCO": "DSCOVR"
    }
    dsn_lines = []
    cur_st = ""
    for el in root:
        if el.tag == "station":
            cur_st = st_names.get(el.attrib.get("name", "").lower(), el.attrib.get("friendlyName", ""))
        elif el.tag == "dish":
            dish_id = el.attrib.get("name", "?")
            down = el.find("downSignal")
            up = el.find("upSignal")
            targets = [t.attrib.get("name", "") for t in el.findall("target") if t.attrib.get("name") and t.attrib.get("name") != "DSN"]
            for sig in (down, up):
                if sig is not None and sig.attrib.get("spacecraft") and sig.attrib.get("spacecraft") != "DSN":
                    targets.append(sig.attrib.get("spacecraft"))
            if not targets:
                continue
            band = down.attrib.get("band", "") if down is not None else ""
            rate_raw = down.attrib.get("dataRate", "") if down is not None else ""
            try:
                r_val = float(rate_raw)
                rate_str = f" | {r_val/1000:.1f} кбит/с" if r_val >= 1000 else (f" | {round(r_val)} бит/с" if r_val > 0 else "")
            except Exception:
                rate_str = ""
            pretty_t = ", ".join(sc_names.get(t, t) for t in dict.fromkeys(targets))
            b_str = f" ({band}-band)" if band else ""
            dsn_lines.append(f"  📡 {cur_st} [{dish_id}]: {pretty_t}{b_str}{rate_str}")
    if dsn_lines:
        cache["dsn"] = "\n".join(dsn_lines[:4])
    else:
        cache["dsn"] = "  📡 NASA DSN: антенны на перенаведении"
except Exception:
    if "dsn" not in cache:
        cache["dsn"] = "  📡 NASA DSN: нет связи с сервером JPL"

# 6. Большой адронный коллайдер (CERN LHC)
try:
    lhc = fetch_json("lhcstatus2.ovh", ["vistars.json"], timeout=8)
    mode = html.escape(str(lhc.get("mode") or lhc.get("beam_mode") or "LONG SHUTDOWN 3 (HiLumi)"))
    energy = lhc.get("energy") or lhc.get("beam_energy")
    en_str = f" | энергия {energy} ГэВ" if energy and str(energy) != "0" else " | пучки отключены (модернизация HiLumi)"
    cache["lhc"] = f"  ⚛️ CERN LHC: {mode}{en_str}"
except Exception:
    if "lhc" not in cache:
        cache["lhc"] = "  ⚛️ CERN LHC: LONG SHUTDOWN 3 (модернизация HiLumi-LHC)"

save_cache(cache)

kp_val = cache.get("kp")
sw_speed = cache.get("sw_speed")
sw_dens = cache.get("sw_dens")
iss_line = cache.get("iss", "  🛰️ МКС: нет связи с трекером")
ast_lines = cache.get("ast", [])
dsn_block = cache.get("dsn", "  📡 NASA DSN: нет данных")
lhc_line = cache.get("lhc", "  ⚛️ CERN LHC: нет данных")

if kp_val is not None:
    if kp_val >= 5.0:
        aur_txt = f"🔥 МАГНИТНАЯ БУРЯ (Kp {kp_val:.1f}) — яркое сияние в Архангельске!"
        c_kp = "#ff5555"
    elif kp_val >= 3.5:
        aur_txt = f"🌌 Kp {kp_val:.1f} — хороший шанс сияния на северном горизонте Архангельска!"
        c_kp = "#50fa7b"
    elif kp_val >= 2.5:
        aur_txt = f"✨ Kp {kp_val:.1f} — слабая возмущённость, возможно тусклое сияние у горизонта"
        c_kp = "#ffb86c"
    else:
        aur_txt = f"🟢 Kp {kp_val:.1f} — магнитосфера спокойна (сполохи маловероятны)"
        c_kp = "#8be9fd"
    kp_short = f"Kp:{kp_val:.1f}"
else:
    aur_txt = "⚪ Индекс Kp: нет данных NOAA"
    c_kp = "#f8f8f2"
    kp_short = "Kp:?"

sw_short = f" 🌬️{round(sw_speed)}км/с" if sw_speed is not None else ""
panel_txt = f"🛸 <span foreground='{c_kp}'>{kp_short}</span>{sw_short} "

lines = [
    "🛸 КОСМИЧЕСКИЙ РАДАР (NOAA / NASA JPL / DSN / МКС):",
    aur_txt,
]
if sw_speed is not None:
    lines.append(f"  ☀️ Солнечный ветер (L1 DSCOVR): {round(sw_speed)} км/с, плотность {sw_dens:.1f} п/см³")

lines.append("Орбита Земли:")
lines.append(iss_line)

lines.append("Ближайшие астероиды (14 дней, &lt; 20 LD):")
if ast_lines:
    lines.extend(ast_lines)
else:
    lines.append("  • Крупных сближений ближе 20 дистанций до Луны не ожидается")

lines.append("Радиотелескопы NASA Deep Space Network:")
lines.append(dsn_block)

lines.append("Ускорители Земли:")
lines.append(lhc_line)

print(f"<txt>{panel_txt}</txt>")
print(f"<tool>{chr(10).join(lines)}")

# --- БЛОК ОБЛАЧНОСТИ АРХАНГЕЛЬСКА И УВЕДОМЛЕНИЯ О СИЯНИИ ---
try:
    met_url = "https://" + "api" + chr(46) + "met" + chr(46) + "no/weatherapi/locationforecast/2.0/compact?lat=64.5401&lon=40.5433"
    req_m = urllib.request.Request(met_url, headers={"User-Agent": "ConkyWeatherReporter/2.1 (contact: testweather@gmail.com)"})
    with urllib.request.urlopen(req_m, timeout=10) as rm:
        mdata = json.loads(rm.read().decode("utf-8"))
    ts = mdata.get("properties", {}).get("timeseries", [])
    if ts:
        det = next(iter(ts)).get("data", {}).get("instant", {}).get("details", {})
        cloud_val = det.get("cloud_area_fraction")
        temp_val = det.get("air_temperature")
        if cloud_val is not None:
            clouds = round(float(cloud_val))
            sky_desc = "Ясно — отличный обзор!" if clouds <= 40 else ("Переменная облачность" if clouds <= 70 else "Пасмурно (сияние за облаками)")
            t_str = f", {round(float(temp_val)):+d}°C" if temp_val is not None else ""
            print(f"☁️ Небо над Архангельском: {clouds}% ({sky_desc}{t_str})")
            if kp_val is not None and kp_val >= 3.5 and clouds <= 55:
                flag = "/tmp/aurora_alert.flag"
                if not os.path.exists(flag) or (time.time() - os.path.getmtime(flag) > 10800):
                    open(flag, "w").close()
                    subprocess.Popen(["notify-send", "-t", "12000", "-i", "weather-clear-night", "🌌 Полярное сияние над Архангельском!", f"Индекс Kp {kp_val:.1f}, облачность {clouds}% ({sky_desc}). Глянь на север!"])
except Exception:
    pass

print("</tool>")
