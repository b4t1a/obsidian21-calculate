#!/usr/bin/env python3
import tkinter as tk
import subprocess, json, threading, os, signal, re, urllib.request, urllib.parse

MUSIC_DIR = os.path.expanduser("~/Музыка")
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
BG_MAIN, BG_ROW, BG_ALT = "#0f1318", "#151a21", "#12171e"
BG_BTN, BG_HOV = "#18202a", "#232c38"
FG_TEXT, FG_DIM, ACCENT, B_DIM = "#ffffff", "#8b98a8", "#9ee7dc", "#2c3542"
F_UI, F_MONO = ("MesloLGS NF", 9, "bold"), ("MesloLGS NF", 8)

class MusicFinder:
    def __init__(self, root):
        self.root = root
        self.root.title("Obsidian21 :: Поиск и загрузка музыки")
        self.root.geometry("760x480")
        self.root.configure(bg=BG_MAIN, highlightbackground=B_DIM, highlightthickness=1)
        self.mode = "rutube"
        self.play_proc = None
        self.rows = []
        os.makedirs(MUSIC_DIR, exist_ok=True)
        self.ui()

    def ui(self):
        top = tk.Frame(self.root, bg=BG_MAIN, pady=8, padx=10)
        top.pack(fill=tk.X)
        self.ent = tk.Entry(top, bg="#151a21", fg=FG_TEXT, insertbackground=ACCENT, relief=tk.FLAT, highlightbackground=B_DIM, highlightthickness=1, font=F_UI)
        self.ent.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 6))
        self.ent.bind("<Return>", lambda e: self.do_search())
        self.ent.focus_set()
        self.mk_btn(top, "🔍 Найти", self.do_search, True).pack(side=tk.LEFT, padx=3)
        self.b_src = self.mk_btn(top, "📺 RuTube", self.toggle_src)
        self.b_src.pack(side=tk.LEFT, padx=3)
        self.mk_btn(top, "⏹ Стоп", self.stop_play).pack(side=tk.LEFT, padx=3)

        tk.Frame(self.root, bg=B_DIM, height=1).pack(fill=tk.X)
        box = tk.Frame(self.root, bg=BG_MAIN)
        box.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)
        self.cv = tk.Canvas(box, bg=BG_MAIN, highlightthickness=0)
        self.lf = tk.Frame(self.cv, bg=BG_MAIN)
        self.lf.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        cw = self.cv.create_window((0, 0), window=self.lf, anchor="nw")
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfig(cw, width=e.width))
        self.cv.pack(fill=tk.BOTH, expand=True)
        self.cv.bind_all("<Button-4>", lambda e: self.cv.yview_scroll(-1, "units"))
        self.cv.bind_all("<Button-5>", lambda e: self.cv.yview_scroll(1, "units"))

        for i in range(12):
            bg = BG_ROW if i % 2 == 0 else BG_ALT
            fr = tk.Frame(self.lf, bg=bg, padx=8, pady=5)
            lbl = tk.Label(fr, text="", bg=bg, fg=FG_TEXT, font=F_MONO, anchor="w")
            lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
            b_dl = tk.Button(fr, text="⬇ В MPD", bg=BG_BTN, fg=ACCENT, activebackground=BG_HOV, activeforeground=ACCENT, relief=tk.FLAT, highlightbackground=ACCENT, highlightthickness=1, padx=7, pady=1, font=F_MONO, cursor="hand2", bd=0)
            b_dl.pack(side=tk.RIGHT, padx=(5, 0))
            b_pl = tk.Button(fr, text="▶", bg=BG_BTN, fg=FG_TEXT, activebackground=BG_HOV, activeforeground=ACCENT, relief=tk.FLAT, highlightbackground=B_DIM, highlightthickness=1, padx=7, pady=1, font=F_MONO, cursor="hand2", bd=0)
            b_pl.pack(side=tk.RIGHT)
            self.rows.append((fr, lbl, b_pl, b_dl))

        tk.Frame(self.root, bg=B_DIM, height=1).pack(fill=tk.X)
        self.st = tk.Label(self.root, text=f"Введите запрос и нажмите Enter  |  Папка: {MUSIC_DIR}", bg="#0b0e12", fg=FG_DIM, anchor="w", padx=10, pady=5, font=F_MONO)
        self.st.pack(fill=tk.X)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def mk_btn(self, p, t, cmd, acc=False):
        fg, br = (ACCENT, ACCENT) if acc else (FG_TEXT, B_DIM)
        b = tk.Button(p, text=t, command=cmd, bg=BG_BTN, fg=fg, activebackground=BG_HOV, activeforeground=ACCENT, relief=tk.FLAT, highlightbackground=br, highlightthickness=1, padx=8, pady=3, font=F_UI, cursor="hand2", bd=0)
        b.bind("<Enter>", lambda e: b.config(bg=BG_HOV, highlightbackground=ACCENT))
        b.bind("<Leave>", lambda e: b.config(bg=BG_BTN, highlightbackground=br))
        return b

    def toggle_src(self):
        self.mode = "archive" if self.mode == "rutube" else "rutube"
        self.b_src.config(text="📚 Archive.org" if self.mode == "archive" else "📺 RuTube")

    def http_get(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read().decode("utf-8", errors="ignore")

    def search_rutube(self, q):
        host = "https://" + ".".join(("rutube", "ru"))
        params = urllib.parse.urlencode({"query": q, "format": "json"})
        data = json.loads(self.http_get(host + "/api/search/video/?" + params))
        items = []
        for r in data.get("results", []):
            title = r.get("title", "Без названия")
            url = r.get("video_url", "")
            sec = int(r.get("duration", 0))
            dur = f"{sec // 60}:{sec % 60:02d}" if sec else "--:--"
            if url: items.append((title, "RuTube", dur, url))
            if len(items) >= 12: break
        return items

    def search_archive(self, q):
        host = "https://" + ".".join(("archive", "org"))
        fq = f"({q}) AND collection:(audio_music OR etree OR netlabels OR 78rpm) AND -collection:(librivoxaudio)"
        params = urllib.parse.urlencode({"q": fq, "fields": "identifier,title,creator", "count": 100})
        raw = self.http_get(host + "/services/search/v1/scrape?" + params)
        if not raw.strip(): return []
        data = json.loads(raw)
        items = []
        for d in data.get("items", []):
            ident = d.get("identifier")
            if not ident: continue
            title = d.get("title", ident)
            if isinstance(title, list): title = title
            try:
                mraw = self.http_get(f"{host}/metadata/{ident}/files")
                if not mraw.strip(): continue
                meta = json.loads(mraw)
                chosen = None
                for f in meta.get("result", []):
                    fn = f.get("name", "")
                    if fn.lower().endswith((".mp3", ".ogg", ".flac")):
                        chosen = (fn, str(f.get("length", "--:--")))
                        if fn.lower().endswith(".mp3"): break
                if chosen:
                    fn, dur = chosen
                    items.append((f"{title} - {fn}", "Archive", dur, f"{host}/download/{ident}/{urllib.parse.quote(fn)}"))
            except Exception: pass
            if len(items) >= 12: break
        return items

    def do_search(self):
        q = self.ent.get().strip()
        if not q: return
        self.st.config(text=f"⏳ Ищу «{q}»...")
        for fr, _, _, _ in self.rows: fr.pack_forget()
        def worker():
            try:
                items = self.search_rutube(q) if self.mode == "rutube" else self.search_archive(q)
            except Exception as e:
                err = str(e)
                self.root.after(0, lambda m=err: self.st.config(text=f"Ошибка: {m}"))
                return
            self.root.after(0, lambda: self.show_results(items))
        threading.Thread(target=worker, daemon=True).start()

    def show_results(self, items):
        for idx, (fr, lbl, b_pl, b_dl) in enumerate(self.rows):
            if idx < len(items):
                title, up, dur, url = items[idx]
                lbl.config(text=f"[{dur}]  {title[:54]}  ({up})")
                b_pl.config(command=lambda u=url, t=title: self.preview(u, t))
                b_dl.config(text="⬇ В MPD", state=tk.NORMAL, command=lambda u=url, t=title, b=b_dl: self.download(u, t, b))
                fr.pack(fill=tk.X, pady=2)
            else: fr.pack_forget()
        self.st.config(text=f"Найдено: {len(items)}  |  ▶ — слушать, ⬇ — сохранить MP3 в {MUSIC_DIR}")

    def stop_play(self):
        if self.play_proc and self.play_proc.poll() is None:
            try: os.killpg(os.getpgid(self.play_proc.pid), signal.SIGKILL)
            except Exception: pass
        self.play_proc = None
        self.st.config(text="Остановлено")

    def preview(self, url, title):
        self.stop_play()
        subprocess.run(("mpc", "pause"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.st.config(text=f"▶ Загружаю поток: {title[:52]}...")
        def worker():
            self.play_proc = subprocess.Popen(("mpv", "--no-video", "--really-quiet", url), start_new_session=True)
            self.play_proc.wait()
        threading.Thread(target=worker, daemon=True).start()

    def download(self, url, title, btn):
        btn.config(text="⏳...", state=tk.DISABLED)
        self.st.config(text=f"⬇ Извлекаю MP3 в ~/Музыка: {title[:48]}...")
        def worker():
            safe = re.sub(r'[\\/*?:"<>|]+', "_", title)[:85].strip()
            if "rutube.ru" in url:
                out_tpl = os.path.join(MUSIC_DIR, safe + ".%(ext)s")
                res = subprocess.run(("nice", "-n", "12", "yt-dlp", "-x", "--audio-format", "mp3", "--audio-quality", "0", "-o", out_tpl, url), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                ok = (res.returncode == 0)
            else:
                out_path = os.path.join(MUSIC_DIR, safe + ".mp3")
                res = subprocess.run(("curl", "-sL", "--fail", "--retry", "3", "-A", UA, "-o", out_path, url))
                ok = (res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 10000)
            if ok:
                subprocess.run(("mpc", "update"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.root.after(0, lambda: (btn.config(text="✔ Готово"), self.st.config(text=f"✔ Сохранено в ~/Музыка и обновлено в MPD: {safe}")))
            else:
                self.root.after(0, lambda: (btn.config(text="Ошибка", state=tk.NORMAL), self.st.config(text="Ошибка скачивания трека")))
        threading.Thread(target=worker, daemon=True).start()

    def on_close(self):
        self.stop_play()
        self.root.destroy()

if __name__ == "__main__":
    r = tk.Tk()
    MusicFinder(r)
    r.mainloop()
