#!/usr/bin/env python3
import json, math, threading, time, urllib.request
from itertools import islice
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo

HOME_LAT = 64.5401
HOME_LON = 40.5433
RANGES_KM = (100, 250, 600, 1500, 3500)
SIZE = 390

def country_from_hex(h):
    h = (h or "").upper()
    if h.startswith(("14", "15")): return "Россия"
    if h.startswith(("78", "79", "7A", "7B")): return "Китай"
    if h.startswith("46"): return "Финляндия"
    if h.startswith("4A"): return "Швеция"
    if h.startswith("47"): return "Норвегия"
    if h.startswith(("3C", "3D", "3E", "3F")): return "Германия"
    if h.startswith(("38", "39", "3A", "3B")): return "Франция"
    if h.startswith(("40", "41", "42", "43")): return "Великобритания"
    if h.startswith("48"): return "Нидерланды"
    if h.startswith(("4B", "4C")): return "Турция"
    if h.startswith("896"): return "ОАЭ"
    if h.startswith("A"): return "США"
    return ""

def fetch_aircraft(radius_km):
    nm = min(250, max(50, int(radius_km / 1.852)))
    if radius_km >= 1500:
        nm = 250
    planes = []
    data = {}
    for host in ("api.adsb.lol", "api.airplanes.live"):
        url = "/".join(["https:/", host, "v2", "point", str(HOME_LAT), str(HOME_LON), str(nm)])
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "void-air-radar/1.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read().decode("utf-8", errors="ignore"))
            if data.get("ac"):
                break
        except Exception:
            data = {}

    for ac in data.get("ac", []):
        lat = ac.get("lat")
        lon = ac.get("lon")
        if lat is None or lon is None:
            continue
        callsign = (ac.get("flight") or ac.get("r") or ac.get("hex") or "N/A").strip()
        alt_ft = ac.get("alt_baro")
        alt_m = 0 if isinstance(alt_ft, str) else int((alt_ft or 0) * 0.3048)
        spd_kmh = int((ac.get("gs") or 0) * 1.852)
        hx = str(ac.get("hex") or "")
        planes.append({
            "kind": "air",
            "id": "air_" + hx,
            "callsign": callsign,
            "lat": float(lat),
            "lon": float(lon),
            "alt_m": alt_m,
            "spd_kmh": spd_kmh,
            "track": float(ac.get("track") or 0.0),
            "cat": (ac.get("category") or "").strip(),
            "type": (ac.get("t") or "").strip(),
            "country": country_from_hex(hx),
        })

    if not planes and radius_km >= 600:
        try:
            dlat = min(30.0, radius_km / 111.32)
            dlon = min(60.0, radius_km / (111.32 * math.cos(math.radians(HOME_LAT))))
            lamin, lamax = max(-85.0, HOME_LAT - dlat), min(85.0, HOME_LAT + dlat)
            lomin, lomax = max(-180.0, HOME_LON - dlon), min(180.0, HOME_LON + dlon)
            os_url = "/".join(["https:/", "opensky-network.org", "api", "states", f"all?lamin={lamin:.2f}&lomin={lomin:.2f}&lamax={lamax:.2f}&lomax={lomax:.2f}"])
            req2 = urllib.request.Request(os_url, headers={"User-Agent": "void-air-radar/1.0"})
            with urllib.request.urlopen(req2, timeout=10) as r2:
                d2 = json.loads(r2.read().decode("utf-8", errors="ignore"))
            for st in (d2.get("states") or []):
                if len(st) >= 11:
                    hx = str(next(islice(st, 0, 1), "") or "")
                    cs = str(next(islice(st, 1, 2), "") or hx or "N/A").strip()
                    cnt = str(next(islice(st, 2, 3), "") or "") or country_from_hex(hx)
                    lon = next(islice(st, 5, 6), None)
                    lat = next(islice(st, 6, 7), None)
                    alt = next(islice(st, 7, 8), None) or next(islice(st, 13, 14), 0)
                    vel = next(islice(st, 9, 10), 0)
                    trk = next(islice(st, 10, 11), 0)
                    if lat is not None and lon is not None:
                        planes.append({
                            "kind": "air",
                            "id": "air_" + hx,
                            "callsign": cs,
                            "lon": float(lon),
                            "lat": float(lat),
                            "alt_m": int(alt or 0),
                            "spd_kmh": int((vel or 0) * 3.6),
                            "track": float(trk or 0.0),
                            "cat": "",
                            "type": "",
                            "country": cnt,
                        })
        except Exception:
            pass
    return planes

