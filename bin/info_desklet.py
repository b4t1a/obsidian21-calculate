#!/usr/bin/env python3
import re, html, time, signal, subprocess, threading
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

POS_X, POS_Y = 55, 45

ITEMS = [
    (["/home/aaw/.local/bin/zagrad.sh"], 5),
    (["/home/aaw/.local/bin/yota.sh"], 5),
    (["/home/aaw/.local/bin/cbr.sh"], 1800),
    (["/home/aaw/.local/bin/tides.sh"], 900),
    (["/home/aaw/.local/bin/quakes.sh"], 600),
    (["/home/aaw/.local/bin/space.sh"], 600),
    (["/home/aaw/.local/bin/volcano.sh"], 1800),
    (["/home/aaw/.local/bin/launches.sh"], 900),
    (["python3", "/home/aaw/.local/bin/gentoo-updater.py"], 3600),
]

CSS = b"""
eventbox { background-color: transparent; }
window {
    background-color: rgba(15, 19, 24, 0.48);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 8px;
}
.info-row {
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 11.5px;
    color: #e6eaee;
    padding: 2px 4px;
    border-radius: 4px;
}
.info-row:hover {
    background-color: rgba(255, 255, 255, 0.08);
}
tooltip {
    background-color: rgba(15, 19, 24, 0.96);
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 6px;
    color: #e6eaee;
    font-family: "MesloLGS NF", "Meslo LG S", monospace;
    font-size: 11.5px;
}
"""

def parse_genmon(cmd):
    try:
        out = subprocess.check_output(cmd, timeout=60).decode("utf-8", errors="replace")
    except Exception as e:
        return "⚠ ошибка датчика", html.escape(str(e)), None
    m_txt = re.search(r"<txt>(.*?)</txt>", out, re.S)
    m_tool = re.search(r"<tool>(.*?)</tool>", out, re.S)
    m_clk = re.search(r"<txtclick>(.*?)</txtclick>", out, re.S)
    raw_txt = " ".join(m_txt.group(1).split()) if m_txt else "—"
    if "<span" not in raw_txt:
        raw_txt = html.escape(html.unescape(raw_txt))
    tool = m_tool.group(1).strip() if m_tool else raw_txt
    if "<span" not in tool:
        tool = html.escape(tool)
    return raw_txt, tool, (m_clk.group(1).strip() if m_clk else None)

class InfoDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("info-desklet")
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

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        vbox.set_margin_top(8)
        vbox.set_margin_bottom(8)
        vbox.set_margin_start(10)
        vbox.set_margin_end(10)
        self.add(vbox)

        hdr_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        hdr = Gtk.Label()
        hdr.set_xalign(0.0)
        hdr.set_markup("<span foreground='#ffffff' weight='bold'>📡 БОРТОВОЙ МОНИТОР</span>")
        hdr_box.pack_start(hdr, True, True, 0)

        self.cam_img = Gtk.Image()
        cam_eb = Gtk.EventBox()
        cam_eb.set_visible_window(True)
        cam_eb.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        cam_eb.add(self.cam_img)
        cam_eb.connect("button-press-event", lambda w, e: (e.button == 1 and subprocess.Popen(["/home/aaw/.local/bin/cam_guard.sh", "--toggle"]) and GLib.timeout_add(400, self.update_guards)))
        hdr_box.pack_end(cam_eb, False, False, 0)

        self.mic_img = Gtk.Image()
        mic_eb = Gtk.EventBox()
        mic_eb.set_visible_window(True)
        mic_eb.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        mic_eb.add(self.mic_img)
        mic_eb.connect("button-press-event", lambda w, e: (e.button == 1 and subprocess.Popen(["/home/aaw/.local/bin/mic_guard.sh", "--toggle"]) and GLib.timeout_add(400, self.update_guards)))
        hdr_box.pack_end(mic_eb, False, False, 0)
        self.cam_eb, self.mic_eb = cam_eb, mic_eb

        vbox.pack_start(hdr_box, False, False, 2)

        self.labels = []
        self.click_cmds = [None] * len(ITEMS)
        self.last_run = [0.0] * len(ITEMS)
        for idx, _ in enumerate(ITEMS):
            eb = Gtk.EventBox()
            eb.set_visible_window(True)
            eb.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
            lbl = Gtk.Label()
            lbl.set_xalign(0.0)
            lbl.get_style_context().add_class("info-row")
            lbl.set_text("загрузка…")
            eb.add(lbl)
            eb.connect("button-press-event", self.on_row_click, idx)
            vbox.pack_start(eb, False, False, 0)
            self.labels.append(lbl)

        self.connect("button-press-event", self.on_click)
        self.move(POS_X, POS_Y)
        self.show_all()

        self.update_guards()
        GLib.timeout_add_seconds(2, self.update_guards)
        signal.signal(signal.SIGUSR1, lambda *_: GLib.idle_add(self.refresh_updates))
        self.tick()
        GLib.timeout_add_seconds(5, self.tick)

    def on_row_click(self, widget, event, idx):
        if event.button == 1 and not (event.state & Gdk.ModifierType.MOD1_MASK):
            cmd = self.click_cmds[idx]
            if cmd:
                subprocess.Popen(cmd, shell=True)
                return True
        return False

    def on_click(self, widget, event):
        if event.button == 1:
            if event.state & Gdk.ModifierType.MOD1_MASK:
                self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            else:
                self.last_run = [0.0] * len(ITEMS)
                self.tick()

    def update_guards(self):
        for script, img_w, eb in [
            ("/home/aaw/.local/bin/cam_guard.sh", self.cam_img, self.cam_eb),
            ("/home/aaw/.local/bin/mic_guard.sh", self.mic_img, self.mic_eb),
        ]:
            try:
                out = subprocess.check_output([script], timeout=3).decode("utf-8", errors="replace")
                m_i = re.search(r"<img>(.*?)</img>", out, re.S)
                m_t = re.search(r"<tool>(.*?)</tool>", out, re.S)
                if m_i:
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(m_i.group(1).strip(), 18, 18, True)
                    img_w.set_from_pixbuf(pb)
                if m_t:
                    eb.set_tooltip_text(m_t.group(1).strip())
            except Exception:
                pass
        return False

    def refresh_updates(self):
        self.last_run[-1] = 0.0
        self.tick()
        return False

    def tick(self):
        now = time.time()
        for idx, (cmd, interval) in enumerate(ITEMS):
            if now - self.last_run[idx] >= interval:
                self.last_run[idx] = now
                threading.Thread(target=self._update_one, args=(idx, cmd), daemon=True).start()
        return True

    def _update_one(self, idx, cmd):
        txt, tool, clk = parse_genmon(cmd)
        def apply():
            self.labels[idx].set_markup(txt)
            self.labels[idx].set_tooltip_markup(tool)
            self.click_cmds[idx] = clk
        GLib.idle_add(apply)

if __name__ == "__main__":
    win = InfoDesklet()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
