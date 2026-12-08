#!/usr/bin/env python3
import os, sys, subprocess, tempfile, shutil
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

CSS = b"""
window.ql-win {
    background-color: rgba(15, 19, 24, 0.94);
    border: 1px solid rgba(158, 231, 220, 0.42);
    border-radius: 14px;
}
.ql-hdr {
    font-family: "MesloLGS NF", sans-serif;
    font-size: 13px;
    font-weight: bold;
    color: #9ee7dc;
    padding: 8px 14px;
    background-color: rgba(10, 14, 18, 0.75);
    border-bottom: 1px solid rgba(158, 231, 220, 0.2);
}
.ql-text {
    font-family: "MesloLGS NF", monospace;
    font-size: 12px;
    color: #e6eaee;
    background-color: rgba(12, 16, 21, 0.85);
}
"""

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg", ".ico")
AV_EXT = (".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus", ".mp4", ".mkv", ".webm", ".avi", ".mov")

def human_size(sz):
    for u in ("Б", "КБ", "МБ", "ГБ"):
        if sz < 1024.0:
            return f"{sz:.1f} {u}" if u != "Б" else f"{int(sz)} {u}"
        sz /= 1024.0
    return f"{sz:.1f} ТБ"

class QuickLookWin(Gtk.Window):
    def __init__(self, path):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.path = path
        self.mpv = None
        self.tmpdir = None

        self.set_title("USSM Quick Look")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_skip_taskbar_hint(True)
        self.get_style_context().add_class("ql-win")

        screen = self.get_screen()
        vis = screen.get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(vbox)

        name = os.path.basename(path)
        sz = human_size(os.path.getsize(path)) if os.path.exists(path) else "—"
        hdr = Gtk.Label(label=f"👁 {name}   •   {sz}   (Пробел / Esc — закрыть)")
        hdr.get_style_context().add_class("ql-hdr")
        vbox.pack_start(hdr, False, False, 0)

        low = path.lower()
        if os.path.isdir(path):
            items = sorted(os.listdir(path))[:80]
            self.add_text_view(vbox, f"📁 Папка ({len(os.listdir(path))} объектов):\n\n" + "\n".join(items))
        elif low.endswith(IMG_EXT):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 860, 580, True)
                img = Gtk.Image.new_from_pixbuf(pb)
                img.set_margin_top(12); img.set_margin_bottom(12)
                img.set_margin_start(12); img.set_margin_end(12)
                vbox.pack_start(img, True, True, 0)
            except Exception as e:
                self.add_text_view(vbox, f"Ошибка изображения: {e}")
        elif low.endswith(".pdf"):
            self.tmpdir = tempfile.mkdtemp(prefix="ql_pdf_")
            out_prefix = os.path.join(self.tmpdir, "page")
            subprocess.run(["pdftoppm", "-png", "-f", "1", "-l", "1", "-scale-to", "760", path, out_prefix], stderr=subprocess.DEVNULL)
            pngs = sorted([os.path.join(self.tmpdir, f) for f in os.listdir(self.tmpdir) if f.endswith(".png")])
            if pngs:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(pngs[0], 820, 600, True)
                img = Gtk.Image.new_from_pixbuf(pb)
                img.set_margin_top(10); img.set_margin_bottom(10)
                vbox.pack_start(img, True, True, 0)
            else:
                self.add_text_view(vbox, "Не удалось отрендерить первую страницу PDF.")
        elif low.endswith(AV_EXT):
            lbl = Gtk.Label(label=f"🎬 Воспроизведение в окне предпросмотра:\n{name}")
            lbl.set_margin_top(30); lbl.set_margin_bottom(30); lbl.set_margin_start(40); lbl.set_margin_end(40)
            vbox.pack_start(lbl, True, True, 0)
            self.mpv = subprocess.Popen(
                ["mpv", "--no-config", "--geometry=760x460", "--title=USSM QuickLook Media", "--loop-file=inf", path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        else:
            try:
                with open(path, "rb") as f:
                    raw = f.read(65536)
                if b"\x00" in raw:
                    self.add_text_view(vbox, f"Двоичный файл: {name} ({sz})")
                else:
                    self.add_text_view(vbox, raw.decode("utf-8", errors="replace"))
            except Exception as e:
                self.add_text_view(vbox, f"Ошибка чтения: {e}")

        self.connect("key-press-event", self.on_key)
        self.connect("destroy", self.on_close)
        self.show_all()

    def add_text_view(self, vbox, text):
        sw = Gtk.ScrolledWindow()
        sw.set_size_request(760, 520)
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_left_margin(12); tv.set_right_margin(12); tv.set_top_margin(10); tv.set_bottom_margin(10)
        tv.get_style_context().add_class("ql-text")
        tv.get_buffer().set_text(text)
        sw.add(tv)
        vbox.pack_start(sw, True, True, 0)

    def on_key(self, widget, event):
        if event.keyval in (Gdk.KEY_space, Gdk.KEY_Escape, Gdk.KEY_Return):
            self.destroy()
            return True
        return False

    def on_close(self, _):
        if self.mpv:
            self.mpv.terminate()
        if self.tmpdir:
            shutil.rmtree(self.tmpdir, ignore_errors=True)
        Gtk.main_quit()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(0)
    QuickLookWin(sys.argv[1])
    Gtk.main()
