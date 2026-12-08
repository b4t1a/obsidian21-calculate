#!/usr/bin/env python3
import array, fcntl, os, stat, subprocess, time

WATCH_DIRS = [
    os.path.expanduser("~/.local/bin"),
    os.path.expanduser("~/bin"),
    os.path.expanduser("~"),
    "/media/Data-SSD",
]

FS_IOC_GETFLAGS = 0x80086601
FS_IMMUTABLE_FL = 0x00000010

def is_immutable(fd):
    try:
        buf = array.array("I", (0,))
        fcntl.ioctl(fd, FS_IOC_GETFLAGS, buf, True)
        return bool(next(iter(buf)) & FS_IMMUTABLE_FL)
    except Exception:
        return False

def get_file_state(path):
    try:
        st = os.stat(path, follow_symlinks=False)
        if not stat.S_ISREG(st.st_mode):
            return None
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            if is_immutable(fd):
                return "lock"
        finally:
            os.close(fd)
        if st.st_mode & 0o111:
            return "exec"
        return "none"
    except Exception:
        return None

def apply_emblem(path, state):
    try:
        if state == "lock":
            subprocess.run(["gio", "set", path, "metadata::emblems", "emblem-readonly"], stderr=subprocess.DEVNULL)
        elif state == "exec":
            subprocess.run(["gio", "set", path, "metadata::emblems", "emblem-system"], stderr=subprocess.DEVNULL)
        else:
            subprocess.run(["gio", "set", "-t", "unset", path, "metadata::emblems"], stderr=subprocess.DEVNULL)
    except Exception:
        pass

def main():
    cache = {}
    while True:
        seen = set()
        for d in WATCH_DIRS:
            if not os.path.isdir(d):
                continue
            try:
                with os.scandir(d) as it:
                    for entry in it:
                        p = entry.path
                        seen.add(p)
                        st = get_file_state(p)
                        if st is not None and cache.get(p) != st:
                            apply_emblem(p, st)
                            cache[p] = st
            except Exception:
                pass
        for dead in list(cache.keys()):
            if dead not in seen:
                cache.pop(dead, None)
        time.sleep(2)

if __name__ == "__main__":
    main()
