#!/usr/bin/env python3
import os, sys, json

STATE_FILE = "/tmp/quant_impulse.json"

def get_quant_line():
    try:
        d = json.loads(open(STATE_FILE).read())
        cur, hist = int(d.get("pos", 0)), list(d.get("hist", [0]*7))[-7:]
    except Exception:
        cur, hist = 0, [0]*7
    rv = (os.urandom(1)[0] % 3) - 1
    nc = max(-4, min(4, cur + rv))
    hist = (hist + [rv])[-7:]
    try: open(STATE_FILE, "w").write(json.dumps({"pos": nc, "hist": hist}))
    except Exception: pass
    if rv > 0: st, col = "▲ +1", "#50fa7b"
    elif rv < 0: st, col = "▼ -0", "#ff5555"
    else: st, col = "◆  0", "#9ee7dc"
    pos = (nc + 4) // 2
    bar = "".join(f"<span foreground='{col}'>■</span>" if i == pos else ("<span foreground='#9ee7dc'>┼</span>" if i == 2 else "<span foreground='#5c7a76'>─</span>") for i in range(5))
    tmap = {1: "<span foreground='#50fa7b'>+</span>", 0: "<span foreground='#e6eaee'>0</span>", -1: "<span foreground='#ff5555'>-</span>"}
    tape = "".join(tmap[t] for t in hist)
    try: ent = int(open("/proc/sys/kernel/random/entropy_avail").read().strip())
    except Exception: ent = 256
    return f"<span foreground='#bd93f9' weight='bold'>⚛ КВАНТ:</span> [{bar}] <span foreground='{col}' weight='bold'>{st}</span> <span foreground='#6272a4'>〔</span>{tape}<span foreground='#6272a4'>〕</span> <span foreground='#8be9fd' size='small'>⚡{ent}b</span>"

if __name__ == "__main__":
    print(get_quant_line())
