#!/usr/bin/env python3
import gzip, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

MSK = timezone(timedelta(hours=3))
M3U_PATHS = [
    os.path.expanduser("~/Новая папка333/super_tv_final/universal.m3u8"),
    os.path.expanduser("~/.config/ussm-tv/universal.m3u8"),
    os.path.expanduser("~/super_tv_final/universal.m3u8"),
    os.path.expanduser("~/.config/tv_epg/channels.m3u"),
]
CACHE_DIR = os.path.expanduser("~/.cache/tv_epg")
EPG_CACHE = os.path.join(CACHE_DIR, "epg.xml.gz")
FAST_JSON = os.path.join(CACHE_DIR, "epg_fast.json")
EPG_URL = "/".join(["https:/", "iptvx.one", "epg", "epg_lite.xml.gz"])

os.makedirs(CACHE_DIR, exist_ok=True)

ALIASES = {
    "первый": ["первыйканал", "1канал", "1tv"],
    "россия1": ["россия", "rossia1"],
    "россияк": ["культура", "россиякультура"],
    "твцентр": ["твц", "tvc"],
    "рентв": ["рен", "rentv"],
    "пятыйканал": ["5канал", "пятый"],
    "че": ["перец", "che"],
    "матч": ["матчтв", "matchtv"],
    "стс": ["ctc"],
    "стсlove": ["стслав", "ctclove"],
    "домашний": ["domashniy"],
    "пятница": ["pyatnitsa"],
    "звезда": ["телеканалзвезда", "zvezda"],
    "мир": ["мир24", "mirtv"],
    "отр": ["общественноетелевидениероссии"],
    "спас": ["телеканалспас"],
    "карусель": ["karusel"],
    "музтв": ["муз", "muztv"],
    "2x2": ["2х2"],
    "ю": ["каналю"],
}

def norm_name(name):
    s = name.lower().replace("ё", "е")
    s = re.sub(r"\b(full\s*hd|fhd|uhd|4k|hd|sd|orig|tv|тв|телеканал|канал)\b", " ", s)
    s = re.sub(r"\(\+\d+\)|\+\d+", " ", s)
    return "".join(ch for ch in s if ch.isalnum())

def expand_keys(norm_k):
    keys = {norm_k}
    for base, alts in ALIASES.items():
        if norm_k == base or norm_k in alts:
            keys.add(base)
            keys.update(alts)
    return keys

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
                            channels.append(name)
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

