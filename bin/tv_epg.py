#!/usr/bin/env python3
import gzip, os, re, subprocess, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from itertools import islice
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf

MSK = timezone(timedelta(hours=3))
CFG_M3U = os.path.expanduser("~/.config/tv_epg/channels.m3u")
LOGOS_DIR = "/home/aaw/Новая папка333/super_tv_final/my_logos"
EPG_CACHE = os.path.expanduser("~/.cache/tv_epg/epg.xml.gz")
EPG_URL = "https://" + "iptvx.one/epg/epg_lite.xml.gz"

CSS = b"""
window { background-color: #1e2127; border: 2px solid #478061; border-radius: 12px; }
label.hdr { color: #50fa7b; font-weight: bold; font-size: 11pt; }
label.ch_name { color: #8be9fd; font-weight: bold; font-size: 10pt; }
label.now_prog { color: #f8f8f2; font-size: 9.5pt; }
label.next_prog { color: #8b9bb4; font-size: 8.8pt; }
entry.search_box { background-color: #282a36; color: #f8f8f2; border: 1px solid #478061; border-radius: 7px; padding: 4px 8px; }
progressbar trough { background-color: #282a36; border-radius: 4px; min-height: 6px; }
progressbar progress { background-color: #50fa7b; border-radius: 4px; min-height: 6px; }
button.play_btn { background: rgba(41,83,64,0.85); color: #50fa7b; border: 1px solid #478061; border-radius: 7px; padding: 4px 12px; font-weight: bold; }
button.play_btn:hover { background: #478061; color: #fff; border-color: #50fa7b; }
button.close_btn { background: rgba(68,71,90,0.7); color: #f8f8f2; border: 1px solid #6272a4; border-radius: 6px; padding: 2px 9px; font-weight: bold; }
button.close_btn:hover { background: #ff5555; color: #fff; }
"""

def norm_name(name):
    s = name.lower()
    s = re.sub(r"\b(full\s*hd|fhd|uhd|4k|hd|sd|orig|tv|тв)\b", " ", s)
    s = re.sub(r"\(\+\d+\)|\+\d+", " ", s)
    return "".join(ch for ch in s if ch.isalnum())

def build_logo_index():
    idx = {}
    if not os.path.isdir(LOGOS_DIR):
        return idx
    for fn in os.listdir(LOGOS_DIR):
        base = next(iter(os.path.splitext(fn)), "")
        k = norm_name(base)
        if k and k not in idx:
            idx[k] = os.path.join(LOGOS_DIR, fn)
    return idx

def parse_m3u(path):
    channels = []
    cur_name = ""
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if s.startswith("#EXTINF:") and "," in s:
                    cur_name = s.split(",", 1).pop().strip()
                elif s and not s.startswith("#"):
                    channels.append((cur_name or "Канал", s))
                    cur_name = ""
    except Exception:
        pass
    return channels

def parse_xmltv_dt(ts_str):
    parts = ts_str.split()
    digits = next(iter(parts), "")
    if len(digits) < 14:
        return None
    d_str = "".join(islice(digits, 0, 14))
    dt = datetime.strptime(d_str, "%Y%m%d%H%M%S")
    tz_part = next(islice(parts, 1, 2), "+0300")
    sign = -1 if tz_part.startswith("-") else 1
    hh_s = "".join(islice(tz_part, 1, 3))
    mm_s = "".join(islice(tz_part, 3, 5))
    hh = int(hh_s) if hh_s.isdigit() else 3
    mm = int(mm_s) if mm_s.isdigit() else 0
    return dt.replace(tzinfo=timezone(timedelta(hours=sign * hh, minutes=sign * mm))).astimezone(MSK)

