#!/usr/bin/env python3
import json, re, subprocess, threading, urllib.parse, urllib.request
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = b"""
window { background-color: #16191e; border: 2px solid #478061; border-radius: 12px; }
label.title_lbl { color: #50fa7b; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 10pt; }
label.sub_lbl { color: #8b9bb4; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; }
textview { background-color: #0f1216; color: #f8f8f2; font-family: "MesloLGS NF", monospace; font-size: 10pt; }
textview text { background-color: #0f1216; color: #f8f8f2; }
textview.out_box text { color: #00ffcc; }
scrolledwindow { border: 1px solid #478061; border-radius: 7px; }
button.act_btn { background: #295340; color: #00ffcc; border: 1px solid #50fa7b; border-radius: 7px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 8.5pt; min-height: 26px; padding: 2px 7px; }
button.act_btn:hover { background: #478061; color: #ffffff; }
button.close_btn { background: transparent; color: #ff5555; border: none; font-weight: bold; font-size: 11pt; }
"""

SRC_LANGS = [
    ("Авто", "auto"), ("Майя (YUA)", "yua"), ("Санскрит (SA)", "sa"), ("Хинди (HI)", "hi"),
    ("Латынь (LA)", "la"), ("Греческий (EL)", "el"), ("Англ (EN)", "en"), ("Рус (RU)", "ru"),
]

LANGS = [
    ("Авто (RU ↔ EN)", "auto"), ("На Русский", "ru"), ("На Английский", "en"),
    ("На Санскрит", "sa"), ("На Хинди", "hi"), ("На Майя (YUA)", "yua"),
    ("На Латынь", "la"), ("На Греческий", "el"), ("На Арабский", "ar"), ("На Китайский", "zh-CN"),
]

LANG_NAMES = {
    "ru": "живой, естественный и литературный русский язык",
    "en": "natural, idiomatic English",
    "sa": "Sanskrit (Devanagari script)",
    "hi": "natural Hindi",
    "yua": "Yucatec Maya",
    "la": "classical Latin",
    "el": "Greek",
    "ar": "Arabic",
    "zh-CN": "Chinese",
}

def grab_selected_text():
    for args in (["xclip", "-o", "-selection", "primary"], ["xclip", "-o", "-selection", "clipboard"]):
        try:
            out = subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=1).decode("utf-8", errors="ignore").strip()
            if out: return out
        except Exception:
            pass
    return ""

def resolve_tl(text, target_mode):
    if target_mode == "auto":
        return "en" if re.search(r"[а-яА-ЯёЁ]", text) else "ru"
    return target_mode

def translate_literal(text, src_mode, tl):
    q = urllib.parse.quote(text)
    host = "translate" + chr(46) + "googleapis" + chr(46) + "com"
    url = f"https://{host}/translate_a/single?client=gtx&sl={src_mode}&tl={tl}&dt=t&dt=rm&q={q}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode("utf-8"))
    blocks = data if (isinstance(data, list) and data and isinstance(data, list)) else []
    parts = [seg for seg in blocks if isinstance(seg, list) and seg and seg]
    tr_out = [seg for seg in blocks if isinstance(seg, list) and len(seg) > 2 and seg]
    tr_in = [seg for seg in blocks if isinstance(seg, list) and len(seg) > 3 and seg]
    src_lang = str(data if (isinstance(data, list) and len(data) > 2 and data) else src_mode)
    clean = "".join(parts).strip() or "Нет результата"
    display = clean
    if tr_out: display += f"\n\n[Чтение: {' '.join(tr_out)}]"
    if tr_in: display += f"\n[Оригинал: {' '.join(tr_in)}]"
    return clean, display, f"📖 {src_lang.upper()} → {tl.upper()}"

def translate_ai(text, src_mode, tl):
    t_desc = LANG_NAMES.get(tl, tl)
    src_hint = f" (исходный язык: {src_mode})" if src_mode != "auto" else ""
    prompt = (
        f"Ты опытный филолог-переводчик. Переведи следующий текст на {t_desc}{src_hint}. "
        f"Передай точный смысл, идиомы, образность и стиль оригинала живым языком без сухих дословных калек. "
        f"Выведи ТОЛЬКО готовый перевод без комментариев и вступлений:\n\n{text}"
    )
    url = "https://text" + chr(46) + "pollinations" + chr(46) + "ai/" + urllib.parse.quote(prompt)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=14) as r:
        ans = r.read().decode("utf-8", errors="ignore").strip()
    if not ans or len(ans) > len(text) * 8 + 400:
        raise ValueError("Пустой или некорректный ответ ИИ")
    return ans, ans, f"🧠 ИИ → {tl.upper()}"

def translate_worker(text, src_mode, target_mode, ai_mode, cb):
    tl = resolve_tl(text, target_mode)
    if ai_mode:
        try:
            clean, disp, tag = translate_ai(text, src_mode, tl)
            GLib.idle_add(cb, clean, disp, tag)
            return
        except Exception:
            pass
    try:
        clean, disp, tag = translate_literal(text, src_mode, tl)
        if ai_mode: tag += " (резерв)"
        GLib.idle_add(cb, clean, disp, tag)
    except Exception as e:
        GLib.idle_add(cb, "", f"Ошибка сети: {e}", "Сбой")

