#!/usr/bin/env python3
import os, json, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

HOME = os.path.expanduser("~")
ICONS = f"{HOME}/.local/share/icons"
CFG_FILE = f"{HOME}/.config/my-dock/groups.json"

DEFAULT_GROUPS = [
    {"title": "Интернет и Радар", "icon": f"{ICONS}/dock_net.png", "items": [
        {"name": "Google Chrome", "cmd": "/usr/bin/google-chrome-stable --renderer-process-limit=3 --disable-background-networking --disable-component-update --num-raster-threads=1 --disable-gpu-compositing", "key": "chrome"},
        {"name": "Firefox", "cmd": "nice -n 10 firefox", "key": "firefox"},
        {"name": "Transmission", "cmd": "transmission-gtk", "key": "transmission"},
        {"name": "Obsidian Torrents", "cmd": f"{HOME}/.local/bin/obsidian_torrent.py", "key": "obsidian_torrent"},
        {"name": "Авиа-радар (Вкл/Выкл)", "cmd": f"{HOME}/.local/bin/radar_toggle.sh", "key": "radar"},
    ]},
    {"title": "Код и ИИ", "icon": f"{ICONS}/dock_dev.png", "items": [
        {"name": "Sublime Text", "cmd": "subl", "key": "sublime_text"},
        {"name": "Терминал (Konsole)", "cmd": "konsole", "key": "konsole"},
        {"name": "Терминал (Kitty)", "cmd": "kitty", "key": "kitty"},
        {"name": "Git Cola", "cmd": "git-cola", "key": "git-cola"},
        {"name": "GitHub Командер", "cmd": f"python3 {HOME}/.local/bin/obsidian21_github.py", "key": "github"},
        {"name": "USSM AI Чат", "cmd": f"{HOME}/.local/bin/ussm_webapp.py", "key": "ussm_webapp"},
        {"name": "Бортовой AI", "cmd": f"{HOME}/.local/bin/ussm_local_ai.py", "key": "ussm_local_ai"},
        {"name": "Portage Monitor", "cmd": f"{HOME}/.local/bin/emerge_desklet.py", "key": "emerge_desklet"},
        {"name": "Виджет-командер", "cmd": f"python3 {HOME}/.local/bin/widget_commander.py", "key": "widget_commander"},
    ]},
    {"title": "Музыка и ТВ", "icon": f"{ICONS}/dock_media.png", "items": [
        {"name": "Плейлисты MPD", "cmd": f"{HOME}/.local/bin/ussm_mpd_list.py", "key": "ussm_mpd_list"},
        {"name": "Музыка (Поиск и загрузка)", "cmd": f"{HOME}/.local/bin/obsidian_music.py", "key": "obsidian_music"},
        {"name": "IPTV Player", "cmd": f"{HOME}/.local/bin/start_tv.sh", "key": "mpv"},
        {"name": "Телепрограмма EPG", "cmd": f"{HOME}/.local/bin/tv_epg.py", "key": "tv_epg"},
        {"name": "DFX-Pine (Звук)", "cmd": f"python3 {HOME}/dfx-pine/dfx_gui.py", "key": "dfx_gui"},
    ]},
    {"title": "Книги, Офис и Наука", "icon": f"{ICONS}/dock_science.png", "items": [
        {"name": "CoolReader3", "cmd": "crqt", "key": "crqt"},
        {"name": "LibreOffice Writer", "cmd": "libreoffice --writer", "key": "soffice"},
        {"name": "Графики и Поток Риччи", "cmd": f"python3 {HOME}/.local/bin/ussm_plot.py", "key": "ussm_plot"},
        {"name": "Таблица Менделеева", "cmd": f"python3 {HOME}/.local/bin/mendeleev.py", "key": "mendeleev"},
        {"name": "Конвертер величин", "cmd": f"python3 {HOME}/.local/bin/converter.py", "key": "converter"},
        {"name": "Калькулятор USSM", "cmd": f"{HOME}/.local/bin/ussm_calc.py", "key": "ussm_calc"},
        {"name": "USSM Paint и Обложки", "cmd": f"{HOME}/.local/bin/ussm_paint.py", "key": "ussm_paint"},
    ]},
    {"title": "Система и Файлы", "icon": f"{ICONS}/dock_sys.png", "items": [
        {"name": "Файлы (Thunar)", "cmd": "thunar", "key": "thunar"},
        {"name": "PCMan Файловый менеджер", "cmd": "pcmanfm", "key": "pcmanfm"},
        {"name": "Настройки XFCE", "cmd": "xfce4-settings-manager", "key": "xfce4-settings"},
        {"name": "Очистка ОЗУ", "cmd": f"{HOME}/.local/bin/ram_clean.sh", "key": "ram_clean"},
        {"name": "Реаниматор борта", "cmd": f"{HOME}/.local/bin/reanimator.py", "key": "reanimator"},
    ]},
]

CSS = b"""
window {
    background-color: transparent;
    border: none;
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
menu {
    background-color: rgba(15, 19, 24, 0.96);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 8px;
    padding: 4px;
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 11px;
}
menuitem { padding: 5px 10px; border-radius: 5px; }
menuitem:hover { background-color: rgba(158, 231, 220, 0.22); }
"""

def load_groups():
    if os.path.exists(CFG_FILE):
        try:
            return json.load(open(CFG_FILE, encoding="utf-8"))
        except Exception:
            pass
    save_groups(DEFAULT_GROUPS)
    return DEFAULT_GROUPS

