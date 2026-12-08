#!/usr/bin/env python3
import gzip, json, os, re, subprocess, sys, threading, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

MSK = timezone(timedelta(hours=3))
M3U_PATHS = [
    os.path.expanduser("~/super_tv_final/universal.m3u8"),
    os.path.expanduser("~/.config/tv_epg/channels.m3u"),
]
LOGOS_DIR = os.path.expanduser("~/super_tv_final/my_logos")
CACHE_DIR = os.path.expanduser("~/.cache/tv_epg")
EPG_CACHE = os.path.join(CACHE_DIR, "epg.xml.gz")
FAST_JSON = os.path.join(CACHE_DIR, "epg_fast.json")
EPG_URL = "https://iptvx.one"

os.makedirs(CACHE_DIR, exist_ok=True)

def norm_name(name):
    s = name.lower()
    s = re.sub(r"\b(full\s*hd|fhd|uhd|4k|hd|sd|orig|tv|тв)\b", " ", s)
    s = re.sub(r"\(\+\d+\)|\+\d+", " ", s)
    return "".join(ch for ch in s if ch.isalnum())

def parse_all_m3u():
    channels = []
    seen = set()
    for path in M3U_PATHS:
        if not os.path.exists(path):
            continue
        cur_name = ""
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    s = line.strip()
                    if s.startswith("#EXTINF:") and "," in s:
                        cur_name = s.split(",", 1).pop().strip()
                    elif s and not s.startswith("#"):
                        name = cur_name or "Канал"
                        if name not in seen:
                            seen.add(name)
                            channels.append((name, s))
                        cur_name = ""
        except Exception:
            pass
    return channels

def parse_xmltv_dt(ts_str):
    if len(ts_str) < 14:
        return None
    try:
        dt = datetime(
            int(ts_str[0:4]), int(ts_str[4:6]), int(ts_str[6:8]),
            int(ts_str[8:10]), int(ts_str[10:12]), int(ts_str[12:14])
        )
        tz_part = ts_str[15:].strip() if len(ts_str) > 15 else "+0300"
        sign = -1 if tz_part.startswith("-") else 1
        hh = int(tz_part[1:3]) if len(tz_part) >= 3 and tz_part[1:3].isdigit() else 3
        mm = int(tz_part[3:5]) if len(tz_part) >= 5 and tz_part[3:5].isdigit() else 0
        return dt.replace(tzinfo=timezone(timedelta(hours=sign * hh, minutes=sign * mm))).astimezone(MSK)
    except Exception:
        return None

def save_fast_json(sched):
    out = {}
    for k, items in sched.items():
        if not items:
            continue
        out[k] = [
            {
                "start": int(st.timestamp()),
                "stop": int(sp.timestamp()),
                "time": st.strftime("%H:%M"),
                "title": title
            }
            for st, sp, title in items
        ]
    tmp_path = FAST_JSON + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, FAST_JSON)

def load_epg(channels, force_download=False):
    need = force_download or not os.path.exists(EPG_CACHE)
    if not need:
        age = datetime.now().timestamp() - os.path.getmtime(EPG_CACHE)
        if age > 10800 or os.path.getsize(EPG_CACHE) < 50000:
            need = True

    if need:
        try:
            req = urllib.request.Request(EPG_URL, headers={"User-Agent": "void-tv-epg/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r, open(EPG_CACHE + ".tmp", "wb") as f:
                f.write(r.read())
            os.replace(EPG_CACHE + ".tmp", EPG_CACHE)
        except Exception:
            pass

    wanted = {norm_name(n): n for n, _ in channels if norm_name(n)}
    id_map, sched = {}, {k: [] for k in wanted}
    now = datetime.now(MSK)
    min_dt = now - timedelta(minutes=30)
    max_dt = now + timedelta(hours=18)

    if not os.path.exists(EPG_CACHE):
        return sched

    try:
        with gzip.open(EPG_CACHE, "rb") as gz:
            for _ev, el in ET.iterparse(gz, events=("end",)):
                if el.tag == "channel":
                    cid = el.attrib.get("id", "")
                    for dn in el.findall("display-name"):
                        if dn.text:
                            nn = norm_name(dn.text)
                            if nn in wanted:
                                id_map[cid] = nn
                    el.clear()
                elif el.tag == "programme":
                    nn = id_map.get(el.attrib.get("channel", ""))
                    if nn:
                        st = parse_xmltv_dt(el.attrib.get("start", ""))
                        sp = parse_xmltv_dt(el.attrib.get("stop", ""))
                        if st and sp and sp >= min_dt and st <= max_dt:
                            t_el = el.find("title")
                            title = t_el.text.strip() if (t_el is not None and t_el.text) else "Передача"
                            sched[nn].append((st, sp, title))
                    el.clear()
    except Exception:
        pass

    for k in sched:
        sched[k].sort(key=lambda x: x)

    save_fast_json(sched)
    return sched

if __name__ == "__main__":
    chs = parse_all_m3u()
    load_epg(chs, force_download=("--force" in sys.argv))
    print("✅ epg_fast.json обновлён:", FAST_JSON)
