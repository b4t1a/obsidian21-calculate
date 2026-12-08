#!/usr/bin/env python3
import gi, math
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

CATEGORIES = {
    "Длина": {
        "Метр (м)": 1.0,
        "Километр (км)": 1000.0,
        "Сантиметр (см)": 0.01,
        "Миллиметр (мм)": 0.001,
        "Микрометр (мкм)": 1e-6,
        "Дюйм (in)": 0.0254,
        "Фут (ft)": 0.3048,
        "Ярд (yd)": 0.9144,
        "Миля сухопутная (mi)": 1609.344,
        "Морская миля (nmi)": 1852.0,
    },
    "Масса": {
        "Килограмм (кг)": 1.0,
        "Грамм (г)": 0.001,
        "Миллиграмм (мг)": 1e-6,
        "Тонна (т)": 1000.0,
        "Центнер (ц)": 100.0,
        "Фунт (lb)": 0.45359237,
        "Унция (oz)": 0.028349523125,
        "Тройская унция (ozt)": 0.0311034768,
        "Карат (ct)": 0.0002,
    },
    "Давление": {
        "мм рт. ст. (Torr)": 133.322368,
        "Паскаль (Па)": 1.0,
        "Килопаскаль (кПа)": 1000.0,
        "Мегапаскаль (МПа)": 1e6,
        "Бар (bar)": 100000.0,
        "Миллибар / гПа (мбар)": 100.0,
        "Атмосфера физ. (атм)": 101325.0,
        "Атмосфера техн. (кгс/см²)": 98066.5,
        "Фунт на кв. дюйм (PSI)": 6894.757,
    },
    "Объём": {
        "Литр (л)": 1.0,
        "Миллилитр / см³ (мл)": 0.001,
        "Кубометр (м³)": 1000.0,
        "Галлон США (gal)": 3.785411784,
        "Пинта США (pt)": 0.473176473,
        "Баррель нефтяной (bbl)": 158.987294928,
    },
    "Площадь": {
        "Кв. метр (м²)": 1.0,
        "Кв. километр (км²)": 1e6,
        "Кв. сантиметр (см²)": 0.0001,
        "Гектар (га)": 10000.0,
        "Сотка / ар (а)": 100.0,
        "Акр (ac)": 4046.8564224,
    },
    "Скорость": {
        "км/ч": 1.0 / 3.6,
        "м/с": 1.0,
        "Узел (kn)": 1852.0 / 3600.0,
        "Миль/ч (mph)": 1609.344 / 3600.0,
        "Мах (у земли)": 340.29,
    },
    "Энергия и мощность": {
        "Джоуль (Дж)": 1.0,
        "Килоджоуль (кДж)": 1000.0,
        "Калория (кал)": 4.184,
        "Килокалория (ккал)": 4184.0,
        "Ватт-час (Вт·ч)": 3600.0,
        "Киловатт-час (кВт·ч)": 3.6e6,
    },
    "Информация": {
        "Байт (Б)": 1.0,
        "Бит (бит)": 0.125,
        "Килобайт (КБ, 1024)": 1024.0,
        "Мегабайт (МБ, 1024²)": 1024.0 ** 2,
        "Гигабайт (ГБ, 1024³)": 1024.0 ** 3,
        "Терабайт (ТБ, 1024⁴)": 1024.0 ** 4,
    },
    "Температура": {
        "Градус Цельсия (°C)": "C",
        "Градус Фаренгейта (°F)": "F",
        "Кельвин (K)": "K",
    },
}

CSS = b"""
window { background-color: #282a36; color: #f8f8f2; }
entry, combobox button { background-color: #1e1f29; color: #f8f8f2; border: 1px solid #44475a; border-radius: 4px; padding: 6px; font-size: 13px; }
entry:focus { border-color: #bd93f9; }
label.title { color: #8be9fd; font-weight: bold; font-size: 13px; }
label.res { background-color: #1e1f29; border: 1px solid #44475a; border-radius: 5px; padding: 8px; color: #50fa7b; font-size: 13px; }
button.swap { background-color: #44475a; color: #f8f8f2; border-radius: 4px; padding: 4px 10px; font-weight: bold; }
button.swap:hover { background-color: #6272a4; }
"""

