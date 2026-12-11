#!/usr/bin/env python3
import os, time, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

HOME = os.path.expanduser("~")
CLK_TCK = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
PAGE_KB = os.sysconf(os.sysconf_names["SC_PAGE_SIZE"]) // 1024

MODULES = [
    ("Часы и календарь", "clock_cal_desklet.py", f"python3 {HOME}/.local/bin/clock_cal_desklet.py"),
    ("Бортовой монитор", "info_desklet.py", f"python3 {HOME}/.local/bin/info_desklet.py"),
    ("Погода (Соломбала/Восток)", "weather_desklet.py", f"python3 {HOME}/.local/bin/weather_desklet.py"),
    ("MPD-плеер", "mpd_desklet.py", f"python3 {HOME}/.local/bin/mpd_desklet.py"),
    ("MPD-обложки артистов", "mpd_artist_art.py", f"python3 {HOME}/.local/bin/mpd_artist_art.py"),
    ("Пульс Пепелаца (+Квант)", "pulse_desklet.py", f"python3 {HOME}/.local/bin/pulse_desklet.py"),
    ("Журнал и логи", "logs_desklet.py", f"python3 {HOME}/.local/bin/logs_desklet.py"),
    ("Нижний док", "dock_desklet.py", f"python3 {HOME}/.local/bin/dock_desklet.py"),
    ("Монитор Emerge", "emerge_desklet.py", f"python3 {HOME}/.local/bin/emerge_desklet.py"),
    ("Пульт питания (демон)", "ussm_power.py", f"python3 {HOME}/.local/bin/ussm_power.py --daemon"),
    ("⚠ Audio Watchdog (звук)", "audio_watchdog.sh", f"{HOME}/.local/bin/audio_watchdog.sh"),
    ("⚠ BT Speaker Fix (звук)", "bt_speaker_fix.sh", f"{HOME}/.local/bin/bt_speaker_fix.sh"),
    ("Укротитель процессов (proc-tamer)", "proc-tamer", f"{HOME}/.local/bin/proc-tamer"),
    ("Флажок каретки (caret-flag)", "caret-flag", f"{HOME}/.local/bin/ukrotitel_toggle.sh --start"),
    ("Композитор Picom", "picom -b", "picom -b"),
    ("Панель Tint2 (основная)", "tint2/tint2rc", f"tint2 -c {HOME}/.config/tint2/tint2rc"),
    ("Панель Tint2 (Void)", "tint2rc_void", f"tint2 -c {HOME}/.config/tint2/tint2rc_void"),
]

CSS = b"""
window { background-color: #212121; color: #e6eaee; font-family: "MesloLGS NF", monospace; }
.row-box { background-color: #181818; border: 1px solid #333333; border-radius: 8px; padding: 5px 10px; }
button { background: #2d2d2d; color: #e6eaee; border: 1px solid #4a4a4a; border-radius: 6px; padding: 3px 9px; font-weight: bold; }
button:hover { background: #3a3a3a; border-color: #9ee7dc; color: #ffffff; }
button.btn-on { border-color: #50fa7b; color: #50fa7b; }
button.btn-off { border-color: #ff5555; color: #ff8080; }
button.btn-rst { border-color: #8be9fd; color: #8be9fd; }
"""

def scan_procs():
    my_pid = os.getpid()
    res = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit(): continue
        pid = int(entry)
        if pid == my_pid: continue
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\x00", b" ").decode("utf-8", "ignore").strip()
            if not cmd or "pgrep" in cmd or "pkill" in cmd: continue
            stat_parts = open(f"/proc/{pid}/stat", "r").read().rsplit(")", 1)[1].split()
            rss_mb = (int(stat_parts[21]) * PAGE_KB) / 1024.0
            res.append((pid, cmd, rss_mb))
        except Exception:
            continue
    return res

