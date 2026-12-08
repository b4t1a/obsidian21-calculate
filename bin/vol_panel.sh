#!/usr/bin/env python3
import sys, re, subprocess

MAX_VOL = 150

def get_state():
    try:
        v = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], text=True, timeout=0.5)
        m = subprocess.check_output(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], text=True, timeout=0.5)
        pct = int(re.search(r"(\d+)%", v).group(1))
        if pct > MAX_VOL:
            subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{MAX_VOL}%"])
            pct = MAX_VOL
        return pct, ("yes" in m.lower())
    except Exception:
        return 0, False

def show():
    pct, muted = get_state()
    print("🔇 OFF" if muted else f"🔊 {pct}%", flush=True)

if len(sys.argv) > 1 and sys.argv[1] == "watch":
    show()
    p = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, text=True)
    for line in p.stdout:
        if "'change' on sink" in line or "'new' on sink" in line or "'change' on server" in line:
            show()
else:
    show()
