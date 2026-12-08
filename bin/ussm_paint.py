#!/usr/bin/env python3
import collections, json, math, os, subprocess, tempfile, threading, urllib.request
import cairo
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

CSS = b"""
window { background-color: #16191e; border: 2px solid #478061; border-radius: 12px; }
label.title_lbl { color: #50fa7b; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 10pt; }
label.sub_lbl { color: #8b9bb4; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; }
button.t_btn { background: #1d222a; color: #f8f8f2; border: 1px solid #383e4a; border-radius: 6px; padding: 3px 6px; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; min-height: 24px; }
button.t_active { background: #295340; color: #00ffcc; border-color: #50fa7b; font-weight: bold; }
button.act_btn { background: #295340; color: #00ffcc; border: 1px solid #50fa7b; border-radius: 6px; padding: 3px 8px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 8.5pt; min-height: 25px; }
button.act_btn:hover { background: #478061; color: #ffffff; }
button.close_btn { background: transparent; color: #ff5555; border: none; font-weight: bold; font-size: 11pt; }
"""

def flood_fill_rgba(surf, x, y, new_rgba, tol=35, erase_alpha=False):
    w, h = surf.get_width(), surf.get_height()
    if not (0 <= x < w and 0 <= y < h):
        return
    surf.flush()
    stride = surf.get_stride()
    data = surf.get_data()
    idx0 = y * stride + x * 4
    b0, g0, r0, a0 = data[idx0], data[idx0+1], data[idx0+2], data[idx0+3]
    nr, ng, nb, na = [int(c * 255) for c in new_rgba]
    if erase_alpha:
        nr = ng = nb = na = 0
    if (r0, g0, b0, a0) == (nr, ng, nb, na):
        return
    vis = bytearray(w * h)
    q = collections.deque([(x, y)])
    vis[y * w + x] = 1
    tol2 = tol * tol * 3
    while q:
        cx, cy = q.popleft()
        i = cy * stride + cx * 4
        data[i], data[i+1], data[i+2], data[i+3] = nb, ng, nr, na
        for nx, ny in ((cx+1, cy), (cx-1, cy), (cx, cy+1), (cx, cy-1)):
            if 0 <= nx < w and 0 <= ny < h:
                v_i = ny * w + nx
                if not vis[v_i]:
                    pi = ny * stride + nx * 4
                    db, dg, dr, da = data[pi]-b0, data[pi+1]-g0, data[pi+2]-r0, data[pi+3]-a0
                    if dr*dr + dg*dg + db*db + da*da <= tol2:
                        vis[v_i] = 1
                        q.append((nx, ny))
    surf.mark_dirty()

def smart_subject_cutout(surf):
    # Локальная градиентно-цветовая сегментация от краёв холста (работает мгновенно и без интернета)
    w, h = surf.get_width(), surf.get_height()
    surf.flush()
    stride = surf.get_stride()
    data = surf.get_data()
    border = []
    for x in range(0, w, 4):
        for y in (2, h - 3):
            if 0 <= y < h:
                i = y * stride + x * 4
                border.append((data[i+2], data[i+1], data[i]))
    if not border:
        return
    mr = sum(c for c in border) / len(border)
    mg = sum(c for c in border) / len(border)
    mb = sum(c for c in border) / len(border)
    vis = bytearray(w * h)
    q = collections.deque()
    for x in range(w):
        for y in (0, h - 1):
            vis[y * w + x] = 1
            q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not vis[y * w + x]:
                vis[y * w + x] = 1
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        i = cy * stride + cx * 4
        b, g, r, a = data[i], data[i+1], data[i+2], data[i+3]
        dist = math.sqrt((r - mr)**2 + (g - mg)**2 + (b - mb)**2)
        if dist < 68 or a == 0:
            data[i] = data[i+1] = data[i+2] = data[i+3] = 0
            for nx, ny in ((cx+1, cy), (cx-1, cy), (cx, cy+1), (cx, cy-1)):
                if 0 <= nx < w and 0 <= ny < h:
                    vi = ny * w + nx
                    if not vis[vi]:
                        vis[vi] = 1
                        pi = ny * stride + nx * 4
                        nb, ng, nr = data[pi], data[pi+1], data[pi+2]
                        grad = abs(nr - r) + abs(ng - g) + abs(nb - b)
                        if grad < 48:
                            q.append((nx, ny))
    surf.mark_dirty()

