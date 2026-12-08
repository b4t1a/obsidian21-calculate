#!/usr/bin/env python3
import json, math, os, urllib.request
from datetime import datetime, timezone, timedelta
from itertools import islice
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf

RELIEF = os.path.expanduser("~/.local/share/quakes_map/world_relief.png")
URL = "https://" + "earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
MSK = timezone(timedelta(hours=3))

CSS = b"""
window { background-color: #1e2127; border: 2px solid #478061; border-radius: 12px; }
label.hdr { color: #50fa7b; font-weight: bold; font-size: 11pt; }
label.sub { color: #8be9fd; font-size: 9pt; }
button.cls { background: rgba(41,83,64,0.85); color: #50fa7b; border: 1px solid #478061; border-radius: 6px; padding: 2px 10px; font-weight: bold; }
button.cls:hover { background: #ff5555; color: #fff; border-color: #ff5555; }
"""

def fetch_quakes():
    evs = []
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "void-quakes/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode("utf-8"))
        for f in data.get("features", []):
            p, c = f.get("properties", {}), f.get("geometry", {}).get("coordinates", [])
            if p.get("mag") is None or p.get("time") is None or len(c) < 2:
                continue
            it = iter(c)
            lon, lat, depth = float(next(it, 0)), float(next(it, 0)), round(float(next(it, 0)))
            dt = datetime.fromtimestamp(p.get("time") / 1000.0, tz=timezone.utc).astimezone(MSK)
            evs.append({"mag": float(p.get("mag")), "lon": lon, "lat": lat, "depth": depth, "place": p.get("place", "?"), "time": dt.strftime("%d.%m %H:%M МСК")})
    except Exception:
        pass
    return evs

class MapWin(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(False)
        self.set_keep_above(True)
        pr = Gtk.CssProvider()
        pr.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.bg = GdkPixbuf.Pixbuf.new_from_file_at_scale(RELIEF, 760, 380, False) if os.path.exists(RELIEF) else None
        self.evs, self.hov, self.pts = fetch_quakes(), -1, []
        self.connect("key-press-event", lambda _w, e: Gtk.main_quit() if e.keyval == Gdk.KEY_Escape else None)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for m in ("top", "bottom", "left", "right"):
            getattr(box, f"set_margin_{m}")(10)
        self.add(box)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.pack_start(top, False, False, 0)
        lh = Gtk.Label(label=f"🌍 СЕЙСМОАКТИВНОСТЬ МИРА (24 ч, M ≥ 4.5 — событий: {len(self.evs)})")
        lh.get_style_context().add_class("hdr")
        top.pack_start(lh, False, False, 0)

        bx = Gtk.Button(label="✕")
        bx.get_style_context().add_class("cls")
        bx.connect("clicked", lambda *_: Gtk.main_quit())
        top.pack_end(bx, False, False, 0)

        self.da = Gtk.DrawingArea()
        self.da.set_size_request(760, 380)
        self.da.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        self.da.connect("draw", self.on_draw)
        self.da.connect("motion-notify-event", self.on_move)
        box.pack_start(self.da, False, False, 0)

        self.li = Gtk.Label(label="Наведите курсор на светящийся эпицентр для подробностей (Esc — закрыть)")
        self.li.get_style_context().add_class("sub")
        self.li.set_xalign(0.0)
        box.pack_start(self.li, False, False, 0)
        self.show_all()

    def xy(self, lon, lat, w, h):
        return (lon + 180.0) / 360.0 * w, (90.0 - lat) / 180.0 * h

    def on_move(self, _w, e):
        bi, bd = -1, 16.0
        for i, (px, py) in enumerate(self.pts):
            d = math.hypot(e.x - px, e.y - py)
            if d <= bd:
                bd, bi = d, i
        if bi != self.hov:
            self.hov = bi
            if bi >= 0:
                ev = next(islice(self.evs, bi, bi + 1))
                self.li.set_markup(f"<b>M {ev.get('mag'):.1f}</b> | {ev.get('place')} | Глубина: <b>{ev.get('depth')} км</b> | {ev.get('time')} ({ev.get('lat'):+.2f}°, {ev.get('lon'):+.2f}°)")
            else:
                self.li.set_text("Наведите курсор на светящийся эпицентр для подробностей (Esc — закрыть)")
            self.da.queue_draw()

    def on_draw(self, wg, cr):
        w, h = wg.get_allocated_width(), wg.get_allocated_height()
        if self.bg:
            Gdk.cairo_set_source_pixbuf(cr, self.bg, 0, 0)
            cr.paint()
            cr.set_source_rgba(0.07, 0.12, 0.11, 0.35)
            cr.rectangle(0, 0, w, h)
            cr.fill()
        else:
            cr.set_source_rgb(0.10, 0.12, 0.16)
            cr.rectangle(0, 0, w, h)
            cr.fill()

        cr.set_source_rgba(0.31, 0.98, 0.48, 0.22)
        cr.set_line_width(0.8)
        for lon in range(-150, 180, 30):
            gx, _ = self.xy(lon, 0, w, h)
            cr.move_to(gx, 0); cr.line_to(gx, h)
        for lat in range(-60, 90, 30):
            _, gy = self.xy(0, lat, w, h)
            cr.move_to(0, gy); cr.line_to(w, gy)
        cr.stroke()

        _, eq = self.xy(0, 0, w, h)
        cr.set_source_rgba(0.55, 0.91, 0.99, 0.35)
        cr.move_to(0, eq); cr.line_to(w, eq); cr.stroke()

        ax, ay = self.xy(40.54, 64.54, w, h)
        cr.set_source_rgba(0.55, 0.91, 0.99, 0.95)
        cr.arc(ax, ay, 3.0, 0, 2 * math.pi); cr.fill()

        self.pts = []
        for i, ev in enumerate(self.evs):
            mag = ev.get("mag", 4.5)
            px, py = self.xy(ev.get("lon", 0), ev.get("lat", 0), w, h)
            rad = max(4.5, (mag - 3.8) * 4.2)
            self.pts.append((px, py))
            rc, gc, bc = (1.0, 0.33, 0.33) if mag >= 6.0 else ((1.0, 0.72, 0.42) if mag >= 5.0 else (0.95, 0.98, 0.55))
            cr.set_source_rgba(rc, gc, bc, 0.28); cr.arc(px, py, rad * 2.1, 0, 2 * math.pi); cr.fill()
            cr.set_source_rgba(rc, gc, bc, 0.95); cr.arc(px, py, rad, 0, 2 * math.pi); cr.fill()
            if i == self.hov:
                cr.set_source_rgb(1.0, 1.0, 1.0); cr.set_line_width(2.2); cr.arc(px, py, rad + 5.0, 0, 2 * math.pi); cr.stroke()

w = MapWin()
w.connect("destroy", Gtk.main_quit)
Gtk.main()
