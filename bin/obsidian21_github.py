#!/usr/bin/env python3
import os
import json
import subprocess
import threading
import urllib.request
import webbrowser
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

HOME = os.path.expanduser("~")
API_HOST = "https://api." + "github.com"
WEB_HOST = "https://" + "github.com"

CSS = b"""
window, .main-bg { background-color: #181818; color: #e6eaee; font-family: "MesloLGS NF", "DejaVu Sans", sans-serif; }
.header-bar { background-color: #212121; border-bottom: 1px solid #333333; padding: 10px 14px; }
.title-lbl { color: #9ee7dc; font-weight: bold; font-size: 14px; }
.sub-lbl { color: #8b98a8; font-size: 11px; }
.card { background-color: #212121; border: 1px solid #323232; border-radius: 8px; padding: 10px 12px; margin: 4px 10px; }
.card:hover { border-color: #9ee7dc; }
.repo-name { color: #ffffff; font-weight: bold; font-size: 13px; }
.badge-pub { background-color: #1d3532; color: #9ee7dc; border-radius: 4px; padding: 1px 6px; font-size: 10px; font-weight: bold; }
.badge-priv { background-color: #362226; color: #ff8a8a; border-radius: 4px; padding: 1px 6px; font-size: 10px; font-weight: bold; }
button { background: #262626; color: #e6eaee; border: 1px solid #3c3c3c; border-radius: 6px; padding: 5px 10px; font-weight: bold; }
button:hover { border-color: #9ee7dc; color: #9ee7dc; }
.btn-accent { background: #1e3835; border-color: #9ee7dc; color: #9ee7dc; }
entry { background: #141414; color: #ffffff; border: 1px solid #3c3c3c; border-radius: 6px; padding: 5px 8px; }
notebook header { background-color: #1c1c1c; border-bottom: 1px solid #333333; }
notebook tab { background-color: #1c1c1c; color: #9aa5b1; padding: 6px 14px; border: none; }
notebook tab:checked { color: #9ee7dc; border-bottom: 2px solid #9ee7dc; }
"""

