#!/usr/bin/env python3
import sys, os, subprocess, html
from itertools import islice

def collect_data():
    try:
        ipt = subprocess.check_output(
            "sudo -n /sbin/iptables -L -v -n -x",
            shell=True, stderr=subprocess.DEVNULL
        ).decode("utf-8", errors="ignore")
    except Exception:
        ipt = ""

    in_counts, out_counts = {}, {}
    for line in ipt.splitlines():
        if "LOG" in line and "IPTABLES BLOCK:" in line:
            parts = line.split()
            first = next(iter(parts), "0")
            pkts = int(first) if first.isdigit() else 0
            after = line.split("IPTABLES BLOCK:", 1).pop().strip()
            tag = next(iter(after.split()), "DROP").strip('"')
            if not tag or tag == "flags":
                tag = "DROP"
            if tag.startswith("OUT_"):
                out_counts[tag] = out_counts.get(tag, 0) + pkts
            else:
                in_counts[tag] = in_counts.get(tag, 0) + pkts

    events = []
    try:
        log_txt = subprocess.check_output(
            "/bin/grep -a 'IPTABLES BLOCK:' /var/log/messages | /bin/tail -n 150",
            shell=True, stderr=subprocess.DEVNULL
        ).decode("utf-8", errors="ignore")
        for line in log_txt.splitlines():
            if "IPTABLES BLOCK:" in line:
                ts = " ".join(line.split()[:2]) if len(line.split()) >= 2 else ""
                after = line.split("IPTABLES BLOCK:", 1).pop().strip()
                words = after.split()
                tag = next(iter(words), "DROP")
                if tag.startswith("IN="):
                    tag = "DROP"
                src, dst, dpt = "?", "?", ""
                for w in words:
                    if w.startswith("SRC="): src = w.replace("SRC=", "")
                    elif w.startswith("DST="): dst = w.replace("DST=", "")
                    elif w.startswith("DPT="): dpt = ":" + w.replace("DPT=", "")
                events.append((ts, tag, src, dst, dpt))
    except Exception:
        pass
    return in_counts, out_counts, events

def panel_mode():
    in_c, out_c, events = collect_data()
    tot_in, tot_out = sum(in_c.values()), sum(out_c.values())
    c_in = "#ff5555" if tot_in > 0 else "#50fa7b"
    c_out = "#ffb86c" if tot_out > 0 else "#8be9fd"
    panel_txt = f"🛡 <span foreground='{c_in}' weight='bold'>IN:{tot_in}</span> <span foreground='{c_out}'>OUT:{tot_out}</span> "

    lines = ["<span foreground='#ffffff' weight='bold'>🛡 ЗАГРАДОТРЯД (Счётчики ядра + журнал)</span>", ""]
    lines.append(f"<span foreground='#9ee7dc' weight='bold'>Входящие капканы (всего {tot_in}):</span>")
    for k, v in sorted(in_c.items(), key=str):
        ke = html.escape(k)
        lines.append(f"  • <span foreground='#ff5555' weight='bold'>{ke}: {v}</span>" if v > 0 else f"  • <span foreground='#e6eaee'>{ke}: {v}</span>")

    lines.append("")
    lines.append(f"<span foreground='#9ee7dc' weight='bold'>Исходящий надзор (всего {tot_out}):</span>")
    for k, v in sorted(out_c.items(), key=str):
        ke = html.escape(k)
        lines.append(f"  • <span foreground='#ffb86c' weight='bold'>{ke}: {v}</span>" if v > 0 else f"  • <span foreground='#e6eaee'>{ke}: {v}</span>")

    if events:
        lines.append("")
        lines.append("<span foreground='#ffffff' weight='bold'>Последние перехваты (из журнала):</span>")
        for _, tag, src, dst, dpt in islice(reversed(events), 5):
            te = html.escape(tag)
            if tag.startswith("OUT_"):
                lines.append(f"  <span foreground='#ffb86c' weight='bold'>OUT</span>  <span foreground='#8be9fd'>{te}</span> → <span foreground='#ffffff'>{html.escape(dst+dpt)}</span>")
            else:
                lines.append(f"  <span foreground='#ff5555' weight='bold'>IN </span>  <span foreground='#ff79c6'>{te}</span> ← <span foreground='#f1fa8c'>{html.escape(src+dpt)}</span>")

    print(f"<txt>{panel_txt}</txt>")
    print(f"<txtclick>python3 {os.path.abspath(__file__)} --gui</txtclick>")
    print(f"<tool>{chr(10).join(lines)}</tool>")

