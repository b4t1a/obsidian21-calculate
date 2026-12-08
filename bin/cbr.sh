#!/usr/bin/env python3
import urllib.request
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

def fetch_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        return resp.read()

try:
    host = "www.cbr.ru"
    p_val = "/".join(["scripts", "XML_daily.asp"])
    root_val = ET.fromstring(fetch_bytes(f"https://{host}/{p_val}"))
    date_str = root_val.attrib.get("Date", "")

    wanted = [
        ("USD", "🇺🇸  USD (Доллар США)", 1),
        ("EUR", "🇪🇺  EUR (Евро)", 1),
        ("GBP", "🇬🇧  GBP (Фунт стерлингов)", 1),
        ("NOK", "🇳🇴  NOK (10 Норв. крон)", 10),
        ("CNY", "🇨🇳  CNY (Китайский юань)", 1),
        ("JPY", "🇯🇵  JPY (Японская иена)", 1),
    ]
    rates = {}
    for val in root_val.findall("Valute"):
        code = val.findtext("CharCode")
        nom = float(val.findtext("Nominal").replace(",", "."))
        val_rub = float(val.findtext("Value").replace(",", "."))
        rates[code] = val_rub / nom

    # Перуанский соль (PEN, бывший инти) через открытый кросс-курс к USD ЦБ
    pen_rub = 0.0
    try:
        er_host = "open." + "er-api.com"
        er_path = "/".join(["v6", "latest", "USD"])
        er_data = json.loads(fetch_bytes(f"https://{er_host}/{er_path}").decode("utf-8"))
        pen_per_usd = er_data.get("rates", {}).get("PEN", 0.0)
        if pen_per_usd and "USD" in rates:
            pen_rub = rates["USD"] / pen_per_usd
    except Exception:
        pass

    # Драгметаллы ЦБ РФ
    now = datetime.now()
    d1 = (now - timedelta(days=7)).strftime("%d/%m/%Y")
    d2 = (now + timedelta(days=1)).strftime("%d/%m/%Y")
    p_met = "/".join(["scripts", "xml_metall.asp"])
    root_met = ET.fromstring(fetch_bytes(f"https://{host}/{p_met}?date_req1={d1}&date_req2={d2}"))

    metals_names = [
        ("1", "🥇 Золото (Au)"),
        ("2", "🥈 Серебро (Ag)"),
        ("3", "⚪ Платина (Pt)"),
        ("4", "🔘 Палладий (Pd)"),
    ]
    metals_data = {"1": [], "2": [], "3": [], "4": []}
    for rec in root_met.findall("Record"):
        code = rec.attrib.get("Code")
        if code in metals_data:
            buy = float(rec.findtext("Buy").replace(",", "."))
            metals_data[code].append(buy)

    au_list = list(metals_data["1"])
    au_now = au_list.pop() if au_list else 0.0

    usd_s = f"{rates.get('USD', 0):.2f}" if "USD" in rates else "—"
    eur_s = f"{rates.get('EUR', 0):.2f}" if "EUR" in rates else "—"
    au_s = f"{au_now:.0f}" if au_now else "—"
    panel_txt = f"  💱 ${usd_s}  €{eur_s}  Au:{au_s}₽ "

    lines = [f"Курсы ЦБ РФ (на {date_str}):", ""]
    prev_rates = {}
    try:
        dt_cur = datetime.strptime(date_str, "%d.%m.%Y")
        for back in range(1, 6):
            dp = (dt_cur - timedelta(days=back)).strftime("%d/%m/%Y")
            rp = ET.fromstring(fetch_bytes(f"https://{host}/{p_val}?date_req={dp}"))
            if rp.attrib.get("Date", "") != date_str:
                for val in rp.findall("Valute"):
                    c = val.findtext("CharCode")
                    prev_rates[c] = float(val.findtext("Value").replace(",", ".")) / float(val.findtext("Nominal").replace(",", "."))
                break
    except Exception:
        pass
    for code, label, mult in wanted:
        if code in rates:
            cur_v = rates[code] * mult
            d_str = f" ({(cur_v - prev_rates[code] * mult):+.2f} ₽)" if code in prev_rates else ""
            lines.append(f"  {label}: {cur_v:.2f} ₽{d_str}")
    if pen_rub > 0:
        lines.append(f"  🇵🇪  PEN (Перуан. соль, кросс): {pen_rub:.2f} ₽")

    lines.append("")
    lines.append("Учётные цены ЦБ РФ на драгметаллы (за 1 г):")
    for code, label in metals_names:
        arr = list(metals_data[code])
        if arr:
            cur_p = arr.pop()
            diff_str = ""
            if arr:
                prev_p = arr.pop()
                diff = cur_p - prev_p
                diff_str = f" ({diff:+.2f} ₽)"
            lines.append(f"  {label}: {cur_p:.2f} ₽{diff_str}")

    tooltip = "\n".join(lines)
    print(f"<txt>{panel_txt}</txt>")
    print(f"<tool>{tooltip}</tool>")
except Exception as e:
    print("<txt>💱 ЦБ: нет связи </txt>")
    print(f"<tool>Ошибка загрузки ЦБ РФ: {e}</tool>")
