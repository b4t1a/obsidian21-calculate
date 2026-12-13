#!/usr/bin/env python3
import json, os, re, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

DATA_FILE = os.path.expanduser("~/.local/share/elements.json")
elements = json.load(open(DATA_FILE, encoding="utf-8")).get("elements", [])
BY_SYM = {el["symbol"]: el for el in elements if el.get("symbol")}

CAT_MAP = {
    "alkali metal": ("alkali", "Щелочные", "#ff5555", "#16191e"),
    "alkaline earth metal": ("alkaline", "Щёлочноземельные", "#ffb86c", "#16191e"),
    "transition metal": ("transition", "Переходные", "#f1fa8c", "#16191e"),
    "post-transition metal": ("post", "Постпереходные", "#50fa7b", "#16191e"),
    "metalloid": ("metalloid", "Полуметаллы", "#8be9fd", "#16191e"),
    "diatomic nonmetal": ("nonmetal", "Неметаллы", "#bd93f9", "#16191e"),
    "polyatomic nonmetal": ("nonmetal", "Неметаллы", "#bd93f9", "#16191e"),
    "noble gas": ("noble", "Благородные газы", "#4c6ef5", "#ffffff"),
    "lanthanide": ("lanthanide", "Лантаноиды", "#ff79c6", "#16191e"),
    "actinide": ("actinide", "Актиноиды", "#d6acff", "#16191e"),
}

CSS = b"""
window { background-color: #16191e; color: #f8f8f2; }
button.el { background-image: none; padding: 1px; border-radius: 4px; border: 1px solid #0f1216; font-weight: bold; font-size: 10px; transition: all 120ms ease; }
button.el:hover { border: 2px solid #ffffff; }
button.dimmed { opacity: 0.22; }
button.hi { border: 2px solid #00ffcc; box-shadow: 0 0 6px #00ffcc; }
.alkali { background-color: #ff5555; color: #16191e; }
.alkaline { background-color: #ffb86c; color: #16191e; }
.transition { background-color: #f1fa8c; color: #16191e; }
.post { background-color: #50fa7b; color: #16191e; }
.metalloid { background-color: #8be9fd; color: #16191e; }
.nonmetal { background-color: #bd93f9; color: #16191e; }
.noble { background-color: #4c6ef5; color: #ffffff; }
.lanthanide { background-color: #ff79c6; color: #16191e; }
.actinide { background-color: #d6acff; color: #16191e; }
.unknown { background-color: #44475a; color: #f8f8f2; }
label.info { background-color: #0f1216; border: 1px solid #478061; border-radius: 7px; padding: 7px 10px; color: #f8f8f2; font-size: 12px; }
entry.search { background-color: #0f1216; background-image: none; color: #00ffcc; border: 1px solid #478061; border-radius: 7px; padding: 4px 8px; font-weight: bold; }
button.leg { background-image: none; padding: 3px 7px; border-radius: 5px; border: 1px solid #2c3542; font-size: 10.5px; font-weight: bold; }
"""

def calc_formula(expr):
    tokens = re.findall(r"([A-Z][a-z]?)(\d*)", expr.strip())
    if not tokens or "".join(s + n for s, n in tokens) != expr.strip():
        return None
    total = 0.0
    syms = set()
    for sym, cnt in tokens:
        el = BY_SYM.get(sym)
        if not el:
            return None
        total += float(el["atomic_mass"]) * (int(cnt) if cnt else 1)
        syms.add(sym)
    return total, syms

