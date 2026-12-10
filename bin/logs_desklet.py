#!/usr/bin/env python3
import os, html, threading
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib

POS_X, POS_Y = 30, 355
MAX_LINES = 40

TABS = [
    ("🛡 Щит",     "/var/log/messages",   "IPTABLES BLOCK:"),
    ("📦 Portage", "/var/log/emerge.log", None),
    ("⚙ Ядро",    "/var/log/messages",   "kernel:"),
    ("🚨 Ошибки",  "/var/log/messages",   "error"),
    ("🔐 Secure",  "/var/log/messages",   "pam_unix"),
    ("🔧 Службы",  "/var/log/messages",   "rc-service"),
]

CSS = b"""
window {
    background-color: rgba(15, 19, 24, 0.48);
    border: 1px solid rgba(158, 231, 220, 0.24);
    border-radius: 8px;
}
.tab-btn {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 11px;
    font-weight: bold;
    color: #9aa5b1;
    background-color: rgba(255, 255, 255, 0.04);
    background-image: none;
    border: 1px solid rgba(158, 231, 220, 0.14);
    border-radius: 5px;
    padding: 3px 8px;
    box-shadow: none;
}
.tab-btn:hover {
    color: #ffffff;
    background-color: rgba(158, 231, 220, 0.14);
}
.tab-btn:checked {
    color: #ffffff;
    background-color: rgba(255, 255, 255, 0.04);
    border-color: #ffffff;
}
.log-body {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 11px;
    color: #e6eaee;
}
scrolledwindow, viewport {
    background-color: transparent;
}
"""

def tail_log(path, filt=None):
    if not os.path.exists(path):
        return "<span foreground='#7a848e'>  файл журнала пока пуст</span>"
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 262144))
            raw = f.read().decode("utf-8", errors="replace")
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if filt:
            lines = [ln for ln in lines if filt in ln]
        lines = lines[-MAX_LINES:]
        if not lines:
            return "<span foreground='#7a848e'>  свежих записей нет</span>"
        out = []
        for ln in lines:
            parts = ln.split(" ", 2)
            if len(parts) == 3 and "T" in parts.pop(0):
                ln = ln.split(" ", 1).pop()
            esc = html.escape(ln)
            if "BLOCK:" in esc or "error" in esc.lower() or "fail" in esc.lower():
                out.append(f"<span foreground='#ff9e64'>• {esc}</span>")
            else:
                out.append(f"• {esc}")
        return "\n".join(out)
    except Exception as e:
        return f"<span foreground='#ff757f'>ошибка чтения: {html.escape(str(e))}</span>"

class LogsDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("logs-desklet")
        self.set_decorated(False)
        self.set_deletable(False)
        self.connect("delete-event", lambda w, e: True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.stick()

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vbox.set_margin_top(8)
        vbox.set_margin_bottom(10)
        vbox.set_margin_start(10)
        vbox.set_margin_end(10)
        self.add(vbox)

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        vbox.pack_start(hbox, False, False, 0)

        self.active_idx = 0
        self.buttons = []
        for idx, (title, _, _) in enumerate(TABS):
            btn = Gtk.ToggleButton(label=title)
            btn.get_style_context().add_class("tab-btn")
            btn.set_can_focus(False)
            if idx == 0:
                btn.set_active(True)
            btn.connect("clicked", self.on_tab_clicked, idx)
            hbox.pack_start(btn, False, False, 0)
            self.buttons.append(btn)

        self.collapsed = False
        self.fold_btn = Gtk.Button(label="▾")
        self.fold_btn.get_style_context().add_class("tab-btn")
        self.fold_btn.set_can_focus(False)
        self.fold_btn.set_tooltip_text("Свернуть / развернуть логи")
        self.fold_btn.connect("clicked", self.on_toggle_fold)
        hbox.pack_end(self.fold_btn, False, False, 0)

        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_min_content_height(115)
        self.scroll.set_max_content_height(115)
        self.scroll.set_propagate_natural_height(True)

        self.lbl = Gtk.Label()
        self.lbl.set_xalign(0.0)
        self.lbl.set_yalign(0.0)
        self.lbl.get_style_context().add_class("log-body")
        self.scroll.add(self.lbl)
        vbox.pack_start(self.scroll, True, True, 0)

        self.last_mk = ""
        self.scroll_bottom = True

        self.connect("button-press-event", self.on_drag)
        self.move(POS_X, POS_Y)
        self.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        self.show_all()

        self.refresh()
        GLib.timeout_add_seconds(3, self.refresh)

    def on_tab_clicked(self, widget, idx):
        if self.collapsed:
            self.on_toggle_fold()
        if self.active_idx == idx:
            widget.set_active(True)
            return
        self.active_idx = idx
        self.scroll_bottom = True
        for i, b in enumerate(self.buttons):
            b.handler_block_by_func(self.on_tab_clicked)
            b.set_active(i == idx)
            b.handler_unblock_by_func(self.on_tab_clicked)
        self.refresh()

    def on_drag(self, widget, event):
        if event.button == 1 and (event.state & Gdk.ModifierType.MOD1_MASK):
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

    def apply_text(self, mk):
        if mk != self.last_mk or self.scroll_bottom:
            self.last_mk = mk
            self.lbl.set_markup(mk)
            if self.scroll_bottom:
                GLib.idle_add(self._to_bottom)

    def _to_bottom(self):
        vadj = self.scroll.get_vadjustment()
        vadj.set_value(vadj.get_upper() - vadj.get_page_size())
        self.scroll_bottom = False
        return False

    def on_toggle_fold(self, _=None):
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.scroll.hide()
            self.fold_btn.set_label("▴")
            self.resize(1, 1)
        else:
            self.scroll.show()
            self.fold_btn.set_label("▾")
            self.scroll_bottom = True
            self.refresh()

    def refresh(self):
        if self.collapsed:
            return True
        _, path, filt = TABS[self.active_idx]
        def worker():
            mk = tail_log(path, filt)
            GLib.idle_add(self.apply_text, mk)
        threading.Thread(target=worker, daemon=True).start()
        return True

if __name__ == "__main__":
    win = LogsDesklet()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