class UssmPaint(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("USSM Paint & Cover Studio")
        self.set_decorated(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_default_size(640, 580)
        self.set_resizable(False)

        self.cw, self.ch = 500, 500
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.cw, self.ch)
        self.undo_stack = []
        self.tool = "brush"
        self.rgba = (0.31, 0.98, 0.48, 1.0)
        self.brush_sz = 4.0
        self.tol = 38
        self.drawing = False
        self.sx = self.sy = self.lx = self.ly = 0.0
        self.preview_surf = None

        pr = Gtk.CssProvider()
        pr.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("key-press-event", self.on_key)
        self.connect("button-press-event", self.on_drag)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        root.set_margin_top(10); root.set_margin_bottom(10); root.set_margin_start(12); root.set_margin_end(12)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_t = Gtk.Label(label="🎨 USSM PAINT & COVER STUDIO")
        lbl_t.get_style_context().add_class("title_lbl")
        self.lbl_st = Gtk.Label(label="500×500 • Прозрачный PNG")
        self.lbl_st.get_style_context().add_class("sub_lbl")
        btn_x = Gtk.Button(label="✕"); btn_x.get_style_context().add_class("close_btn")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        top.pack_start(lbl_t, False, False, 0); top.pack_start(self.lbl_st, True, True, 6); top.pack_end(btn_x, False, False, 0)
        root.pack_start(top, False, False, 0)

        t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.t_btns = {}
        tools = [("brush","🖌 Кисть"),("eraser","🧹 Ластик"),("line","📏 Линия"),("arrow","↗ Стрелка"),
                 ("rect","▭ Рамка"),("oval","◯ Круг"),("text","🔤 Текст"),("fill","🪣 Заливка"),("wand","🪄 Убрать фон")]
        for tid, tname in tools:
            b = Gtk.Button(label=tname); b.get_style_context().add_class("t_btn")
            b.connect("clicked", self.set_tool, tid)
            t_row.pack_start(b, True, True, 0); self.t_btns[tid] = b
        root.pack_start(t_row, False, False, 0)

        p_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.col_btn = Gtk.ColorButton()
        self.col_btn.set_rgba(Gdk.RGBA(*self.rgba))
        self.col_btn.connect("color-set", self.on_color)
        p_row.pack_start(self.col_btn, False, False, 0)

        for hex_c, tup in [("#50fa7b",(0.31,0.98,0.48,1)),("#ff5555",(1,0.33,0.33,1)),("#00ffcc",(0,1,0.8,1)),
                           ("#f1fa8c",(0.95,0.98,0.55,1)),("#ffffff",(1,1,1,1)),("#0f1216",(0.06,0.07,0.09,1))]:
            cb = Gtk.Button(label="■"); cb.get_style_context().add_class("t_btn")
            cb.connect("clicked", self.pick_quick, tup)
            p_row.pack_start(cb, False, False, 0)

        lbl_s = Gtk.Label(label="Толщ:"); lbl_s.get_style_context().add_class("sub_lbl")
        self.sp_sz = Gtk.SpinButton.new_with_range(1, 60, 1); self.sp_sz.set_value(4)
        self.sp_sz.connect("value-changed", lambda w: setattr(self, "brush_sz", w.get_value()))
        lbl_tol = Gtk.Label(label="Допуск:"); lbl_tol.get_style_context().add_class("sub_lbl")
        self.sp_tol = Gtk.SpinButton.new_with_range(5, 140, 5); self.sp_tol.set_value(38)
        self.sp_tol.connect("value-changed", lambda w: setattr(self, "tol", int(w.get_value())))
        p_row.pack_start(lbl_s, False, False, 2); p_row.pack_start(self.sp_sz, False, False, 0)
        p_row.pack_start(lbl_tol, False, False, 2); p_row.pack_start(self.sp_tol, False, False, 0)
        root.pack_start(p_row, False, False, 0)

        self.da = Gtk.DrawingArea()
        self.da.set_size_request(self.cw, self.ch)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.da.connect("draw", self.on_draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("motion-notify-event", self.on_motion)
        self.da.connect("button-release-event", self.on_release)

        frm = Gtk.Frame(); frm.add(self.da)
        al = Gtk.Alignment.new(0.5, 0.5, 0, 0); al.add(frm)
        root.pack_start(al, True, True, 2)
        b_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        acts = [("✨ Авто-фон", self.do_smart_bg), ("📂 Открыть", self.do_open), ("📋 Буфер", self.do_paste),
                ("↩ Отмена", self.do_undo), ("🗑 Очистить", self.do_clear), ("💾 Сохранить", self.do_save), ("🎵 В трек MPD", self.do_embed_track)]
        for aname, afn in acts:
            ab = Gtk.Button(label=aname); ab.get_style_context().add_class("act_btn")
            ab.connect("clicked", afn); b_row.pack_start(ab, True, True, 0)
        root.pack_start(b_row, False, False, 0)
        self.show_all(); self.set_tool(None, "brush")

    def on_drag(self, _, e):
        if e.button == 1 and e.y < 36: self.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
        return False

    def set_tool(self, _, tid):
        self.tool = tid
        for k, b in self.t_btns.items():
            (b.get_style_context().add_class if k == tid else b.get_style_context().remove_class)("t_active")

    def on_color(self, w):
        c = w.get_rgba(); self.rgba = (c.red, c.green, c.blue, c.alpha)

    def pick_quick(self, _, tup):
        self.rgba = tup; self.col_btn.set_rgba(Gdk.RGBA(*tup))

    def push_undo(self):
        snap = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.cw, self.ch)
        cr = cairo.Context(snap); cr.set_source_surface(self.surf, 0, 0); cr.paint()
        self.undo_stack.append(snap)
        if len(self.undo_stack) > 15: self.undo_stack.pop(0)

    def do_undo(self, _=None):
        if self.undo_stack:
            self.surf = self.undo_stack.pop(); self.da.queue_draw(); self.lbl_st.set_text("Действие отменено")

    def do_clear(self, _=None):
        self.push_undo(); cr = cairo.Context(self.surf); cr.set_operator(cairo.OPERATOR_CLEAR); cr.paint()
        self.da.queue_draw(); self.lbl_st.set_text("Холст очищен")

    def on_key(self, _, e):
        if e.keyval == Gdk.KEY_Escape: Gtk.main_quit(); return True
        if (e.state & Gdk.ModifierType.CONTROL_MASK):
            if e.keyval == Gdk.KEY_z: self.do_undo(); return True
            if e.keyval == Gdk.KEY_v: self.do_paste(); return True
            if e.keyval == Gdk.KEY_s: self.do_save(); return True
        return False

    def on_draw(self, _, cr):
        sz = 12
        for y in range(0, self.ch, sz):
            for x in range(0, self.cw, sz):
                c = 0.16 if ((x // sz + y // sz) % 2 == 0) else 0.22
                cr.set_source_rgb(c, c + 0.02, c + 0.04); cr.rectangle(x, y, sz, sz); cr.fill()
        cr.set_source_surface(self.preview_surf or self.surf, 0, 0); cr.paint()

    def draw_shape(self, cr, x1, y1, x2, y2):
        cr.set_source_rgba(*self.rgba); cr.set_line_width(self.brush_sz)
        cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
        if self.tool == "line":
            cr.move_to(x1, y1); cr.line_to(x2, y2); cr.stroke()
        elif self.tool == "arrow":
            cr.move_to(x1, y1); cr.line_to(x2, y2); cr.stroke()
            ang = math.atan2(y2 - y1, x2 - x1); hl = max(12.0, self.brush_sz * 3.0)
            for s in (-0.45, 0.45):
                cr.move_to(x2, y2); cr.line_to(x2 - hl * math.cos(ang + s), y2 - hl * math.sin(ang + s)); cr.stroke()
        elif self.tool == "rect":
            cr.rectangle(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)); cr.stroke()
        elif self.tool == "oval":
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            rx, ry = max(1.0, abs(x2 - x1) / 2.0), max(1.0, abs(y2 - y1) / 2.0)
            cr.save(); cr.translate(cx, cy); cr.scale(rx, ry); cr.arc(0, 0, 1.0, 0, 2 * math.pi); cr.restore(); cr.stroke()
    def on_press(self, _, e):
        if e.button != 1: return
        x, y = int(e.x), int(e.y)
        if self.tool in ("wand", "fill"):
            self.push_undo(); flood_fill_rgba(self.surf, x, y, self.rgba, self.tol, erase_alpha=(self.tool == "wand"))
            self.da.queue_draw(); self.lbl_st.set_text("Готово"); return
        if self.tool == "text":
            dlg = Gtk.Dialog(title="Текст", transient_for=self, flags=0)
            dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
            ent = Gtk.Entry(); dlg.get_content_area().add(ent); dlg.show_all()
            if dlg.run() == Gtk.ResponseType.OK and ent.get_text().strip():
                self.push_undo(); cr = cairo.Context(self.surf); cr.set_source_rgba(*self.rgba)
                cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(max(14.0, self.brush_sz * 4.5)); cr.move_to(e.x, e.y); cr.show_text(ent.get_text().strip())
                self.da.queue_draw()
            dlg.destroy(); return
        self.push_undo(); self.drawing = True; self.sx = self.lx = e.x; self.sy = self.ly = e.y

    def on_motion(self, _, e):
        if not self.drawing: return
        if self.tool in ("brush", "eraser"):
            cr = cairo.Context(self.surf)
            cr.set_operator(cairo.OPERATOR_CLEAR) if self.tool == "eraser" else cr.set_source_rgba(*self.rgba)
            cr.set_line_width(self.brush_sz); cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(self.lx, self.ly); cr.line_to(e.x, e.y); cr.stroke()
            self.lx, self.ly = e.x, e.y; self.da.queue_draw()
        else:
            self.preview_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.cw, self.ch)
            cr = cairo.Context(self.preview_surf); cr.set_source_surface(self.surf, 0, 0); cr.paint()
            self.draw_shape(cr, self.sx, self.sy, e.x, e.y); self.da.queue_draw()

    def on_release(self, _, e):
        if not self.drawing: return
        self.drawing = False
        if self.tool not in ("brush", "eraser"):
            self.draw_shape(cairo.Context(self.surf), self.sx, self.sy, e.x, e.y)
            self.preview_surf = None; self.da.queue_draw()

    def load_pixbuf(self, pb):
        self.push_undo()
        sw, sh = pb.get_width(), pb.get_height(); sc = min(self.cw / sw, self.ch / sh)
        nw, nh = max(1, int(sw * sc)), max(1, int(sh * sc))
        scaled = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
        cr = cairo.Context(self.surf); cr.set_operator(cairo.OPERATOR_CLEAR); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        Gdk.cairo_set_source_pixbuf(cr, scaled, (self.cw - nw) // 2, (self.ch - nh) // 2); cr.paint()
        self.da.queue_draw()

    def do_open(self, _=None):
        dlg = Gtk.FileChooserDialog(title="Открыть", parent=self, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            try: self.load_pixbuf(GdkPixbuf.Pixbuf.new_from_file(dlg.get_filename())); self.lbl_st.set_text(os.path.basename(dlg.get_filename()))
            except Exception as ex: self.lbl_st.set_text(str(ex))
        dlg.destroy()

    def do_paste(self, _=None):
        pb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_image()
        if pb: self.load_pixbuf(pb); self.lbl_st.set_text("Вставлено из буфера")

    def do_smart_bg(self, _):
        self.push_undo(); smart_subject_cutout(self.surf); self.da.queue_draw(); self.lbl_st.set_text("Авто-вырезка выполнена")

    def get_covers_dir(self):
        try: pic = subprocess.check_output(["xdg-user-dir", "PICTURES"], stderr=subprocess.DEVNULL).decode().strip()
        except Exception: pic = os.path.expanduser("~/Pictures")
        d = os.path.join(pic, "USSM-Covers"); os.makedirs(d, exist_ok=True); return d

    def do_save(self, _=None):
        dlg = Gtk.FileChooserDialog(title="Сохранить PNG", parent=self, action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        dlg.set_current_folder(self.get_covers_dir()); dlg.set_current_name("cover.png")
        if dlg.run() == Gtk.ResponseType.OK:
            fn = dlg.get_filename(); fn = fn if fn.lower().endswith(".png") else fn + ".png"
            self.surf.write_to_png(fn); self.lbl_st.set_text(f"Сохранено: {os.path.basename(fn)}")
        dlg.destroy()

    def do_embed_track(self, _):
        dlg = Gtk.FileChooserDialog(title="Трек MPD (.mp3/.flac)", parent=self, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "Вшить", Gtk.ResponseType.OK)
        mus = os.path.expanduser("~/Музыка")
        if os.path.isdir(mus): dlg.set_current_folder(mus)
        if dlg.run() == Gtk.ResponseType.OK:
            track = dlg.get_filename(); dlg.destroy()
            self.surf.write_to_png("/tmp/u_cov.png")
            pb = GdkPixbuf.Pixbuf.new_from_file("/tmp/u_cov.png")
            pb.savev("/tmp/u_cov.jpg", "jpeg", ["quality"], ["92"])
            try: pb.savev(os.path.join(os.path.dirname(track), "cover.jpg"), "jpeg", ["quality"], ["92"])
            except Exception: pass
            ext = os.path.splitext(track)[1]; out_t = f"/tmp/u_tag{ext}"
            cmd = ["ffmpeg", "-y", "-i", track, "-i", "/tmp/u_cov.jpg", "-map", "0:a", "-map", "1:v", "-c", "copy", "-disposition:v:0", "attached_pic", out_t]
            if subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 and os.path.exists(out_t):
                os.replace(out_t, track); subprocess.run(["mpc", "update"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.lbl_st.set_text(f"Вшито в {os.path.basename(track)}!")
            else: self.lbl_st.set_text("Ошибка ffmpeg")
        else: dlg.destroy()

if __name__ == "__main__":
    w = UssmPaint(); w.connect("destroy", Gtk.main_quit); Gtk.main()
