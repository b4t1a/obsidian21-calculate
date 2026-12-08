#!/usr/bin/env python3
import os, glob, subprocess, threading
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

def detect_wifi_iface():
    devs = sorted([os.path.basename(os.path.dirname(p)) for p in glob.glob("/sys/class/net/*/wireless")])
    ext = [d for d in devs if d != "wlp2s0"]
    return ext[0] if ext else (devs[0] if devs else "wlp2s0")

IFACE = detect_wifi_iface()
CSS = b"""
window.wifi-win { background-color: #212121; border: 1px solid #444444; border-radius: 12px; }
.wf-title { font-family: 'MesloLGS NF', sans-serif; font-size: 12pt; font-weight: bold; color: #9ee7dc; }
.wf-status { font-family: 'MesloLGS NF', monospace; font-size: 9pt; color: #a9b1d6; }
.wf-ip { font-family: 'MesloLGS NF', monospace; font-size: 8.5pt; color: #50fa7b; }
treeview { background-color: #181818; color: #e6eaee; font-family: 'MesloLGS NF', monospace; font-size: 10pt; }
treeview:selected { background-color: rgba(158, 231, 220, 0.25); color: #ffffff; }
button.wf-btn { background: #2b2b2b; color: #9ee7dc; border: 1px solid rgba(158, 231, 220, 0.4); border-radius: 8px; padding: 5px 10px; font-family: 'MesloLGS NF', monospace; font-size: 9pt; }
button.wf-btn:hover { background: #383838; border-color: #9ee7dc; color: #ffffff; }
button.radio-on { border-color: #50fa7b; color: #50fa7b; }
button.radio-off { border-color: #ff5555; color: #ff5555; }
button.btn-del:hover { border-color: #ff5555; color: #ff5555; }
"""

def split_nm(line):
    res, buf, esc = [], "", False
    for ch in line:
        if esc: buf += ch; esc = False
        elif ch == "\\": esc = True
        elif ch == ":": res.append(buf); buf = ""
        else: buf += ch
    res.append(buf)
    return res

