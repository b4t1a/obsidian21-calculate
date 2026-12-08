#!/usr/bin/env python3
import os, threading, subprocess
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib

CSS = b"""
window {
    background-color: #0f1318;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 10px;
}
label {
    color: #e6eaee;
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 12px;
}
.title-lbl {
    color: #ffffff;
    font-weight: bold;
    font-size: 14px;
}
button {
    background-color: rgba(255, 255, 255, 0.06);
    background-image: none;
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 7px;
    color: #ffffff;
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 12px;
    padding: 6px 12px;
    box-shadow: none;
}
button:hover {
    background-color: rgba(255, 255, 255, 0.16);
    border: 1px solid #ffffff;
}
.big-btn {
    background-color: rgba(80, 250, 123, 0.14);
    border: 1px solid #50fa7b;
    font-weight: bold;
    padding: 9px 14px;
}
.big-btn:hover {
    background-color: rgba(80, 250, 123, 0.28);
}
"""

def proc_exact(name):
    try:
        return subprocess.run(["pgrep", "-x", name], stdout=subprocess.DEVNULL, timeout=1).returncode == 0
    except Exception:
        return False

def py_running(script_name):
    try:
        return subprocess.run(["pgrep", "-f", f"python3.*{script_name}"], stdout=subprocess.DEVNULL, timeout=1).returncode == 0
    except Exception:
        return False

def audio_ok():
    try:
        if not proc_exact("pipewire"):
            return False
        res = subprocess.run(["pactl", "list", "short", "sinks"], capture_output=True, text=True, timeout=1)
        out = res.stdout.strip()
        return bool(out) and "auto_null" not in out
    except Exception:
        return False

def run_bg(cmd):
    subprocess.Popen(["setsid", "-f", "sh", "-c", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class ReanimatorWin(Gtk.Window):
    def __init__(self):
        super().__init__(title="Реаниматор борта")
        self.set_default_size(430, 340)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(False)
        self._busy = False

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vbox.set_margin_top(14)
        vbox.set_margin_bottom(14)
        vbox.set_margin_start(16)
        vbox.set_margin_end(16)
        self.add(vbox)

        hdr = Gtk.Label(label="🚑 РЕАНИМАТОР ПЕПЕЛАЦА (VOID LINUX)")
        hdr.get_style_context().add_class("title-lbl")
        vbox.pack_start(hdr, False, False, 4)

        self.rows = {}
        items = [
            ("sound", "🔊 Звук (PipeWire + WirePlumber)", self.fix_sound),
            ("bt",    "🦷 Bluetooth (blueman-applet)",     self.fix_bt),
            ("tint",  "📊 Верхняя панель (tint2 + лоток)", self.fix_tint),
            ("dock",  "🚀 Нижняя док-панель",              self.fix_dock),
            ("mpd",   "🎵 MPD Плеер + десклеты",           self.fix_desklets),
        ]

        for key, title, cb in items:
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            st = Gtk.Label(label="● ...")
            lbl = Gtk.Label(label=title)
            lbl.set_xalign(0.0)
            btn = Gtk.Button(label="Поднять")
            btn.connect("clicked", lambda _, f=cb: (f(), GLib.timeout_add(1500, self.refresh_once)))
            hb.pack_start(st, False, False, 0)
            hb.pack_start(lbl, True, True, 0)
            hb.pack_end(btn, False, False, 0)
            vbox.pack_start(hb, False, False, 0)
            self.rows[key] = st

        all_btn = Gtk.Button(label="⚡ РЕАНИМИРОВАТЬ ВСЁ СРАЗУ")
        all_btn.get_style_context().add_class("big-btn")
        all_btn.connect("clicked", lambda _: (self.fix_all(), GLib.timeout_add(1800, self.refresh_once)))
        vbox.pack_start(all_btn, False, False, 6)

        self.refresh_once()
        GLib.timeout_add_seconds(3, self.refresh_loop)
        self.show_all()

    def refresh_once(self):
        if not self._busy:
            self._busy = True
            threading.Thread(target=self._worker_check, daemon=True).start()
        return False

    def refresh_loop(self):
        self.refresh_once()
        return True

    def _worker_check(self):
        checks = {
            "sound": audio_ok(),
            "bt":    py_running("blueman-applet"),
            "tint":  proc_exact("tint2"),
            "dock":  py_running("dock_desklet.py"),
            "mpd":   py_running("mpd_desklet.py") and py_running("info_desklet.py"),
        }
        GLib.idle_add(self._apply_ui, checks)

    def _apply_ui(self, checks):
        for k, ok in checks.items():
            color = "#50fa7b" if ok else "#ff5555"
            txt = "OK" if ok else "СБОЙ"
            self.rows[k].set_markup(f"<span foreground='{color}' weight='bold'>● {txt}</span>")
        self._busy = False
        return False

    def fix_sound(self):
        run_bg("pkill -9 -x wireplumber pipewire 2>/dev/null; sleep 0.3; find /run/user/$(id -u) -maxdepth 2 \\( -name 'pipewire-*' -o -path '*/pulse/*' \\) -delete 2>/dev/null; pipewire & sleep 0.8; wireplumber & sleep 0.8; pkill -x mpd 2>/dev/null; mpd ~/.config/mpd/mpd.conf &")

    def fix_bt(self):
        run_bg("pkill -f '[b]lueman-applet' 2>/dev/null; sleep 0.2; setsid -f blueman-applet >/dev/null 2>blueman-applet &1")

    def fix_tint(self):
        run_bg("pkill -9 -x tint2 2>/dev/null; sleep 0.2; tint2 -c ~/.config/tint2/tint2rc >/dev/null 2>&1 & tint2 -c ~/.config/tint2/tint2rc_void >/dev/null 2>&1 & sleep 0.5; pkill -f '[b]lueman-applet' 2>/dev/null; setsid -f blueman-applet >/dev/null 2>&1; pgrep -x xfce4-clipman >/dev/null || xfce4-clipman &")

    def fix_dock(self):
        run_bg("pkill -f dock_desklet.py 2>/dev/null; sleep 0.2; ~/.local/bin/dock_desklet.py &")

    def fix_desklets(self):
        for sc in ["mpd_desklet.py", "info_desklet.py", "weather_desklet.py", "pulse_desklet.py", "logs_desklet.py", "clock_cal_desklet.py"]:
            p = os.path.expanduser(f"~/.local/bin/{sc}")
            if os.path.isfile(p) and not py_running(sc):
                run_bg(f"{p} &")

    def fix_all(self):
        self.fix_sound()
        self.fix_bt()
        self.fix_tint()
        self.fix_dock()
        self.fix_desklets()

if __name__ == "__main__":
    w = ReanimatorWin()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
