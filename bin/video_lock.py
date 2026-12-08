#!/usr/bin/env python3
import os, random, signal, subprocess, threading
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib
from datetime import datetime

WALL_DIR = "/home/aaw/Wallpapers"
EXTS = (".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".gif")

CSS = b"""
window.lock-root {
    background-color: rgba(0, 0, 0, 0.01);
}
.lock-box {
    background-color: rgba(15, 19, 24, 0.34);
    border: 1px solid rgba(158, 231, 220, 0.45);
    border-radius: 14px;
    padding: 24px 36px;
}
.lock-time {
    font-family: "MesloLGS NF", sans-serif;
    font-size: 42px;
    font-weight: bold;
    color: #9ee7dc;
}
.lock-sub {
    font-family: "MesloLGS NF", monospace;
    font-size: 13px;
    color: #e6eaee;
}
.lock-entry {
    font-family: "MesloLGS NF", monospace;
    font-size: 15px;
    color: #ffffff;
    background-color: rgba(10, 14, 18, 0.45);
    border: 1px solid rgba(125, 207, 255, 0.65);
    border-radius: 8px;
    padding: 8px 14px;
}
.lock-err {
    font-family: "MesloLGS NF", monospace;
    font-size: 12px;
    color: #ff6b6b;
}
"""

def get_playlist():
    if not os.path.isdir(WALL_DIR):
        return []
    files = [
        os.path.join(WALL_DIR, f)
        for f in os.listdir(WALL_DIR)
        if f.lower().endswith(EXTS) and os.path.isfile(os.path.join(WALL_DIR, f))
    ]
    random.shuffle(files)
    return files

def check_password(pw):
    if not pw:
        return False
    user = os.environ.get("USER") or "aaw"
    try:
        p = subprocess.run(
            ["su", "-c", "true", user],
            input=(pw + "\n").encode("utf-8"),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return p.returncode == 0
    except Exception:
        return False

class VideoLock(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("void-video-lock")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(True)
        self.stick()
        self.get_style_context().add_class("lock-root")

        screen = self.get_screen()
        vis = screen.get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)

        geom = screen.get_monitor_geometry(screen.get_primary_monitor())
        self.set_default_size(geom.width, geom.height)
        self.move(geom.x, geom.y)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.mpv_proc = None
        playlist = get_playlist()
        if playlist:
            cmd = [
                "mpv", "--no-config",
                f"--geometry={geom.width}x{geom.height}+{geom.x}+{geom.y}",
                "--no-border", "--ontop=no",
                "--loop-playlist=inf", "--no-audio",
                "--no-osc", "--no-osd-bar", "--no-input-default-bindings",
                "--keepaspect=no", "--cursor-autohide=always",
            ] + playlist
            self.mpv_proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        overlay = Gtk.Overlay()
        self.add(overlay)

        self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.card.get_style_context().add_class("lock-box")
        self.card.set_halign(Gtk.Align.CENTER)
        self.card.set_valign(Gtk.Align.CENTER)

        self.lbl_time = Gtk.Label()
        self.lbl_time.get_style_context().add_class("lock-time")
        self.card.pack_start(self.lbl_time, False, False, 0)

        lbl_sub = Gtk.Label(label="🔒 БОРТ ЗАБЛОКИРОВАН — введите пароль")
        lbl_sub.get_style_context().add_class("lock-sub")
        self.card.pack_start(lbl_sub, False, False, 0)

        self.entry = Gtk.Entry()
        self.entry.set_visibility(False)
        self.entry.set_invisible_char("●")
        self.entry.set_width_chars(22)
        self.entry.set_alignment(0.5)
        self.entry.get_style_context().add_class("lock-entry")
        self.entry.connect("activate", self.on_submit)
        self.card.pack_start(self.entry, False, False, 4)

        self.lbl_err = Gtk.Label(label="")
        self.lbl_err.get_style_context().add_class("lock-err")
        self.card.pack_start(self.lbl_err, False, False, 0)

        overlay.add_overlay(self.card)

        self.hide_timer = None
        self.checking = False

        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("key-press-event", self.on_activity)
        self.connect("motion-notify-event", self.on_activity)
        self.connect("button-press-event", self.on_activity)
        self.connect("delete-event", lambda w, e: True)

        self.show_all()

        self.update_clock()
        GLib.timeout_add_seconds(1, self.update_clock)
        GLib.timeout_add(250, self.grab_input)
        self.hide_timer = GLib.timeout_add_seconds(8, self.hide_card)

    def grab_input(self):
        win = self.get_window()
        if not win:
            return True
        self.present()
        seat = Gdk.Display.get_default().get_default_seat()
        st = seat.grab(win, Gdk.SeatCapabilities.ALL, True, None, None, None)
        if st != Gdk.GrabStatus.SUCCESS:
            return True
        if not self.entry.has_focus():
            self.entry.grab_focus()
        return False

    def update_clock(self):
        self.lbl_time.set_text(datetime.now().strftime("%H:%M:%S"))
        return True

    def on_activity(self, widget, event):
        if not self.card.get_visible():
            self.card.show_all()
            self.entry.grab_focus()
        elif not self.entry.has_focus():
            self.entry.grab_focus()
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
        self.hide_timer = GLib.timeout_add_seconds(10, self.hide_card)
        return False

    def hide_card(self):
        if not self.checking and not self.entry.get_text():
            self.card.hide()
        self.hide_timer = None
        return False

    def on_submit(self, widget):
        if self.checking:
            return
        pw = self.entry.get_text()
        self.checking = True
        self.entry.set_sensitive(False)
        self.lbl_err.set_text("Проверка...")

        def worker():
            ok = check_password(pw)
            GLib.idle_add(self.finish_check, ok)

        threading.Thread(target=worker, daemon=True).start()

    def finish_check(self, ok):
        self.checking = False
        if ok:
            self.cleanup_and_exit()
        else:
            self.lbl_err.set_text("Неверный пароль")
            self.entry.set_text("")
            self.entry.set_sensitive(True)
            self.entry.grab_focus()

    def cleanup_and_exit(self):
        seat = Gdk.Display.get_default().get_default_seat()
        seat.ungrab()
        if self.mpv_proc:
            self.mpv_proc.terminate()
            try:
                self.mpv_proc.wait(timeout=1)
            except Exception:
                self.mpv_proc.kill()
        Gtk.main_quit()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    win = VideoLock()
    Gtk.main()
