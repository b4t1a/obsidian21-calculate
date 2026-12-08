#!/usr/bin/env python3
import os, re, threading, subprocess
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib

HOME = os.path.expanduser("~")
POS_X, POS_Y = 450, 45

SECTIONS = [
    ("⛵ Соломбала", [
        ("Yr.no",      [f"{HOME}/.local/bin/weather.sh", "--src", "yr"],        "/dev/shm/weather_yr.cache"),
        ("Open-Meteo", [f"{HOME}/.local/bin/weather.sh", "--src", "openmeteo"], "/dev/shm/weather_openmeteo.cache"),
        ("OWM",        [f"{HOME}/.local/bin/weather_owm.sh"],                   "/dev/shm/weather_owm.last"),
    ]),
    ("Ст. Восток 🐧", [
        ("Open-Meteo", [f"{HOME}/.local/bin/weather_vostok.sh"],                "/dev/shm/weather_vostok.cache"),
    ]),
]

CSS = b"""
window {
    background-color: rgba(15, 19, 24, 0.42);
    border: 1px solid rgba(158, 231, 220, 0.22);
    border-radius: 8px;
}
.sec-hdr {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 13px;
    font-weight: bold;
    color: #ffffff;
    padding: 4px 10px 1px 10px;
}
.row-box {
    padding: 3px 10px;
    border-radius: 5px;
}
.row-box:hover {
    background-color: rgba(158, 231, 220, 0.14);
}
.tag {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 12px;
    font-weight: bold;
    color: #9ee7dc;
}
.ref-btn {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 12px;
    color: #9ee7dc;
    padding: 0 3px;
}
.ref-btn:hover {
    color: #ffffff;
}
.val {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 13px;
    color: #e6eaee;
}
"""

def parse_genmon(raw):
    m_txt = re.search(r"<txt>(.*?)</txt>", raw, re.S)
    m_tool = re.search(r"<tool>(.*?)</tool>", raw, re.S)
    txt = m_txt.group(1).strip() if m_txt else "нет данных"
    tool = m_tool.group(1).strip() if m_tool else ""
    return txt, tool

class WeatherDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("weather-desklet")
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

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_margin_top(6)
        vbox.set_margin_bottom(8)
        vbox.set_margin_start(8)
        vbox.set_margin_end(8)
        self.add(vbox)

        self.rows = []
        for idx, (sec_title, items) in enumerate(SECTIONS):
            hdr = Gtk.Label(label=sec_title)
            hdr.set_xalign(0.0)
            hdr.get_style_context().add_class("sec-hdr")
            if idx > 0:
                hdr.set_margin_top(6)
            vbox.pack_start(hdr, False, False, 0)

            for name, cmd, cache in items:
                eb = Gtk.EventBox()
                eb.set_visible_window(True)
                eb.get_style_context().add_class("row-box")
                eb.set_has_tooltip(True)

                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                lbl_tag = Gtk.Label(label=f"{name:<10}")
                lbl_tag.set_xalign(0.0)
                lbl_tag.get_style_context().add_class("tag")

                ref_eb = Gtk.EventBox()
                ref_eb.set_visible_window(False)
                ref_eb.set_tooltip_text(f"Обновить {name}")
                lbl_ref = Gtk.Label(label="↻")
                lbl_ref.get_style_context().add_class("ref-btn")
                ref_eb.add(lbl_ref)

                lbl_val = Gtk.Label(label="⏳ загрузка...")
                lbl_val.set_xalign(0.0)
                lbl_val.get_style_context().add_class("val")

                row_idx = len(self.rows)
                ref_eb.connect("button-press-event", self.on_row_refresh, row_idx)

                hbox.pack_start(lbl_tag, False, False, 0)
                hbox.pack_start(ref_eb, False, False, 0)
                hbox.pack_start(lbl_val, True, True, 0)
                eb.add(hbox)
                vbox.pack_start(eb, False, False, 0)
                self.rows.append((name, cmd, cache, eb, lbl_val))

        self.connect("button-press-event", self.on_click)
        self.move(POS_X, POS_Y)
        self.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        self.show_all()

        self.refresh_async(force=False)
        GLib.timeout_add_seconds(900, lambda: (self.refresh_async(False), True))

    def on_click(self, widget, event):
        if event.button == 1:
            if event.state & Gdk.ModifierType.MOD1_MASK:
                self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            else:
                self.refresh_async(force=True)

    def on_row_refresh(self, widget, event, row_idx):
        if event.button == 1 and not (event.state & Gdk.ModifierType.MOD1_MASK):
            name, cmd, cache, eb, lbl_val = self.rows[row_idx]
            lbl_val.set_markup("⏳ обновление...")
            threading.Thread(target=self._fetch_one, args=(name, cmd, cache, eb, lbl_val, True), daemon=True).start()
            return True
        return False

    def _fetch_one(self, name, cmd, cache, eb, lbl_val, force=False):
        if force and cache and os.path.exists(cache):
            try: os.remove(cache)
            except OSError: pass
        try:
            out = subprocess.check_output(cmd, timeout=20).decode("utf-8", errors="replace")
            txt, tool = parse_genmon(out)
        except Exception as e:
            txt, tool = "ошибка связи", str(e)
        GLib.idle_add(self.apply_row, eb, lbl_val, txt, tool)

    def refresh_async(self, force=False):
        for name, cmd, cache, eb, lbl_val in self.rows:
            if force:
                lbl_val.set_markup("⏳ обновление...")
            threading.Thread(target=self._fetch_one, args=(name, cmd, cache, eb, lbl_val, force), daemon=True).start()

    def apply_row(self, eb, lbl_val, txt, tool):
        lbl_val.set_markup(txt)
        if tool:
            eb.set_tooltip_markup(tool)
        else:
            eb.set_has_tooltip(False)

if __name__ == "__main__":
    win = WeatherDesklet()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
