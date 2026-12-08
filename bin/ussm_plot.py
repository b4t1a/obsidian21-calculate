#!/usr/bin/env python3
import os, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

CSS = b"""
window { background-color: #16191e; border: 2px solid #478061; border-radius: 12px; }
label.title_lbl { color: #50fa7b; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 10pt; }
label.sub_lbl { color: #8b9bb4; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; }
entry.inp_box { background-color: #0f1216; color: #00ffcc; border: 1px solid #478061; border-radius: 7px; padding: 5px 8px; font-family: "MesloLGS NF", monospace; font-size: 10.5pt; }
button.act_btn { background: #295340; color: #00ffcc; border: 1px solid #50fa7b; border-radius: 7px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 9.5pt; min-height: 28px; }
button.act_btn:hover { background: #478061; color: #ffffff; }
button.pre_btn { background: #1c1e29; color: #bd93f9; border: 1px solid #44475a; border-radius: 6px; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; min-height: 24px; }
button.pre_btn:hover { border-color: #bd93f9; color: #ffffff; }
button.close_btn { background: transparent; color: #ff5555; border: none; font-weight: bold; font-size: 11pt; }
"""

PRESETS = [
    ("2D: sin(x)/x", "sin(x)/x", "-15:15", "-5:5", "2d"),
    ("3D: Сигара Гамильтона", "1/(1 + x**2 + y**2)", "-3:3", "-3:3", "3d"),
    ("3D: Седло (R < 0)", "x**2 - y**2", "-2:2", "-2:2", "3d"),
    ("3D: Волна sin(r)/r", "sin(sqrt(x**2+y**2))/sqrt(x**2+y**2+0.01)", "-10:10", "-10:10", "3d"),
]

class UssmPlotter(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Графопостроитель USSM")
        self.set_decorated(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_default_size(390, 290)
        self.set_resizable(False)

        pr = Gtk.CssProvider()
        pr.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("key-press-event", lambda _, e: Gtk.main_quit() if e.keyval == Gdk.KEY_Escape else False)
        self.connect("button-press-event", self.on_drag)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        root.set_margin_top(10); root.set_margin_bottom(12); root.set_margin_start(12); root.set_margin_end(12)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_t = Gtk.Label(label="📈 USSM PLOTTER • GNUPLOT")
        lbl_t.get_style_context().add_class("title_lbl")
        btn_x = Gtk.Button(label="✕")
        btn_x.get_style_context().add_class("close_btn")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        top.pack_start(lbl_t, False, False, 0); top.pack_end(btn_x, False, False, 0)
        root.pack_start(top, False, False, 0)

        lbl_f = Gtk.Label(label="Формула y = f(x) или z = f(x, y):")
        lbl_f.get_style_context().add_class("sub_lbl"); lbl_f.set_xalign(0.0)
        root.pack_start(lbl_f, False, False, 0)

        self.ent_expr = Gtk.Entry()
        self.ent_expr.set_text("1/(1 + x**2 + y**2)")
        self.ent_expr.get_style_context().add_class("inp_box")
        root.pack_start(self.ent_expr, False, False, 0)

        rng_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_x = Gtk.Label(label="X:"); lbl_x.get_style_context().add_class("sub_lbl")
        self.ent_xr = Gtk.Entry(); self.ent_xr.set_text("-3:3"); self.ent_xr.get_style_context().add_class("inp_box")
        lbl_y = Gtk.Label(label="Y:"); lbl_y.get_style_context().add_class("sub_lbl")
        self.ent_yr = Gtk.Entry(); self.ent_yr.set_text("-3:3"); self.ent_yr.get_style_context().add_class("inp_box")
        rng_row.pack_start(lbl_x, False, False, 0); rng_row.pack_start(self.ent_xr, True, True, 0)
        rng_row.pack_start(lbl_y, False, False, 0); rng_row.pack_start(self.ent_yr, True, True, 0)
        root.pack_start(rng_row, False, False, 2)

        pre_grid = Gtk.Grid(); pre_grid.set_row_spacing(4); pre_grid.set_column_spacing(4); pre_grid.set_column_homogeneous(True)
        for idx, (title, expr, xr, yr, mode) in enumerate(PRESETS):
            b = Gtk.Button(label=title)
            b.get_style_context().add_class("pre_btn")
            b.connect("clicked", self.apply_preset, expr, xr, yr, mode)
            pre_grid.attach(b, idx % 2, idx // 2, 1, 1)
        root.pack_start(pre_grid, False, False, 2)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); btn_row.set_homogeneous(True)
        b2d = Gtk.Button(label="📊 2D График")
        b3d = Gtk.Button(label="🌐 3D Поверхность")
        b_ricci = Gtk.Button(label="🌀 Поток Риччи")
        for b in (b2d, b3d, b_ricci):
            b.get_style_context().add_class("act_btn")
            btn_row.pack_start(b, True, True, 0)
        b2d.connect("clicked", lambda *_: self.plot("2d"))
        b3d.connect("clicked", lambda *_: self.plot("3d"))
        b_ricci.connect("clicked", self.launch_ricci)
        root.pack_start(btn_row, False, False, 4)

        self.show_all()

    def on_drag(self, _, e):
        if e.button == 1 and e.y < 36:
            self.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
        return False

    def apply_preset(self, _, expr, xr, yr, mode):
        self.ent_expr.set_text(expr)
        self.ent_xr.set_text(xr)
        self.ent_yr.set_text(yr)
        self.plot(mode)

    def launch_ricci(self, _):
        ricci_path = os.path.expanduser("~/ricci_lab.py")
        if os.path.exists(ricci_path):
            subprocess.Popen(["python3", ricci_path])

    def plot(self, mode):
        expr = self.ent_expr.get_text().strip()
        xr = self.ent_xr.get_text().strip() or "-5:5"
        yr = self.ent_yr.get_text().strip() or "-5:5"
        if not expr:
            return
        gp_file = "/tmp/ussm_user_plot.gp"
        if mode == "2d":
            script = f"""
            set terminal x11 enhanced font "DejaVu Sans,10" size 860,480 title "USSM 2D Plot"
            set grid
            set zeroaxis lw 1.2 lc rgb "#8b9bb4"
            set xlabel "x"; set ylabel "y"
            set title "y = {expr}"
            plot [{xr}] {expr} with lines lw 2.5 lc rgb "#50fa7b" notitle
            pause -1
            """
        else:
            script = f"""
            set terminal x11 enhanced font "DejaVu Sans,10" size 900,540 title "USSM 3D Surface"
            set pm3d depthorder
            set palette defined (0 "#16191e", 1 "#295340", 2 "#50fa7b", 3 "#00ffcc")
            set isosamples 45,45
            set hidden3d
            set xlabel "x"; set ylabel "y"; set zlabel "z"
            set title "z = {expr}"
            splot [{xr}] [{yr}] {expr} with pm3d notitle
            pause -1
            """
        with open(gp_file, "w", encoding="utf-8") as f:
            f.write(script)
        subprocess.Popen(["gnuplot", "-persist", gp_file])

if __name__ == "__main__":
    w = UssmPlotter()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