class WidgetCommander(Gtk.Window):
    def __init__(self):
        super().__init__(title="🎛 Виджет-командер // Пепелац")
        self.set_default_size(740, 600)
        self.set_position(Gtk.WindowPosition.CENTER)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        root.set_margin_top(10); root.set_margin_bottom(10); root.set_margin_start(12); root.set_margin_end(12)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label()
        lbl.set_markup("<span foreground='#9ee7dc' weight='bold' size='large'>🎛 ВИДЖЕТ-КОМАНДЕР // Диспетчер модулей</span>")
        hdr.pack_start(lbl, False, False, 0)

        btn_snd = Gtk.Button(label="🔊 Починить звук")
        btn_snd.get_style_context().add_class("btn-rst")
        btn_snd.connect("clicked", self.restart_sound)
        hdr.pack_end(btn_snd, False, False, 0)

        btn_ref = Gtk.Button(label="🔄 Обновить")
        btn_ref.connect("clicked", lambda _: self.refresh())
        hdr.pack_end(btn_ref, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        sc.add(self.list_box)
        root.pack_start(sc, True, True, 0)

        self.status_lbl = Gtk.Label(xalign=0.0)
        self.status_lbl.set_markup("<span foreground='#8be9fd'>Готов. Отключайте/перезапускайте любой модуль одним кликом.</span>")
        root.pack_start(self.status_lbl, False, False, 0)

        self.add(root)
        self.rows = []
        for title, pat, cmd in MODULES:
            rb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            rb.get_style_context().add_class("row-box")
            nlbl = Gtk.Label(xalign=0.0); nlbl.set_width_chars(27)
            slbl = Gtk.Label(xalign=0.0); slbl.set_width_chars(26)

            b_on = Gtk.Button(label="▶ Вкл"); b_on.get_style_context().add_class("btn-on")
            b_off = Gtk.Button(label="■ Выкл"); b_off.get_style_context().add_class("btn-off")
            b_rst = Gtk.Button(label="↻ Обн"); b_rst.get_style_context().add_class("btn-rst")

            b_on.connect("clicked", lambda _, t=title, p=pat, c=cmd: self.start_mod(t, p, c))
            b_off.connect("clicked", lambda _, t=title, p=pat: self.stop_mod(t, p))
            b_rst.connect("clicked", lambda _, t=title, p=pat, c=cmd: self.restart_mod(t, p, c))

            rb.pack_start(nlbl, False, False, 0)
            rb.pack_start(slbl, True, True, 0)
            rb.pack_end(b_rst, False, False, 0)
            rb.pack_end(b_off, False, False, 0)
            rb.pack_end(b_on, False, False, 0)
            self.list_box.pack_start(rb, False, False, 0)
            self.rows.append((title, pat, nlbl, slbl, b_on, b_off))

        self.refresh()
        GLib.timeout_add_seconds(3, self.refresh)
        self.show_all()

    def refresh(self):
        procs = scan_procs()
        for title, pat, nlbl, slbl, b_on, b_off in self.rows:
            matched = [(pid, rss) for pid, cmd, rss in procs if pat in cmd]
            col_t = "#ffb86c" if "⚠" in title else "#ffffff"
            nlbl.set_markup(f"<span foreground='{col_t}' weight='bold'>{title}</span>")
            if matched:
                pid0 = matched[0][0]
                tot_ram = sum(r for _, r in matched)
                slbl.set_markup(f"<span foreground='#50fa7b'>● АКТИВЕН</span> <span foreground='#9ee7dc'>PID:{pid0} | RAM:{tot_ram:.1f}M</span>")
                b_on.set_sensitive(False); b_off.set_sensitive(True)
            else:
                slbl.set_markup("<span foreground='#ff5555'>○ ОСТАНОВЛЕН</span>")
                b_on.set_sensitive(True); b_off.set_sensitive(False)
        return True

    def kill_pat(self, pat):
        for pid, cmd, _ in scan_procs():
            if pat in cmd:
                try: os.kill(pid, 15)
                except Exception: pass

    def start_mod(self, title, pat, cmd):
        subprocess.Popen(f"setsid -f {cmd} >/dev/null 2>&1", shell=True)
        self.status_lbl.set_markup(f"<span foreground='#50fa7b'>▶ Запущен: {title}</span>")
        GLib.timeout_add(300, self.refresh)

    def stop_mod(self, title, pat):
        self.kill_pat(pat)
        self.status_lbl.set_markup(f"<span foreground='#ff5555'>■ Остановлен: {title}</span>")
        GLib.timeout_add(300, self.refresh)

    def restart_mod(self, title, pat, cmd):
        self.kill_pat(pat)
        GLib.timeout_add(300, lambda: (subprocess.Popen(f"setsid -f {cmd} >/dev/null 2>&1", shell=True), self.status_lbl.set_markup(f"<span foreground='#8be9fd'>↻ Перезапущен: {title}</span>"), GLib.timeout_add(300, self.refresh), False)[-1])

    def restart_sound(self, _):
        subprocess.Popen("/home/aaw/.local/bin/bt_speaker_fix.sh >/dev/null 2>&1", shell=True)
        self.status_lbl.set_markup("<span foreground='#50fa7b'>🔊 Bluetooth-колонка BY 443-059 переподключена и выбрана по умолчанию!</span>")
        GLib.timeout_add(1800, self.refresh)

if __name__ == "__main__":
    w = WidgetCommander()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
