#!/usr/bin/env python3
import json, subprocess, time, urllib.request
from itertools import islice

CACHE = "/tmp/yota_net.json"

def get_default_iface():
    try:
        out = subprocess.check_output(["ip", "route"], stderr=subprocess.DEVNULL).decode("utf-8")
        for line in out.splitlines():
            if line.startswith("default "):
                parts = line.split()
                if "dev" in parts:
                    idx = parts.index("dev")
                    return next(islice(parts, idx + 1, idx + 2), "enp0s26f7u1")
    except Exception:
        pass
    return "enp0s26f7u1"

def get_bytes(target_iface):
    try:
        with open("/proc/net/dev") as f:
            for line in f:
                if ":" in line:
                    ifc, data = line.split(":", 1)
                    if ifc.strip() == target_iface:
                        parts = data.split()
                        rx = int(next(islice(parts, 0, 1), 0))
                        tx = int(next(islice(parts, 8, 9), 0))
                        return rx, tx
    except Exception:
        pass
    return 0, 0

def fmt_spd(bps):
    if bps >= 1048576:
        return f"{bps / 1048576:.1f} МБ/с"
    if bps >= 1024:
        return f"{bps / 1024:.0f} КБ/с"
    return f"{bps} Б/с"

def fmt_size(b):
    if b >= 1073741824:
        return f"{b / 1073741824:.2f} ГБ"
    return f"{b / 1048576:.1f} МБ"

def fmt_uptime(sec):
    h = sec // 3600
    m = (sec % 3600) // 60
    return f"{h} ч {m} мин"

iface = get_default_iface()
rx_now, tx_now = get_bytes(iface)
rx_spd, tx_spd = 0, 0

try:
    with open(CACHE) as f:
        prev = json.load(f)
    if prev.get("iface") == iface:
        dt = max(1.0, time.time() - prev.get("t", time.time()))
        rx_spd = max(0, int((rx_now - prev.get("rx", rx_now)) / dt))
        tx_spd = max(0, int((tx_now - prev.get("tx", tx_now)) / dt))
except Exception:
    pass

with open(CACHE, "w") as f:
    json.dump({"t": time.time(), "iface": iface, "rx": rx_now, "tx": tx_now}, f)

# Читаем телеметрию модема Yota с http://10.0.0
m = {}
try:
    gw = "10.0.0.1"
    req = urllib.request.Request(f"http://{gw}/status", headers={"User-Agent": "void-yota/1.0"})
    with urllib.request.urlopen(req, timeout=2) as r:
        raw = r.read().decode("utf-8", errors="ignore")
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            m[k.strip()] = v.strip()
except Exception:
    pass

state = m.get("State", "Offline")
dev_name = m.get("DeviceName", "Modem YOTA 4G LTE")
sinr = m.get("3GPP.SINR", "")
rsrp = m.get("3GPP.RSRP", "")
rssi = m.get("3GPP.RSSI", "")
rsrq = m.get("3GPP.RSRQ", "")
enb = m.get("3GPP.eNBID", "")
freq = m.get("3GPP.CenterFreq", "")
conn_sec = int(m.get("ConnectedTime", 0)) if m.get("ConnectedTime", "").isdigit() else 0

# Оценка сигнала по RSRP и SINR
bars = "||||"
sig_color = "#50fa7b"
quality_txt = "Отличный"
try:
    r_val = int(rsrp)
    if r_val >= -85:
        bars, sig_color, quality_txt = "||||", "#50fa7b", "Отличный"
    elif r_val >= -95:
        bars, sig_color, quality_txt = "|||·", "#8be9fd", "Хороший"
    elif r_val >= -105:
        bars, sig_color, quality_txt = "||··", "#ffb86c", "Средний"
    else:
        bars, sig_color, quality_txt = "|···", "#ff5555", "Слабый"
except Exception:
    if state != "Connected":
        bars, sig_color, quality_txt = "····", "#ff5555", "Нет сети"

c_rx = "#50fa7b" if rx_spd >= 102400 else ("#8be9fd" if rx_spd > 0 else "#f8f8f2")
c_tx = "#ffb86c" if tx_spd >= 51200 else ("#bd93f9" if tx_spd > 0 else "#f8f8f2")

sinr_tag = f" {sinr}dB" if sinr else ""
panel = f"🌐 <span foreground='{sig_color}'>{bars}{sinr_tag}</span> <span foreground='{c_rx}'>↓{fmt_spd(rx_spd)}</span> <span foreground='{c_tx}'>↑{fmt_spd(tx_spd)}</span> "

lines = [
    f"📶 {dev_name} ({state})",
    f"  Интерфейс: {iface}  |  В сети: {fmt_uptime(conn_sec)}",
    "",
    "Качество радиоканала 4G LTE:",
    f"  • Уровень RSRP: {rsrp} дБм ({quality_txt})" if rsrp else "  • Уровень RSRP: н/д",
    f"  • Сигнал/шум SINR: {sinr} дБ" if sinr else "  • Сигнал/шум SINR: н/д",
    f"  • Мощность RSSI: {rssi} дБм  |  RSRQ: {rsrq} дБ" if rssi else "  • Мощность RSSI: н/д",
    f"  • Вышка eNB: {enb}  |  Частота: {freq} кГц" if enb else "  • Вышка: н/д",
    "",
    "Скорость и трафик:",
    f"  • Приём (↓): {fmt_spd(rx_spd)}  (всего: {fmt_size(rx_now)})",
    f"  • Отдача (↑): {fmt_spd(tx_spd)}  (всего: {fmt_size(tx_now)})",
]

safe_tool = "\n".join(lines).replace("<", "(").replace(">", ")").replace("&", "+")
print(f"<txt>{panel}</txt>")
print(f"<tool>{safe_tool}</tool>")
