#!/usr/bin/env python3
import os, time; os.environ["TZ"] = "Europe/Moscow"; time.tzset()
import calendar, math, os
from datetime import datetime, date, timedelta
from itertools import islice
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo

DB_PATH = os.path.expanduser("~/.local/share/calendar_db/db.txt")

MONTHS_RU = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"
]

HOLIDAYS = {
    (1, 1): "Новый год", (1, 2): "Новый год", (1, 3): "Новый год",
    (1, 4): "Новый год", (1, 5): "Новый год", (1, 6): "Новый год",
    (1, 7): "Рождество Христово", (1, 8): "Новый год",
    (2, 23): "День защитника Отечества",
    (3, 8): "Международный женский день",
    (5, 1): "Праздник Весны и Труда",
    (5, 9): "День Победы",
    (6, 12): "День России",
    (11, 4): "День народного единства",
}

VEDIC_16 = [
    "", "१", "२", "३", "४", "५", "६", "७", "८",
    "९", "१०", "११", "१२", "१३", "१४", "१५", "१६"
]

SLAVIC_SHORTS = [
    "", "Паб", "Веч", "Нич", "Аус", "Зау", "Зтр", "Утр", "Поу",
    "Обд", "Поб", "Пдн", "Одн", "Сва", "Уст", "Рад", "Зан"
]

CSS = b"""
window {
    background-color: rgba(24, 28, 32, 0.84);
    border: 1px solid rgba(71, 128, 97, 0.75);
    border-radius: 14px;
}
label.cal_title {
    color: #74aeab;
    font-weight: bold;
    font-size: 11pt;
}
label.cal_wd {
    color: #74aeab;
    font-weight: bold;
    font-size: 9pt;
}
label.day_base {
    color: #74aeab;
    font-size: 9.5pt;
    padding: 2px 5px;
}
label.day_shift {
    color: #ffb703;
    font-weight: bold;
    font-size: 9.5pt;
    padding: 2px 5px;
}
label.day_holiday {
    color: #00ff55;
    font-weight: bold;
    font-size: 9.5pt;
    padding: 2px 5px;
}
label.day_today {
    color: #ff3333;
    font-weight: bold;
    font-size: 10pt;
    border: 1px solid rgba(255, 51, 51, 0.7);
    border-radius: 5px;
    padding: 1px 4px;
}
label.mode_hint {
    color: #74aeab;
    font-size: 8pt;
}
"""

def load_start_date():
    try:
        with open(DB_PATH, encoding="utf-8") as f:
            line = f.readline().strip()
        if line:
            parts = line.split("-")
            y = int(next(islice(parts, 0, 1)))
            m = int(next(islice(parts, 1, 2)))
            d = int(next(islice(parts, 2, 3)))
            return date(y, m, d)
    except Exception:
        pass
    return None

def save_start_date(y, m, d):
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with open(DB_PATH, "w", encoding="utf-8") as f:
        f.write(f"{y}-{m}-{d}\n")

def clear_start_date():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with open(DB_PATH, "w", encoding="utf-8") as f:
        f.write("")

ASSIA_MONTHS = [
    ("Рамхатъ", 41), ("Айлѣтъ", 40), ("Бейлѣтъ", 41),
    ("Гэйлѣтъ", 40), ("Дайлѣтъ", 41), ("Элѣтъ", 40),
    ("Вэйлѣтъ", 41), ("Хейлѣтъ", 40), ("Тайлетъ", 41)
]
ASSIA_WD = ["Пн", "Вт", "Тр", "Чт", "Пт", "Шс", "См", "Ос", "Нд"]

def gregorian_to_assia(d):
    ny = date(d.year, 9, 22)
    if d >= ny:
        leto = d.year + 5509
        days_since = (d - ny).days
    else:
        leto = d.year + 5508
        days_since = (d - date(d.year - 1, 9, 22)).days
    rem = days_since
    m_idx = 0
    for idx, (_name, mlen) in enumerate(ASSIA_MONTHS):
        if rem < mlen:
            m_idx = idx
            break
        rem -= mlen
    else:
        m_idx = 8
        rem = min(rem, 40)
    a_day = rem + 1
    first_wd = (days_since - rem) % 9
    return leto, m_idx, a_day, first_wd

