"""Windows window backend (written, not yet tested on a real Windows machine).

Win32 through ctypes, nothing to install: EnumWindows lists visible top-level
windows (title and process name such as chrome.exe), SetForegroundWindow
brings one forward. Windows only lets the foreground app hand over focus, so an
Alt key tap is sent first, the usual way to lift that lock. The process is DPI
aware so frames are in physical pixels, matching the capture layer.

Apps are launched from a Start menu shortcut, an executable on PATH, or the
shell's App Paths (`start "" code`).
"""

import ctypes
import glob
import os
import shutil
import subprocess
import time
from ctypes import wintypes

from . import WindowError

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
dwmapi = ctypes.windll.dwmapi
SW_RESTORE, SW_MINIMIZE, VK_MENU, KEYEVENTF_KEYUP = 9, 6, 0x12, 0x0002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
GW_OWNER = 4


def _title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _pid(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _exe(pid):
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
        return ""
    finally:
        kernel32.CloseHandle(h)


def _rect(hwnd):
    r = wintypes.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    return {"x": r.left, "y": r.top, "width": r.right - r.left, "height": r.bottom - r.top}


def _cloaked(hwnd):
    v = ctypes.c_int(0)
    dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(v), ctypes.sizeof(v))
    return v.value != 0


def list_windows():
    out = []
    fg = user32.GetForegroundWindow()
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not _cloaked(hwnd) and not user32.GetWindow(hwnd, GW_OWNER):
            t = _title(hwnd)
            if t:
                pid = _pid(hwnd)
                out.append({"id": hwnd, "title": t, "app": _exe(pid), "app_instance": "", "pid": pid,
                            "focused": hwnd == fg, **_rect(hwnd)})
        return True

    user32.EnumWindows(proc(cb), 0)
    return out


def activate(win):
    hwnd = win["id"]
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    user32.keybd_event(VK_MENU, 0, 0, 0)
    user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    user32.SetForegroundWindow(hwnd)
    for _ in range(20):
        if user32.GetForegroundWindow() == hwnd:
            return
        time.sleep(0.05)
    raise WindowError(f"Windows refused to bring {win['title']!r} to the front")


def is_minimized(win):
    return bool(user32.IsIconic(win["id"]))


def minimize(win):
    user32.ShowWindow(win["id"], SW_MINIMIZE)


def frame(win):
    return _rect(win["id"])


# ---------------------------------------------------------------- launching apps

def _norm(s):
    return (s or "").casefold()


def _shortcuts():
    roots = [os.path.join(os.environ.get(v, ""), "Microsoft", "Windows", "Start Menu", "Programs")
             for v in ("APPDATA", "PROGRAMDATA")]
    for root in roots:
        yield from glob.glob(os.path.join(root, "**", "*.lnk"), recursive=True)


def find_shortcut(app):
    a = _norm(app)
    best = None
    for lnk in _shortcuts():
        stem = _norm(os.path.splitext(os.path.basename(lnk))[0])
        if "uninstall" in stem:
            continue
        rank = 0 if stem == a else (1 if a in stem.split() else (2 if a in stem else None))
        if rank is not None and (best is None or rank < best[0]):
            best = (rank, lnk)
    return best[1] if best else None


def launch(app, command=None):
    """Start an app. Returns {"how", "target", "hints"}; hints are extra names the
    new window's title or exe may carry."""
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    if command:
        subprocess.Popen(command, shell=True, **kw)
        return {"how": "command", "target": command, "hints": []}
    lnk = find_shortcut(app)
    if lnk:
        os.startfile(lnk)
        return {"how": "start-menu", "target": lnk, "hints": [os.path.splitext(os.path.basename(lnk))[0]]}
    exe = shutil.which(app)
    if exe:
        subprocess.Popen([exe], **kw)
        return {"how": "executable", "target": exe, "hints": [os.path.basename(exe)]}
    # App Paths in the registry (chrome, msedge, code ...) are resolved by the shell's `start`
    p = subprocess.run(["cmd", "/c", "start", "", app], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                       errors="replace")
    if p.returncode != 0:
        raise WindowError(f"no app called {app!r} was found (no Start menu shortcut, not on PATH); "
                          "pass --cmd to say how to start it")
    return {"how": "shell-start", "target": app, "hints": []}
