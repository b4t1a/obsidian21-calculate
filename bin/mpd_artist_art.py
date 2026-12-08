#!/usr/bin/env python3
import json, os, shutil, subprocess, time, urllib.parse, urllib.request
from itertools import islice

MUSIC_DIR = os.path.expanduser("~/Музыка")
CACHE_DIR = os.path.expanduser("~/.cache/mpd_artists")
def fix_cp1251(s):
    if not s: return s
    s = "".join(ch for ch in s if ord(ch) >= 32)
    if not s: return s
    if any(0xC0 <= ord(c) <= 0xFF for c in s):
        try: return s.encode("latin1").decode("cp1251")
        except Exception: pass
    return s

CURRENT_IMG = os.path.join(CACHE_DIR, "current.jpg")
TMP_IMG = os.path.join(CACHE_DIR, "tmp_cover.jpg")
os.makedirs(CACHE_DIR, exist_ok=True)

def safe_name(text):
    clean = "".join(ch if ch.isalnum() else "_" for ch in text.strip())
    return clean.strip("_") or "unknown"

def extract_embedded_art(rel_path):
    if not rel_path:
        return None
    full_path = os.path.join(MUSIC_DIR, rel_path)
    if not os.path.exists(full_path):
        return None
    if os.path.exists(TMP_IMG):
        os.remove(TMP_IMG)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", full_path, "-an", "-vcodec", "mjpeg", "-f", "image2", TMP_IMG],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5
        )
        if os.path.exists(TMP_IMG) and os.path.getsize(TMP_IMG) > 1000:
            return TMP_IMG
    except Exception:
        pass
    return None

def fetch_online_photo(artist):
    fname = os.path.join(CACHE_DIR, f"{safe_name(artist)}.jpg")
    if os.path.exists(fname) and os.path.getsize(fname) > 2000:
        return fname
    q = urllib.parse.quote(artist)
    pic_url = None

    try:
        host = ".".join(("api", "deezer", "com"))
        url = f"https://{host}/search/artist?q={q}&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "void-mpd-art/1.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        first = next(iter(data.get("data", [])), None)
        if first:
            pic_url = first.get("picture_big") or first.get("picture_medium") or first.get("picture")
    except Exception:
        pass

    if not pic_url:
        try:
            host2 = ".".join(("itunes", "apple", "com"))
            url2 = f"https://{host2}/search?term={q}&entity=song&limit=1"
            req2 = urllib.request.Request(url2, headers={"User-Agent": "void-mpd-art/1.0"})
            with urllib.request.urlopen(req2, timeout=6) as resp2:
                data2 = json.loads(resp2.read().decode("utf-8"))
            first2 = next(iter(data2.get("results", [])), None)
            if first2 and first2.get("artworkUrl100"):
                pic_url = first2.get("artworkUrl100").replace("100x100bb", "400x400bb")
        except Exception:
            pass

    if not pic_url:
        return None

    try:
        req_img = urllib.request.Request(pic_url, headers={"User-Agent": "void-mpd-art/1.0"})
        with urllib.request.urlopen(req_img, timeout=8) as r_img:
            raw = r_img.read()
        if len(raw) > 2000:
            with open(fname, "wb") as f:
                f.write(raw)
            return fname
    except Exception:
        pass
    return None

last_file = ""

def on_track_change():
    global last_file
    try:
        state = subprocess.check_output(["mpc", "status"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
        if "playing" not in state and "paused" not in state:
            return
        fpath = subprocess.check_output(["mpc", "current", "-f", "%file%"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore").strip()
        if not fpath:
            return
        artist = fix_cp1251(subprocess.check_output(["mpc", "current", "-f", "%artist%"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore").strip())
        title = fix_cp1251(subprocess.check_output(["mpc", "current", "-f", "%title%"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore").strip())
        album = fix_cp1251(subprocess.check_output(["mpc", "current", "-f", "%album%"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore").strip())

        if fpath == last_file and os.path.exists(CURRENT_IMG):
            return
        last_file = fpath

        if fpath.startswith("Best/"):
            artist = ""
        junk = {"разные", "various", "various artists", "сборник", "va", "unknown", "неизвестный исполнитель"}
        if (not artist or artist.lower() in junk) and fpath:
            base = os.path.splitext(os.path.basename(fpath)).pop(0)
            base = base.split("(").pop(0).replace("_", " ").strip()
            if " - " in base:
                artist, title_f = base.split(" - ", 1)
                if not title:
                    title = title_f.strip()
            else:
                words = base.split()
                artist = " ".join(islice(words, 0, 2))
        if not title:
            title = "Без названия"

        photo = extract_embedded_art(fpath)
        if not photo and artist:
            photo = fetch_online_photo(artist)

        if photo and os.path.exists(photo):
            shutil.copyfile(photo, TMP_IMG + ".swap")
            os.replace(TMP_IMG + ".swap", CURRENT_IMG)
            notify_img = os.path.join(CACHE_DIR, f"notify_{int(time.time() * 1000)}.jpg")
            for old_n in os.listdir(CACHE_DIR):
                if old_n.startswith("notify_"):
                    try:
                        os.remove(os.path.join(CACHE_DIR, old_n))
                    except Exception:
                        pass
            shutil.copyfile(photo, notify_img)
            ico_arg = ["-i", notify_img]
        else:
            if os.path.exists(CURRENT_IMG):
                os.remove(CURRENT_IMG)
            ico_arg = ["-i", "audio-x-generic"]

        if "playing" in state:
            a_ok = fix_cp1251(artist) or "MPD"
            t_ok = fix_cp1251(title)
            al_ok = fix_cp1251(album)
            body = f"{t_ok}\n<i>{al_ok}</i>" if al_ok else t_ok
            subprocess.run(("notify-send", "-a", "MPD", *ico_arg, a_ok, body), stderr=subprocess.DEVNULL)
    except Exception:
        pass

# Ждём готовности демона MPD при старте системы
for _ in range(15):
    try:
        subprocess.check_output(["mpc", "status"], stderr=subprocess.DEVNULL)
        break
    except Exception:
        time.sleep(1)

on_track_change()
while True:
    try:
        subprocess.run(["mpc", "idle", "player"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        on_track_change()
    except Exception:
        time.sleep(2)