def load_epg(channels):
    need = True
    if os.path.exists(EPG_CACHE):
        if datetime.now().timestamp() - os.path.getmtime(EPG_CACHE) < 43200 and os.path.getsize(EPG_CACHE) > 50000:
            need = False
    if need:
        try:
            req = urllib.request.Request(EPG_URL, headers={"User-Agent": "void-tv-epg/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r, open(EPG_CACHE + ".tmp", "wb") as f:
                f.write(r.read())
            os.replace(EPG_CACHE + ".tmp", EPG_CACHE)
        except Exception:
            pass

    wanted = {norm_name(n): n for n, _ in channels}
    id_map, sched = {}, {k: [] for k in wanted}
    now = datetime.now(MSK)
    if not os.path.exists(EPG_CACHE):
        return sched
    try:
        with gzip.open(EPG_CACHE, "rb") as gz:
            for _ev, el in ET.iterparse(gz, events=("end",)):
                if el.tag == "channel":
                    cid = el.attrib.get("id", "")
                    for dn in el.findall("display-name"):
                        if dn.text:
                            nn = norm_name(dn.text)
                            if nn in wanted:
                                id_map[cid] = nn
                    el.clear()
                elif el.tag == "programme":
                    nn = id_map.get(el.attrib.get("channel", ""))
                    if nn:
                        st = parse_xmltv_dt(el.attrib.get("start", ""))
                        sp = parse_xmltv_dt(el.attrib.get("stop", ""))
                        t_el = el.find("title")
                        title = t_el.text.strip() if (t_el is not None and t_el.text) else "Передача"
                        if st and sp and sp >= now - timedelta(minutes=15) and st <= now + timedelta(hours=12):
                            sched[nn].append((st, sp, title))
                    el.clear()
    except Exception:
        pass
    for k in sched:
        sched[k].sort(key=lambda x: x)
    return sched

class TvEpgWindow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Телегид EPG • Void XFCE")
        self.set_decorated(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_default_size(840, 520)
        self.set_keep_above(True)

        pr = Gtk.CssProvider()
        pr.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.connect("key-press-event", lambda _w, e: Gtk.main_quit() if e.keyval == Gdk.KEY_Escape else None)

        self.channels = parse_m3u(CFG_M3U)
        self.epg = load_epg(self.channels)
        self.logos = build_logo_index()
        self.filtered = list(enumerate(self.channels))
        self.current_ch = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_left(12)
        root.set_margin_right(12)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.pack_start(top, False, False, 0)

        self.lbl_h = Gtk.Label(label=f"📺 ТЕЛЕПРОГРАММА EPG  •  Каналов: {len(self.channels)}")
        self.lbl_h.get_style_context().add_class("hdr")
        top.pack_start(self.lbl_h, False, False, 0)

        self.search = Gtk.Entry()
        self.search.set_placeholder_text("Поиск канала или передачи...")
        self.search.get_style_context().add_class("search_box")
        self.search.set_size_request(240, -1)
        self.search.connect("changed", self.on_search_changed)
        top.pack_start(self.search, True, True, 8)

        btn_x = Gtk.Button(label="✕")
        btn_x.get_style_context().add_class("close_btn")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        top.pack_end(btn_x, False, False, 0)

        paned = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        root.pack_start(paned, True, True, 0)

        sw_left = Gtk.ScrolledWindow()
        sw_left.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw_left.set_size_request(350, -1)
        paned.pack_start(sw_left, False, False, 0)

        self.ch_list = Gtk.ListBox()
        self.ch_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.ch_list.set_activate_on_single_click(False)
        self.ch_list.connect("row-selected", self.on_channel_selected)
        self.ch_list.connect("row-activated", self.on_watch_clicked)
        sw_left.add(self.ch_list)

        right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        paned.pack_start(right_box, True, True, 0)

        r_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        right_box.pack_start(r_head, False, False, 0)

        self.lbl_sel_ch = Gtk.Label(label="Выберите канал")
        self.lbl_sel_ch.get_style_context().add_class("ch_name")
        self.lbl_sel_ch.set_xalign(0.0)
        r_head.pack_start(self.lbl_sel_ch, True, True, 0)

        self.btn_watch = Gtk.Button(label="▶ Смотреть в mpv")
        self.btn_watch.get_style_context().add_class("play_btn")
        self.btn_watch.connect("clicked", self.on_watch_clicked)
        r_head.pack_end(self.btn_watch, False, False, 0)

        sw_right = Gtk.ScrolledWindow()
        sw_right.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        right_box.pack_start(sw_right, True, True, 0)

        self.prog_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sw_right.add(self.prog_box)

        self.populate_channels("")
        self.show_all()

    def get_now_next(self, ch_name):
        now = datetime.now(MSK)
        items = self.epg.get(norm_name(ch_name), [])
        cur, nxt = None, None
        for idx, (st, sp, title) in enumerate(items):
            if st <= now < sp:
                cur = (st, sp, title)
                nxt = next(islice(items, idx + 1, idx + 2), None)
                break
            elif st > now and cur is None:
                nxt = (st, sp, title)
                break
        return cur, nxt, items

    def on_search_changed(self, entry):
        self.populate_channels(entry.get_text().strip().lower())

    def populate_channels(self, query):
        for child in self.ch_list.get_children():
            self.ch_list.remove(child)

        self.filtered = []
        now = datetime.now(MSK)

        for orig_idx, (name, url) in enumerate(self.channels):
            cur, _nxt, _items = self.get_now_next(name)
            cur_title = cur.lower() if False else (next(islice(cur, 2, 3), "").lower() if cur else "")
            if query and (query not in name.lower()) and (query not in cur_title):
                continue

            self.filtered.append((orig_idx, name, url))
            row = Gtk.ListBoxRow()
            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            hbox.set_margin_top(4)
            hbox.set_margin_bottom(4)
            hbox.set_margin_left(6)
            hbox.set_margin_right(6)

            logo_p = self.logos.get(norm_name(name))
            if logo_p:
                try:
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(logo_p, 28, 28, True)
                    hbox.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
                except Exception:
                    pass

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            hbox.pack_start(vbox, True, True, 0)

            lbl_n = Gtk.Label(label=f"{orig_idx + 1}. {name}")
            lbl_n.get_style_context().add_class("ch_name")
            lbl_n.set_xalign(0.0)
            vbox.pack_start(lbl_n, False, False, 0)

            pbar = Gtk.ProgressBar()
            if cur:
                st, sp, title = cur
                tot = max(1.0, (sp - st).total_seconds())
                frac = min(1.0, max(0.0, (now - st).total_seconds() / tot))
                left_m = max(0, int((sp - now).total_seconds() // 60))
                lbl_p = Gtk.Label(label=f"{st.strftime('%H:%M')} {title} (-{left_m} мин)")
                pbar.set_fraction(frac)
            else:
                lbl_p = Gtk.Label(label="Нет данных EPG")
                pbar.set_fraction(0.0)

            lbl_p.get_style_context().add_class("now_prog")
            lbl_p.set_xalign(0.0)
            lbl_p.set_ellipsize(3)
            lbl_p.set_max_width_chars(32)
            vbox.pack_start(lbl_p, False, False, 0)
            vbox.pack_start(pbar, False, False, 0)

            row.add(hbox)
            self.ch_list.add(row)

        self.lbl_h.set_text(f"📺 ТЕЛЕПРОГРАММА EPG  •  Показано: {len(self.filtered)} из {len(self.channels)}")
        self.ch_list.show_all()

        first_row = self.ch_list.get_row_at_index(0)
        if first_row:
            self.ch_list.select_row(first_row)

    def on_channel_selected(self, _lb, row):
        if row is None:
            return
        r_idx = row.get_index()
        if r_idx < 0 or r_idx >= len(self.filtered):
            return
        orig_idx, ch_name, ch_url = next(islice(self.filtered, r_idx, r_idx + 1))
        self.current_ch = (ch_name, ch_url)
        self.lbl_sel_ch.set_text(f"📺 {orig_idx + 1}. {ch_name}")
        self.btn_watch.set_sensitive(bool(ch_url))

        for child in self.prog_box.get_children():
            self.prog_box.remove(child)

        now = datetime.now(MSK)
        _cur, _nxt, items = self.get_now_next(ch_name)
        if not items:
            lbl_empty = Gtk.Label(label="Программа передач для этого канала не найдена в EPG.")
            lbl_empty.get_style_context().add_class("next_prog")
            lbl_empty.set_xalign(0.0)
            self.prog_box.pack_start(lbl_empty, False, False, 0)
        else:
            for st, sp, title in items:
                p_row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                is_now = (st <= now < sp)
                t_str = f"{st.strftime('%H:%M')} – {sp.strftime('%H:%M')}"
                lbl = Gtk.Label(label=f"{'▶ СЕЙЧАС  ' if is_now else ''}{t_str}   {title}")
                lbl.get_style_context().add_class("now_prog" if is_now else "next_prog")
                lbl.set_xalign(0.0)
                lbl.set_line_wrap(True)
                p_row.pack_start(lbl, False, False, 0)

                if is_now:
                    pb = Gtk.ProgressBar()
                    tot = max(1.0, (sp - st).total_seconds())
                    pb.set_fraction(min(1.0, max(0.0, (now - st).total_seconds() / tot)))
                    p_row.pack_start(pb, False, False, 2)

                self.prog_box.pack_start(p_row, False, False, 2)
        self.prog_box.show_all()

    def on_watch_clicked(self, *_args):
        if not self.current_ch:
            return
        ch_name, ch_url = self.current_ch
        if ch_url:
            subprocess.Popen(["mpv", f"--force-media-title={ch_name}", ch_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            Gtk.main_quit()

win = TvEpgWindow()
win.connect("destroy", Gtk.main_quit)
Gtk.main()