def sync_epg(force_download=False):
    need = force_download or not os.path.exists(EPG_CACHE)
    if not need:
        age = datetime.now().timestamp() - os.path.getmtime(EPG_CACHE)
        if age > 10800 or os.path.getsize(EPG_CACHE) < 50000:
            need = True

    if need:
        try:
            req = urllib.request.Request(EPG_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as r, open(EPG_CACHE + ".tmp", "wb") as f:
                f.write(r.read())
            os.replace(EPG_CACHE + ".tmp", EPG_CACHE)
        except Exception:
            pass

    channels = parse_all_m3u()
    alias_to_targets = {}
    sched = {}
    for ch in channels:
        nk = norm_name(ch)
        if not nk:
            continue
        sched[nk] = []
        for k in expand_keys(nk):
            alias_to_targets.setdefault(k, set()).add(nk)

    id_to_targets = {}
    now = datetime.now(MSK)
    min_dt = now - timedelta(minutes=30)
    max_dt = now + timedelta(hours=18)

    if os.path.exists(EPG_CACHE):
        try:
            with gzip.open(EPG_CACHE, "rb") as gz:
                for _ev, el in ET.iterparse(gz, events=("end",)):
                    if el.tag == "channel":
                        cid = el.attrib.get("id", "")
                        matched = set()
                        for dn in el.findall("display-name"):
                            if dn.text:
                                nn = norm_name(dn.text)
                                if nn in alias_to_targets:
                                    matched.update(alias_to_targets[nn])
                        if matched:
                            id_to_targets[cid] = matched
                        el.clear()
                    elif el.tag == "programme":
                        targets = id_to_targets.get(el.attrib.get("channel", ""))
                        if targets:
                            st = parse_xmltv_dt(el.attrib.get("start", ""))
                            sp = parse_xmltv_dt(el.attrib.get("stop", ""))
                            if st and sp and sp >= min_dt and st <= max_dt:
                                t_el = el.find("title")
                                title = t_el.text.strip() if (t_el is not None and t_el.text) else "Передача"
                                entry = (st, sp, title)
                                for t in targets:
                                    sched[t].append(entry)
                        el.clear()
        except Exception:
            pass

    out = {}
    for k, items in sched.items():
        if not items:
            continue
        items.sort(key=lambda x: x[0])
        out[k] = [
            {
                "start": int(st.timestamp()),
                "stop": int(sp.timestamp()),
                "time": st.strftime("%H:%M"),
                "title": title
            }
            for st, sp, title in items
        ]

    tmp_json = FAST_JSON + ".tmp"
    with open(tmp_json, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_json, FAST_JSON)
    print(f"✅ EPG готов для {len(out)} из {len(sched)} каналов")


def clean_logo_key(name):
    s = re.sub(r"\([^)]*\)", " ", name.lower().replace("ё", "е"))
    s = " " + re.sub(r"[^a-zа-я0-9]+", " ", s) + " "
    for _ in range(3):
        s = re.sub(r" (full hd|fhd|uhd|4k|hd|sd|orig|tv|тв|телеканал|канал) ", " ", s)
    return re.sub(r"[^a-zа-я0-9]", "", s).replace("ь", "").replace("ъ", "")

def sync_missing_logos():
    icon_dirs = [
        os.path.expanduser("~/.local/share/ussm-tv/my_logos"),
        os.path.expanduser("~/.local/share/ussm-tv/icons"),
        os.path.expanduser("~/Новая папка333/super_tv_final/my_logos"),
        os.path.expanduser("~/Новая папка333/super_tv_final/icons"),
    ]
    save_dir = os.path.expanduser("~/.local/share/ussm-tv/icons")
    os.makedirs(save_dir, exist_ok=True)

    existing = set()
    for d in icon_dirs:
        if os.path.isdir(d):
            for fn in os.listdir(d):
                stem = os.path.splitext(fn)[0]
                existing.add(clean_logo_key(stem))

    # Собираем каналы и tvg-logo из M3U
    channels = []
    for m3u in M3U_PATHS:
        if not os.path.isfile(m3u):
            continue
        with open(m3u, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line.startswith("#EXTINF:"):
                    m_logo = re.search(r'tvg-logo="([^"]+)"', line)
                    tvg_url = m_logo.group(1) if m_logo else ""
                    ch_name = line.rsplit(",", 1)[-1].strip()
                    if ch_name:
                        channels.append((ch_name, tvg_url))

    # Индексируем 4436 иконок из epg.xml.gz
    xml_icons = {}
    if os.path.isfile(EPG_CACHE):
        try:
            with gzip.open(EPG_CACHE, "rb") as f:
                for _, el in ET.iterparse(f, events=("end",)):
                    if el.tag == "channel":
                        ic = el.find("icon")
                        src = ic.get("src") if ic is not None else ""
                        if src:
                            for dn in el.findall("display-name"):
                                if dn.text:
                                    k = clean_logo_key(dn.text)
                                    for ek in expand_keys(k):
                                        xml_icons.setdefault(ek, src)
                        el.clear()
        except Exception:
            pass

    downloaded = 0
    for ch_name, tvg_url in channels:
        k = clean_logo_key(ch_name)
        if not k:
            continue
        keys = expand_keys(k)
        if any(ek in existing for ek in keys):
            continue
        url = tvg_url
        if not url:
            for ek in keys:
                if ek in xml_icons:
                    url = xml_icons[ek]
                    break
        if not url or not url.startswith("http"):
            continue
        ext = os.path.splitext(url.split("?")[0])[1].lower()
        if ext not in (".png", ".jpg", ".jpeg", ".svg"):
            ext = ".png"
        dest = os.path.join(save_dir, k + ext)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=2) as resp:
                data = resp.read()
                if len(data) > 200:
                    with open(dest, "wb") as out_f:
                        out_f.write(data)
                    existing.add(k)
                    downloaded += 1
        except Exception:
            pass
    if downloaded >= 25:
            break
    if downloaded:
        print(f"🎨 Автоматически докачано новых логотипов: {downloaded}")

if __name__ == "__main__":
    sync_epg(force_download=("--force" in sys.argv))
    sync_missing_logos()