def save_groups(data):
    os.makedirs(os.path.dirname(CFG_FILE), exist_ok=True)
    json.dump(data, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def get_proc_blob():
    chunks = []
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                chunks.append(open(f"/proc/{p}/cmdline", "rb").read().replace(b"\x00", b" ").decode("utf-8", "ignore").lower())
            except Exception:
                pass
    return "\n".join(chunks)

class DockDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("dock-desklet")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.stick()
        self.connect("realize", lambda w: w.stick())
        self.connect("delete-event", lambda w, e: True)

        scr = self.get_screen()
        vis = scr.get_rgba_visual()
        if vis:
            self.set_visual(vis)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.groups = load_groups()
        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.box.set_margin_top(6)
        self.box.set_margin_bottom(7)
        self.box.set_margin_start(8)
        self.box.set_margin_end(8)

        self.dots = []
        for idx, grp in enumerate(self.groups):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            btn = Gtk.Button()
            btn.get_style_context().add_class("dock-btn")
            btn.set_tooltip_text(grp["title"])
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(grp["icon"], 34, 34, True)
            btn.add(Gtk.Image.new_from_pixbuf(pb))
            btn.connect("clicked", self.on_group_click, idx)

            dot = Gtk.Box()
            dot.set_halign(Gtk.Align.CENTER)
            dot.get_style_context().add_class("dock-dot")
            col.pack_start(btn, False, False, 0)
            col.pack_start(dot, False, False, 0)
            self.box.pack_start(col, False, False, 0)
            self.dots.append((dot, idx))

        self.add(self.box)
        self.connect("size-allocate", self.reposition)
        self.show_all()
        self.update_dots()
        GLib.timeout_add_seconds(3, self.update_dots)

    def reposition(self, *_):
        scr = self.get_screen()
        sw, sh = scr.get_width(), scr.get_height()
        w, h = self.get_size()
        x = min(sw - w - 24, (sw - w) // 2 + 15)
        self.move(max(10, x), max(10, sh - h - 16))

    def update_dots(self):
        blob = get_proc_blob()
        for dot, idx in self.dots:
            keys = [it.get("key", "") for it in self.groups[idx]["items"] if it.get("key")]
            active = any(k.lower() in blob for k in keys)
            sc = dot.get_style_context()
            if active:
                sc.add_class("dock-dot-on")
            else:
                sc.remove_class("dock-dot-on")
        return True

    def on_group_click(self, widget, idx):
        grp = self.groups[idx]
        blob = get_proc_blob()
        menu = Gtk.Menu()
        hdr = Gtk.MenuItem(label=grp["title"])
        hdr.set_sensitive(False)
        menu.append(hdr)
        menu.append(Gtk.SeparatorMenuItem())

        for it in grp["items"]:
            mark = "● " if it.get("key", "").lower() in blob else "  "
            mi = Gtk.MenuItem(label=f"{mark}{it['name']}")
            mi.connect("activate", lambda _, c=it["cmd"]: subprocess.Popen(f"setsid -f {c} >/dev/null 2>&1", shell=True))
            menu.append(mi)

        menu.append(Gtk.SeparatorMenuItem())
        mi_add = Gtk.MenuItem(label="+ Добавить программу...")
        mi_add.connect("activate", lambda _: self.add_item_dialog(idx))
        menu.append(mi_add)

        if grp["items"]:
            del_sub = Gtk.Menu()
            for it_idx, it in enumerate(grp["items"]):
                d_mi = Gtk.MenuItem(label=f"✕ {it['name']}")
                d_mi.connect("activate", lambda _, ii=it_idx: self.remove_item(idx, ii))
                del_sub.append(d_mi)
            mi_del = Gtk.MenuItem(label="Удалить из группы")
            mi_del.set_submenu(del_sub)
            menu.append(mi_del)

        menu.show_all()
        menu.popup_at_widget(widget, Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, None)

    def remove_item(self, grp_idx, it_idx):
        self.groups[grp_idx]["items"].pop(it_idx)
        save_groups(self.groups)
        self.update_dots()

    def add_item_dialog(self, grp_idx):
        dlg = Gtk.Dialog(title=f"Добавить в «{self.groups[grp_idx]['title']}»", parent=self, flags=0)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OK, Gtk.ResponseType.OK)
        dlg.set_default_size(400, 170)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(12)
        box.set_margin_end(12)

        e_name = Gtk.Entry()
        e_name.set_placeholder_text("Название программы")
        e_cmd = Gtk.Entry()
        e_cmd.set_placeholder_text("Команда или путь к скрипту")
        btn_pick = Gtk.Button(label="Выбрать из установленных программ...")

        def pick_app(_):
            adlg = Gtk.AppChooserDialog(parent=dlg, flags=0, content_type="application/octet-stream")
            if adlg.run() == Gtk.ResponseType.OK:
                info = adlg.get_app_info()
                if info:
                    e_name.set_text(info.get_name() or "")
                    e_cmd.set_text((info.get_commandline() or "").split("%")[0].strip())
            adlg.destroy()

        btn_pick.connect("clicked", pick_app)
        box.pack_start(btn_pick, False, False, 0)
        box.pack_start(e_name, False, False, 0)
        box.pack_start(e_cmd, False, False, 0)
        dlg.show_all()

        if dlg.run() == Gtk.ResponseType.OK:
            nm, cm = e_name.get_text().strip(), e_cmd.get_text().strip()
            if nm and cm:
                parts = cm.split()
                key = os.path.basename(parts[0]).replace(".py", "").replace(".sh", "") if parts else nm.lower()
                self.groups[grp_idx]["items"].append({"name": nm, "cmd": cm, "key": key})
                save_groups(self.groups)
                self.update_dots()
        dlg.destroy()

if __name__ == "__main__":
    w = DockDesklet()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
