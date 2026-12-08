#!/usr/bin/env python3
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
import os, subprocess, json, urllib.request, base64

RPC_URL = "http://localhost:9091/transmission/rpc"
DL_DIR = "/mnt/data/Torrents/Downloads"
CFG_DIR = "/mnt/data/Torrents/.transmission"

BG_MAIN = "#0f1318"
BG_CARD = "#151a21"
BG_SEL = "#1c2430"
BG_BTN = "#161c24"
BG_HOV = "#232c38"
FG_TEXT = "#ffffff"
FG_DIM = "#8b98a8"
ACCENT = "#9ee7dc"
B_DIM = "#2c3542"

F_UI = ("MesloLGS NF", 9, "bold")
F_MONO = ("MesloLGS NF", 8)

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Obsidian21 :: Torrents")
        self.root.geometry("640x380")
        self.root.configure(bg=BG_MAIN, highlightbackground=B_DIM, highlightthickness=1)
        self.sid = ""
        self.sel = None
        self.cards = {}
        self.lim = True
        self.tick = 0
        self.ensure_daemon()
        self.ui()
        self.loop()

    def ensure_daemon(self):
        os.makedirs(DL_DIR, exist_ok=True)
        os.makedirs(CFG_DIR, exist_ok=True)
        if subprocess.run(("pgrep", "-x", "transmission-daemon"), stdout=subprocess.DEVNULL).returncode != 0:
            subprocess.Popen(("transmission-daemon", "-g", CFG_DIR, "-w", DL_DIR, "--no-auth"), start_new_session=True)

    def ui(self):
        top = tk.Frame(self.root, bg=BG_MAIN, pady=8, padx=10)
        top.pack(fill=tk.X)
        self.btn(top, "+ .torrent", self.add_file, True).pack(side=tk.LEFT, padx=(0, 5))
        self.btn(top, "+ Magnet", self.add_mag).pack(side=tk.LEFT, padx=5)
        self.btn(top, "Старт", lambda: self.act("torrent-start")).pack(side=tk.LEFT, padx=(10, 3))
        self.btn(top, "Пауза", lambda: self.act("torrent-stop")).pack(side=tk.LEFT, padx=3)
        self.btn(top, "Удалить", self.rem).pack(side=tk.LEFT, padx=3)
        self.btn(top, "📁 Папка", lambda: subprocess.Popen(["xdg-open", DL_DIR])).pack(side=tk.RIGHT, padx=(5, 0))
        self.blim = self.btn(top, "⚡ Лимит", self.tog_lim)
        self.blim.pack(side=tk.RIGHT, padx=5)

        tk.Frame(self.root, bg=B_DIM, height=1).pack(fill=tk.X)
        box = tk.Frame(self.root, bg=BG_MAIN)
        box.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        self.cv = tk.Canvas(box, bg=BG_MAIN, highlightthickness=0)
        self.lf = tk.Frame(self.cv, bg=BG_MAIN)
        self.lf.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        cw = self.cv.create_window((0, 0), window=self.lf, anchor="nw")
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfig(cw, width=e.width))
        self.cv.pack(fill=tk.BOTH, expand=True)
        self.cv.bind_all("<Button-4>", lambda e: self.cv.yview_scroll(-1, "units"))
        self.cv.bind_all("<Button-5>", lambda e: self.cv.yview_scroll(1, "units"))

        self.emp = tk.Label(self.lf, text="Список закачек пуст", bg=BG_MAIN, fg=FG_DIM, font=F_MONO, pady=40)
        tk.Frame(self.root, bg=B_DIM, height=1).pack(fill=tk.X)
        self.st = tk.Label(self.root, text="Подключение...", bg="#0b0e12", fg=FG_DIM, anchor="w", padx=10, pady=5, font=F_MONO)
        self.st.pack(fill=tk.X)

    def btn(self, p, t, cmd, acc=False):
        fg, br = (ACCENT, ACCENT) if acc else (FG_TEXT, B_DIM)
        b = tk.Button(p, text=t, command=cmd, bg=BG_BTN, fg=fg, activebackground=BG_HOV, activeforeground=ACCENT,
                      relief=tk.FLAT, highlightbackground=br, highlightthickness=1, padx=8, pady=3, font=F_UI, cursor="hand2", bd=0)
        b.bind("<Enter>", lambda e: b.config(bg=BG_HOV, highlightbackground=ACCENT))
        b.bind("<Leave>", lambda e: b.config(bg=BG_BTN, highlightbackground=br))
        return b

    def rpc(self, m, args=None):
        data = json.dumps({"method": m, "arguments": args or {}}).encode()
        req = urllib.request.Request(RPC_URL, data=data, headers={"Content-Type": "application/json", "X-Transmission-Session-Id": self.sid})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=2) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 409:
                self.sid = e.headers.get("X-Transmission-Session-Id", "")
                return self.rpc(m, args)
            return {"result": f"HTTP {e.code}"}
        except Exception as e:
            return {"result": str(e)}

    def tog_lim(self):
        self.lim = not self.lim
        self.rpc("session-set", {"speed-limit-down-enabled": self.lim, "speed-limit-up-enabled": self.lim})
        self.blim.config(fg=ACCENT if self.lim else FG_DIM)

    def add_file(self):
        p = filedialog.askopenfilename(filetypes=[("Torrent", "*.torrent"), ("All", "*.*")])
        if p:
            with open(p, "rb") as f:
                self.rpc("torrent-add", {"metainfo": base64.b64encode(f.read()).decode(), "download-dir": DL_DIR, "paused": False})
            self.upd()

    def add_mag(self):
        m = simpledialog.askstring("Magnet", "Вставьте magnet-ссылку:", parent=self.root)
        if m and m.strip():
            self.rpc("torrent-add", {"filename": m.strip(), "download-dir": DL_DIR, "paused": False})
            self.upd()

    def act(self, m):
        if self.sel is not None:
            self.rpc(m, {"ids": [self.sel]})
            self.upd()

    def rem(self):
        if self.sel is not None and messagebox.askyesno("Удалить", "Убрать из списка? (Файлы останутся)"):
            self.rpc("torrent-remove", {"ids": [self.sel], "delete-local-data": False})
            self.sel = None
            self.upd()

    def spd(self, b):
        return f"{b} Б/с" if b < 1024 else (f"{b/1024:.0f} КБ/с" if b < 1048576 else f"{b/1048576:.2f} МБ/с")

    def sz(self, b):
        return f"{b/(1024**3):.2f} ГБ" if b >= 1024**3 else f"{b/(1024**2):.1f} МБ"

    def mk_card(self, tid):
        c = tk.Frame(self.lf, bg=BG_CARD, highlightbackground=B_DIM, highlightthickness=1, padx=10, pady=7)
        c.pack(fill=tk.X, pady=4)
        n = tk.Label(c, text="", bg=BG_CARD, fg=FG_TEXT, anchor="w", font=F_UI)
        n.pack(fill=tk.X)
        pb = tk.Canvas(c, height=5, bg="#0b0e12", highlightthickness=0)
        pb.pack(fill=tk.X, pady=5)
        rc = pb.create_rectangle(0, 0, 0, 5, fill=ACCENT, width=0)
        inf = tk.Label(c, text="", bg=BG_CARD, fg=FG_DIM, anchor="w", font=F_MONO)
        inf.pack(fill=tk.X)
        for w in (c, n, pb, inf):
            w.bind("<Button-1>", lambda e, x=tid: self.sel_c(x))
        self.cards[tid] = {"f": c, "n": n, "pb": pb, "rc": rc, "i": inf}

    def sel_c(self, tid):
        self.sel = tid
        self.upd()

    def upd(self):
        res = self.rpc("torrent-get", {"fields": ["id", "name", "percentDone", "rateDownload", "rateUpload", "status", "totalSize"]})
        if not res or res.get("result") != "success":
            self.st.config(text=f"Нет связи: {res.get('result') if res else 'ошибка'}")
            return
        ts = res["arguments"].get("torrents", [])
        ids = {t["id"] for t in ts}
        for k in list(self.cards):
            if k not in ids:
                self.cards[k]["f"].destroy()
                del self.cards[k]
        if not ts:
            self.emp.pack(fill=tk.X)
        else:
            self.emp.pack_forget()
        smap = {0: "Пауза", 1: "Очередь", 2: "Проверка", 3: "Очередь", 4: "Загрузка", 5: "Очередь", 6: "Раздача"}
        dl = up = 0
        for t in ts:
            tid = t["id"]
            dl += t["rateDownload"]
            up += t["rateUpload"]
            if tid not in self.cards:
                self.mk_card(tid)
            w = self.cards[tid]
            is_s = (tid == self.sel)
            bg = BG_SEL if is_s else BG_CARD
            w["f"].config(bg=bg, highlightbackground=ACCENT if is_s else B_DIM)
            w["n"].config(text=t["name"], bg=bg)
            pct = t["percentDone"] * 100
            txt = f"{smap.get(t['status'], '?')} • {pct:.1f}% из {self.sz(t['totalSize'])} • ↓ {self.spd(t['rateDownload'])}  ↑ {self.spd(t['rateUpload'])}"
            w["i"].config(text=txt, bg=bg, fg=ACCENT if t["status"] == 4 else FG_DIM)
            cw = w["pb"].winfo_width()
            if cw <= 1:
                cw = 590
            w["pb"].coords(w["rc"], 0, 0, int(cw * t["percentDone"]), 5)
            w["pb"].itemconfig(w["rc"], fill=ACCENT if t["status"] != 0 else FG_DIM)
        self.st.config(text=f"Раздач: {len(ts)} | ↓ {self.spd(dl)}  ↑ {self.spd(up)} | {DL_DIR}")

    def loop(self):
        self.tick += 1
        if self.tick % 20 == 0:
            subprocess.run(("pkill", "-HUP", "-x", "transmission-daemon"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.upd()
        self.root.after(1500, self.loop)

if __name__ == "__main__":
    r = tk.Tk()
    App(r)
    r.mainloop()
