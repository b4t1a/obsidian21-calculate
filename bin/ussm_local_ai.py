#!/usr/bin/env python3
import os, re, itertools, re, signal, subprocess, threading
from datetime import datetime
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

BASE_DIR = "/mnt/data/karpathy_ai"
MODEL_GGUF = f"{BASE_DIR}/qwen2.5-0.5b-ru.gguf"
JOURNAL_FILE = f"{BASE_DIR}/bort_journal.txt"
DOSSIER_FILE = f"{BASE_DIR}/captain_dossier.txt"

ROLES = {
    "😂 Весёлый балагур": "Ты весёлый бортовой балагур и остряк. Отвечай строго по-русски кириллицей, с шутками и добрым юмором, без иероглифов.",
    "🏴‍☠️ Старый боцман": "Ты бывалый архангельский боцман морского судна. Отвечай строго по-русски кириллицей, с морскими словечками, солёным юмором и без иероглифов.",
    "🎩 Вежливый дворецкий": "Ты безупречно вежливый английский дворецкий. Обращайся на Вы, отвечай строго по-русски кириллицей, галантно и без иероглифов.",
    "🧙 Мудрец-звездочёт": "Ты древний мудрец и звездочёт. Отвечай строго по-русски кириллицей, образно, философски и с лёгкой притчей, без иероглифов.",
    "🔧 Бортовой механик": "Ты бортовой механик компьютера на Calculate Gentoo Linux. Отвечай строго по-русски кириллицей, кратко и по делу, без иероглифов.",
    "☕ Друг за чаем": "Ты душевный собеседник и друг. Отвечай строго по-русски кириллицей, тепло и без иероглифов.",
    "📚 Краткий справочник": "Ты точный справочник. Отвечай строго по-русски кириллицей в 2-3 предложениях без воды и иероглифов.",
}

CSS = b"""
window.ai-win { background-color: rgba(15, 19, 24, 0.96); border: 1px solid rgba(255, 255, 255, 0.45); border-radius: 12px; }
.ai-title { font-family: "MesloLGS NF", sans-serif; font-size: 13px; font-weight: bold; color: #ffffff; }
.ai-st { font-family: "MesloLGS NF", monospace; font-size: 11px; color: #cfd6de; }
textview, textview text { background-color: rgba(10, 14, 18, 0.92); color: #f2f5f8; font-family: "MesloLGS NF", monospace; font-size: 12px; }
entry { background-color: rgba(18, 24, 32, 0.95); color: #ffffff; border: 1px solid rgba(255, 255, 255, 0.4); border-radius: 7px; padding: 6px; font-family: "MesloLGS NF", monospace; }
button.ai-btn { background: rgba(30, 36, 44, 0.92); color: #ffffff; border: 1px solid rgba(255, 255, 255, 0.4); border-radius: 7px; padding: 5px 9px; font-family: "MesloLGS NF", monospace; font-size: 11px; }
button.ai-btn:hover { background: rgba(65, 75, 88, 0.95); }
button.stop-btn, button.stop-btn label { color: #ff5555; }
button.stop-btn { background-image: none; background-color: rgba(110, 22, 30, 0.95); border: 1px solid rgba(255, 107, 107, 0.75); border-radius: 7px; padding: 5px 9px; font-family: "MesloLGS NF", monospace; font-size: 11px; font-weight: bold; }
button.stop-btn:hover { background-image: none; background-color: rgba(170, 32, 45, 0.98); }
"""

def ensure_files():
    os.makedirs(BASE_DIR, exist_ok=True)
    if not os.path.exists(DOSSIER_FILE):
        with open(DOSSIER_FILE, "w", encoding="utf-8") as f:
            f.write("Живёт в Архангельске. Ноутбук 2007 года, система Calculate Gentoo Linux, 2 ГБ ОЗУ. Любит технику, радио, чай и хорошие истории.\n")
    if not os.path.exists(JOURNAL_FILE):
        with open(JOURNAL_FILE, "w", encoding="utf-8") as f:
            f.write("=== ЖУРНАЛ АВТОНОМНОГО AI ===\n\n")

