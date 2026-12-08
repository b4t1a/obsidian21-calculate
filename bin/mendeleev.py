#!/usr/bin/env python3
import json, os, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

DATA_FILE = os.path.expanduser("~/.local/share/elements.json")
elements = json.load(open(DATA_FILE, encoding="utf-8")).get("elements", [])

CAT_MAP = {
    "alkali metal": ("alkali", "Щелочной металл"),
    "alkaline earth metal": ("alkaline", "Щёлочноземельный металл"),
    "transition metal": ("transition", "Переходный металл"),
    "post-transition metal": ("post", "Постпереходный металл"),
    "metalloid": ("metalloid", "Полуметалл"),
    "diatomic nonmetal": ("nonmetal", "Неметалл"),
    "polyatomic nonmetal": ("nonmetal", "Неметалл"),
    "noble gas": ("noble", "Благородный газ"),
    "lanthanide": ("lanthanide", "Лантаноид"),
    "actinide": ("actinide", "Актиноид"),
}

CSS = b"""
window { background-color: #282a36; color: #f8f8f2; }
button.el { padding: 1px; border-radius: 3px; border: 1px solid #1e1f29; color: #282a36; font-weight: bold; font-size: 10px; }
button.el:hover { border: 1px solid #ffffff; }
.alkali { background-color: #ff5555; }
.alkaline { background-color: #ffb86c; }
.transition { background-color: #f1fa8c; }
.post { background-color: #50fa7b; }
.metalloid { background-color: #8be9fd; }
.nonmetal { background-color: #bd93f9; }
.noble { background-color: #6272a4; color: #f8f8f2; }
.lanthanide { background-color: #ff79c6; }
.actinide { background-color: #d6acff; }
.unknown { background-color: #44475a; color: #f8f8f2; }
label.info { background-color: #1e1f29; border: 1px solid #44475a; border-radius: 5px; padding: 6px; color: #f8f8f2; font-size: 12px; }
"""

class App(Gtk.Window):
    def __init__(self):
        super().__init__(title="Таблица Менделеева")
        self.set_default_size(1120, 480)
        self.set_position(Gtk.WindowPosition.CENTER)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=6)
        self.add(vbox)

        self.info = Gtk.Label(xalign=0.0)
        self.info.get_style_context().add_class("info")
        self.info.set_markup("<b>Наведи или нажми на элемент</b>  <i>(Esc — закрыть)</i>")
        vbox.pack_start(self.info, False, False, 0)

        grid = Gtk.Grid(row_spacing=2, column_spacing=2, column_homogeneous=True, row_homogeneous=True)
        vbox.pack_start(grid, True, True, 0)

        for el in elements:
            num = el.get("number", 0)
            sym = el.get("symbol", "")
            col = el.get("xpos", 1) - 1
            row = el.get("ypos", 1) - 1
            cat_raw = el.get("category", "")
            css_cls, _ = CAT_MAP.get(cat_raw, ("unknown", cat_raw))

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

        self.connect("key-press-event", lambda w, e: self.close() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("destroy", Gtk.main_quit)

    def show_el(self, w, el):
        cat_raw = el.get("category", "")
        _, cat_ru = CAT_MAP.get(cat_raw, ("unknown", cat_raw))
        melt = f"{el.get('melt') - 273.15:.1f} °C" if el.get("melt") is not None else "—"
        boil = f"{el.get('boil') - 273.15:.1f} °C" if el.get("boil") is not None else "—"
        self.info.set_markup(
            f"<b><span foreground='#50fa7b'>{el.get('number')}. {el.get('name')} ({el.get('symbol')})</span></b> — <i>{cat_ru}</i>  |  "
            f"Масса: <b>{el.get('atomic_mass')}</b>  |  Плотн.: <b>{el.get('density') or '—'}</b>  |  "
            f"Тпл: <b>{melt}</b>  |  Ткип: <b>{boil}</b>  |  <b>{el.get('electron_configuration_semantic', '')}</b>"
        )

win = App()
win.show_all()
Gtk.main()
