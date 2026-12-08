#!/usr/bin/env python3
import tkinter as tk
from tkinter import messagebox
import subprocess, os, signal

BG_MAIN, BG_ROW, BG_ALT = "#0f1318", "#151a21", "#12171e"
BG_BTN, BG_KILL = "#18202a", "#2c161b"
FG_TEXT, FG_DIM, ACCENT, DANGER, B_DIM = "#ffffff", "#8b98a8", "#9ee7dc", "#ff6b6b", "#2c3542"
F_UI, F_MONO = ("MesloLGS NF", 9, "bold"), ("MesloLGS NF", 8)

class ProcApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Obsidian21 :: Диспетчер задач")
        self.root.geometry("680x440")
        self.root.configure(bg=BG_MAIN, highlightbackground=B_DIM, highlightthickness=1)
        self.sort_by = "cpu"
        self.rows = []
        self.ui()
        self.loop()

    def ui(self):
        top = tk.Frame(self.root, bg=BG_MAIN, pady=8, padx=10)
        top.pack(fill=tk.X)
        self.b_cpu = self.mk_btn(top, "Сорт: ЦП %", lambda: self.set_sort("cpu"), True)
        self.b_cpu.pack(side=tk.LEFT, padx=(0, 6))
        self.b_mem = self.mk_btn(top, "Сорт: ОЗУ %", lambda: self.set_sort("mem"), False)
        self.b_mem.pack(side=tk.LEFT, padx=6)
        self.mk_btn(top, "Обновить", self.upd).pack(side=tk.RIGHT)

        tk.Frame(self.root, bg=B_DIM, height=1).pack(fill=tk.X)
        hdr = tk.Frame(self.root, bg="#0b0e12", padx=12, pady=4)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=f"{'PID':<7} {'ЦП%':<6} {'ОЗУ%':<6} {'ПРОЦЕСС / СКРИПТ'}", bg="#0b0e12", fg=ACCENT, font=F_MONO, anchor="w").pack(side=tk.LEFT)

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

        for i in range(22):
            bg = BG_ROW if i % 2 == 0 else BG_ALT
            fr = tk.Frame(self.lf, bg=bg, padx=8, pady=3)
            fr.pack(fill=tk.X, pady=1)
            lbl = tk.Label(fr, text="", bg=bg, fg=FG_TEXT, font=F_MONO, anchor="w")
            lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
            btn = tk.Button(fr, text="✕ Убить", bg=BG_KILL, fg=DANGER, activebackground=DANGER, activeforeground="#0f1318",
                            relief=tk.FLAT, highlightbackground=DANGER, highlightthickness=1, padx=6, pady=1, font=F_MONO, cursor="hand2", bd=0)
            btn.pack(side=tk.RIGHT)
            self.rows.append((fr, lbl, btn))

        tk.Frame(self.root, bg=B_DIM, height=1).pack(fill=tk.X)
        self.st = tk.Label(self.root, text="", bg="#0b0e12", fg=FG_DIM, anchor="w", padx=10, pady=5, font=F_MONO)
        self.st.pack(fill=tk.X)

    def mk_btn(self, p, t, cmd, acc=False):
        fg, br = (ACCENT, ACCENT) if acc else (FG_TEXT, B_DIM)
        return tk.Button(p, text=t, command=cmd, bg=BG_BTN, fg=fg, activebackground="#232c38", activeforeground=ACCENT,
                         relief=tk.FLAT, highlightbackground=br, highlightthickness=1, padx=8, pady=3, font=F_UI, cursor="hand2", bd=0)

    def set_sort(self, s):
        self.sort_by = s
        self.b_cpu.config(fg=ACCENT if s == "cpu" else FG_TEXT, highlightbackground=ACCENT if s == "cpu" else B_DIM)
        self.b_mem.config(fg=ACCENT if s == "mem" else FG_TEXT, highlightbackground=ACCENT if s == "mem" else B_DIM)
        self.upd()

    def kill_proc(self, pid, name):
        if messagebox.askyesno("Завершить процесс", f"Убить процесс {name} (PID {pid})?"):
            try:
                os.kill(pid, signal.SIGTERM)
                self.root.after(400, lambda: self.force_kill(pid))
            except PermissionError:
                subprocess.Popen(["pkexec", "kill", "-9", str(pid)])
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))
            self.upd()

    def force_kill(self, pid):
        try:
            os.kill(pid, 0)
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass
        self.upd()

    def nice_name(self, comm, args):
        parts = args.split()
        if comm in ("python", "python3", "sh", "bash", "zsh", "perl", "ruby") and len(parts) > 1:
            for tok in parts[1:]:
                if not tok.startswith("-"):
                    return f"{os.path.basename(tok)} ({comm})"
        return comm

    def upd(self):
        key = "-%cpu" if self.sort_by == "cpu" else "-%mem"
        lines = subprocess.check_output(["ps", "-eo", "pid,%cpu,%mem,comm,args", "--sort=" + key], text=True).splitlines()[1:23]
        for idx, (fr, lbl, btn) in enumerate(self.rows):
            if idx < len(lines):
                p_str, c_str, m_str, comm, args = lines[idx].split(None, 4)
                pid, cpu, mem = int(p_str), float(c_str), float(m_str)
                label_name = self.nice_name(comm, args)
                txt = f"{pid:<7} {cpu:>4.1f}%  {mem:>4.1f}%  {label_name[:42]}"
                col = DANGER if cpu >= 70 else (ACCENT if cpu >= 20 else FG_TEXT)
                lbl.config(text=txt, fg=col)
                btn.config(command=lambda p=pid, n=label_name: self.kill_proc(p, n))
                btn.pack(side=tk.RIGHT)
            else:
                lbl.config(text="")
                btn.pack_forget()
        with open("/proc/loadavg") as f:
            la = " ".join(f.read().split()[:3])
        self.st.config(text=f"Load Average: {la}  |  Клик «Убить» шлёт TERM → KILL (-9)")

    def loop(self):
        self.upd()
        self.root.after(2000, self.loop)

if __name__ == "__main__":
    r = tk.Tk()
    ProcApp(r)
    r.mainloop()