def read_github_token():
    try:
        inp = b"protocol=https\nhost=github" + b".com\n\n"
        out = subprocess.check_output(["git", "credential", "fill"], input=inp, stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            if line.startswith("password="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return ""

class GitHubCommander(Gtk.Window):
    def __init__(self):
        super().__init__(title="Obsidian21 :: GitHub Клиент")
        self.set_default_size(760, 520)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.token = read_github_token()

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.get_style_context().add_class("main-bg")
        self.add(root)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr.get_style_context().add_class("header-bar")
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t_lbl = Gtk.Label(label="◈ OBSIDIAN21 // GITHUB КОМАНДЕР", xalign=0)
        t_lbl.get_style_context().add_class("title-lbl")
        self.status_lbl = Gtk.Label(
            label="Токен подключён ✓" if self.token else "Токен не найден в ~/.git-credentials",
            xalign=0
        )
        self.status_lbl.get_style_context().add_class("sub-lbl")
        title_box.pack_start(t_lbl, False, False, 0)
        title_box.pack_start(self.status_lbl, False, False, 0)
        hdr.pack_start(title_box, True, True, 0)

        btn_new = Gtk.Button(label="➕ Создать репо")
        btn_new.get_style_context().add_class("btn-accent")
        btn_new.connect("clicked", self.on_create_repo)
        hdr.pack_end(btn_new, False, False, 0)

        btn_ref = Gtk.Button(label="↻ Обновить")
        btn_ref.connect("clicked", lambda _: self.refresh_all())
        hdr.pack_end(btn_ref, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        nb = Gtk.Notebook()
        root.pack_start(nb, True, True, 0)

        self.remote_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sc1 = Gtk.ScrolledWindow()
        sc1.add(self.remote_box)
        nb.append_page(sc1, Gtk.Label(label="☁ Облако GitHub (b4t1a)"))

        self.local_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sc2 = Gtk.ScrolledWindow()
        sc2.add(self.local_box)
        nb.append_page(sc2, Gtk.Label(label="💻 Локальные проекты"))

        self.show_all()
        self.refresh_all()

    def set_status(self, text):
        GLib.idle_add(self.status_lbl.set_text, text)

    def refresh_all(self):
        self.load_local_repos()
        threading.Thread(target=self.load_remote_repos, daemon=True).start()

    def api_request(self, path, method="GET", payload=None):
        url = API_HOST + path
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("User-Agent", "Obsidian21-GitHub-Client")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def load_remote_repos(self):
        self.set_status("Загрузка списка репозиториев с GitHub...")
        try:
            repos = self.api_request("/user/repos?sort=updated&per_page=50")
            GLib.idle_add(self.render_remote_repos, repos)
            self.set_status(f"Синхронизировано репозиториев: {len(repos)}")
        except Exception as e:
            self.set_status(f"Ошибка API: {e}")

    def render_remote_repos(self, repos):
        for child in self.remote_box.get_children():
            self.remote_box.remove(child)
        for r in repos:
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            card.get_style_context().add_class("card")

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            name_lbl = Gtk.Label(label=r.get("name", ""), xalign=0)
            name_lbl.get_style_context().add_class("repo-name")
            top.pack_start(name_lbl, False, False, 0)

            priv = r.get("private", False)
            badge = Gtk.Label(label="PRIVATE" if priv else "PUBLIC")
            badge.get_style_context().add_class("badge-priv" if priv else "badge-pub")
            top.pack_start(badge, False, False, 0)

            stars = r.get("stargazers_count", 0)
            size_kb = r.get("size", 0)
            meta = Gtk.Label(label=f"★ {stars}   •   {size_kb} КБ")
            meta.get_style_context().add_class("sub-lbl")
            top.pack_start(meta, False, False, 0)
            info.pack_start(top, False, False, 0)

            desc = r.get("description") or "Без описания"
            d_lbl = Gtk.Label(label=desc, xalign=0)
            d_lbl.get_style_context().add_class("sub-lbl")
            info.pack_start(d_lbl, False, False, 0)
            card.pack_start(info, True, True, 0)

            html_url = r.get("html_url", WEB_HOST)
            btn_open = Gtk.Button(label="🌐 Открыть")
            btn_open.connect("clicked", lambda _, u=html_url: webbrowser.open(u))
            card.pack_end(btn_open, False, False, 0)

            self.remote_box.pack_start(card, False, False, 0)
        self.remote_box.show_all()

    def load_local_repos(self):
        for child in self.local_box.get_children():
            self.local_box.remove(child)

        candidates = [os.path.join(HOME, "Obsidian21-Calculate")]
        proj_dir = os.path.join(HOME, "Projects")
        if os.path.isdir(proj_dir):
            for name in sorted(os.listdir(proj_dir)):
                candidates.append(os.path.join(proj_dir, name))

        for path in candidates:
            if not os.path.isdir(os.path.join(path, ".git")):
                continue
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            card.get_style_context().add_class("card")

            st_out = subprocess.getoutput(f"git -C '{path}' status -s")
            changed = len([x for x in st_out.splitlines() if x.strip()])
            branch = subprocess.getoutput(f"git -C '{path}' branch --show-current").strip() or "main"

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            n_lbl = Gtk.Label(label=f"{os.path.basename(path)}  [{branch}]", xalign=0)
            n_lbl.get_style_context().add_class("repo-name")
            s_lbl = Gtk.Label(
                label=f"Изменено файлов: {changed}" if changed else "Чисто (всё отправлено) ✓",
                xalign=0
            )
            s_lbl.get_style_context().add_class("sub-lbl")
            info.pack_start(n_lbl, False, False, 0)
            info.pack_start(s_lbl, False, False, 0)
            card.pack_start(info, True, True, 0)

            btn_push = Gtk.Button(label="⬆ Commit & Push")
            btn_push.get_style_context().add_class("btn-accent")
            btn_push.connect("clicked", lambda _, p=path: self.on_push_local(p))
            card.pack_end(btn_push, False, False, 0)

            self.local_box.pack_start(card, False, False, 0)
        self.local_box.show_all()

    def on_push_local(self, repo_path):
        dlg = Gtk.Dialog(title="Commit & Push", parent=self, flags=0)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "Отправить", Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)
        box.add(Gtk.Label(label=f"Проект: {os.path.basename(repo_path)}"))
        ent = Gtk.Entry()
        ent.set_text("Update project files")
        box.add(ent)
        dlg.show_all()
        resp = dlg.run()
        msg = ent.get_text().strip() or "Update"
        dlg.destroy()
        if resp != Gtk.ResponseType.OK:
            return

        def worker():
            self.set_status(f"Отправка {os.path.basename(repo_path)}...")
            cmd = f"git -C '{repo_path}' add -A && git -C '{repo_path}' commit -m '{msg}' ; git -C '{repo_path}' push"
            out = subprocess.getoutput(cmd)
            last_line = out.splitlines()[-1] if out.splitlines() else "Готово"
            self.set_status(f"{os.path.basename(repo_path)}: {last_line}")
            GLib.idle_add(self.load_local_repos)

        threading.Thread(target=worker, daemon=True).start()

    def on_create_repo(self, _btn):
        dlg = Gtk.Dialog(title="Новый репозиторий на GitHub", parent=self, flags=0)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "Создать", Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)

        box.add(Gtk.Label(label="Имя репозитория:"))
        ent_name = Gtk.Entry()
        ent_name.set_placeholder_text("например: obsidian21-tv")
        box.add(ent_name)

        box.add(Gtk.Label(label="Описание:"))
        ent_desc = Gtk.Entry()
        ent_desc.set_placeholder_text("Краткое описание проекта")
        box.add(ent_desc)

        chk_priv = Gtk.CheckButton(label="Сделать приватным (Private)")
        box.add(chk_priv)
        dlg.show_all()

        resp = dlg.run()
        r_name = ent_name.get_text().strip()
        r_desc = ent_desc.get_text().strip()
        r_priv = chk_priv.get_active()
        dlg.destroy()

        if resp != Gtk.ResponseType.OK or not r_name:
            return

        def worker():
            self.set_status(f"Создание {r_name} на GitHub...")
            try:
                self.api_request("/user/repos", method="POST", payload={
                    "name": r_name,
                    "description": r_desc,
                    "private": r_priv,
                    "auto_init": False
                })
                self.set_status(f"Репозиторий {r_name} создан ✓")
                self.load_remote_repos()
            except Exception as e:
                self.set_status(f"Ошибка создания: {e}")

        threading.Thread(target=worker, daemon=True).start()

if __name__ == "__main__":
    win = GitHubCommander()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