class UssmClockCalDesklet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("USSM Clock & Shift Calendar")
        self.set_decorated(False)
        self.set_deletable(False)
        self.connect("delete-event", lambda w, e: True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_accept_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.set_keep_below(True)
        self.stick()
        self.set_resizable(False)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)
        self.set_app_paintable(True)

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        now = datetime.now()
        self.view_year = now.year
        self.view_month = now.month
        self.last_day = now.day
        self.assia_mode = False

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_left(14)
        root.set_margin_right(12)
        self.add(root)

        cal_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cal_box.set_valign(Gtk.Align.CENTER)
        root.pack_start(cal_box, False, False, 0)

        title_eb = Gtk.EventBox()
        title_eb.set_visible_window(True)
        title_eb.set_tooltip_text("ЛКМ: следующий месяц | ПКМ: предыдущий месяц | СКМ: сегодня")
        title_eb.connect("button-press-event", self.on_title_click)
        self.lbl_month = Gtk.Label()
        self.lbl_month.get_style_context().add_class("cal_title")
        title_eb.add(self.lbl_month)
        cal_box.pack_start(title_eb, False, False, 2)

        self.grid = Gtk.Grid()
        self.grid.set_column_spacing(5)
        self.grid.set_row_spacing(3)
        cal_box.pack_start(self.grid, False, False, 0)

        clock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        clock_box.set_valign(Gtk.Align.CENTER)
        root.pack_start(clock_box, False, False, 0)

        clock_eb = Gtk.EventBox()
        clock_eb.set_visible_window(True)
        clock_eb.set_tooltip_text("Клик по центру оси стрелок: переключить 12 ч (Вавилон) ↔ 16 ч (Ассия)")
        clock_box.pack_start(clock_eb, False, False, 0)

        self.darea = Gtk.DrawingArea()
        self.darea.set_size_request(192, 192)
        self.darea.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.darea.connect("button-press-event", self.on_clock_click)
        self.darea.connect("draw", self.on_draw_clock)
        clock_eb.add(self.darea)

        self.lbl_mode = Gtk.Label(label="Вавилон • 12 ч")
        self.lbl_mode.get_style_context().add_class("mode_hint")
        clock_box.pack_start(self.lbl_mode, False, False, 0)

        self.rebuild_calendar()
        self.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
        self.show_all()

        mon = screen.get_primary_monitor()
        geom = screen.get_monitor_workarea(mon)
        w, h = self.get_size()
        self.move(geom.x + geom.width - w - 24, geom.y + 18)

        GLib.timeout_add(1000, self.on_tick)

        self.connect("size-allocate", self.on_size_alloc)

    def on_size_alloc(self, _widget, alloc):
        scr = self.get_screen()
        geom = scr.get_monitor_workarea(scr.get_primary_monitor())
        target_x = geom.x + geom.width - alloc.width - 24
        target_y = geom.y + 18
        cur_x, cur_y = self.get_position()
        if abs(cur_x - target_x) > 1 or abs(cur_y - target_y) > 1:
            self.move(target_x, target_y)

    def on_title_click(self, _widget, event):
        if event.button == 1:
            self.view_month += 1
            if self.view_month > 12:
                self.view_month = 1
                self.view_year += 1
            self.rebuild_calendar()
        elif event.button == 3:
            self.view_month -= 1
            if self.view_month < 1:
                self.view_month = 12
                self.view_year -= 1
            self.rebuild_calendar()
        elif event.button == 2:
            now = datetime.now()
            self.view_year = now.year
            self.view_month = now.month
            self.rebuild_calendar()

    def on_day_click(self, _widget, event, day):
        if event.button == 1:
            save_start_date(self.view_year, self.view_month, day)
            self.rebuild_calendar()
        elif event.button == 3:
            clear_start_date()
            self.rebuild_calendar()

    def on_clock_click(self, widget, event):
        if event.button == 1:
            w = widget.get_allocated_width() or 192
            h = widget.get_allocated_height() or 192
            dist = ((event.x - w / 2.0) ** 2 + (event.y - h / 2.0) ** 2) ** 0.5
            if dist <= 34.0:
                self.assia_mode = not self.assia_mode
                self.lbl_mode.set_text("Ассия • 16 ч" if self.assia_mode else "Вавилон • 12 ч")
                self.rebuild_calendar()
                self.darea.queue_draw()
                return True

    def rebuild_calendar(self):
        for child in self.grid.get_children():
            self.grid.remove(child)

        if self.assia_mode:
            real_t = date.today()
            start_d = load_start_date()
            leto, m_idx, cur_aday, first_wd = gregorian_to_assia(real_t)
            m_name, m_len = ASSIA_MONTHS[m_idx]
            self.lbl_month.set_text(f"{m_name} • Лето {leto}")

            for col, wd in enumerate(ASSIA_WD):
                lbl = Gtk.Label(label=wd)
                lbl.get_style_context().add_class("cal_wd")
                self.grid.attach(lbl, col, 0, 1, 1)

            ny = date(real_t.year, 9, 22) if real_t >= date(real_t.year, 9, 22) else date(real_t.year - 1, 9, 22)
            month_offset = sum(x[1] for x in ASSIA_MONTHS[:m_idx])

            for d_num in range(1, m_len + 1):
                pos = first_wd + (d_num - 1)
                r_idx = (pos // 9) + 1
                c_idx = pos % 9
                cell_d = ny + timedelta(days=month_offset + d_num - 1)

                is_shift = False
                if start_d is not None and ((cell_d - start_d).days % 4) in (0, 1):
                    is_shift = True

                lbl = Gtk.Label(label=f"{d_num:2d}")
                sc = lbl.get_style_context()
                if cell_d == real_t:
                    sc.add_class("day_today")
                elif is_shift:
                    sc.add_class("day_shift")
                else:
                    sc.add_class("day_base")

                eb = Gtk.EventBox()
                eb.set_visible_window(True)
                tip = f"{d_num} {m_name}, Лето {leto} ({cell_d.strftime('%d.%m.%Y')})"
                if is_shift:
                    tip += "\n🛠 Рабочая смена (2/2)"
                eb.set_tooltip_text(tip)
                eb.add(lbl)
                self.grid.attach(eb, c_idx, r_idx, 1, 1)

            self.grid.show_all()
            return

        m_name = next(islice(MONTHS_RU, self.view_month, self.view_month + 1))
        self.lbl_month.set_text(f"{m_name} {self.view_year}")

        for col, wd in enumerate(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]):
            lbl = Gtk.Label(label=wd)
            lbl.get_style_context().add_class("cal_wd")
            self.grid.attach(lbl, col, 0, 1, 1)

        real_t = date.today()
        start_d = load_start_date()
        cal = calendar.monthcalendar(self.view_year, self.view_month)

        for r_idx, week in enumerate(cal, start=1):
            for c_idx, day in enumerate(week):
                if day == 0:
                    self.grid.attach(Gtk.Label(label=" "), c_idx, r_idx, 1, 1)
                    continue

                cell_d = date(self.view_year, self.view_month, day)
                hol_name = HOLIDAYS.get((self.view_month, day))
                is_shift = False
                if start_d is not None:
                    diff = (cell_d - start_d).days
                    cyc = diff % 4
                    if cyc == 0 or cyc == 1:
                        is_shift = True

                lbl = Gtk.Label(label=f"{day:2d}")
                sc = lbl.get_style_context()

                if cell_d == real_t:
                    sc.add_class("day_today")
                elif hol_name:
                    sc.add_class("day_holiday")
                elif is_shift:
                    sc.add_class("day_shift")
                else:
                    sc.add_class("day_base")

                eb = Gtk.EventBox()
                eb.set_visible_window(True)
                tip_parts = []
                if hol_name:
                    tip_parts.append(f"🎉 {hol_name}")
                if is_shift:
                    tip_parts.append("🛠 Рабочая смена (2/2)")
                tip_parts.append("ЛКМ: старт смен с этого дня | ПКМ: сбросить смены")
                eb.set_tooltip_text("\n".join(tip_parts))
                eb.connect("button-press-event", self.on_day_click, day)
                eb.add(lbl)
                self.grid.attach(eb, c_idx, r_idx, 1, 1)

        self.grid.show_all()

    def on_draw_clock(self, widget, cr):
        now = datetime.now()
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        x, y = w / 2.0, h / 2.0
        r = min(x, y) - 10.0

        cr.set_source_rgb(0.45, 0.68, 0.67)
        cr.set_line_width(2.0)
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.stroke()

        for i in range(1, 61):
            ang = i * math.pi / 30.0
            dot_r = 2.0 if i % 5 == 0 else 0.8
            cr.arc(x + r * 0.95 * math.sin(ang), y - r * 0.95 * math.cos(ang), dot_r, 0, 2 * math.pi)
            cr.fill()

        layout = PangoCairo.create_layout(cr)

        if self.assia_mode:
            for i in range(1, 17):
                ang = i * math.pi / 8.0
                v_dig = next(islice(VEDIC_16, i, i + 1))
                layout.set_markup(f"<span font='Samanata 12' color='#ffcf73'>{v_dig}</span>", -1)
                _, ext = layout.get_pixel_extents()
                tx = x + r * 0.82 * math.sin(ang) - ext.width / 2.0
                ty = y - r * 0.82 * math.cos(ang) - ext.height / 2.0
                cr.move_to(tx, ty)
                PangoCairo.show_layout(cr, layout)

                s_txt = next(islice(SLAVIC_SHORTS, i, i + 1))
                layout.set_markup(f"<span font='Sans Bold 7.5' color='#73aeab'>{s_txt}</span>", -1)
                _, ext2 = layout.get_pixel_extents()
                tx2 = x + r * 0.58 * math.sin(ang) - ext2.width / 2.0
                ty2 = y - r * 0.58 * math.cos(ang) - ext2.height / 2.0
                cr.move_to(tx2, ty2)
                PangoCairo.show_layout(cr, layout)
        else:
            for i in range(1, 13):
                ang = i * math.pi / 6.0
                v_dig = next(islice(VEDIC_16, i, i + 1))
                layout.set_markup(f"<span font='Samanata 13' color='#ffcf73'>{v_dig}</span>", -1)
                _, ext = layout.get_pixel_extents()
                tx = x + r * 0.84 * math.sin(ang) - ext.width / 2.0
                ty = y - r * 0.84 * math.cos(ang) - ext.height / 2.0
                cr.move_to(tx, ty)
                PangoCairo.show_layout(cr, layout)

                layout.set_markup(f"<span font='Sans 9' color='#73aeab'>{i}</span>", -1)
                _, ext2 = layout.get_pixel_extents()
                tx2 = x + r * 0.61 * math.sin(ang) - ext2.width / 2.0
                ty2 = y - r * 0.61 * math.cos(ang) - ext2.height / 2.0
                cr.move_to(tx2, ty2)
                PangoCairo.show_layout(cr, layout)

        def draw_hand(ang, length, width_px, rc, gc, bc):
            cr.set_source_rgb(rc, gc, bc)
            cr.set_line_width(width_px)
            cr.set_line_cap(1)
            cr.move_to(x, y)
            cr.line_to(x + length * math.sin(ang), y - length * math.cos(ang))
            cr.stroke()

        if self.assia_mode:
            sec = now.second + now.microsecond / 1000000.0
            tot_sec = now.hour * 3600 + now.minute * 60 + sec
            shifted = (tot_sec - 64800) if tot_sec >= 64800 else (tot_sec + 21600)
            draw_hand((shifted / 86400.0) * 2 * math.pi, r * 0.50, 4.5, 0.45, 0.68, 0.67)
            draw_hand(((shifted % 5400) / 5400.0) * 2 * math.pi, r * 0.76, 2.8, 0.45, 0.68, 0.67)
        else:
            draw_hand((now.hour + now.minute / 60.0) * math.pi / 6.0, r * 0.50, 4.5, 0.45, 0.68, 0.67)
            sec = now.second + now.microsecond / 1000000.0
            draw_hand((now.minute + sec / 60.0) * math.pi / 30.0, r * 0.78, 2.8, 0.45, 0.68, 0.67)

        draw_hand(sec * math.pi / 30.0, r * 0.88, 1.4, 1.0, 0.3, 0.3)

        cr.set_source_rgb(0.45, 0.68, 0.67)
        cr.arc(x, y, 4.0, 0, 2 * math.pi)
        cr.fill()

    def on_tick(self):
        now = datetime.now()
        if now.day != self.last_day:
            self.last_day = now.day
            self.view_year = now.year
            self.view_month = now.month
            self.rebuild_calendar()
        self.darea.queue_draw()
        return True

win = UssmClockCalDesklet()
win.connect("destroy", Gtk.main_quit)
Gtk.main()
