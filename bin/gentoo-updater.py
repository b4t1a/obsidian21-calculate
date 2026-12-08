#!/usr/bin/env python3
import sys, subprocess, os, re, json, time

CACHE_FILE = "/tmp/gentoo_updates.json"

def is_kernel(pkg_name):
    return "sources" in pkg_name or "linux-image" in pkg_name or "kernel" in pkg_name

def refresh_cache_sync():
    try:
        out = subprocess.check_output(
            ["emerge", "-uDNpq", "--with-bdeps=y", "@world"],
            text=True, stderr=subprocess.DEVNULL
        )
        pkgs = []
        for line in out.strip().splitlines():
            m = re.match(r"^\[(?:ebuild|binary)\s+([U|N|R|D|\*]+)\s*\]\s+(\S+)", line)
            if m and ("U" in m.group(1) or "N" in m.group(1)):
                pkgs.append(m.group(2))
        tmp = CACHE_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"ts": time.time(), "pkgs": pkgs}, f)
        os.replace(tmp, CACHE_FILE)
        subprocess.Popen(["pkill", "-USR1", "-f", "info_desklet.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def get_updates():
    need_refresh = True
    pkgs = []
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r") as f:
                data = json.load(f)
            pkgs = data.get("pkgs", [])
            if time.time() - data.get("ts", 0) < 3600:
                need_refresh = False
        except Exception:
            pass
    if need_refresh:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "--bg-refresh"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return pkgs

def genmon_output():
    pkgs = get_updates()
    cnt = len(pkgs)
    has_kernel = any(is_kernel(p) for p in pkgs)
    script_path = os.path.abspath(__file__)
    if cnt == 0:
        txt = "<span foreground='#6b9c86'>  0 </span>"
        tip = "Система Calculate / Gentoo обновлена"
    else:
        k_tag = " " if has_kernel else ""
        txt = f"<span foreground='#e6eaee' weight='bold'>  {cnt}{k_tag} </span>"
        tip = f"Доступно обновлений: {cnt}" + (" (включая ЯДРО!)" if has_kernel else "")
    print(f"<txt>{txt}</txt>")
    print(f"<txtclick>python3 {script_path} --list</txtclick>")
    print(f"<tool>{tip}</tool>")

def run_update():
    cmd = (
        "echo '=== ОБНОВЛЕНИЕ CALCULATE / GENTOO ==='; "
        "su -c 'cl-update || emerge -avuDN @world'; "
        "echo ''; "
        "rm -f /tmp/gentoo_updates.json; "
        "python3 ~/.local/bin/gentoo-updater.py --bg-refresh; "
        "echo ''; "
        "echo 'Готово! Нажмите Enter для выхода...'; "
        "read"
    )
    subprocess.Popen(["konsole", "-e", "bash", "-c", cmd])

def show_list():
    from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget
    pkgs = get_updates()
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("Обновления Calculate / Gentoo")
    w.setFixedSize(500, 420)
    w.setStyleSheet("QWidget{background:#212121;color:#ffffff;font-family:'MesloLGS NF',monospace;} QListWidget{background:#181818;border:1px solid #383838;border-radius:8px;padding:6px;font-size:12px;} QPushButton{background:#383838;color:#e6eaee;border:1px solid #8a9ba8;border-radius:6px;padding:8px 14px;font-weight:bold;} QPushButton:hover{background:#464646;color:#fff;}")
    l = QVBoxLayout(w)
    has_k = any(is_kernel(p) for p in pkgs)
    hdr = QLabel(f"ДОСТУПНО ОБНОВЛЕНИЙ: {len(pkgs)}" + ("  [⚠ ЕСТЬ НОВОЕ ЯДРО]" if has_k else ""))
    hdr.setStyleSheet("font-size: 13px; font-weight: bold; color: #ffffff;")
    l.addWidget(hdr)

    lw = QListWidget()
    if pkgs:
        for p in pkgs:
            lw.addItem(("⚡ " if is_kernel(p) else "📦 ") + p)
    else:
        lw.addItem("Обновлений нет (или идёт фоновая проверка Portage).")
    l.addWidget(lw)

    btns = QHBoxLayout()
    b_upd = QPushButton("ОБНОВИТЬ СЕЙЧАС")
    b_upd.clicked.connect(lambda: (run_update(), w.close()))
    b_cls = QPushButton("ЗАКРЫТЬ")
    b_cls.clicked.connect(w.close)
    btns.addWidget(b_upd); btns.addWidget(b_cls)
    l.addLayout(btns)
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    if "--bg-refresh" in sys.argv: refresh_cache_sync()
    elif "--list" in sys.argv: show_list()
    elif "--update" in sys.argv: run_update()
    else: genmon_output()
