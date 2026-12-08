#!/usr/bin/env python3
import html, json, math, struct, subprocess
from datetime import datetime, timezone, timedelta

# Гармонические постоянные порта Архангельск (Соломбала / устье Сев. Двины)
EPOCH = datetime(2000, 1, 1, 0, 0, tzinfo=timezone.utc)
MEAN_LEVEL = 0.65

CONSTITUENTS = [
    ("M2", 0.41, 28.9841042, 232.0),
    ("S2", 0.11, 30.0000000, 288.0),
    ("N2", 0.08, 28.4397295, 205.0),
    ("K1", 0.06, 15.0410686, 118.0),
    ("O1", 0.05, 13.9430356, 94.0),
]

ICEBREAKERS = [
    ("273439190", "Капитан Евдокимов"),
    ("273420070", "Капитан Чадаев"),
    ("273912100", "Диксон"),
    ("273911100", "Капитан Косолапов"),
]

def tide_height(dt_utc):
    hours = (dt_utc - EPOCH).total_seconds() / 3600.0
    h = MEAN_LEVEL
    for _, amp, speed, phase0 in CONSTITUENTS:
        arg = math.radians(speed * hours - phase0)
        h += amp * math.cos(arg)
    return h

def get_ais_delta(msk):
    host = ".".join(["www", "vesselfinder", "com"])
    ref = f"https://{host}/"
    ships_cnt = None
    try:
        p_box = "/".join(["api", "pub", "mp2?bbox=23880000%2C38670000%2C24540000%2C38970000&zoom=11&mmsi=0"])
        raw_b = subprocess.check_output(["curl", "-4", "-sSL", "-m", "6", "-A", "Mozilla/5.0", "-H", f"Referer: {ref}", f"https://{host}/{p_box}"], timeout=8)
        if len(raw_b) >= 8:
            ships_cnt = struct.unpack(">I", raw_b[4:8])[0]
    except Exception:
        pass

    ib_lines = []
    for mmsi, ru_name in ICEBREAKERS:
        try:
            p_c = "/".join(["api", "pub", "click", mmsi])
            raw_j = subprocess.check_output(["curl", "-4", "-sSL", "-m", "5", "-A", "Mozilla/5.0", "-H", f"Referer: {ref}", f"https://{host}/{p_c}"], timeout=7).decode("utf-8", errors="replace")
            d = json.loads(raw_j)
            spd = float(d.get("ss") or 0.0)
            if spd > 25.0: spd = spd / 10.0
            crs = round(float(d.get("cu") or 0.0))
            dest = html.escape(str(d.get("dest") or "").strip())
            ts = int(d.get("ts") or 0)
            t_tag = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(msk).strftime("%d.%m %H:%M") if ts > 0 else "—"
            is_old = (ts > 0 and abs(int(datetime.now(timezone.utc).timestamp()) - ts) > 604800)
            if is_old:
                st = "⚓ у причала (AIS архив)"
            elif spd >= 0.8:
                st = f"🟢 на ходу {spd:.1f} уз (курс {crs}°)"
            else:
                st = f"⚓ у причала ({spd:.1f} уз)"
            d_str = f" → {dest}" if dest else ""
            ib_lines.append(f"  🚢 {ru_name}: {st}{d_str} [{t_tag}]")
        except Exception:
            ib_lines.append(f"  ⚪ {ru_name}: нет AIS-пакета")
    return ships_cnt, ib_lines

msk = timezone(timedelta(hours=3))
now_utc = datetime.now(timezone.utc)
now_msk = now_utc.astimezone(msk)

h_now = tide_height(now_utc)
h_next = tide_height(now_utc + timedelta(minutes=10))
rising = h_next > h_now

extrema = []
step = timedelta(minutes=5)
t_scan = now_utc - timedelta(hours=1)
prev_h = tide_height(t_scan - step)
cur_h = tide_height(t_scan)

for _ in range(370):
    nxt_t = t_scan + step
    nxt_h = tide_height(nxt_t)
    if cur_h > prev_h and cur_h >= nxt_h:
        extrema.append((t_scan.astimezone(msk), "Полная вода (Прилив)", cur_h))
    elif cur_h < prev_h and cur_h <= nxt_h:
        extrema.append((t_scan.astimezone(msk), "Малая вода (Отлив)", cur_h))
    prev_h, cur_h, t_scan = cur_h, nxt_h, nxt_t

future_ext = [e for e in extrema if e[0] >= now_msk]
next_ev = next(iter(future_ext), None)

arrow = "📈" if rising else "📉"
state_long = "Прилив (вода прибывает)" if rising else "Отлив (вода убывает)"

pct = max(0, min(100, int((h_now - 0.10) / 1.15 * 100)))
bars = int(round(pct / 10))
gauge = "🟦" * bars + "⬜" * (10 - bars)

ships_cnt, ib_lines = get_ais_delta(msk)
ships_badge = f" | 🚢 {ships_cnt}" if ships_cnt is not None else ""

next_str = f" → {next_ev[0].strftime('%H:%M')}" if next_ev else ""
panel_txt = f"🌊 {arrow} {h_now:.2f}м{next_str}{ships_badge} "

lines = [
    "🌊 ПРИЛИВЫ И АКВАТОРИЯ — Архангельск (Соломбала / Сев. Двина)",
    f"Сейчас ({now_msk.strftime('%H:%M')}): {state_long}",
    f"Уровень воды: {h_now:.2f} м  [{gauge}] ({pct}%)",
    "Ближайшие полные и малые воды:",
]

for dt_e, kind, val_h in future_ext[:4]:
    day_tag = "Сегодня" if dt_e.date() == now_msk.date() else "Завтра "
    ico = "🔺" if "Полная" in kind else "🔻"
    lines.append(f"  {ico} {day_tag} {dt_e.strftime('%H:%M')} — {kind}: {val_h:.2f} м")

lines.append(f"Дельта Северной Двины (AIS-радар{f': {ships_cnt} судов' if ships_cnt is not None else ''}):")
lines.extend(ib_lines)

print(f"<txt>{panel_txt}</txt>")
print(f"<tool>{chr(10).join(lines)}</tool>")
