#!/usr/bin/env python3
import subprocess
try:
    out = subprocess.check_output(["xset", "-q"], timeout=1).decode()
    for ln in out.splitlines():
        if "LED mask:" in ln:
            mask = int(ln.split("LED mask:").pop().strip().split().pop(0), 16)
            print("🇷🇺 RU" if (mask & 0x1000) else "🇺🇸 EN")
            raise SystemExit(0)
except Exception:
    pass
print("🇺🇸 EN")
