#!/usr/bin/env python3
import sys, re, html, subprocess

mode = "txt"
if len(sys.argv) > 1 and sys.argv[1] == "--popup":
    mode = "popup"
    cmd = sys.argv[2:]
else:
    cmd = sys.argv[1:]

if not cmd:
    raise SystemExit(0)

try:
    out = subprocess.check_output(cmd, timeout=18).decode("utf-8", errors="replace")
except Exception as e:
    out = f"<txt>err</txt><tool>{e}</tool>"

m_txt = re.search(r"<txt>(.*?)</txt>", out, re.S)
m_tool = re.search(r"<tool>(.*?)</tool>", out, re.S)
txt = re.sub(r"<[^>]+>", "", m_txt.group(1)).strip() if m_txt else ""
tool = m_tool.group(1).strip() if m_tool else ""

if mode == "txt":
    print(txt)
else:
    plain = html.unescape(re.sub(r"<[^>]+>", "", tool)).strip() or txt
    subprocess.Popen(["zenity", "--info", "--no-wrap", "--title=Подробности", "--text", plain])