class WifiDialog(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("USSM Wi-Fi")
        self.set_default_size(490, 360)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("wifi-win")
        scr = self.get_screen()
        vis = scr.get_rgba_visual()
        if vis: self.set_visual(vis)
        self.set_app_paintable(True)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vbox.set_margin_top(12); vbox.set_margin_bottom(12); vbox.set_margin_start(14); vbox.set_margin_end(14)
        self.add(vbox)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hdr = Gtk.Label(label=f"📡 Сети Wi-Fi ({IFACE})")
        hdr.get_style_context().add_class("wf-title"); hdr.set_halign(Gtk.Align.START)
        top.pack_start(hdr, True, True, 0)

        self.btn_radio = Gtk.Button(label="📡 Модуль")
        self.btn_radio.get_style_context().add_class("wf-btn")
        self.btn_radio.connect("clicked", self.on_toggle_radio)
        top.pack_end(self.btn_radio, False, False, 0)
        vbox.pack_start(top, False, False, 0)

        self.store = Gtk.ListStore(str, str, str, str)
        self.tv = Gtk.TreeView(model=self.store)
        for i, title in enumerate(("Статус", "Сеть (SSID)", "Сигнал", "Защита")):
            col = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            col.set_expand(i == 1); self.tv.append_column(col)
        self.tv.connect("row-activated", lambda *_: self.on_connect(None))
        sw = Gtk.ScrolledWindow(); sw.add(self.tv)
        vbox.pack_start(sw, True, True, 0)

        self.lbl_st = Gtk.Label(label="Сканирование..."); self.lbl_st.get_style_context().add_class("wf-status"); self.lbl_st.set_halign(Gtk.Align.START)
        self.lbl_ip = Gtk.Label(label="IP: не назначен"); self.lbl_ip.get_style_context().add_class("wf-ip"); self.lbl_ip.set_halign(Gtk.Align.START)
        vbox.pack_start(self.lbl_st, False, False, 0)
        vbox.pack_start(self.lbl_ip, False, False, 0)

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); vbox.pack_start(hbox, False, False, 0)
        for lbl, cls, fn in (("🔄 Эфир", "", self.on_scan), ("🔗 Коннект", "", self.on_connect), ("✖ Разрыв", "", self.on_disconnect), ("🗑 Забыть", "btn-del", self.on_forget)):
            b = Gtk.Button(label=lbl); b.get_style_context().add_class("wf-btn")
            if cls: b.get_style_context().add_class(cls)
            b.connect("clicked", fn); hbox.pack_start(b, False, False, 0)

        bc = Gtk.Button(label="✕"); bc.get_style_context().add_class("wf-btn"); bc.connect("clicked", lambda _: Gtk.main_quit()); hbox.pack_end(bc, False, False, 0)
        self.connect("key-press-event", lambda w, e: Gtk.main_quit() if e.keyval == Gdk.KEY_Escape else False)
        self.connect("destroy", lambda _: Gtk.main_quit())
        self.show_all()
        self.refresh_radio_and_ip()
        self.on_scan(None, rescan=False)

    def is_radio_on(self):
        try:
            return subprocess.check_output(["nmcli", "radio", "wifi"], stderr=subprocess.DEVNULL).decode().strip() == "enabled"
        except Exception:
            return False

    def refresh_radio_and_ip(self):
        on = self.is_radio_on()
        ctx = self.btn_radio.get_style_context()
        ctx.remove_class("radio-on"); ctx.remove_class("radio-off")
        if on:
            self.btn_radio.set_label("🟢 Модуль ВКЛ"); ctx.add_class("radio-on")
        else:
            self.btn_radio.set_label("🔴 Модуль ВЫКЛ"); ctx.add_class("radio-off")
        try:
            out = subprocess.check_output(["nmcli", "-t", "-f", "IP4.ADDRESS,IP4.GATEWAY,IP4.DNS", "dev", "show", IFACE], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
            ip, gw, dns = "—", "—", "—"
            for ln in out.splitlines():
                if ln.startswith("IP4.ADDRESS"): ip = ln.split(":", 1)[1].strip()
                elif ln.startswith("IP4.GATEWAY"): gw = ln.split(":", 1)[1].strip()
                elif ln.startswith("IP4.DNS[1]"): dns = ln.split(":", 1)[1].strip()
            self.lbl_ip.set_text(f"🌐 IP: {ip}  •  Шлюз: {gw}  •  DNS: {dns}")
        except Exception:
            self.lbl_ip.set_text("🌐 IP: не назначен")

    def on_toggle_radio(self, _):
        target = "off" if self.is_radio_on() else "on"
        self.lbl_st.set_text(f"Переключение радиомодуля ({target.upper()})...")
        def worker():
            subprocess.run(["nmcli", "radio", "wifi", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            GLib.timeout_add(1200, lambda: (self.refresh_radio_and_ip(), self.on_scan(None, rescan=(target=="on")), False)[-1])
        threading.Thread(target=worker, daemon=True).start()

    def on_scan(self, _, rescan=True):
        if not self.is_radio_on():
            self.store.clear(); self.lbl_st.set_text("Радиомодуль Wi-Fi отключён"); self.refresh_radio_and_ip(); return
        self.lbl_st.set_text("Сканирование эфира...")
        def worker():
            try:
                cmd = ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "ifname", IFACE]
                if rescan: cmd += ["--rescan", "yes"]
                out = subprocess.check_output(cmd, stderr=subprocess.PIPE, timeout=8).decode("utf-8", errors="ignore")
                GLib.idle_add(self.load_results, out)
            except Exception as e:
                GLib.idle_add(self.lbl_st.set_text, f"Ошибка nmcli: {e}")
        threading.Thread(target=worker, daemon=True).start()

    def load_results(self, out):
        seen, cur = {}, ""
        for ln in out.splitlines():
            p = split_nm(ln)
            if len(p) < 4: continue
            in_use, ssid, sig, sec = (p[0].strip() == "*"), p[1].strip(), p[2].strip(), p[3].strip()
            if not ssid: continue
            if in_use: cur = ssid
            try: pct = int(sig)
            except Exception: pct = 0
            sec_lbl = "Открытая" if (not sec or sec == "--") else sec
            if ssid not in seen or pct > seen[ssid][0] or in_use: seen[ssid] = (pct, sec_lbl, in_use)
        self.store.clear()
        for ssid, (pct, sec_lbl, in_use) in sorted(seen.items(), key=lambda x: (-x[1][2], -x[1][0])):
            self.store.append(["● Активна" if in_use else "", ssid, f"{pct}%", sec_lbl])
        self.lbl_st.set_text(f"Найдено: {len(seen)}" + (f" • Активна: {cur}" if cur else ""))
        self.refresh_radio_and_ip()

    def on_connect(self, _):
        model, it = self.tv.get_selection().get_selected()
        if not it: return
        ssid, sec = model.get_value(it, 1), model.get_value(it, 3)
        known = False
        try:
            conns = subprocess.check_output(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
            for ln in conns.splitlines():
                p = split_nm(ln)
                if len(p) >= 2 and p[0] == ssid and "wireless" in p[1]: known = True; break
        except Exception: pass
        psk = None
        if not known and sec != "Открытая":
            dlg = Gtk.Dialog(title=f"Пароль: {ssid}", parent=self, flags=0)
            dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
            ent = Gtk.Entry(); ent.set_visibility(False); ent.set_activates_default(True); dlg.set_default_response(Gtk.ResponseType.OK)
            box = dlg.get_content_area(); box.add(Gtk.Label(label=f"Пароль для «{ssid}»:")); box.add(ent); dlg.show_all()
            resp = dlg.run(); psk = ent.get_text(); dlg.destroy()
            if resp != Gtk.ResponseType.OK or not psk: return
        self.lbl_st.set_text(f"Подключение к {ssid}...")
        def worker():
            if known: res = subprocess.run(["nmcli", "con", "up", "id", ssid], capture_output=True, text=True)
            else:
                cmd = ["nmcli", "dev", "wifi", "connect", ssid, "ifname", IFACE]
                if psk: cmd += ["password", psk]
                res = subprocess.run(cmd, capture_output=True, text=True)
                if res.returncode != 0: subprocess.run(["nmcli", "con", "delete", "id", ssid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            GLib.idle_add(self.lbl_st.set_text, f"Подключено к {ssid}" if res.returncode == 0 else "Сбой подключения")
            GLib.timeout_add(1500, lambda: (self.on_scan(None, rescan=False), False)[-1])
        threading.Thread(target=worker, daemon=True).start()

    def on_disconnect(self, _):
        subprocess.run(["nmcli", "dev", "disconnect", IFACE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.lbl_st.set_text("Wi-Fi отключён")
        GLib.timeout_add(1000, lambda: (self.on_scan(None, rescan=False), False)[-1])

    def on_forget(self, _):
        model, it = self.tv.get_selection().get_selected()
        if not it: return
        ssid = model.get_value(it, 1)
        subprocess.run(["nmcli", "con", "delete", "id", ssid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.lbl_st.set_text(f"Профиль «{ssid}» удалён")
        GLib.timeout_add(800, lambda: (self.on_scan(None, rescan=False), False)[-1])

if __name__ == "__main__":
    WifiDialog(); Gtk.main()
