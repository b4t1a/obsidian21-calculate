import cairo, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from collections import deque
from itertools import islice

def fmt_rate(bps):
    if bps >= 1048576: return f"{bps / 1048576:.1f} MiB/s"
    if bps >= 1024: return f"{round(bps / 1024)} KiB/s"
    return f"{round(bps)} B/s"

def fmt_bytes(b):
    for u in ("B", "KiB", "MiB", "GiB"):
        if b < 1024.0: return f"{b:.1f} {u}" if u not in ("B", "KiB") else f"{round(b)} {u}"
        b /= 1024.0
    return f"{b:.1f} TiB"

def read_disk_io():
    r_s, w_s = 0, 0
    try:
        for line in open("/proc/diskstats"):
            p = line.split()
            if len(p) >= 14:
                dev = next(islice(p, 2, 3))
                if dev.startswith(("sd", "nvme", "vd")) and not dev.endswith(tuple("0123456789")):
                    r_s += int(next(islice(p, 5, 6)))
                    w_s += int(next(islice(p, 9, 10)))
    except Exception: pass
    return r_s * 512, w_s * 512

def read_net_io():
    rx, tx = 0, 0
    try:
        for line in islice(open("/proc/net/dev"), 2, None):
            if ":" in line:
                iface, data = line.split(":", 1)
                if iface.strip() != "lo" and not iface.strip().startswith(("docker", "veth", "br-")):
                    c = data.split()
                    if len(c) >= 9:
                        rx += int(next(islice(c, 0, 1)))
                        tx += int(next(islice(c, 8, 9)))
    except Exception: pass
    return rx, tx

class GraphTracker:
    def __init__(self):
        self.hw = deque([0.0]*180, maxlen=180)
        self.hr = deque([0.0]*180, maxlen=180)
        self.hd = deque([0.0]*180, maxlen=180)
        self.hu = deque([0.0]*180, maxlen=180)
        self.pr, self.pw = read_disk_io()
        self.prx, self.ptx = read_net_io()
        self.rx0 = self.prx
        self.io = (0.0, 0.0)
        self.net = (0.0, 0.0, 0)

    def update(self):
        rn, wn = read_disk_io()
        rb, wb = max(0.0, float(rn - self.pr)), max(0.0, float(wn - self.pw))
        self.pr, self.pw = rn, wn
        self.hr.append(rb); self.hw.append(wb); self.io = (rb, wb)
        rxn, txn = read_net_io()
        db, ub = max(0.0, float(rxn - self.prx)), max(0.0, float(txn - self.ptx))
        self.prx, self.ptx = rxn, txn
        self.hd.append(db); self.hu.append(ub); self.net = (db, ub, max(0, rxn - self.rx0))

    def _bars(self, cr, x, y, w, h, data, lbl, floor):
        cr.save()
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        pk = max(max(data), floor)
        g = cairo.LinearGradient(x, y, x + w, y)
        g.add_color_stop_rgb(0.00, 1.00, 0.62, 0.39)
        g.add_color_stop_rgb(0.32, 0.95, 0.98, 0.55)
        g.add_color_stop_rgb(0.65, 0.31, 0.98, 0.48)
        g.add_color_stop_rgb(1.00, 0.49, 0.81, 1.00)
        cr.set_source(g)
        for i, val in enumerate(data):
            bh = max(1.0, min(1.0, val / pk) * h)
            cr.rectangle(x + i, y + h - bh, 1, bh)
        cr.fill()
        cr.set_source_rgba(0.06, 0.08, 0.10, 0.38)
        for i in range(1, len(data)):
            cr.rectangle(x + i, y, 0.35, h)
        cr.fill()
        cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
        cr.select_font_face("MesloLGS NF", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.5); cr.set_source_rgb(0.90, 0.92, 0.93)
        cr.move_to(x + w + 8, y + h - 2); cr.show_text(lbl)
        cr.restore()

    def draw_disk(self, cr):
        self._bars(cr, 2, 2, 180, 15, self.hw, "Write", 8192.0)
        self._bars(cr, 2, 21, 180, 15, self.hr, "Read", 8192.0)

    def draw_net(self, cr):
        self._bars(cr, 2, 2, 180, 15, self.hd, "Down", 4096.0)
        self._bars(cr, 2, 21, 180, 15, self.hu, "Up", 2048.0)

    def disk_markup(self):
        rb, wb = self.io
        return f"<span foreground='#e6eaee'>⚡ I/O: <b>{fmt_rate(rb+wb)}</b> (R:{fmt_rate(rb)} W:{fmt_rate(wb)})</span>"

    def net_markup(self):
        db, ub, tot = self.net
        return f"<span foreground='#e6eaee'>🌐 NET: ↓<b>{fmt_rate(db)}</b> ↑<b>{fmt_rate(ub)}</b> | Total: {fmt_bytes(tot)}</span>"
