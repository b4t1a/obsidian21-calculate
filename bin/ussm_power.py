#!/usr/bin/env python3
import os, signal, subprocess, sys, gi
from datetime import datetime, timedelta
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = b"""
button.t-pill{background:rgba(255,184,108,0.10);background-image:none;box-shadow:none;border:1px solid rgba(255,184,108,0.55);border-radius:7px;color:#ffb86c;min-height:20px;min-width:0;padding:1px 6px;font-family:'MesloLGS NF',sans-serif;font-size:7.5pt;font-weight:bold;}
button.t-pill:hover{background:rgba(255,184,108,0.22);border-color:#ffb86c;}
window.pwr-win{background-color:#212121;border:1px solid #444;border-radius:12px;}
button.sq-btn{background:transparent;background-image:none;box-shadow:none;border-radius:10px;min-width:54px;min-height:54px;padding:4px;}
button.btn-red{border:1px solid rgba(255,85,85,0.55);color:#ff5555;}
button.btn-red:hover{background:rgba(255,85,85,0.16);border-color:#ff5555;}
button.btn-sos{border:1px solid rgba(255,50,50,0.85);color:#ff3333;background:rgba(255,30,30,0.12);}
button.btn-sos:hover{background:rgba(255,30,30,0.28);border-color:#ff5555;}
button.btn-grn{border:1px solid rgba(80,250,123,0.55);color:#50fa7b;}
button.btn-grn:hover{background:rgba(80,250,123,0.16);border-color:#50fa7b;}
button.btn-yel{border:1px solid rgba(241,250,140,0.55);color:#f1fa8c;}
button.btn-yel:hover{background:rgba(241,250,140,0.16);border-color:#f1fa8c;}
button.btn-blu{border:1px solid rgba(139,233,253,0.55);color:#8be9fd;}
button.btn-blu:hover{background:rgba(139,233,253,0.16);border-color:#8be9fd;}
button.btn-pur{border:1px solid rgba(189,147,249,0.55);color:#bd93f9;}
button.btn-pur:hover{background:rgba(189,147,249,0.16);border-color:#bd93f9;}
label.btn-ico{font-family:'MesloLGS NF',sans-serif;font-size:16pt;}
label.btn-txt{font-family:'MesloLGS NF',sans-serif;font-size:7.5pt;font-weight:bold;}
.glass-cover{background:linear-gradient(135deg, rgba(255,255,255,0.20) 0%, rgba(160,210,230,0.08) 50%, rgba(255,255,255,0.14) 100%);border:1px solid rgba(180,220,240,0.50);border-radius:10px;}
label.glass-lock{font-family:'MesloLGS NF',sans-serif;font-size:9pt;color:rgba(255,255,255,0.80);}
"""

DESKLETS = ["dock_desklet.py", "mpd_desklet.py", "info_desklet.py", "pulse_desklet.py", "logs_desklet.py", "clock_cal_desklet.py", "weather_desklet.py"]

