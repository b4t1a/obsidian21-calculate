#!/usr/bin/env python3
import os, sys, glob, subprocess, threading
sys.path.insert(0, os.path.expanduser("~/.local/bin"))
from pulse_graphs import GraphTracker
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

POS_X, POS_Y = 810, 275

CSS = b"""
window {
    background-color: rgba(15, 19, 24, 0.45);
    border: 1px solid rgba(158, 231, 220, 0.22);
    border-radius: 8px;
}
.pulse-lbl {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 12px;
    color: #e6eaee;
}
"""

def read_uptime():
    try:
        raw = open("/proc/uptime").read().split()
        sec = int(float(raw.pop(0)))
        h, m = sec // 3600, (sec % 3600) // 60
        return f"{h} ч {m:02d} мин" if h else f"{m} мин"
    except Exception:
        return "—"

def read_mem_and_zram():
    info = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split().pop(0))
        tot = info.get("MemTotal", 1) // 1024
        avail = info.get("MemAvailable", 0) // 1024
        used = tot - avail
        pct = round(used * 100 / tot, 1)
        mem_s = f"{used} МБ / {tot} МБ ({pct}%)"
    except Exception:
        mem_s = "—"

    zram_s = "—"
    try:
        if os.path.exists("/sys/block/zram0/mm_stat"):
            parts = open("/sys/block/zram0/mm_stat").read().split()
            orig_mb = int(parts.pop(0)) // (1024 * 1024)
            comp_mb = int(parts.pop(0)) // (1024 * 1024)
            zram_s = f"{orig_mb}M (сжато {comp_mb}M)"
    except Exception:
        pass
    return mem_s, zram_s

def read_temps():
    cpu_t, gpu_t, ssd_t = [], None, None
    for hw in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            name = open(os.path.join(hw, "name")).read().strip()
            for tf in sorted(glob.glob(os.path.join(hw, "temp*_input"))):
                val = round(int(open(tf).read().strip()) / 1000)
                if "coretemp" in name:
                    cpu_t.append(val)
                elif "nouveau" in name and gpu_t is None:
                    gpu_t = val
                elif ("drivetemp" in name or "acpitz" in name) and val < 55 and ssd_t is None:
                    ssd_t = val
        except Exception:
            pass
    c_str = f"{max(cpu_t)}°C" if cpu_t else "—"
    g_str = f"{gpu_t}°C" if gpu_t is not None else "—"
    s_str = f"{ssd_t}°C" if ssd_t is not None else "—"
    return c_str, g_str, s_str

def read_disk():
    try:
        st = os.statvfs("/")
        tot = round(st.f_blocks * st.f_frsize / (1024**3))
        free = round(st.f_bavail * st.f_frsize / (1024**3))
        return f"{free}G свободно из {tot}G"
    except Exception:
        return "—"

def read_top_cpu():
    try:
        out = subprocess.check_output(["ps", "-eo", "comm,%cpu", "--sort=-%cpu"], timeout=2).decode("utf-8", errors="replace")
        res = []
        for line in out.splitlines()[1:]:
            parts = line.rsplit(None, 1)
            if len(parts) == 2:
                cmd_name, cpu_s = parts
                if cmd_name not in ("ps", "pulse_desklet.p"):
                    cpu_v = float(cpu_s)
                    if cpu_v > 0.2:
                        res.append(f"  - {cmd_name} ({cpu_v:.1f}%)")
                    if len(res) == 3:
                        break
        return "\n".join(res) if res else "  - система в покое (0.0%)"
    except Exception:
        return "  - —"

def read_net_ports():
    try:
        out = subprocess.check_output(["ss", "-tunp", "state", "established"], timeout=2).decode("utf-8", errors="replace")
        seen = []
        for line in out.splitlines()[1:]:
            cols = line.split()
            if len(cols) >= 5:
                peer = cols.pop(4)
                port = peer.rsplit(":", 1).pop()
                proc = "система"
                if 'users:(("' in line:
                    _, rest = line.split('users:(("', 1)
                    proc, _ = rest.split('"', 1)
                item = f"  - {proc} (Порт: {port})"
                if item not in seen:
                    seen.append(item)
                if len(seen) == 4:
                    break
        return "\n".join(seen) if seen else "  - активных соединений нет"
    except Exception:
        return "  - —"

