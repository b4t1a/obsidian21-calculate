#!/usr/bin/env python3
import os, signal, subprocess
my_pid = os.getpid()
for line in subprocess.getoutput("pgrep -f emerge_desklet.py").splitlines():
    if line.strip().isdigit() and int(line.strip()) != my_pid:
        try:
            os.kill(int(line.strip()), signal.SIGKILL)
        except Exception:
            pass
import os, re, time, threading, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

class PortageDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(title="Obsidian21 :: Portage")
        self.set_default_size(530, 265)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_app_paintable(True)
        self.move(1360, 40)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self.on_drag)

        css = b"""
        window { background-color: #14191f; border: 1px solid #2b4c3f; border-radius: 12px; }
        label#header { color: #64d2ff; font-family: 'MesloLGS NF', monospace; font-weight: bold; font-size: 12px; }
        label#badge { background-color: #1c3329; color: #56d364; border: 1px solid #2e5745; border-radius: 5px; padding: 2px 7px; font-family: monospace; font-size: 10px; font-weight: bold; }
        label#pkg { color: #f0f6fc; font-family: 'MesloLGS NF', monospace; font-size: 13px; font-weight: bold; }
        label#stage { color: #9cd1b9; font-family: monospace; font-size: 11px; }
        label#meta { color: #8b949e; font-family: monospace; font-size: 11px; }
        entry#pkginput { background-color: #0d1117; color: #f0f6fc; border: 1px solid #30363d; border-radius: 6px; padding: 4px 8px; font-family: 'MesloLGS NF', monospace; font-size: 12px; }
        entry#pkginput:focus { border-color: #58a6ff; }
        button#actbtn { background-color: #1c3329; color: #56d364; border: 1px solid #2e5745; border-radius: 6px; padding: 4px 9px; font-weight: bold; font-size: 11px; }
        button#actbtn:hover { background-color: #284a3b; color: #ffffff; }
        button#delbtn { background-color: #2d1619; color: #ff7b72; border: 1px solid #5c262c; border-radius: 6px; padding: 4px 9px; font-weight: bold; font-size: 11px; }
        button#delbtn:hover { background-color: #472025; color: #ffffff; }
        button#syncbtn { background-color: #2b2111; color: #e3b341; border: 1px solid #5c451e; border-radius: 6px; padding: 4px 9px; font-weight: bold; font-size: 11px; }
        button#syncbtn:hover { background-color: #423218; color: #ffffff; }
        button#srchbtn { background-color: #16222f; color: #58a6ff; border: 1px solid #26405c; border-radius: 6px; padding: 4px 8px; font-weight: bold; font-size: 11px; }
        button#srchbtn:hover { background-color: #1f3347; }
        textview#logview, textview#logview text { background-color: #0d1117; color: #7ee787; font-family: 'MesloLGS NF', monospace; font-size: 10px; }
        scrolledwindow#logbox { border: 1px solid #21262d; border-radius: 6px; }
        progressbar trough { min-height: 6px; border-radius: 3px; background-color: #0d1117; border: 1px solid #21262d; }
        progressbar progress { min-height: 6px; border-radius: 3px; background-image: linear-gradient(to right, #238636, #3fb950, #58a6ff); }
        button.flatbtn { background: transparent; color: #8b949e; border: none; padding: 0 5px; font-weight: bold; }
        button.flatbtn:hover { color: #f0f6fc; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        root.set_margin_top(12); root.set_margin_bottom(12); root.set_margin_start(15); root.set_margin_end(15)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_header = Gtk.Label(label="◈ PORTAGE INSTALLER"); self.lbl_header.set_name("header")
        top.pack_start(self.lbl_header, False, False, 0)
        self.lbl_badge = Gtk.Label(label="READY"); self.lbl_badge.set_name("badge")
        top.pack_start(self.lbl_badge, False, False, 0)

        btn_close = Gtk.Button(label="✕"); btn_close.get_style_context().add_class("flatbtn")
        btn_close.connect("clicked", Gtk.main_quit)
        top.pack_end(btn_close, False, False, 0)

        self.btn_expand = Gtk.Button(label="▾ лог"); self.btn_expand.get_style_context().add_class("flatbtn")
        self.btn_expand.connect("clicked", self.toggle_log_height)
        top.pack_end(self.btn_expand, False, False, 0)
        root.pack_start(top, False, False, 0)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.entry = Gtk.Entry(); self.entry.set_name("pkginput"); self.entry.set_placeholder_text("Имя пакета...")
        self.entry.connect("activate", self.on_install_click)
        input_row.pack_start(self.entry, True, True, 0)

        self.btn_search = Gtk.Button(label="🔍"); self.btn_search.set_name("srchbtn")
        self.btn_search.connect("clicked", self.on_search_click)
        input_row.pack_start(self.btn_search, False, False, 0)

        self.btn_install = Gtk.Button(label="▶ Ставить"); self.btn_install.set_name("actbtn")
        self.btn_install.connect("clicked", self.on_install_click)
        input_row.pack_start(self.btn_install, False, False, 0)

        self.btn_remove = Gtk.Button(label="🗑 Удал"); self.btn_remove.set_name("delbtn")
        self.btn_remove.connect("clicked", self.on_remove_click)
        input_row.pack_start(self.btn_remove, False, False, 0)

        self.btn_sync = Gtk.Button(label="↻ Синхр"); self.btn_sync.set_name("syncbtn")
        self.btn_sync.connect("clicked", self.on_sync_click)
        input_row.pack_start(self.btn_sync, False, False, 0)
        root.pack_start(input_row, False, False, 0)

        pkg_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_pkg = Gtk.Label(label="Готов к работе с пакетами"); self.lbl_pkg.set_name("pkg"); self.lbl_pkg.set_halign(Gtk.Align.START); self.lbl_pkg.set_ellipsize(3)
        pkg_row.pack_start(self.lbl_pkg, True, True, 0)
        self.lbl_count = Gtk.Label(label=""); self.lbl_count.set_name("stage")
        pkg_row.pack_end(self.lbl_count, False, False, 0)
        root.pack_start(pkg_row, False, False, 0)

        self.pbar = Gtk.ProgressBar(); self.pbar.set_show_text(False)
        root.pack_start(self.pbar, False, False, 2)

        meta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_stage = Gtk.Label(label="▸ Ожидание команды"); self.lbl_stage.set_name("stage"); self.lbl_stage.set_halign(Gtk.Align.START)
        meta_row.pack_start(self.lbl_stage, True, True, 0)
        self.lbl_meta = Gtk.Label(label=""); self.lbl_meta.set_name("meta")
        meta_row.pack_end(self.lbl_meta, False, False, 0)
        root.pack_start(meta_row, False, False, 0)

        self.log_scroll = Gtk.ScrolledWindow(); self.log_scroll.set_name("logbox"); self.log_scroll.set_min_content_height(85)
        self.log_view = Gtk.TextView(); self.log_view.set_name("logview"); self.log_view.set_editable(False); self.log_view.set_cursor_visible(False); self.log_view.set_wrap_mode(Gtk.WrapMode.CHAR)
        self.log_view.set_left_margin(6); self.log_view.set_right_margin(6); self.log_view.set_top_margin(4); self.log_view.set_bottom_margin(4)
        self.log_buf = self.log_view.get_buffer()
        self.log_scroll.add(self.log_view)
        root.pack_start(self.log_scroll, True, True, 0)

        self.expanded = False; self.proc = None; self.log_lines = []; self.cur_num, self.tot_num = 0, 0; self.stage_bonus = 0.1; self.start_ts = None
        GLib.timeout_add(1000, self.tick)

    def on_drag(self, widget, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

    def toggle_log_height(self, _btn):
        self.expanded = not self.expanded
        self.log_scroll.set_min_content_height(210 if self.expanded else 85)
        self.btn_expand.set_label("▴ свернуть" if self.expanded else "▾ лог")
        if not self.expanded:
            self.resize(530, 265)

    def append_log(self, text):
        line = text.rstrip()
        if not line: return
        self.log_lines.append(line)
        if len(self.log_lines) > 120: self.log_lines = self.log_lines[-120:]
        self.log_buf.set_text("\n".join(self.log_lines))
        adj = self.log_scroll.get_vadjustment(); adj.set_value(adj.get_upper())

        m = re.search(r">>> emerge \((\d+) of (\d+)\) (\S+)", line)
        if m:
            self.cur_num, self.tot_num = int(m.group(1)), int(m.group(2))
            self.stage_bonus = 0.10
            self.lbl_pkg.set_text(m.group(3).split("::")[0])
            self.lbl_badge.set_text("BUILDING")

        low = line.lower()
        if ">>> emerging binary" in low:
            self.lbl_badge.set_text("BINARY"); self.lbl_stage.set_text("▸ Установка готового бинарника (.xpak)"); self.stage_bonus = 0.70
        elif ">>> unpacking" in low:
            self.lbl_stage.set_text("▸ Распаковка исходников (unpack)"); self.stage_bonus = 0.20
        elif ">>> configuring" in low or "checking for" in low:
            self.lbl_stage.set_text("▸ Конфигурация сборки (configure)"); self.stage_bonus = 0.35
        elif ">>> compiling" in low or "ninja:" in low or "gcc " in low or "g++ " in low or "building " in low:
            self.lbl_stage.set_text("▸ Компиляция кода (compile)"); self.stage_bonus = 0.60
        elif ">>> installing" in low or ">>> merging" in low:
            self.lbl_stage.set_text("▸ Установка файлов в систему (install)"); self.stage_bonus = 0.85
        elif ">>> unmerging" in low:
            self.lbl_stage.set_text("▸ Удаление файлов пакета из системы..."); self.pbar.set_fraction(0.65)
        elif "git pull" in low or "syncing" in low or "обновление" in low or "синхронизация" in low:
            self.lbl_stage.set_text("▸ Синхронизация репозиториев и оверлеев...")

        if self.tot_num > 0:
            frac = min(0.99, max(0.05, ((self.cur_num - 1) + self.stage_bonus) / self.tot_num))
            self.pbar.set_fraction(frac)
            self.lbl_count.set_text(f"[{self.cur_num}/{self.tot_num}] {int(frac * 100)}%")

    def start_task(self, cmd, badge, pkg_title, stage_title, track_progress=True):
        if self.proc is not None: return
        self.log_lines = [f"$ {' '.join(cmd)}"]
        self.log_buf.set_text(self.log_lines[0])
        self.cur_num, self.tot_num = 0, 0
        self.start_ts = time.time() if track_progress else None
        self.lbl_badge.set_text(badge); self.lbl_pkg.set_text(pkg_title); self.lbl_count.set_text(""); self.lbl_stage.set_text(f"▸ {stage_title}")
        self.btn_install.set_label("■ Стоп")
        threading.Thread(target=self._run_worker, args=(cmd, track_progress), daemon=True).start()

    def on_search_click(self, _btn):
        pkg = self.entry.get_text().strip()
        if pkg: self.start_task(["emerge", "--color=n", "-s", pkg], "SEARCH", f"Поиск: {pkg}", "Поиск в дереве Portage", False)

    def on_install_click(self, _widget):
        if self.proc is not None:
            subprocess.run(["pkexec", "pkill", "-INT", "-f", "emerge|cl-update"], stderr=subprocess.DEVNULL)
            self.append_log("!!! Отправлен сигнал остановки операции...")
            return
        pkg = self.entry.get_text().strip()
        if pkg: self.start_task(["pkexec", "env", "NOCOLOR=true", "emerge", "--color=n", "-v", pkg], "RESOLVING", pkg, "Расчёт зависимостей и установка...", True)

    def on_remove_click(self, _btn):
        pkg = self.entry.get_text().strip()
        if pkg: self.start_task(["pkexec", "env", "NOCOLOR=true", "emerge", "--color=n", "-C", pkg], "REMOVE", f"Удаление: {pkg}", "Удаление пакета из системы...", True)

    def on_sync_click(self, _btn):
        self.start_task(["pkexec", "cl-update", "--sync-only"], "SYNC", "Синхронизация репозиториев", "Обновление дерева Portage и оверлеев...", True)

    def _run_worker(self, cmd, track_progress):
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in iter(self.proc.stdout.readline, ""):
                GLib.idle_add(self.append_log, line)
            rc = self.proc.wait()
            GLib.idle_add(self._on_finish, rc, track_progress)
        except Exception as e:
            GLib.idle_add(self.append_log, f"Ошибка запуска: {e}")
            GLib.idle_add(self._on_finish, 1, track_progress)

    def _on_finish(self, rc, track_progress):
        self.proc = None; self.start_ts = None; self.btn_install.set_label("▶ Ставить")
        if not track_progress:
            self.lbl_badge.set_text("READY"); self.lbl_stage.set_text("▸ Поиск завершён"); return
        if rc == 0:
            self.pbar.set_fraction(1.0); self.lbl_badge.set_text("DONE"); self.lbl_count.set_text("100%")
            self.lbl_stage.set_text("▸ Операция успешно завершена!"); self.append_log("=== ГОТОВО! Операция выполнена без ошибок ===")
        else:
            self.lbl_badge.set_text("ERROR"); self.lbl_stage.set_text(f"▸ Ошибка выполнения (код {rc})")
            self.append_log(f"=== ОШИБКА: процесс завершился с кодом {rc} ===")

    def get_sys_stats(self):
        try:
            with open("/proc/loadavg") as f: load = f.read().split()[0]
            mem_tot, mem_avail = 0, 0
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"): mem_tot = int(line.split()[1])
                    elif line.startswith("MemAvailable:"): mem_avail = int(line.split()[1])
            return f"Load {load} • RAM {(mem_tot - mem_avail)//1024}/{mem_tot//1024}M"
        except Exception: return ""

    def tick(self):
        sys_info = self.get_sys_stats()
        if self.start_ts:
            m, s = divmod(int(time.time() - self.start_ts), 60)
            self.lbl_meta.set_text(f"{m:02d}:{s:02d} • {sys_info}")
            if self.tot_num == 0: self.pbar.pulse()
        else:
            self.lbl_meta.set_text(sys_info)
        return True

win = PortageDesklet()
win.show_all()
Gtk.main()
