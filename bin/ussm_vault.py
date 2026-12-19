#!/usr/bin/env python3
import os, sys, shutil, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

def msg_box(title, text, mtype=Gtk.MessageType.INFO):
    d = Gtk.MessageDialog(flags=0, message_type=mtype, buttons=Gtk.ButtonsType.OK, text=title)
    d.format_secondary_text(text)
    d.run(); d.destroy()

def ask_pass(title, confirm=False):
    dlg = Gtk.Dialog(title=title, flags=0)
    dlg.set_default_size(360, 130); dlg.set_position(Gtk.WindowPosition.CENTER)
    dlg.add_buttons("Отмена", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
    box = dlg.get_content_area(); box.set_spacing(8)
    e1 = Gtk.Entry(); e1.set_visibility(False); e1.set_placeholder_text("Пароль..."); e1.set_activates_default(True)
    box.pack_start(e1, False, False, 0)
    e2 = Gtk.Entry() if confirm else None
    if e2:
        e2.set_visibility(False); e2.set_placeholder_text("Повторите пароль..."); e2.set_activates_default(True)
        box.pack_start(e2, False, False, 0)
    dlg.set_default_response(Gtk.ResponseType.OK); dlg.show_all()
    res = dlg.run(); p1 = e1.get_text(); p2 = e2.get_text() if e2 else p1; dlg.destroy()
    if res != Gtk.ResponseType.OK or not p1: return None
    if confirm and p1 != p2: msg_box("Ошибка", "Пароли не совпадают!", Gtk.MessageType.ERROR); return None
    return p1

def shred_remove(path):
    if os.path.isfile(path) or os.path.islink(path):
        subprocess.run(["shred", "-u", "-n", "1", path], stderr=subprocess.DEVNULL)
        if os.path.exists(path): os.remove(path)
    elif os.path.isdir(path):
        for r, _, files in os.walk(path):
            for f in files: subprocess.run(["shred", "-u", "-n", "1", os.path.join(r, f)], stderr=subprocess.DEVNULL)
        shutil.rmtree(path, ignore_errors=True)

def encrypt_target(target):
    target = os.path.abspath(target)
    if not os.path.exists(target): return
    parent, name = os.path.dirname(target), os.path.basename(target)
    out_file = os.path.join(parent, f"🔒_{name}.vault")
    if os.path.exists(out_file): msg_box("Ошибка", "Сейф уже существует!", Gtk.MessageType.ERROR); return
    pwd = ask_pass(f"Зашифровать: {name}", confirm=True)
    if not pwd: return
    env = os.environ.copy(); env["VPWD"] = pwd
    c1 = 'tar -cf - -C "$1" "$2" | openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -salt -pass env:VPWD -out "$3"'
    c2 = 'openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass env:VPWD -in "$1" | tar -tf - >/dev/null 2>&1'
    r1 = subprocess.run(["sh", "-c", c1, "_", parent, name, out_file], env=env)
    r2 = subprocess.run(["sh", "-c", c2, "_", out_file], env=env) if r1.returncode == 0 else None
    if r2 and r2.returncode == 0 and os.path.getsize(out_file) > 0:
        shred_remove(target); msg_box("Готово", f"Создан сейф: 🔒_{name}.vault")
    else:
        if os.path.exists(out_file): os.remove(out_file)
        msg_box("Ошибка", "Проверка сейфа не прошла!", Gtk.MessageType.ERROR)

def decrypt_target(vfile):
    vfile = os.path.abspath(vfile)
    if not vfile.endswith(".vault") or not os.path.isfile(vfile): return
    pwd = ask_pass(f"Открыть: {os.path.basename(vfile)}", confirm=False)
    if not pwd: return
    parent = os.path.dirname(vfile); env = os.environ.copy(); env["VPWD"] = pwd
    cmd = 'openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass env:VPWD -in "$1" | tar -xf - -C "$2"'
    if subprocess.run(["sh", "-c", cmd, "_", vfile, parent], env=env).returncode == 0:
        os.remove(vfile); msg_box("Готово", f"Сейф распакован в: {parent}")
    else:
        msg_box("Ошибка", "Неверный пароль!", Gtk.MessageType.ERROR)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        p = sys.argv[1]
        decrypt_target(p) if p.endswith(".vault") else encrypt_target(p)
