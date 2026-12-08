#!/usr/bin/env python3
import signal, subprocess, sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = b"window.pwr-win{background-color:#212121;border:1px solid #444;border-radius:12px;}button.sq-btn{background:transparent;background-image:none;box-shadow:none;border-radius:10px;min-width:54px;min-height:54px;padding:4px;}button.btn-red{border:1px solid rgba(255,85,85,0.55);color:#ff5555;}button.btn-red:hover{background:rgba(255,85,85,0.16);border-color:#ff5555;}button.btn-grn{border:1px solid rgba(80,250,123,0.55);color:#50fa7b;}button.btn-grn:hover{background:rgba(80,250,123,0.16);border-color:#50fa7b;}button.btn-yel{border:1px solid rgba(241,250,140,0.55);color:#f1fa8c;}button.btn-yel:hover{background:rgba(241,250,140,0.16);border-color:#f1fa8c;}button.btn-blu{border:1px solid rgba(139,233,253,0.55);color:#8be9fd;}button.btn-blu:hover{background:rgba(139,233,253,0.16);border-color:#8be9fd;}label.btn-ico{font-family:'MesloLGS NF',sans-serif;font-size:16pt;}label.btn-txt{font-family:'MesloLGS NF',sans-serif;font-size:7.5pt;font-weight:bold;}"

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
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8); hbox.set_homogeneous(True)
        hbox.set_margin_top(8); hbox.set_margin_bottom(8); hbox.set_margin_start(10); hbox.set_margin_end(10)
        self.add(hbox)
        for ico, txt, tip, cls, cmd in [("⏻","Эцих","Выключить","btn-red",["/home/aaw/.local/bin/soft_power.sh"]),("↻","Транклюк","Перезагрузка","btn-grn",["/home/aaw/.local/bin/soft_power.sh","reboot"]),("⇥","Кю","Выход","btn-yel",["openbox","--exit"]),("✕","Ку","Отбой","btn-blu",None)]:
            btn = Gtk.Button(); btn.set_tooltip_text(tip); btn.get_style_context().add_class("sq-btn"); btn.get_style_context().add_class(cls)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); box.set_valign(Gtk.Align.CENTER)
            l1 = Gtk.Label(label=ico); l1.get_style_context().add_class("btn-ico")
            l2 = Gtk.Label(label=txt); l2.get_style_context().add_class("btn-txt")
            box.pack_start(l1, False, False, 0); box.pack_start(l2, False, False, 0); btn.add(box)
            btn.connect("clicked", self.on_act, cmd); hbox.pack_start(btn, True, True, 0)
        self.connect("key-press-event", lambda w, e: self.close_or_hide() if e.keyval == Gdk.KEY_Escape else False)
        self.connect("delete-event", lambda *_: (self.close_or_hide(), True)[-1])
        self.show_all()
        if daemon: self.hide()
    def close_or_hide(self):
        if self.daemon: self.hide()
        else: Gtk.main_quit()
    def toggle_show(self):
        if self.get_visible(): self.hide()
        else: self.set_position(Gtk.WindowPosition.CENTER); self.show_all(); self.present()
        return True
    def on_act(self, _, cmd):
        self.close_or_hide()
        if cmd: subprocess.Popen(cmd)

if __name__ == "__main__":
    d = "--daemon" in sys.argv
    w = PowerMenu(daemon=d)
    if d: GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, w.toggle_show)
    Gtk.main()
