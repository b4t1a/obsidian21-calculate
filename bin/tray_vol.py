#!/usr/bin/env python3
import subprocess, cairo
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

MAX_VOL = 150

class VolTray:
    def __init__(self):
        self.icon = Gtk.StatusIcon()
        self.icon.set_has_tooltip(False)
        self.icon.connect("scroll-event", self.on_scroll)
        self.icon.connect("button-press-event", self.on_click)
        self.update_icon()
        GLib.timeout_add_seconds(2, self.update_icon)

    def get_vol_mute(self):
        try:
            v = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], text=True, timeout=1)
            m = subprocess.check_output(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], text=True, timeout=1)
            pct = int(v.split("%")[0].split()[-1])
            muted = "yes" in m.lower()
            return pct, muted
        except Exception:
            return 50, False

    def render_pixbuf(self, pct, muted):
        w, h = 24, 24
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(surf)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        if muted or pct == 0:
            cr.set_source_rgba(1.0, 0.33, 0.33, 1.0)
            txt = "OFF"
            cr.set_font_size(11.0)
        elif pct > 100:
            cr.set_source_rgba(1.0, 0.72, 0.42, 1.0)
            txt = f"{pct}"
            cr.set_font_size(12.0)
        else:
            cr.set_source_rgba(1.0, 1.0, 1.0, 1.0)
            txt = f"{pct}"
            cr.set_font_size(15.0)
        ext = cr.text_extents(txt)
        x = (w - ext.width) / 2.0 - ext.x_bearing
        y = (h - ext.height) / 2.0 - ext.y_bearing
        cr.move_to(x, y)
        cr.show_text(txt)
        return Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)

    def update_icon(self):
        pct, muted = self.get_vol_mute()
        self.icon.set_from_pixbuf(self.render_pixbuf(pct, muted))
        return True

    def on_scroll(self, _, event):
        pct, _ = self.get_vol_mute()
        if event.direction == Gdk.ScrollDirection.UP:
            new_pct = min(MAX_VOL, pct + 5)
            subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{new_pct}%"], timeout=1)
        elif event.direction == Gdk.ScrollDirection.DOWN:
            new_pct = max(0, pct - 5)
            subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{new_pct}%"], timeout=1)
        self.update_icon()

    def on_click(self, _, event):
        if event.button == 2:
            subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], timeout=1)
            self.update_icon()
        elif event.button == 1:
            subprocess.Popen(["pavucontrol"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    VolTray()
    Gtk.main()
