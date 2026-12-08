#!/usr/bin/env python3
import sys, re, html, subprocess

if len(sys.argv) < 2:
    raise SystemExit(0)

try:
    out = subprocess.check_output(sys.argv[1:], timeout=18).decode("utf-8", errors="replace")
except Exception as e:
    out = f"<txt>err</txt><tool>{e}</tool>"

m_img = re.search(r"<img>(.*?)</img>", out, re.S)
m_txt = re.search(r"<txt>(.*?)</txt>", out, re.S)
m_tool = re.search(r"<tool>(.*?)</tool>", out, re.S)

img = m_img.group(1).strip() if m_img else ""
txt = html.unescape(re.sub(r"<[^>]+>", "", m_txt.group(1))).strip() if m_txt else ""
tool = html.unescape(re.sub(r"<[^>]+>", "", m_tool.group(1))).strip() if m_tool else txt

if img:
    print(img)
else:
    print(txt)
    if tool:
        print(tool)