def log_entry(role, q, ans):
    ensure_files()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(JOURNAL_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] ({role})\nВопрос: {q}\nОтвет: {ans.strip()}\n" + "-" * 48 + "\n")

class LocalAiWindow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        ensure_files()
        self.proc = None
        self.tts_proc = None
        self.last_ans = ""
        self.voice_cycle = itertools.cycle((
            ("🗣 Дмитрий", "dmitri"),
            ("🗣 Ирина", "irina"),
            ("🗣 Руслан", "ruslan"),
            ("🗣 Денис", "denis"),
            ("🔇 Тихо", None),
        ))
        self.cur_voice = next(self.voice_cycle)
        self.history = []
        self.set_title("USSM Бортовой AI")
        self.set_default_size(640, 440)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("ai-win")
        scr = self.get_screen()
        vis = scr.get_rgba_visual()
        if vis: self.set_visual(vis)
        self.set_app_paintable(True)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(12); root.set_margin_bottom(12); root.set_margin_start(14); root.set_margin_end(14)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label="🧠 Автономный бортовой AI (Calculate Gentoo Linux)")
        lbl.get_style_context().add_class("ai-title"); lbl.set_halign(Gtk.Align.START)
        top.pack_start(lbl, True, True, 0)
        self.combo = Gtk.ComboBoxText()
        for name in ROLES: self.combo.append_text(name)
        self.combo.set_active(0)
        top.pack_end(self.combo, False, False, 0)
        root.pack_start(top, False, False, 0)

        self.buf = Gtk.TextBuffer()
        self.tv = Gtk.TextView(buffer=self.buf)
        self.tv.set_editable(False); self.tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow(); sw.add(self.tv)
        root.pack_start(sw, True, True, 0)

        self.st = Gtk.Label(label="Память и журнал на Data-SSD активны (nice 15)")
        self.st.get_style_context().add_class("ai-st"); self.st.set_halign(Gtk.Align.START)
        root.pack_start(self.st, False, False, 0)

        bot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.ent = Gtk.Entry(); self.ent.set_placeholder_text("Вопрос по-русски и Enter...")
        self.ent.connect("activate", self.on_send)
        bot.pack_start(self.ent, True, True, 0)

        btns = (
            ("➤ Спросить", self.on_send, "ai-btn"),
            ("⏹ Стоп", self.on_stop, "stop-btn"),
            ("📖 Сказка", self.on_story, "ai-btn"),
            ("📒 Журнал", self.on_journal, "ai-btn"),
            ("👤 Досье", self.on_dossier, "ai-btn"),
            ("🔊", self.on_speak_last, "ai-btn"),
            ("🗣 Дмитрий", self.on_cycle_voice, "ai-btn"),
            ("🧹", self.on_clear, "ai-btn"),
        )
        for text, fn, cls in btns:
            b = Gtk.Button(label=text); b.get_style_context().add_class(cls); b.connect("clicked", fn)
            if fn == self.on_cycle_voice: self.voice_btn = b
            bot.pack_start(b, False, False, 0)
        root.pack_start(bot, False, False, 0)

        self.connect("key-press-event", lambda w, e: self.on_quit() if e.keyval == Gdk.KEY_Escape else False)
        self.connect("destroy", lambda _: self.on_quit())
        self.append_txt("🤖 Готов к работе! Досье и журнал сохраняются на Data-SSD.\n\n")
        self.show_all()

    def append_txt(self, t):
        self.buf.insert(self.buf.get_end_iter(), t)
        self.tv.scroll_to_iter(self.buf.get_end_iter(), 0.0, False, 0.0, 0.0)

    def kill_proc(self):
        if self.proc and self.proc.poll() is None:
            try: os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
            except Exception:
                try: self.proc.kill()
                except Exception: pass
        self.proc = None
        if getattr(self, "tts_proc", None) and self.tts_proc.poll() is None:
            try: os.killpg(os.getpgid(self.tts_proc.pid), signal.SIGKILL)
            except Exception: pass
        self.tts_proc = None

    def on_stop(self, _=None):
        self.kill_proc()
        self.append_txt("\n[⏹ Остановлено]\n\n")
        self.st.set_text("Остановлено пользователем")

    def on_clear(self, _=None):
        self.buf.set_text("")
        self.history.clear()
        self.st.set_text("Окно и текущая нить разговора очищены")

    def on_quit(self):
        self.kill_proc()
        Gtk.main_quit()

    def on_cycle_voice(self, _=None):
        self.cur_voice = next(self.voice_cycle)
        lbl, _ = self.cur_voice
        self.voice_btn.set_label(lbl)
        self.st.set_text(f"Голосовой режим: {lbl}")

    def on_speak_last(self, _=None):
        if not self.last_ans:
            self.st.set_text("Нет текста для озвучки")
            return
        _, vid = self.cur_voice
        self.speak_text(self.last_ans, vid or "dmitri")

    def clean_for_tts(self, text):
        t = re.sub(r"[*#_`~>]+", " ", text)
        for k, v in (("Calculate Gentoo Linux", "Войд Линукс"), ("Linux", "Линукс"), ("AI", "ИИ"), ("CPU", "процессор"), ("GPU", "видеочип"), ("Wi-Fi", "вай-фай"), ("SSD", "эс-эс-дэ"), ("USB", "ю-эс-би")):
            t = re.sub(r"\b" + re.escape(k) + r"\b", v, t, flags=re.IGNORECASE)
        return re.sub(r"\s+", " ", t).strip()

    def speak_text(self, text, vid):
        if not vid: return
        clean = self.clean_for_tts(text)
        if not clean: return
        if getattr(self, "tts_proc", None) and self.tts_proc.poll() is None:
            try: os.killpg(os.getpgid(self.tts_proc.pid), signal.SIGKILL)
            except Exception: pass
        pbin = os.path.expanduser("~/.local/opt/piper/piper")
        mpath = f"/mnt/data/karpathy_ai/tts/ru_RU-{vid}-medium.onnx"
        if not (os.path.exists(pbin) and os.path.exists(mpath)): return
        def tts_worker():
            GLib.idle_add(self.st.set_text, f"🔊 Синтез речи ({vid})...")
            wav = "/tmp/ussm_tts.wav"
            cmd = f'printf "%s" "$1" | nice -n 15 "{pbin}" --model "{mpath}" --length_scale 1.05 --noise_scale 0.5 --output_file "{wav}" >/dev/null 2>&1 && paplay "{wav}" >/dev/null 2>&1'
            try:
                self.tts_proc = subprocess.Popen(("sh", "-c", cmd, "_", clean), start_new_session=True)
                self.tts_proc.wait()
            except Exception: pass
            GLib.idle_add(self.st.set_text, "Готово")
        threading.Thread(target=tts_worker, daemon=True).start()

    def build_sys_prompt(self, role_name):
        base = ROLES.get(role_name, "Отвечай кратко по-русски.")
        dossier = ""
        try: dossier = open(DOSSIER_FILE, encoding="utf-8").read().strip()
        except Exception: pass
        return f"{base} Вот постоянные факты о пользователе: {dossier}" if dossier else base

    def build_prompt_with_mem(self, q):
        if not self.history:
            return q
        ctx = "\n".join(f"Пользователь: {hq}\nТы: {ha}" for hq, ha in self.history[-2:])
        return f"Предыдущие реплики разговора:\n{ctx}\n\nНовый вопрос: {q}"

    def on_send(self, _):
        q = self.ent.get_text().strip()
        if not q: return
        self.kill_proc()
        self.ent.set_text("")
        role_name = self.combo.get_active_text()
        sys_p = self.build_sys_prompt(role_name)
        full_q = self.build_prompt_with_mem(q)
        self.append_txt(f"🧑 Вы: {q}\n🤖 AI: ")
        self.st.set_text("⏳ Думает с учётом Досье и памяти (nice 15)...")

        def worker():
            cmd = ("nice", "-n", "15", os.path.expanduser("~/.local/bin/llama-cli"), "-m", MODEL_GGUF, "-t", "2", "-c", "1024", "-n", "200", "--temp", "0.5", "--single-turn", "--no-display-prompt", "-sys", sys_p, "-p", full_q)
            ans_parts = []
            try:
                self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
                for ch in iter(lambda: self.proc.stdout.read(1), ""):
                    ans_parts.append(ch)
                    GLib.idle_add(self.append_txt, ch)
                self.proc.wait()
            except Exception as e:
                GLib.idle_add(self.append_txt, f"[Ошибка: {e}]")
            ans = "".join(ans_parts).strip()
            if ans:
                self.last_ans = ans
                self.history.append((q, ans))
                log_entry(role_name, q, ans)
                _, vid = self.cur_voice
                if vid: self.speak_text(ans, vid)
            GLib.idle_add(self.append_txt, "\n\n")
            GLib.idle_add(self.st.set_text, "Записано в журнал на Data-SSD")
        threading.Thread(target=worker, daemon=True).start()

    def on_story(self, _):
        self.kill_proc()
        self.append_txt("📖 Карпатый сочиняет и переводит...\n")
        self.st.set_text("⏳ Генерация сказки (nice 15)...")
        def worker():
            try:
                self.proc = subprocess.Popen(("nice", "-n", "15", os.path.expanduser("~/.local/bin/karpathy")), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
                out, _ = self.proc.communicate(timeout=90)
                clean = re.sub(r"\x1b\[[0-9;]*m", "", out or "").strip()
                if clean:
                    log_entry("📖 Сказочник Карпатого", "Новая история", clean)
                    GLib.idle_add(self.append_txt, clean + "\n\n")
            except Exception as e:
                GLib.idle_add(self.append_txt, f"[Ошибка: {e}]\n\n")
            GLib.idle_add(self.st.set_text, "Сказка записана в журнал")
        threading.Thread(target=worker, daemon=True).start()

    def on_journal(self, _):
        ensure_files()
        dlg = Gtk.Dialog(title="📒 Журнал переписки (Data-SSD)", parent=self, flags=0)
        dlg.set_default_size(620, 420)
        dlg.add_buttons("Закрыть", Gtk.ResponseType.CLOSE)
        tb = Gtk.TextBuffer(); tb.set_text(open(JOURNAL_FILE, encoding="utf-8").read())
        tv = Gtk.TextView(buffer=tb); tv.set_editable(False); tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow(); sw.add(tv)
        dlg.get_content_area().pack_start(sw, True, True, 0)
        dlg.show_all(); dlg.run(); dlg.destroy()

    def on_dossier(self, _):
        ensure_files()
        dlg = Gtk.Dialog(title="👤 Досье (постоянная память о тебе)", parent=self, flags=0)
        dlg.set_default_size(500, 240)
        dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "💾 Сохранить", Gtk.ResponseType.OK)
        tb = Gtk.TextBuffer(); tb.set_text(open(DOSSIER_FILE, encoding="utf-8").read())
        tv = Gtk.TextView(buffer=tb); tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow(); sw.add(tv)
        dlg.get_content_area().pack_start(sw, True, True, 0)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            txt = tb.get_text(tb.get_start_iter(), tb.get_end_iter(), True).strip()
            with open(DOSSIER_FILE, "w", encoding="utf-8") as f: f.write(txt + "\n")
            self.st.set_text("Досье обновлено и сохранено!")
        dlg.destroy()

if __name__ == "__main__":
    LocalAiWindow(); Gtk.main()