class App(Gtk.Window):
    def __init__(self):
        super().__init__(title="Таблица Менделеева • Obsidian21")
        self.set_default_size(1160, 540)
        self.set_position(Gtk.WindowPosition.CENTER)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.cards = []
        self.active_cat = None

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        self.add(vbox)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.info = Gtk.Label(xalign=0.0)
        self.info.get_style_context().add_class("info")
        self.info.set_markup("<b>Наведи на элемент</b> или введи формулу справа (например, <b>H2SO4</b>, <b>Fe</b>, <b>Gold</b>)  <i>[Esc — выход]</i>")
        top.pack_start(self.info, True, True, 0)

        self.ent = Gtk.Entry()
        self.ent.set_placeholder_text("🔍 Поиск / Формула (H2O)...")
        self.ent.set_width_chars(22)
        self.ent.get_style_context().add_class("search")
        self.ent.connect("changed", self.on_search)
        top.pack_end(self.ent, False, False, 0)
        vbox.pack_start(top, False, False, 0)

        grid = Gtk.Grid(row_spacing=3, column_spacing=3, column_homogeneous=True, row_homogeneous=True)
        vbox.pack_start(grid, True, True, 0)

        for el in elements:
            num = el.get("number", 0)
            sym = el.get("symbol", "")
            col = el.get("xpos", 1) - 1
            row = el.get("ypos", 1) - 1
            cat_raw = el.get("category", "")
            css_cls, _, _, _ = CAT_MAP.get(cat_raw, ("unknown", cat_raw, "#44475a", "#f8f8f2"))

            btn = Gtk.Button()
            ctx = btn.get_style_context()
            ctx.add_class("el")
            ctx.add_class(css_cls)

            lbl = Gtk.Label(justify=Gtk.Justification.CENTER)
            lbl.set_markup(f"<span size='xx-small'>{num}</span>\n<b>{sym}</b>")
            btn.add(lbl)
            btn.connect("clicked", self.show_el, el)
            btn.connect("enter-notify-event", lambda w, e, x=el: self.show_el(w, x))
            grid.attach(btn, col, row, 1, 1)
            self.cards.append((btn, css_cls, el))

        leg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        b_all = Gtk.Button(label="Все (118)")
        b_all.get_style_context().add_class("leg")
        b_all.get_style_context().add_class("unknown")
        b_all.connect("clicked", lambda *_: self.filter_cat(None))
        leg.pack_start(b_all, True, True, 0)

        seen = set()
        for _, (css_cls, ru_name, _, _) in CAT_MAP.items():
            if css_cls in seen:
                continue
            seen.add(css_cls)
            b = Gtk.Button(label=ru_name)
            b.get_style_context().add_class("leg")
            b.get_style_context().add_class(css_cls)
            b.connect("clicked", lambda _, c=css_cls: self.filter_cat(c))
            leg.pack_start(b, True, True, 0)
        vbox.pack_start(leg, False, False, 0)

        self.connect("key-press-event", lambda w, e: self.close() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("destroy", Gtk.main_quit)

    def filter_cat(self, cat):
        self.active_cat = None if self.active_cat == cat else cat
        for btn, css_cls, _ in self.cards:
            ctx = btn.get_style_context()
            ctx.remove_class("hi")
            if self.active_cat and css_cls != self.active_cat:
                ctx.add_class("dimmed")
            else:
                ctx.remove_class("dimmed")

    def on_search(self, entry):
        q = entry.get_text().strip()
        for btn, _, _ in self.cards:
            btn.get_style_context().remove_class("dimmed")
            btn.get_style_context().remove_class("hi")
        if not q:
            return
        res = calc_formula(q)
        if res:
            mass, syms = res
            self.info.set_markup(f"🧪 Формула <b><span foreground='#00ffcc'>{q}</span></b>  |  Молярная масса: <b><span foreground='#50fa7b'>{mass:.3f} г/моль</span></b>")
            for btn, _, el in self.cards:
                if el.get("symbol") in syms:
                    btn.get_style_context().add_class("hi")
                else:
                    btn.get_style_context().add_class("dimmed")
            return
        ql = q.lower()
        found = None
        for btn, _, el in self.cards:
            match = (ql == el.get("symbol", "").lower() or ql in el.get("name", "").lower() or ql == str(el.get("number", "")))
            if match:
                btn.get_style_context().add_class("hi")
                if not found:
                    found = el
            else:
                btn.get_style_context().add_class("dimmed")
        if found:
            self.show_el(None, found)

    def show_el(self, w, el):
        cat_raw = el.get("category", "")
        _, cat_ru, _, _ = CAT_MAP.get(cat_raw, ("unknown", cat_raw, "#44475a", "#f8f8f2"))
        melt = f"{el.get('melt') - 273.15:.1f} °C" if el.get("melt") is not None else "—"
        boil = f"{el.get('boil') - 273.15:.1f} °C" if el.get("boil") is not None else "—"
        en = el.get("electronegativity_pauling") or "—"
        self.info.set_markup(
            f"<b><span foreground='#50fa7b'>{el.get('number')}. {el.get('name')} ({el.get('symbol')})</span></b> — <i>{cat_ru}</i>  |  "
            f"Масса: <b>{el.get('atomic_mass')}</b>  |  Плотн.: <b>{el.get('density') or '—'}</b>  |  "
            f"Тпл: <b>{melt}</b>  |  Ткип: <b>{boil}</b>  |  ЭО: <b>{en}</b>  |  <b>{el.get('electron_configuration_semantic', '')}</b>"
        )

win = App()
win.show_all()
Gtk.main()