class ConverterApp(Gtk.Window):
    def __init__(self):
        super().__init__(title="Конвертер величин и калькулятор")
        self.set_default_size(560, 420)
        self.set_position(Gtk.WindowPosition.CENTER)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        self.add(vbox)

        # Выбор категории
        hbox_cat = Gtk.Box(spacing=8)
        lbl_cat = Gtk.Label(label="Категория:")
        lbl_cat.get_style_context().add_class("title")
        self.cb_cat = Gtk.ComboBoxText()
        for cat in CATEGORIES:
            self.cb_cat.append_text(cat)
        self.cb_cat.set_active(0)
        hbox_cat.pack_start(lbl_cat, False, False, 0)
        hbox_cat.pack_start(self.cb_cat, True, True, 0)
        vbox.pack_start(hbox_cat, False, False, 0)

        # Поле ввода (поддерживает арифметику: 25*2.54 или 755*133.32)
        self.entry = Gtk.Entry()
        self.entry.set_text("1")
        self.entry.set_placeholder_text("Введите число или выражение (например: 100 / 3.6)")
        vbox.pack_start(self.entry, False, False, 0)

        # Из -> В + кнопка обмена
        hbox_units = Gtk.Box(spacing=6)
        self.cb_from = Gtk.ComboBoxText()
        self.btn_swap = Gtk.Button(label="⇄")
        self.btn_swap.get_style_context().add_class("swap")
        self.cb_to = Gtk.ComboBoxText()
        hbox_units.pack_start(self.cb_from, True, True, 0)
        hbox_units.pack_start(self.btn_swap, False, False, 0)
        hbox_units.pack_start(self.cb_to, True, True, 0)
        vbox.pack_start(hbox_units, False, False, 0)

        # Главный результат и сводка по всем единицам категории
        self.lbl_main = Gtk.Label(xalign=0.0)
        self.lbl_main.set_selectable(True)
        self.lbl_main.get_style_context().add_class("res")
        vbox.pack_start(self.lbl_main, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.lbl_all = Gtk.Label(xalign=0.0, yalign=0.0)
        self.lbl_all.set_selectable(True)
        scroll.add(self.lbl_all)
        vbox.pack_start(scroll, True, True, 0)

        self.cb_cat.connect("changed", self.on_cat_changed)
        self.cb_from.connect("changed", self.recalc)
        self.cb_to.connect("changed", self.recalc)
        self.entry.connect("changed", self.recalc)
        self.btn_swap.connect("clicked", self.on_swap)
        self.connect("key-press-event", lambda w, e: self.close() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("destroy", Gtk.main_quit)

        self.on_cat_changed(None)

    def on_cat_changed(self, _):
        cat = self.cb_cat.get_active_text()
        units = list(CATEGORIES.get(cat, {}).keys())
        self.cb_from.remove_all()
        self.cb_to.remove_all()
        for u in units:
            self.cb_from.append_text(u)
            self.cb_to.append_text(u)
        self.cb_from.set_active(0)
        self.cb_to.set_active(1 if len(units) > 1 else 0)
        self.recalc()

    def on_swap(self, _):
        i1 = self.cb_from.get_active()
        i2 = self.cb_to.get_active()
        self.cb_from.set_active(i2)
        self.cb_to.set_active(i1)

    def convert_temp(self, val, u_from, u_to):
        c = val if u_from == "C" else ((val - 32.0) * 5.0 / 9.0 if u_from == "F" else val - 273.15)
        if u_to == "C":
            return c
        if u_to == "F":
            return c * 9.0 / 5.0 + 32.0
        return c + 273.15

    def recalc(self, *_):
        cat = self.cb_cat.get_active_text()
        u_from = self.cb_from.get_active_text()
        u_to = self.cb_to.get_active_text()
        if not cat or not u_from or not u_to:
            return
        raw = self.entry.get_text().strip().replace(",", ".")
        try:
            allowed = {k: getattr(math, k) for k in ("sin", "cos", "tan", "sqrt", "pi", "e", "log10")}
            val = float(eval(raw, {"__builtins__": None}, allowed)) if raw else 0.0
        except Exception:
            self.lbl_main.set_markup("<span foreground='#ff5555'>Ошибка в выражении</span>")
            return

        units = CATEGORIES.get(cat, {})
        all_lines = []
        if cat == "Температура":
            res = self.convert_temp(val, units[u_from], units[u_to])
            for name, code in units.items():
                v = self.convert_temp(val, units[u_from], code)
                all_lines.append(f"  • {name}: <b>{v:.4g}</b>")
        else:
            base = val * units[u_from]
            res = base / units[u_to]
            for name, factor in units.items():
                v = base / factor
                all_lines.append(f"  • {name}: <b>{v:.6g}</b>")

        self.lbl_main.set_markup(f"<b>{val:.6g}</b> {u_from}  =  <b><span size='large'>{res:.6g}</span></b> {u_to}")
        self.lbl_all.set_markup("\n".join(all_lines))

win = ConverterApp()
win.show_all()
Gtk.main()
