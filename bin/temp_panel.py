#!/usr/bin/env python3
import glob, os

def colorize(t):
    if t <= 59:
        col = "#58a6ff"   # сине-голубой
    elif t <= 69:
        col = "#50fa7b"   # зелёный
    elif t <= 79:
        col = "#f1fa8c"   # жёлтый
    else:
        col = "#ff5555"   # красный
    return f"<span foreground='{col}' weight='bold'>{t}°</span>"

cpu_temps = []
gpu_temp = None

for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
    name_file = os.path.join(hw, "name")
    if not os.path.isfile(name_file):
        continue
    name = open(name_file).read().strip()
    if name == "coretemp":
        for tf in glob.glob(os.path.join(hw, "temp*_input")):
            try:
                cpu_temps.append(int(open(tf).read().strip()) // 1000)
            except Exception:
                pass
    elif name == "nouveau":
        tf = os.path.join(hw, "temp1_input")
        if os.path.isfile(tf):
            try:
                gpu_temp = int(open(tf).read().strip()) // 1000
            except Exception:
                pass

cpu_t = max(cpu_temps) if cpu_temps else 0
parts = [f"<span foreground='#9ee7dc'></span> {colorize(cpu_t)}"]
if gpu_temp is not None:
    parts.append(f"<span foreground='#9ee7dc'>GPU</span> {colorize(gpu_temp)}")

print(" ".join(parts))
