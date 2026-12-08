#!/usr/bin/env python3
import os, glob, subprocess

def detect_wifi_iface():
    devs = sorted([os.path.basename(os.path.dirname(p)) for p in glob.glob("/sys/class/net/*/wireless")])
    ext = [d for d in devs if d != "wlp2s0"]
    return ext[0] if ext else (devs[0] if devs else "wlp2s0")

IFACE = detect_wifi_iface()

def get_wifi_info():
    oper = f"/sys/class/net/{IFACE}/operstate"
    if not os.path.exists(oper):
        return None, 0
    try:
        st = open(oper).read().strip()
    except Exception:
        st = "down"
    if st != "up":
        return None, 0

    ssid = ""
    try:
        out = subprocess.check_output(["iw", "dev", IFACE, "link"], stderr=subprocess.DEVNULL, timeout=1).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("SSID:"):
                ssid = line.split(":", 1)[1].strip()
                break
    except Exception:
        pass

    if not ssid:
        try:
            out = subprocess.check_output(["wpa_cli", "-i", IFACE, "status"], stderr=subprocess.DEVNULL, timeout=1).decode("utf-8", errors="ignore")
            for line in out.splitlines():
                if line.startswith("ssid="):
                    ssid = line.split("=", 1)[1].strip()
                    break
        except Exception:
            pass

    qual = 0
    try:
        with open("/proc/net/wireless") as f:
            for line in f:
                if IFACE + ":" in line:
                    parts = line.split()
                    link_val = float(parts[2].rstrip("."))
                    qual = max(0, min(100, int(round(link_val * 100.0 / 70.0))))
                    break
    except Exception:
        pass

    return (ssid or "Wi-Fi"), qual

ssid, q = get_wifi_info()
if not ssid:
    print("<span foreground='#7a8490'>   Wi-Fi</span>")
else:
    if q >= 70:
        col, ico = "#9ee7dc", "  "
    elif q >= 40:
        col, ico = "#ffcf73", "  "
    else:
        col, ico = "#ff6b6b", "  "
    short = (ssid[:12] + "…") if len(ssid) > 13 else ssid
    print(f"<span foreground='{col}'>{ico} {short} {q}%</span>")