class UssmTranslator(Gtk.Window):
    def __init__(self, initial_text=""):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Переводчик USSM")
        self.set_decorated(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_default_size(460, 330)
        self.set_resizable(False)
        self.ai_mode = True
        self.clean_result = ""

        pr = Gtk.CssProvider()
        pr.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("key-press-event", self.on_key)
        self.connect("button-press-event", self.on_drag)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        root.set_margin_top(10); root.set_margin_bottom(12); root.set_margin_start(12); root.set_margin_end(12)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_t = Gtk.Label(label="🌐 USSM TRANSLATE • AI")
        lbl_t.get_style_context().add_class("title_lbl")
        self.lbl_dir = Gtk.Label(label="Ctrl+Enter — перевод")
        self.lbl_dir.get_style_context().add_class("sub_lbl")
        btn_x = Gtk.Button(label="✕")
        btn_x.get_style_context().add_class("close_btn")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        top.pack_start(lbl_t, False, False, 0); top.pack_start(self.lbl_dir, True, True, 6); top.pack_end(btn_x, False, False, 0)
        root.pack_start(top, False, False, 0)

        self.tv_in = Gtk.TextView(); self.tv_in.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.tv_in.set_left_margin(6); self.tv_in.set_right_margin(6); self.tv_in.set_top_margin(4)
        sc1 = Gtk.ScrolledWindow(); sc1.set_min_content_height(90); sc1.add(self.tv_in)
        root.pack_start(sc1, True, True, 0)

        ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.btn_mode = Gtk.Button(label="🧠 ИИ-смысл")
        self.btn_mode.get_style_context().add_class("act_btn")
        self.btn_mode.connect("clicked", self.toggle_mode)

        self.cmb_src = Gtk.ComboBoxText()
        for name, _ in SRC_LANGS: self.cmb_src.append_text(name)
        self.cmb_src.set_active(0)
        self.cmb_src.connect("changed", lambda *_: self.do_translate())

        self.cmb_lang = Gtk.ComboBoxText()
        for name, _ in LANGS: self.cmb_lang.append_text(name)
        self.cmb_lang.set_active(0)
        self.cmb_lang.connect("changed", lambda *_: self.do_translate())

        b_tr = Gtk.Button(label="🔄")
        b_tr.set_tooltip_text("Перевести (Ctrl+Enter)")
        b_tr.get_style_context().add_class("act_btn")
        b_tr.connect("clicked", lambda *_: self.do_translate())

        b_cp = Gtk.Button(label="📋 Копия")
        b_cp.set_tooltip_text("Скопировать чистый перевод в буфер")
        b_cp.get_style_context().add_class("act_btn")
        b_cp.connect("clicked", self.copy_out)

        ctrl.pack_start(self.btn_mode, False, False, 0)
        ctrl.pack_start(self.cmb_src, False, False, 0)
        ctrl.pack_start(self.cmb_lang, True, True, 0)
        ctrl.pack_start(b_tr, False, False, 0)
        ctrl.pack_start(b_cp, False, False, 0)
        root.pack_start(ctrl, False, False, 2)

        self.tv_out = Gtk.TextView(); self.tv_out.set_wrap_mode(Gtk.WrapMode.WORD_CHAR); self.tv_out.set_editable(False)
        self.tv_out.set_left_margin(6); self.tv_out.set_right_margin(6); self.tv_out.set_top_margin(4)
        self.tv_out.get_style_context().add_class("out_box")
        sc2 = Gtk.ScrolledWindow(); sc2.set_min_content_height(100); sc2.add(self.tv_out)
        root.pack_start(sc2, True, True, 0)

        self.show_all()
        if initial_text:
            self.tv_in.get_buffer().set_text(initial_text)
            self.do_translate()

    def on_drag(self, _, e):
        if e.button == 1 and e.y < 36:
            self.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
        return False

    def on_key(self, _, e):
        if e.keyval == Gdk.KEY_Escape:
            Gtk.main_quit(); return True
        if (e.state & Gdk.ModifierType.CONTROL_MASK) and e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.do_translate(); return True
        return False

    def toggle_mode(self, _):
        self.ai_mode = not self.ai_mode
        self.btn_mode.set_label("🧠 ИИ-смысл" if self.ai_mode else "📖 Подстрочник")
        self.do_translate()

    def do_translate(self):
        buf = self.tv_in.get_buffer()
        txt = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).strip()
        if not txt: return
        s_mode = dict(enumerate(v for _, v in SRC_LANGS)).get(self.cmb_src.get_active(), "auto")
        t_mode = dict(enumerate(v for _, v in LANGS)).get(self.cmb_lang.get_active(), "auto")
        self.lbl_dir.set_text("ИИ думает..." if self.ai_mode else "Перевод...")
        threading.Thread(target=translate_worker, args=(txt, s_mode, t_mode, self.ai_mode, self.on_done), daemon=True).start()

    def on_done(self, clean, disp, tag):
        self.clean_result = clean or disp
        self.tv_out.get_buffer().set_text(disp)
        self.lbl_dir.set_text(tag)

    def copy_out(self, _):
        txt = self.clean_result.strip()
        if txt:
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            cb.set_text(txt, -1); cb.store()
            self.lbl_dir.set_text("Чистый текст скопирован!")

if __name__ == "__main__":
    w = UssmTranslator(grab_selected_text())
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
