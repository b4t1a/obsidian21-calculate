#!/usr/bin/env python3
import json, math, os, re, threading, urllib.request
import xml.etree.ElementTree as ET
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

RATES_CACHE = os.path.expanduser("~/.cache/ussm_calc_rates.json")
CSS = b"""
window { background-color: #16191e; border: 2px solid #478061; border-radius: 12px; }
label.title_lbl { color: #50fa7b; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 10pt; }
label.hist_lbl { color: #8b9bb4; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; }
label.base_lbl { color: #bd93f9; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; }
entry.display_box { background-color: #0f1216; color: #00ffcc; border: 1px solid #478061; border-radius: 8px; padding: 6px 10px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 14pt; padding: 3px 8px; }
button.mode_btn { background: #1d222a; color: #8b9bb4; border: 1px solid #323844; border-radius: 6px; padding: 3px 6px; font-family: "MesloLGS NF", monospace; font-size: 8.5pt; font-weight: bold; }
button.mode_active { background: #295340; color: #50fa7b; border-color: #50fa7b; }
button.sym_btn { background: #132226; color: #8be9fd; border: 1px solid #3c6e71; border-radius: 6px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 10pt; min-height: 20px; padding: 0px; }
button.sci_btn { background: #1c1e29; color: #bd93f9; border: 1px solid #44475a; border-radius: 6px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 9.5pt; min-height: 21px; padding: 1px; }
button.calc_btn { background: #21252b; color: #f8f8f2; border: 1px solid #383e4a; border-radius: 7px; font-family: "MesloLGS NF", monospace; font-weight: bold; font-size: 11.5pt; min-height: 24px; padding: 1px; }
button.calc_btn:hover { border-color: #50fa7b; }
button.op_btn { background: #1a2c26; color: #50fa7b; border-color: #478061; }
button.clr_btn { background: #331c20; color: #ff5555; border-color: #803640; }
button.eq_btn { background: #295340; color: #00ffcc; border-color: #50fa7b; }
button.close_btn { background: transparent; color: #ff5555; border: none; font-weight: bold; font-size: 11pt; }
"""

UNITS = {
    "Валюты ЦБ РФ": {"RUB": 1.0, "USD": 82.5, "EUR": 91.2, "CNY": 12.35, "GBP": 109.1, "JPY": 0.525, "NOK": 8.63},
    "Длина / Море": {"м": 1.0, "мм": 0.001, "см": 0.01, "км": 1000.0, "дюйм": 0.0254, "фут (англ)": 0.3048, "кабельтов": 185.2, "мор.миля": 1852.0},
    "Русские меры": {"м": 1.0, "вершок": 0.04445, "пядь": 0.1778, "аршин": 0.7112, "сажень маховая": 1.76, "сажень казённая": 2.1336, "сажень косая": 2.48, "верста": 1066.8, "верста межевая": 2133.6},
    "Футы и Древность": {"м": 1.0, "фут римский (pes)": 0.2957, "фут английский": 0.3048, "фут греческий": 0.3083, "фут парижский": 0.32484, "фут египетский": 0.349, "локоть вавилонский": 0.495, "локоть цар. Египта": 0.5236, "стадий греческий": 185.0, "лига (лье)": 4828.03},
    "Скорость": {"м/с": 1.0, "км/ч": 1/3.6, "узел": 1852/3600, "Мах": 340.3},
    "Память": {"Байт": 1.0, "КиБ": 1024.0, "МиБ": 1024.0**2, "ГиБ": 1024.0**3, "МБ": 1e6, "ГБ": 1e9},
    "Температура": {"°C": 1.0, "°F": 2.0, "K": 3.0},
}

def fmt_num(val):
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val): raise ValueError("∞")
        val = round(val, 10)
        if val.is_integer(): return str(int(val))
    return str(val)

def safe_eval(expr, deg=True):
    s = expr.replace("×", "*").replace("÷", "/").replace("−", "-").replace(",", ".").replace("^", "**").replace("π", str(math.pi))
    s = re.sub(r"(?<![a-zA-Z0-9_])e(?![a-zA-Z0-9_])", str(math.e), s)
    s = re.sub(r"(\d+(?:\.\d+)?)%", r"(\1/100)", s)
    f = math.radians if deg else (lambda x: x)
    g = math.degrees if deg else (lambda x: x)
    env = {"__builtins__": None, "sin": lambda x: math.sin(f(x)), "cos": lambda x: math.cos(f(x)),
           "tan": lambda x: math.tan(f(x)), "asin": lambda x: g(math.asin(x)), "acos": lambda x: g(math.acos(x)),
           "atan": lambda x: g(math.atan(x)), "ln": math.log, "log": math.log10, "sqrt": math.sqrt, "fact": math.factorial}
    return fmt_num(eval(s, env, {}))