def gui_mode():
    from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("🛡 Заградотряд // Журнал перехватов")
    w.setFixedSize(620, 480)
    w.setStyleSheet("""
        QWidget { background: #212121; color: #ffffff; font-family: 'MesloLGS NF', monospace; }
        QTextEdit { background: #181818; border: 1px solid #383838; border-radius: 8px; padding: 8px; font-size: 12px; }
        QPushButton { background: #383838; color: #ffffff; border: 1px solid #9ee7dc; border-radius: 6px; padding: 8px 14px; font-weight: bold; }
        QPushButton:hover { background: #464646; color: #fff; }
        QPushButton#Zero { border-color: #ff5555; color: #ff8080; }
        QPushButton#Zero:hover { background: #4a1c1c; color: #fff; }
    """)
    l = QVBoxLayout(w)
    hdr = QLabel("🛡 ЗАГРАДОТРЯД — СВОДКА КАПКАНОВ И ЖУРНАЛ ПЕРЕХВАТОВ")
    hdr.setStyleSheet("font-size: 13px; font-weight: bold; color: #ffffff;")
    l.addWidget(hdr)

    box = QTextEdit()
    box.setReadOnly(True)
    l.addWidget(box)

    def refresh():
        in_c, out_c, events = collect_data()
        tot_in, tot_out = sum(in_c.values()), sum(out_c.values())
        out_html = [f"<b style='color:#ffffff;'>Входящие капканы (всего: <span style='color:#ff5555;'>{tot_in}</span>):</b><br>"]
        traps = [f"<span style='color:{'#ff5555;font-weight:bold' if v>0 else '#e6eaee'};'>{html.escape(k)}: {v}</span>" for k, v in sorted(in_c.items(), key=str)]
        out_html.append(" &nbsp;|&nbsp; ".join(traps) + "<br><br>")

        out_html.append(f"<b style='color:#ffffff;'>Исходящий надзор (всего: <span style='color:#ffb86c;'>{tot_out}</span>):</b><br>")
        otraps = [f"<span style='color:{'#ffb86c;font-weight:bold' if v>0 else '#e6eaee'};'>{html.escape(k)}: {v}</span>" for k, v in sorted(out_c.items(), key=str)]
        out_html.append(" &nbsp;|&nbsp; ".join(otraps) + "<br><hr style='border:1px solid #383838;'>")

        out_html.append("<b style='color:#ffffff;'>Последние перехваты (из журнала ядра):</b><br>")
        if not events:
            out_html.append("<span style='color:#e6eaee;'>Записей в текущем логе пока нет.</span>")
        else:
            for ts, tag, src, dst, dpt in islice(reversed(events), 60):
                te = html.escape(tag)
                if tag.startswith("OUT_"):
                    out_html.append(f"<span style='color:#e6eaee;'>{html.escape(ts)}</span> <b style='color:#ffb86c;'>OUT</b> <span style='color:#8be9fd;'>{te}</span> → <span style='color:#ffffff;'>{html.escape(dst+dpt)}</span><br>")
                else:
                    out_html.append(f"<span style='color:#e6eaee;'>{html.escape(ts)}</span> <b style='color:#ff5555;'>IN </b> <span style='color:#ff79c6;'>{te}</span> ← <span style='color:#f1fa8c;'>{html.escape(src+dpt)}</span><br>")
        box.setHtml("".join(out_html))

    def zero_counters():
        subprocess.run("sudo -n /sbin/iptables -Z && sudo -n /sbin/ip6tables -Z", shell=True)
        refresh()

    btns = QHBoxLayout()
    b_zero = QPushButton("ОБНУЛИТЬ КАПКАНЫ"); b_zero.setObjectName("Zero"); b_zero.clicked.connect(zero_counters)
    b_ref = QPushButton("ОБНОВИТЬ"); b_ref.clicked.connect(refresh)
    b_cls = QPushButton("ЗАКРЫТЬ"); b_cls.clicked.connect(w.close)
    btns.addWidget(b_zero); btns.addWidget(b_ref); btns.addWidget(b_cls)
    l.addLayout(btns)

    refresh()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    if "--gui" in sys.argv: gui_mode()
    else: panel_mode()