class PowerMenu(Gtk.Window):
    def __init__(self, daemon=False):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.daemon = daemon
        self.set_title("USSM Power"); self.set_decorated(False); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False); self.set_keep_above(True)
        self.get_style_context().add_class("pwr-win")
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis: self.set_visual(vis)
        self.set_app_paintable(True)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add(vbox)

        top_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        top_box.set_margin_top(8); top_box.set_margin_start(10); top_box.set_margin_end(10)
        vbox.pack_start(top_box, False, False, 0)

        sos_overlay = Gtk.Overlay()
        sos_btn = Gtk.Button()
        sos_btn.set_tooltip_text("SOS: Обнулить диск/флешку без права восстановления")
        sos_btn.get_style_context().add_class("sq-btn"); sos_btn.get_style_context().add_class("btn-sos")
        sbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); sbox.set_valign(Gtk.Align.CENTER)
        sl1 = Gtk.Label(label="☠"); sl1.get_style_context().add_class("btn-ico")
        sl2 = Gtk.Label(label="Ку-ку"); sl2.get_style_context().add_class("btn-txt")
        sbox.pack_start(sl1, False, False, 0); sbox.pack_start(sl2, False, False, 0); sos_btn.add(sbox)
        sos_btn.connect("clicked", self.on_act, ["konsole", "-e", "/home/aaw/.local/bin/ussm_sos_erase.sh"])
        sos_overlay.add(sos_btn)

        self.shutter = Gtk.EventBox(); self.shutter.set_visible_window(True)
        self.shutter.get_style_context().add_class("glass-cover")
        self.shutter.set_tooltip_text("Защитная шторка: 2× клик чтобы открыть SOS")
        lock_lbl = Gtk.Label(label="🔒"); lock_lbl.get_style_context().add_class("glass-lock")
        lock_lbl.set_halign(Gtk.Align.END); lock_lbl.set_valign(Gtk.Align.START)
        lock_lbl.set_margin_top(3); lock_lbl.set_margin_end(4)
        self.shutter.add(lock_lbl); self.shutter_tid = None

        def close_shutter():
            self.shutter.show_all(); sl2.set_label("Ку-ку"); self.shutter_tid = None; return False

        def on_shutter_click(_, ev):
            if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
                self.shutter.hide(); sl2.set_label("5с!")
                if self.shutter_tid: GLib.source_remove(self.shutter_tid)
                self.shutter_tid = GLib.timeout_add_seconds(5, close_shutter)
            return True

        self.shutter.connect("button-press-event", on_shutter_click)
        sos_overlay.add_overlay(self.shutter)
        top_box.pack_start(sos_overlay, False, False, 0)
        self.desk_btn = Gtk.Button()
        self.desk_btn.set_tooltip_text("Убрать или вернуть все виджеты со стола")
        self.desk_btn.get_style_context().add_class("sq-btn"); self.desk_btn.get_style_context().add_class("btn-pur")
        dbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); dbox.set_valign(Gtk.Align.CENTER)
        dl1 = Gtk.Label(label="👁"); dl1.get_style_context().add_class("btn-ico")
        dl2 = Gtk.Label(label="Стол"); dl2.get_style_context().add_class("btn-txt")
        dbox.pack_start(dl1, False, False, 0); dbox.pack_start(dl2, False, False, 0); self.desk_btn.add(dbox)
        self.desk_btn.connect("clicked", self.toggle_desklets)
        top_box.pack_end(self.desk_btn, False, False, 0)

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8); hbox.set_homogeneous(True)
        hbox.set_margin_top(2); hbox.set_margin_bottom(4); hbox.set_margin_start(10); hbox.set_margin_end(10)
        vbox.pack_start(hbox, False, False, 0)
        for ico, txt, tip, cls, cmd in [
            ("⏻","Эцих","Выключить","btn-red",["/home/aaw/.local/bin/soft_power.sh"]),
            ("↻","Транклюк","Перезагрузка","btn-grn",["/home/aaw/.local/bin/soft_power.sh","reboot"]),
            ("⇥","Кю","Выход","btn-yel",["openbox","--exit"]),
            ("✕","Ку","Отбой","btn-blu",None)
        ]:
            btn = Gtk.Button(); btn.set_tooltip_text(tip); btn.get_style_context().add_class("sq-btn"); btn.get_style_context().add_class(cls)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); box.set_valign(Gtk.Align.CENTER)
            l1 = Gtk.Label(label=ico); l1.get_style_context().add_class("btn-ico")
            l2 = Gtk.Label(label=txt); l2.get_style_context().add_class("btn-txt")
            box.pack_start(l1, False, False, 0); box.pack_start(l2, False, False, 0); btn.add(box)
            btn.connect("clicked", self.on_act, cmd); hbox.pack_start(btn, True, True, 0)

        tbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        tbox.set_margin_bottom(8); tbox.set_margin_start(10); tbox.set_margin_end(10)
        vbox.pack_start(tbox, False, False, 0)
        dt = datetime.now() + timedelta(minutes=30)
        self.th = dt.hour; self.tm = (dt.minute // 5) * 5
        self.target_dt = None; self.tid = None
        self.bh = Gtk.Button(label=f"{self.th:02d}"); self.bh.get_style_context().add_class("t-pill")
        self.bm = Gtk.Button(label=f"{self.tm:02d}"); self.bm.get_style_context().add_class("t-pill")
        self.t_btn = Gtk.Button(); self.t_btn.get_style_context().add_class("t-pill")
        for b in (self.bh, self.bm, self.t_btn): b.set_size_request(-1, 20)
        def upd():
            self.bh.set_label(f"{self.th:02d}"); self.bm.set_label(f"{self.tm:02d}")
            if self.target_dt:
                rem = max(0, int((self.target_dt - datetime.now()).total_seconds() // 60))
                self.t_btn.set_label(f"⏳ В {self.target_dt:%H:%M} (~{rem}м) • Отмена")
            else:
                self.t_btn.set_label(f"⏰ Выключить в {self.th:02d}:{self.tm:02d}")
        upd()
        def chg_h(w, e):
            self.th = (self.th + (-1 if e.button == 3 else 1)) % 24; upd(); return True
        def chg_m(w, e):
            self.tm = (self.tm + (-5 if e.button == 3 else 5)) % 60; upd(); return True
        self.bh.connect("button-press-event", chg_h); self.bm.connect("button-press-event", chg_m)
        def tick():
            if not self.target_dt: return False
            if datetime.now() >= self.target_dt:
                subprocess.Popen(["/home/aaw/.local/bin/soft_power.sh"]); return False
            upd(); return True
        def clk(_):
            if self.target_dt:
                self.target_dt = None; upd(); return
            now = datetime.now()
            tgt = now.replace(hour=self.th, minute=self.tm, second=0)
            if tgt <= now: tgt += timedelta(days=1)
            self.target_dt = tgt; upd()
            if not self.tid: self.tid = GLib.timeout_add_seconds(5, tick)
            self.close_or_hide()
        self.t_btn.connect("clicked", clk)
        for w in (self.bh, Gtk.Label(label=":"), self.bm): tbox.pack_start(w, False, False, 0)
        tbox.pack_start(self.t_btn, True, True, 0)
        self.connect("key-press-event", lambda w, e: self.close_or_hide() if e.keyval == Gdk.KEY_Escape else False)
        self.connect("delete-event", lambda *_: (self.close_or_hide(), True)[-1])
        self.show_all()
        if daemon: self.hide()

    def toggle_desklets(self, _):
        running = subprocess.run(["pgrep", "-f", "_desklet.py"], stdout=subprocess.DEVNULL).returncode == 0
        if running:
            subprocess.run(["pkill", "-f", "_desklet.py"])
        else:
            for d in DESKLETS:
                p = os.path.expanduser(f"~/.local/bin/{d}")
                if os.path.exists(p):
                    subprocess.Popen(["python3", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.close_or_hide()

    def close_or_hide(self):
        if self.daemon: self.hide()
        else: Gtk.main_quit()

    def toggle_show(self):
        if self.get_visible():
            self.hide()
        else:
            self.shutter.show_all()
            self.set_position(Gtk.WindowPosition.CENTER); self.show_all(); self.present()
        return True

    def on_act(self, _, cmd):
        self.close_or_hide()
        if cmd: subprocess.Popen(cmd)

if __name__ == "__main__":
    d = "--daemon" in sys.argv
    w = PowerMenu(daemon=d)
    if d: GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, w.toggle_show)
    Gtk.main()