def fetch_cbr(cb):
    try:
        url = "https://" + "www" + chr(46) + "cbr" + chr(46) + "ru/scripts/XML_daily.asp"
        xml = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8).read()
        rates = {"RUB": 1.0}
        for v in ET.fromstring(xml).findall("Valute"):
            c = v.findtext("CharCode", "").strip()
            if c in ("USD", "EUR", "CNY", "GBP", "JPY", "NOK"):
                rates[c] = round(float(v.findtext("Value").replace(",", ".")) / float(v.findtext("Nominal").replace(",", ".")), 6)
        GLib.idle_add(cb, rates)
    except Exception:
        pass

class UssmCalc(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Калькулятор USSM")
        self.set_decorated(False); self.set_position(Gtk.WindowPosition.CENTER)
        self.set_default_size(310, 355); self.set_resizable(False)
        self.deg = True
        pr = Gtk.CssProvider(); pr.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("key-press-event", self.on_key); self.connect("button-press-event", self.on_drag)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        root.set_margin_top(10); root.set_margin_bottom(12); root.set_margin_start(12); root.set_margin_end(12)
        self.add(root)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        lbl_t = Gtk.Label(label="🧮 USSM CALC • VOID"); lbl_t.get_style_context().add_class("title_lbl")
        btn_x = Gtk.Button(label="✕"); btn_x.get_style_context().add_class("close_btn")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        top.pack_start(lbl_t, False, False, 0); top.pack_end(btn_x, False, False, 0)
        root.pack_start(top, False, False, 0)

        m_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5); m_row.set_homogeneous(True)
        self.m_btns = {}
        for m, title in (("std", "Обычный"), ("sci", "Инженер"), ("cnv", "Конвертер")):
            b = Gtk.Button(label=title); b.get_style_context().add_class("mode_btn")
            b.connect("clicked", self.set_mode, m); m_row.pack_start(b, True, True, 0); self.m_btns[m] = b
        root.pack_start(m_row, False, False, 0)

        self.lbl_hist = Gtk.Label(label="Готов к расчётам"); self.lbl_hist.get_style_context().add_class("hist_lbl")
        self.lbl_hist.set_xalign(1.0); self.lbl_hist.set_ellipsize(1); root.pack_start(self.lbl_hist, False, False, 0)

        self.disp = Gtk.Entry(); self.disp.set_text("0"); self.disp.set_alignment(1.0); self.disp.set_can_focus(False)
        self.disp.get_style_context().add_class("display_box"); root.pack_start(self.disp, False, False, 2)

        self.lbl_base = Gtk.Label(label="HEX: 0x0 | BIN: 0b0"); self.lbl_base.get_style_context().add_class("base_lbl")
        self.lbl_base.set_xalign(1.0); self.lbl_base.set_ellipsize(1); root.pack_start(self.lbl_base, False, False, 0)

        s_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5); s_row.set_homogeneous(True)
        for sym in ("²", "³", "√", "∞", "π", "°"):
            sb = Gtk.Button(label=sym); sb.get_style_context().add_class("sym_btn")
            sb.connect("clicked", self.copy_sym, sym); s_row.pack_start(sb, True, True, 0)
        root.pack_start(s_row, False, False, 0)

        self.cnv_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.cmb_cat = Gtk.ComboBoxText()
        for c in UNITS: self.cmb_cat.append_text(c)
        self.cmb_cat.set_active(0); self.cmb_cat.connect("changed", self.on_cat)
        self.cnv_box.pack_start(self.cmb_cat, False, False, 0)
        u_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.cmb_f = Gtk.ComboBoxText(); self.cmb_t = Gtk.ComboBoxText()
        self.cmb_f.connect("changed", lambda *_: self.recalc()); self.cmb_t.connect("changed", lambda *_: self.recalc())
        u_row.pack_start(self.cmb_f, True, True, 0); u_row.pack_start(Gtk.Label(label="→"), False, False, 0); u_row.pack_start(self.cmb_t, True, True, 0)
        self.cnv_box.pack_start(u_row, False, False, 0)
        self.lbl_cnv = Gtk.Label(label="= 0"); self.lbl_cnv.get_style_context().add_class("title_lbl"); self.lbl_cnv.set_xalign(1.0)
        self.cnv_box.pack_start(self.lbl_cnv, False, False, 0); root.pack_start(self.cnv_box, False, False, 2)

        self.sci_grid = Gtk.Grid(); self.sci_grid.set_row_spacing(4); self.sci_grid.set_column_spacing(4)
        self.sci_grid.set_row_homogeneous(True); self.sci_grid.set_column_homogeneous(True)
        self.btn_deg = Gtk.Button(label="DEG"); self.btn_deg.get_style_context().add_class("sci_btn")
        self.btn_deg.connect("clicked", self.toggle_deg)
        for ri, row in enumerate([[self.btn_deg, "sin", "cos", "tan", "π"], ["ln", "log", "asin", "acos", "atan"], ["xʸ", "eˣ", "1/x", "n!", "e"]]):
            for ci, it in enumerate(row):
                w = it if isinstance(it, Gtk.Widget) else Gtk.Button(label=it)
                if not isinstance(it, Gtk.Widget):
                    w.get_style_context().add_class("sci_btn"); w.connect("clicked", self.on_sci, it)
                self.sci_grid.attach(w, ci, ri, 1, 1)
        root.pack_start(self.sci_grid, False, False, 2)

        grid = Gtk.Grid(); grid.set_row_spacing(3); grid.set_column_spacing(3); grid.set_row_homogeneous(True); grid.set_column_homogeneous(True)
        btns = [[("C","clr_btn"),("⌫","clr_btn"),("(","op_btn"),(")","op_btn")],[("√","op_btn"),("x²","op_btn"),("%","op_btn"),("÷","op_btn")],
                [("7",""),("8",""),("9",""),("×","op_btn")],[("4",""),("5",""),("6",""),("−","op_btn")],
                [("1",""),("2",""),("3",""),("+","op_btn")],[("±","op_btn"),("0",""),(".",""),("=","eq_btn")]]
        for ri, row in enumerate(btns):
            for ci, (lb, cl) in enumerate(row):
                b = Gtk.Button(label=lb); b.get_style_context().add_class("calc_btn")
                if cl: b.get_style_context().add_class(cl)
                b.connect("clicked", self.on_btn, lb); grid.attach(b, ci, ri, 1, 1)
        root.pack_start(grid, True, True, 2)

        self.show_all(); self.on_cat(self.cmb_cat); self.set_mode(None, "std")
        threading.Thread(target=fetch_cbr, args=(self.on_cbr,), daemon=True).start()

    def on_cbr(self, r): UNITS["Валюты ЦБ РФ"].update(r); self.recalc()
    def set_mode(self, _, m):
        for k, b in self.m_btns.items():
            (b.get_style_context().add_class if k == m else b.get_style_context().remove_class)("mode_active")
        self.sci_grid.set_visible(m == "sci"); self.lbl_base.set_visible(m == "sci"); self.cnv_box.set_visible(m == "cnv")
        if m == "cnv": self.recalc()
        self.resize(310, 355 if m == "std" else 420)
    def toggle_deg(self, _): self.deg = not self.deg; self.btn_deg.set_label("DEG" if self.deg else "RAD")
    def on_cat(self, c):
        cat = c.get_active_text()
        if not cat: return
        self.cmb_f.remove_all(); self.cmb_t.remove_all()
        ks = list(UNITS[cat].keys())
        for k in ks: self.cmb_f.append_text(k); self.cmb_t.append_text(k)
        self.cmb_f.set_active(1 if len(ks) > 1 else 0); self.cmb_t.set_active(0); self.recalc()
    def recalc(self):
        if not self.cnv_box.get_visible(): return
        cat, uf, ut = self.cmb_cat.get_active_text(), self.cmb_f.get_active_text(), self.cmb_t.get_active_text()
        if not (cat and uf and ut): return
        try:
            v = float(safe_eval(self.disp.get_text(), self.deg))
            if cat == "Температура":
                c = v if uf == "°C" else ((v - 32) * 5/9 if uf == "°F" else v - 273.15)
                res = c if ut == "°C" else (c * 9/5 + 32 if ut == "°F" else c + 273.15)
            else:
                res = v * UNITS[cat][uf] / UNITS[cat][ut]
            self.lbl_cnv.set_text(f"{fmt_num(v)} {uf} = {fmt_num(round(res, 6))} {ut}")
        except Exception: self.lbl_cnv.set_text("Введите число")
    def upd_base(self, t):
        try: n = int(float(t)); self.lbl_base.set_text(f"HEX: {hex(n)} | BIN: {bin(n)}")
        except Exception: self.lbl_base.set_text("HEX: — | BIN: —")
    def copy_sym(self, _, s):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); cb.set_text(s, -1); cb.store(); self.lbl_hist.set_text(f"Скопировано: {s}")
    def on_drag(self, _, e):
        if e.button == 1 and e.y < 36: self.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
        return False
    def on_key(self, _, e):
        kv, ch = e.keyval, e.string
        if kv == Gdk.KEY_Escape: Gtk.main_quit(); return True
        if kv in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_equal): self.on_btn(None, "="); return True
        if kv == Gdk.KEY_BackSpace: self.on_btn(None, "⌫"); return True
        if kv == Gdk.KEY_Delete: self.on_btn(None, "C"); return True
        mp = {"*": "×", "/": "÷", "-": "−", ",": "."}
        if ch in mp: self.on_btn(None, mp[ch]); return True
        if ch in "0123456789+.()%^": self.on_btn(None, ch); return True
        return False

    def on_sci(self, _, op):
        cur = self.disp.get_text()
        if op in ("sin","cos","tan","asin","acos","atan","ln","log"): self.disp.set_text(f"{op}(" if cur == "0" else f"{cur}{op}(")
        elif op == "xʸ": self.disp.set_text(f"{cur}^")
        elif op == "eˣ": self.disp.set_text("e^" if cur == "0" else f"{cur}*e^")
        elif op == "1/x":
            try: r = fmt_num(1.0 / float(safe_eval(cur, self.deg))); self.lbl_hist.set_text(f"1/({cur}) ="); self.disp.set_text(r); self.upd_base(r)
            except Exception: self.lbl_hist.set_text("Ошибка")
        elif op == "n!":
            try: v = int(float(safe_eval(cur, self.deg))); r = str(math.factorial(v)); self.lbl_hist.set_text(f"{v}! ="); self.disp.set_text(r); self.upd_base(r)
            except Exception: self.lbl_hist.set_text("Ошибка")
        elif op in ("π", "e"): self.disp.set_text(op if cur == "0" else cur + op)
        self.recalc()

    def on_btn(self, _, lb):
        cur = self.disp.get_text()
        if lb == "C": self.disp.set_text("0"); self.lbl_hist.set_text("Сброшено"); self.upd_base("0"); self.recalc(); return
        if lb == "⌫": self.disp.set_text(cur[:-1] or "0"); self.recalc(); return
        if lb == "√":
            try: r = fmt_num(math.sqrt(float(safe_eval(cur, self.deg)))); self.lbl_hist.set_text(f"√({cur}) ="); self.disp.set_text(r); self.upd_base(r)
            except Exception: self.lbl_hist.set_text("Ошибка")
            self.recalc(); return
        if lb == "x²":
            try: v = float(safe_eval(cur, self.deg)); r = fmt_num(v*v); self.lbl_hist.set_text(f"({cur})² ="); self.disp.set_text(r); self.upd_base(r)
            except Exception: self.lbl_hist.set_text("Ошибка")
            self.recalc(); return
        if lb == "±": self.disp.set_text(cur[1:] if cur.startswith(("−","-")) else ("−"+cur if cur != "0" else "0")); self.recalc(); return
        if lb == "=":
            try:
                r = safe_eval(cur, self.deg); self.lbl_hist.set_text(f"{cur} ="); self.disp.set_text(r); self.upd_base(r)
                Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(r, -1)
            except Exception: self.lbl_hist.set_text("Ошибка выражения")
            self.recalc(); return
        self.disp.set_text(lb if (cur == "0" and lb not in (".","+","−","×","÷","%",")")) else cur + lb); self.recalc()

if __name__ == "__main__":
    w = UssmCalc(); w.connect("destroy", Gtk.main_quit); Gtk.main()