def build_markup():
    up = read_uptime()
    mem_s, zram_s = read_mem_and_zram()
    c_t, g_t, s_t = read_temps()
    disk_s = read_disk()
    top_s = read_top_cpu()
    net_s = read_net_ports()

    return "\n".join([
        f"<span foreground='#ff9e64' weight='bold'>🔥 ПУЛЬС ПЕПЕЛАЦА</span> <span foreground='#9ee7dc'>(в сети: {up})</span>",
                f"<span foreground='#e6eaee'>• Память: <b>{mem_s}</b></span>",
        f"<span foreground='#9ee7dc'>  ⚡ zRam: {zram_s}</span>",
                "<span foreground='#ffffff' weight='bold'>• Топ нагрузки CPU:</span>",
        f"<span foreground='#e6eaee'>{top_s}</span>",
                f"<span foreground='#e6eaee'>🌡 CPU: <b>{c_t}</b> | GPU: <b>{g_t}</b> | SSD: <b>{s_t}</b></span>",
        __import__("subprocess").check_output(["/home/aaw/.local/bin/quant_impulse.py"], text=True).strip(),
        f"<span foreground='#e6eaee'>💾 ТРЮМ: Корень диска -> <b>{disk_s}</b></span>",
                "<span foreground='#7dcfff' weight='bold'>🌐 Активные сетевые порты:</span>",
        f"<span foreground='#e6eaee'>{net_s}</span>",
    ])

class PulseDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("pulse-desklet")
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

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vbox.set_margin_top(8); vbox.set_margin_bottom(8); vbox.set_margin_start(14); vbox.set_margin_end(14)
        self.lbl = Gtk.Label()
        self.lbl.set_xalign(0.0)
        self.lbl.get_style_context().add_class("pulse-lbl")
        vbox.pack_start(self.lbl, False, False, 0)
        self.gt = GraphTracker()
        vbox.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        def make_row(icon_names, draw_fn):
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_names, 36, 36, True)
            img = Gtk.Image.new_from_pixbuf(pb)
            img.set_valign(Gtk.Align.CENTER)
            da = Gtk.DrawingArea()
            da.set_size_request(240, 38)
            da.set_valign(Gtk.Align.CENTER)
            da.connect("draw", lambda w, cr: draw_fn(cr))
            hb.pack_start(img, False, False, 0)
            hb.pack_start(da, False, False, 0)
            return hb, da

        row_d, self.da_d = make_row("/home/aaw/icons eXtreme/Icon_28_256x256-24.png", self.gt.draw_disk)
        row_n, self.da_n = make_row("/home/aaw/icons eXtreme/Icon_70_256x256-24.png", self.gt.draw_net)
        self.disk_lbl = Gtk.Label(); self.disk_lbl.set_xalign(0.0); self.disk_lbl.get_style_context().add_class("pulse-lbl")
        self.net_lbl = Gtk.Label(); self.net_lbl.set_xalign(0.0); self.net_lbl.get_style_context().add_class("pulse-lbl")
        vbox.pack_start(row_d, False, False, 0)
        vbox.pack_start(self.disk_lbl, False, False, 0)
        vbox.pack_start(row_n, False, False, 0)
        vbox.pack_start(self.net_lbl, False, False, 0)
        self.add(vbox)

        self.connect("button-press-event", self.on_click)
        self.move(POS_X, POS_Y)
        self.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        self.show_all()

        self.tick()
        GLib.timeout_add_seconds(5, self.tick)
        GLib.timeout_add_seconds(1, lambda: (self.gt.update(), self.da_d.queue_draw(), self.da_n.queue_draw(), self.disk_lbl.set_markup(self.gt.disk_markup()), self.net_lbl.set_markup(self.gt.net_markup()), True)[-1])

    def on_click(self, widget, event):
        if event.button == 1:
            if event.state & Gdk.ModifierType.MOD1_MASK:
                self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            else:
                self.tick()

    def tick(self):
        def worker():
            mk = build_markup()
            GLib.idle_add(self.lbl.set_markup, mk)
        threading.Thread(target=worker, daemon=True).start()
        return True

if __name__ == "__main__":
    win = PulseDesklet()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
