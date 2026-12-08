#!/usr/bin/env python3
import os, time, ctypes

SHM_PATH = "/dev/shm/ukrotitel.vars"

class XkbStateRec(ctypes.Structure):
    _fields_ = [
        ("group", ctypes.c_ubyte),
        ("locked_group", ctypes.c_ubyte),
        ("base_group", ctypes.c_ushort),
        ("latched_group", ctypes.c_ushort),
        ("mods", ctypes.c_ubyte),
        ("base_mods", ctypes.c_ubyte),
        ("latched_mods", ctypes.c_ubyte),
        ("locked_mods", ctypes.c_ubyte),
        ("compat_state", ctypes.c_ubyte),
        ("grab_mods", ctypes.c_ubyte),
        ("compat_grab_mods", ctypes.c_ubyte),
        ("lookup_mods", ctypes.c_ubyte),
        ("compat_lookup_mods", ctypes.c_ubyte),
        ("ptr_buttons", ctypes.c_ushort),
    ]

class XFixesCursorImage(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_short),
        ("y", ctypes.c_short),
        ("width", ctypes.c_ushort),
        ("height", ctypes.c_ushort),
        ("xhot", ctypes.c_ushort),
        ("yhot", ctypes.c_ushort),
        ("serial", ctypes.c_ulong),
        ("pixels", ctypes.POINTER(ctypes.c_ulong)),
        ("atom", ctypes.c_ulong),
        ("name", ctypes.c_char_p),
    ]

x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
xfixes = ctypes.cdll.LoadLibrary("libXfixes.so.3")

x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XFree.argtypes = [ctypes.c_void_p]
x11.XkbGetState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(XkbStateRec)]

xfixes.XFixesGetCursorImage.restype = ctypes.POINTER(XFixesCursorImage)
xfixes.XFixesGetCursorImage.argtypes = [ctypes.c_void_p]

dpy = x11.XOpenDisplay(None)

while True:
    if not dpy:
        time.sleep(1)
        dpy = x11.XOpenDisplay(None)
        continue

    st = XkbStateRec()
    x11.XkbGetState(dpy, 0x0100, ctypes.byref(st))
    grp = int(st.group)

    cur_ptr = xfixes.XFixesGetCursorImage(dpy)
    if cur_ptr:
        cur = cur_ptr.contents
        cname = (cur.name.decode("utf-8", errors="ignore") if cur.name else "").lower()
        cx, cy = int(cur.x), int(cur.y)
        w, h, xhot, yhot = int(cur.width), int(cur.height), int(cur.xhot), int(cur.yhot)
        x11.XFree(cur_ptr)

        # Распознаём текстовый курсор I-beam по имени (GTK/X11/Sublime) ИЛИ по геометрии Qt (Konsole: у I-beam горячая точка xhot по центру ширины, а не 0 как у стрелки!)
        is_ibeam = (
            any(k in cname for k in ("xterm", "ibeam", "beam", "text", "caret"))
            or (cname == "" and xhot >= 3 and yhot >= 6 and (w <= 20 or abs(w // 2 - xhot) <= 3))
        )
        data = f"{cx}\n{cy}\n{grp}\n{1 if is_ibeam else 0}\n"
    else:
        data = f"0\n0\n{grp}\n0\n"

    try:
        tmp = SHM_PATH + ".tmp"
        with open(tmp, "w") as f:
            f.write(data)
        os.replace(tmp, SHM_PATH)
    except Exception:
        pass

    time.sleep(0.025)
