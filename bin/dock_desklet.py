#!/usr/bin/env python3
import re
import os, threading, glob, shutil, subprocess, configparser
from urllib.parse import unquote, urlparse
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

ICON_SIZE = 26
DOCK_DIR = os.path.expanduser("~/.config/my-dock")

CSS = b"""
window {
    background-color: rgba(15, 19, 24, 0.58);
    border: 1px solid rgba(255, 255, 255, 0.24);
    border-radius: 10px;
}
.dock-btn {
    background-color: rgba(255, 255, 255, 0.04);
    background-image: none;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 8px;
    padding: 4px;
    box-shadow: none;
    color: #ffffff;
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-weight: bold;
    font-size: 13px;
}
.dock-btn:hover {
    background-color: rgba(255, 255, 255, 0.18);
    border: 1px solid #ffffff;
}
.dock-dot {
    min-width: 5px;
    min-height: 5px;
    border-radius: 3px;
    background-color: transparent;
}
.dock-dot-on {
    background-color: #9ee7dc;
    box-shadow: 0 0 4px #9ee7dc;
}
tooltip {
    background-color: rgba(15, 19, 24, 0.96);
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 6px;
    color: #ffffff;
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 11px;
}
"""

def reindex_files():
    files = sorted(glob.glob(os.path.join(DOCK_DIR, "*.desktop")))
    tmp_list = []
    for idx, p in enumerate(files, 1):
        base = os.path.basename(p)
        clean = re.sub(r"^(\d{2}-)+", "", base)
        tmp = os.path.join(DOCK_DIR, f"__tmp_{idx:02d}-{clean}")
        os.rename(p, tmp)
        tmp_list.append((tmp, os.path.join(DOCK_DIR, f"{idx:02d}-{clean}")))
    for tmp, dst in tmp_list:
        os.rename(tmp, dst)

def load_icon(icon_spec, size):
    if icon_spec and os.path.isfile(icon_spec):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_spec, size, size, True)
            return Gtk.Image.new_from_pixbuf(pb)
        except Exception:
            pass
    theme = Gtk.IconTheme.get_default()
    if icon_spec and theme.has_icon(icon_spec):
        try:
            pb = theme.load_icon(icon_spec, size, Gtk.IconLookupFlags.FORCE_SIZE)
            return Gtk.Image.new_from_pixbuf(pb)
        except Exception:
            pass
    return Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.LARGE_TOOLBAR)

def parse_desktop(path):
    cp = configparser.RawConfigParser()
    cp.read(path, encoding="utf-8")
    if "Desktop Entry" not in cp:
        return None
    sec = cp["Desktop Entry"]
    name = sec.get("Name[ru]", sec.get("Name", os.path.basename(path)))
    icon = sec.get("Icon", "application-x-executable")
    exe = sec.get("Exec", "")
    for code in ("%u", "%U", "%f", "%F", "%i", "%c", "%k"):
        exe = exe.replace(code, "")
    return name.strip(), icon.strip(), exe.strip()

def get_running_blob():
    chunks = []
    try:
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    with open(f"/proc/{pid}/cmdline", "rb") as f:
                        chunks.append(f.read().replace(b"\x00", b" ").decode("utf-8", errors="ignore").lower())
                except Exception:
                    pass
    except Exception:
        pass
    blob = "\n".join(chunks)
    if "thunar" in blob:
        try:
            out = subprocess.check_output(["xprop", "-root", "_NET_CLIENT_LIST"], stderr=subprocess.DEVNULL, timeout=1).decode()
            has_win = False
            for w in out.split("#", 1)[-1].split(","):
                w = w.strip()
                if w.startswith("0x"):
                    cl = subprocess.check_output(["xprop", "-id", w, "WM_CLASS"], stderr=subprocess.DEVNULL, timeout=1).decode().lower()
                    if "thunar" in cl:
                        has_win = True
                        break
            if not has_win:
                blob = blob.replace("thunar", "")
        except Exception:
            blob = blob.replace("thunar", "")
    return blob

def is_cmd_running(cmd, blob):
    parts = [t for t in cmd.split() if t not in ("env", "python3", "python", "bash", "sh", "setsid", "-f") and not t.startswith("-")]
    if not parts:
        return False
    exe = os.path.basename(parts[0]).lower()
    if len(exe) < 3:
        return False
    return exe in blob

class DockDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("dock-desklet")
        self.set_decorated(False)
        self.set_deletable(False)
        self.connect("delete-event", lambda w, e: True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.stick()

        scr = self.get_screen()
        vis = scr.get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.box.set_margin_top(7)
        self.box.set_margin_bottom(7)
        self.box.set_margin_start(6)
        self.box.set_margin_end(6)
        self.add(self.box)

        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.drag_dest_add_text_targets()
        self.connect("drag-data-received", self.on_drop)
        self.connect("button-press-event", self.on_drag_win)

        os.makedirs(DOCK_DIR, exist_ok=True)
        reindex_files()
        self.rebuild()
        self.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        self.show_all()
        GLib.timeout_add(400, lambda: (self.reposition_right(), self.update_indicators(), False)[-1])
        GLib.timeout_add(1500, self.update_indicators)

    def _apply_blob(self, blob):
        for cmd, dot in getattr(self, "indicators", []):
            ctx = dot.get_style_context()
            if is_cmd_running(cmd, blob):
                ctx.add_class("dock-dot-on")
            else:
                ctx.remove_class("dock-dot-on")
        return False

    def update_indicators(self):
        threading.Thread(target=lambda: GLib.idle_add(self._apply_blob, get_running_blob()), daemon=True).start()
        return True

    def reposition_right(self):
        scr = self.get_screen()
        sw, sh = scr.get_width(), scr.get_height()
        w, h = self.get_size()
        self.move(max(10, (sw - w) // 2), max(10, sh - h - 16))

    def rebuild(self):
        for child in self.box.get_children():
            self.box.remove(child)

        files = sorted(glob.glob(os.path.join(DOCK_DIR, "*.desktop")))
        self.indicators = []
        for idx, path in enumerate(files):
            parsed = parse_desktop(path)
            if not parsed:
                continue
            name, icon, cmd = parsed
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            col.set_valign(Gtk.Align.END)

            btn = Gtk.Button()
            btn.set_can_focus(False)
            btn.get_style_context().add_class("dock-btn")
            pb_n = load_icon(icon, ICON_SIZE).get_pixbuf()
            pb_z = load_icon(icon, 38).get_pixbuf()
            btn.set_image(Gtk.Image.new_from_pixbuf(pb_n) if pb_n else load_icon(icon, ICON_SIZE))
            btn.set_tooltip_text(f"{name}\n(ПКМ — порядок / иконка / убрать)")
            btn.connect("clicked", lambda _, c=cmd: (subprocess.Popen(c, shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), GLib.timeout_add(900, self.update_indicators)))
            btn.connect("button-press-event", self.on_item_rclick, idx, files, name)
            btn.connect("enter-notify-event", lambda b, e, pz=pb_z, ic=icon: (b.set_image(Gtk.Image.new_from_pixbuf(pz) if pz else load_icon(ic, 38)), GLib.idle_add(self.reposition_right), False)[-1])
            btn.connect("leave-notify-event", lambda b, e, pn=pb_n, ic=icon: (b.set_image(Gtk.Image.new_from_pixbuf(pn) if pn else load_icon(ic, ICON_SIZE)), GLib.idle_add(self.reposition_right), False)[-1])

            dot = Gtk.Box()
            dot.set_halign(Gtk.Align.CENTER)
            dot.get_style_context().add_class("dock-dot")
            self.indicators.append((cmd, dot))

            col.pack_start(btn, False, False, 0)
            col.pack_start(dot, False, False, 0)
            self.box.pack_start(col, False, False, 0)

        add_btn = Gtk.Button(label="+")
        add_btn.set_can_focus(False)
        add_btn.get_style_context().add_class("dock-btn")
        add_btn.set_tooltip_text("Добавить программу в док\n(или перетащите ярлык сюда)")
        add_btn.connect("clicked", self.on_add_dialog)
        self.box.show_all()
        self.box.pack_start(add_btn, False, False, 0)
        self.box.show_all()
        self.resize(1, 1)
        self.reposition_right()

    def move_item(self, files, idx, delta):
        target = idx + delta
        if 0 <= target < len(files):
            files[idx], files[target] = files[target], files[idx]
            tmp_map = []
            for i, p in enumerate(files, 1):
                clean = re.sub(r"^(\d{2}-)+", "", os.path.basename(p))
                tmp = os.path.join(DOCK_DIR, f"__swp_{i:02d}-{clean}")
                os.rename(p, tmp)
                tmp_map.append((tmp, os.path.join(DOCK_DIR, f"{i:02d}-{clean}")))
            for tmp, dst in tmp_map:
                os.rename(tmp, dst)
            self.rebuild()

    def on_change_icon(self, path):
        dlg = Gtk.FileChooserDialog(title="Выберите новую иконку (PNG / SVG)", parent=self, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        dlg.set_current_folder(os.path.expanduser("~"))
        flt = Gtk.FileFilter()
        flt.set_name("Изображения (PNG, SVG, ICO)")
        flt.add_pattern("*.png")
        flt.add_pattern("*.svg")
        flt.add_pattern("*.ico")
        dlg.add_filter(flt)
        if dlg.run() == Gtk.ResponseType.OK:
            new_ico = dlg.get_filename()
            cp = configparser.RawConfigParser()
            cp.optionxform = str
            cp.read(path, encoding="utf-8")
            if "Desktop Entry" in cp:
                cp["Desktop Entry"]["Icon"] = new_ico
                with open(path, "w", encoding="utf-8") as f:
                    cp.write(f, space_around_delimiters=False)
                self.rebuild()
        dlg.destroy()

    def on_item_rclick(self, widget, event, idx, files, name):
        if event.button == 3:
            path = files[idx]
            menu = Gtk.Menu()
            if idx > 0:
                mi_up = Gtk.MenuItem(label="⬅ Переместить влево")
                mi_up.connect("activate", lambda _: self.move_item(files, idx, -1))
                menu.append(mi_up)
            if idx < len(files) - 1:
                mi_dn = Gtk.MenuItem(label="➡ Переместить вправо")
                mi_dn.connect("activate", lambda _: self.move_item(files, idx, 1))
                menu.append(mi_dn)
            mi_ico = Gtk.MenuItem(label=f"🖼 Сменить иконку для «{name}»…")
            mi_ico.connect("activate", lambda _: self.on_change_icon(path))
            menu.append(mi_ico)
            mi = Gtk.MenuItem(label=f"✖ Убрать «{name}» из дока")
            mi.connect("activate", lambda _: (os.remove(path) if os.path.exists(path) else None, reindex_files(), self.rebuild()))
            menu.append(mi)
            menu.show_all()
            menu.popup_at_pointer(event)
            return True
        return False

    def add_desktop_file(self, src_path):
        if os.path.isfile(src_path) and src_path.endswith(".desktop"):
            dst = os.path.join(DOCK_DIR, f"99-{os.path.basename(src_path)}")
            shutil.copy2(src_path, dst)
            reindex_files()
            self.rebuild()

    def on_drop(self, widget, context, x, y, data, info, time):
        uris = data.get_uris()
        if uris:
            for u in uris:
                self.add_desktop_file(unquote(urlparse(u).path))
        else:
            for ln in (data.get_text() or "").strip().splitlines():
                p = unquote(urlparse(ln.strip()).path) if ln.startswith("file://") else ln.strip()
                self.add_desktop_file(p)

    def on_add_dialog(self, _):
        dlg = Gtk.AppChooserDialog(parent=self, flags=0, content_type="application/octet-stream")
        dlg.set_heading("Выберите программу для добавления в док")
        if dlg.run() == Gtk.ResponseType.OK:
            app_info = dlg.get_app_info()
            if app_info and hasattr(app_info, "get_filename") and app_info.get_filename():
                self.add_desktop_file(app_info.get_filename())
            elif app_info:
                ico = app_info.get_icon().to_string() if app_info.get_icon() else "application-x-executable"
                with open(os.path.join(DOCK_DIR, "99-custom.desktop"), "w", encoding="utf-8") as f:
                    f.write(f"[Desktop Entry]\nType=Application\nName={app_info.get_name()}\nIcon={ico}\nExec={app_info.get_commandline()}\n")
                reindex_files()
                self.rebuild()
        dlg.destroy()

    def on_drag_win(self, widget, event):
        if event.button == 1 and (event.state & Gdk.ModifierType.MOD1_MASK):
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

if __name__ == "__main__":
    w = DockDesklet()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
