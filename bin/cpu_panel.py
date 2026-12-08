#!/usr/bin/env python3
import time

def read_cpu():
    with open("/proc/stat") as f:
        u, n, s, i, iw, irq, sirq = map(int, f.readline().split()[1:8])
    return i + iw, u + n + s + i + iw + irq + sirq

i1, t1 = read_cpu()
time.sleep(0.25)
i2, t2 = read_cpu()

pct = int(round((1.0 - (i2 - i1) / max(1, t2 - t1)) * 100))
col = "#ff6b6b" if pct >= 80 else ("#ffd166" if pct >= 50 else "#9ee7dc")
print(f'<span foreground="{col}"> {pct}%</span>')