def fetch_ships(radius_km):
    ships = []
    # Открытый AIS-фид Digitraffic Marine (отдаёт позиции судов по координатам и радиусу в км)
    r_req = max(100, int(radius_km))
    ais_url = "/".join(["https:/", "meri.digitraffic.fi", "api", "ais", "v1", f"locations?latitude={HOME_LAT}&longitude={HOME_LON}&radius={r_req}"])
    meta_url = "/".join(["https:/", "meri.digitraffic.fi", "api", "ais", "v1", "vessels"])
    try:
        req = urllib.request.Request(ais_url, headers={"User-Agent": "void-sea-radar/1.0", "Accept-Encoding": "identity"})
        with urllib.request.urlopen(req, timeout=8) as r:
            loc_data = json.loads(r.read().decode("utf-8", errors="ignore"))

        names_map = {}
        try:
            req_m = urllib.request.Request(meta_url, headers={"User-Agent": "void-sea-radar/1.0", "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req_m, timeout=8) as rm:
                for v in json.loads(rm.read().decode("utf-8", errors="ignore")):
                    mmsi = str(v.get("mmsi", ""))
                    if mmsi:
                        names_map[mmsi] = (v.get("name") or "").strip()
        except Exception:
            pass

        for feat in loc_data.get("features", []):
            geom = feat.get("geometry") or {}
            coords = geom.get("coordinates") or []
            props = feat.get("properties") or {}
            if len(coords) < 2:
                continue
            lon, lat = float(coords[0]), float(coords[1])
            mmsi = str(feat.get("mmsi") or props.get("mmsi") or "")
            sog_kn = float(props.get("sog") or 0.0)
            cog = float(props.get("cog") or props.get("heading") or 0.0)
            if cog >= 360:
                cog = 0.0
            ship_name = names_map.get(mmsi) or f"MMSI {mmsi}"
            ships.append({
                "kind": "sea",
                "id": "sea_" + mmsi,
                "mmsi": mmsi,
                "callsign": ship_name,
                "lat": lat,
                "lon": lon,
                "sog_kn": round(sog_kn, 1),
                "spd_kmh": int(sog_kn * 1.852),
                "track": cog,
            })
    except Exception:
        pass
    return ships
def latlon_to_xy_km(lat, lon):
    dlat = (lat - HOME_LAT) * 111.32
    dlon = (lon - HOME_LON) * 111.32 * math.cos(math.radians(HOME_LAT))
    return dlon, -dlat

COAST_POLY = (
    (64.55, 40.50), (64.68, 40.15), (64.58, 39.80), (64.75, 39.10),
    (65.15, 37.50), (64.80, 36.80), (64.30, 37.20), (63.95, 38.05),
    (64.40, 36.50), (65.05, 35.60), (65.80, 34.80), (66.50, 33.50),
    (66.70, 36.50), (66.10, 39.20), (66.35, 40.40), (67.10, 41.30),
    (66.20, 43.80), (65.50, 40.50), (65.10, 40.15), (64.75, 40.45), (64.55, 40.50),
)

class AirRadarDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("ADS-B & AIS Radar")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_keep_below(True)
        self.stick()
        self.set_resizable(False)
        self.set_default_size(SIZE, SIZE)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)
        self.set_app_paintable(True)

        self.range_idx = 1
        self.planes = []
        self.ships = []
        self.last_fetch_t = 0.0
        self.sweep_deg = 0.0
        self.selected_id = ""
        self.screen_pts = []

        self.da = Gtk.DrawingArea()
        self.da.set_size_request(SIZE, SIZE)
        self.da.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.da.connect("draw", self.on_draw)
        self.da.connect("scroll-event", self.on_scroll)
        self.da.connect("button-press-event", self.on_click)
        self.add(self.da)

        self.show_all()
        self.move(165, 340)

        threading.Thread(target=self.net_loop, daemon=True).start()
        GLib.timeout_add(1000, self.on_tick)

    def net_loop(self):
        while True:
            self.refresh_once()
            time.sleep(25)

    def on_tick(self):
        self.sweep_deg = (self.sweep_deg + 12.0) % 360.0
        self.da.queue_draw()
        return True

    def on_scroll(self, _w, ev):
        if ev.direction == Gdk.ScrollDirection.UP:
            self.range_idx = max(0, self.range_idx - 1)
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            self.range_idx = min(len(RANGES_KM) - 1, self.range_idx + 1)
        self.da.queue_draw()
        threading.Thread(target=self.refresh_once, daemon=True).start()
        return True

    def refresh_once(self):
        rk = next(islice(RANGES_KM, self.range_idx, self.range_idx + 1), 250)
        fresh_air = fetch_aircraft(rk)
        fresh_sea = []
        if fresh_air:
            self.planes = fresh_air
        if fresh_sea:
            self.ships = fresh_sea
        if fresh_air or fresh_sea:
            self.last_fetch_t = time.time()
        GLib.idle_add(self.da.queue_draw)

    def on_click(self, _w, ev):
        if ev.button == 3:
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
            return True
        if ev.button == 1:
            best_id, best_d = "", 18.0
            for obj_id, px, py in self.screen_pts:
                d = math.hypot(ev.x - px, ev.y - py)
                if d < best_d:
                    best_d, best_id = d, obj_id
            self.selected_id = best_id
            self.da.queue_draw()
        return True

    def draw_ship_icon(self, cr, x, y, track_deg, selected):
        cr.save()
        cr.translate(x, y)
        cr.rotate(math.radians(track_deg))
        cr.set_source_rgba(1.0, 0.84, 0.0, 1.0) if selected else cr.set_source_rgba(0.55, 0.91, 0.99, 0.95)
        cr.move_to(0, -6.5)
        cr.line_to(3.2, -1.5)
        cr.line_to(3.2, 5.5)
        cr.line_to(-3.2, 5.5)
        cr.line_to(-3.2, -1.5)
        cr.close_path()
        cr.fill()
        cr.restore()

    def draw_aircraft_icon(self, cr, x, y, track_deg, cat, selected):
        cr.save()
        cr.translate(x, y)
        cr.rotate(math.radians(track_deg))
        if cat == "B2":
            cr.set_source_rgba(1.0, 0.72, 0.42, 0.95)
            cr.save(); cr.scale(0.55, 1.35); cr.arc(0, 0, 6.5, 0, 2 * math.pi); cr.fill(); cr.restore()
        elif cat == "A7":
            cr.set_source_rgba(0.55, 0.91, 0.99, 0.95)
            cr.arc(0, 0, 4.0, 0, 2 * math.pi); cr.fill()
            cr.move_to(-7, -7); cr.line_to(7, 7); cr.move_to(7, -7); cr.line_to(-7, 7)
            cr.set_line_width(1.2); cr.stroke()
        else:
            cr.set_source_rgba(1.0, 0.84, 0.0, 1.0) if selected else cr.set_source_rgba(0.31, 0.98, 0.48, 0.95)
            cr.move_to(0, -7); cr.line_to(2.2, -2); cr.line_to(8, 1.5); cr.line_to(8, 3.2)
            cr.line_to(2, 1.8); cr.line_to(1.6, 6); cr.line_to(4, 7.5); cr.line_to(4, 8.8)
            cr.line_to(0, 7.6); cr.line_to(-4, 8.8); cr.line_to(-4, 7.5); cr.line_to(-1.6, 6)
            cr.line_to(-2, 1.8); cr.line_to(-8, 3.2); cr.line_to(-8, 1.5); cr.line_to(-2.2, -2)
            cr.close_path(); cr.fill()
        cr.restore()

    def on_draw(self, _w, cr):
        cx, cy = SIZE / 2.0, SIZE / 2.0
        R = (SIZE / 2.0) - 6.0
        rk = next(islice(RANGES_KM, self.range_idx, self.range_idx + 1), 250)
        scale = R / float(rk)

        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        cr.arc(cx, cy, R, 0, 2 * math.pi); cr.clip_preserve()
        cr.set_source_rgba(0.08, 0.11, 0.12, 0.80); cr.fill()

        cr.set_source_rgba(0.28, 0.50, 0.38, 0.38); cr.set_line_width(1.2)
        first = True
        for clat, clon in COAST_POLY:
            kx, ky = latlon_to_xy_km(clat, clon)
            px, py = cx + kx * scale, cy + ky * scale
            if first: cr.move_to(px, py); first = False
            else: cr.line_to(px, py)
        cr.stroke()

        for frac in (0.33, 0.66, 1.0):
            cr.set_source_rgba(0.31, 0.98, 0.48, 0.18 if frac < 1.0 else 0.65)
            cr.set_line_width(1.0 if frac < 1.0 else 2.0)
            cr.arc(cx, cy, R * frac, 0, 2 * math.pi); cr.stroke()

        cr.set_source_rgba(0.31, 0.98, 0.48, 0.14); cr.set_line_width(1.0)
        cr.move_to(cx - R, cy); cr.line_to(cx + R, cy)
        cr.move_to(cx, cy - R); cr.line_to(cx, cy + R); cr.stroke()

        rad_sw = math.radians(self.sweep_deg - 90.0)
        cr.set_source_rgba(0.31, 0.98, 0.48, 0.22)
        cr.move_to(cx, cy); cr.arc(cx, cy, R, rad_sw - 0.35, rad_sw); cr.close_path(); cr.fill()

        cr.set_source_rgba(0.55, 0.91, 0.99, 0.9); cr.arc(cx, cy, 3.0, 0, 2 * math.pi); cr.fill()

        cr.select_font_face("MesloLGS NF", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        self.screen_pts = []
        dt_est = min(35.0, max(0.0, time.time() - self.last_fetch_t))
        sel_obj = None
        air_cnt = sea_cnt = 0

        for obj in (self.ships + self.planes):
            kx, ky = latlon_to_xy_km(obj.get("lat", 0), obj.get("lon", 0))
            dist_step = (obj.get("spd_kmh", 0) / 3600.0) * dt_est
            tr_rad = math.radians(obj.get("track", 0))
            kx += dist_step * math.sin(tr_rad)
            ky -= dist_step * math.cos(tr_rad)
            dist_km = math.hypot(kx, ky)
            if dist_km > rk:
                continue

            px, py = cx + kx * scale, cy + ky * scale
            oid = obj.get("id", "")
            is_sel = (oid == self.selected_id)
            if is_sel:
                sel_obj = (obj, int(dist_km))
            self.screen_pts.append((oid, px, py))

            if obj.get("kind") == "sea":
                sea_cnt += 1
                cr.set_source_rgba(0.55, 0.91, 0.99, 0.45); cr.set_line_width(1.0)
                cr.move_to(px, py); cr.line_to(px + 11 * math.sin(tr_rad), py - 11 * math.cos(tr_rad)); cr.stroke()
                self.draw_ship_icon(cr, px, py, obj.get("track", 0), is_sel)
                if rk <= 600 or is_sel:
                    cr.set_source_rgba(0.55, 0.91, 0.99, 0.9)
                    cr.move_to(px + 8, py + 3); cr.show_text(obj.get("callsign", ""))
            else:
                air_cnt += 1
                cr.set_source_rgba(0.31, 0.98, 0.48, 0.45); cr.set_line_width(1.1)
                cr.move_to(px, py); cr.line_to(px + 14 * math.sin(tr_rad), py - 14 * math.cos(tr_rad)); cr.stroke()
                self.draw_aircraft_icon(cr, px, py, obj.get("track", 0), obj.get("cat", ""), is_sel)
                if rk <= 600 or is_sel:
                    cr.set_source_rgba(0.97, 0.97, 0.95, 0.88)
                    cr.move_to(px + 9, py + 3); cr.show_text(obj.get("callsign", ""))

        cr.set_font_size(10.0); cr.set_source_rgba(0.31, 0.98, 0.48, 0.9)
        top_txt = f"{rk} км • Бортов: {air_cnt}"
        ext = cr.text_extents(top_txt); cr.move_to(cx - ext.width / 2.0, 42); cr.show_text(top_txt)

        if sel_obj:
            sp, d_km = sel_obj
            if sp.get("kind") == "sea":
                l1 = f"🚢 {sp.get('callsign', 'Судно')} • {d_km} км"
                l2 = f"Курс: {int(sp.get('track', 0))}° • V: {sp.get('sog_kn', 0)} уз ({sp.get('spd_kmh', 0)} км/ч)"
            else:
                c_lbl = f" ({sp['country']})" if sp.get("country") else ""
                t_lbl = f" [{sp['type']}]" if sp.get("type") else ""
                l1 = f"✈ {sp.get('callsign', 'N/A')}{c_lbl}{t_lbl} • {d_km} км"
                l2 = f"H: {sp.get('alt_m', 0)}м • V: {sp.get('spd_kmh', 0)}км/ч"
            cr.set_font_size(10.0); cr.set_source_rgba(1.0, 0.84, 0.0, 0.98)
            e1 = cr.text_extents(l1); cr.move_to(cx - e1.width / 2.0, SIZE - 48); cr.show_text(l1)
            e2 = cr.text_extents(l2); cr.move_to(cx - e2.width / 2.0, SIZE - 34); cr.show_text(l2)
         else:
            hint = "Колесо: зум • ПКМ: двиг."
            cr.set_source_rgba(0.55, 0.91, 0.99, 0.75)
            e2 = cr.text_extents(hint); cr.move_to(cx - e2.width / 2.0, SIZE - 34); cr.show_text(hint)

win = AirRadarDesklet()
win.connect("destroy", Gtk.main_quit)
Gtk.main()
