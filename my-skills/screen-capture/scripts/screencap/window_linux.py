"""Linux window backend.

GNOME on Wayland does not let programs list or raise other apps' windows. The
GNOME Shell extension "Window Calls" (GNOME 45 to 51) adds D-Bus methods for
that: https://extensions.gnome.org/extension/4724/window-calls/
(install.sh installs it). On X11, wmctrl (and xdotool for minimising) are used.

Apps are launched from their .desktop entry (`gio launch`), or as a command.
"""

import configparser
import glob
import json
import os
import re
import shutil
import subprocess

from . import WindowError

EXT_UUID = "window-calls@domandoman.xyz"
EXT_HELP = ("the GNOME extension 'Window Calls' is needed to list and focus windows on GNOME (Wayland). "
            "Run the skill's install.sh, or install it from https://extensions.gnome.org/extension/4724/window-calls/ "
            f"and run `gnome-extensions enable {EXT_UUID}`")
NORMAL_WINDOW = 0  # Meta.WindowType.NORMAL


def session():
    st = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if st in ("wayland", "x11"):
        return st
    return "wayland" if os.environ.get("WAYLAND_DISPLAY") else ("x11" if os.environ.get("DISPLAY") else "unknown")


def _x11():
    return session() == "x11"


# ---------------------------------------------------------------- GNOME (Window Calls)

def _call(method, *args):
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError) as e:
        raise WindowError(f"python3-gi is not available ({e}); install python3-gi")
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    params = GLib.Variant("(" + "u" * len(args) + ")", tuple(args)) if args else None
    try:
        reply = bus.call_sync("org.gnome.Shell", "/org/gnome/Shell/Extensions/Windows",
                              "org.gnome.Shell.Extensions.Windows", method, params, None,
                              Gio.DBusCallFlags.NONE, 5000, None)
    except GLib.Error as e:
        text = str(e)
        if any(k in text for k in ("UnknownMethod", "UnknownObject", "No such interface", "doesn't exist",
                                   "ServiceUnknown")):
            raise WindowError(EXT_HELP)
        raise WindowError(f"GNOME Shell refused {method}: {e.message}")
    result = reply.unpack()
    return result[0] if result else None


def _gnome_list():
    out = []
    for w in json.loads(_call("List")):
        if w.get("window_type", NORMAL_WINDOW) != NORMAL_WINDOW or not w.get("title"):
            continue
        out.append({"id": w["id"], "title": w["title"], "app": w.get("wm_class") or "",
                    "app_instance": w.get("wm_class_instance") or "", "workspace": w.get("workspace"),
                    "focused": bool(w.get("focus")), "pid": w.get("pid")})
    for w in out:
        try:
            w.update(json.loads(_call("GetFrameRect", w["id"])))
        except WindowError:
            pass
    return out


# ---------------------------------------------------------------- X11 (wmctrl, xprop, xdotool)

def _run(cmd, timeout=10):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)


def _x11_active():
    if not shutil.which("xprop"):
        return None
    m = re.search(r"window id # (0x[0-9a-f]+)", _run(["xprop", "-root", "_NET_ACTIVE_WINDOW"]).stdout)
    return int(m.group(1), 16) if m else None


def _x11_list():
    if not shutil.which("wmctrl"):
        raise WindowError("install wmctrl to list and focus windows on X11 (sudo apt install wmctrl)")
    active = _x11_active()
    out = []
    for line in _run(["wmctrl", "-lxGp"]).stdout.splitlines():
        m = re.match(r"(0x[0-9a-f]+)\s+(-?\d+)\s+(\d+)\s+(-?\d+)\s+(-?\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+\S+\s+(.*)", line)
        if m:
            wid, ws, pid, x, y, w, h, cls, title = m.groups()
            inst, _, name = cls.partition(".")
            out.append({"id": wid, "title": title, "app": name, "app_instance": inst, "workspace": int(ws),
                        "focused": active == int(wid, 16), "pid": int(pid),
                        "x": int(x), "y": int(y), "width": int(w), "height": int(h)})
    return out


# ---------------------------------------------------------------- windows

def list_windows():
    return _x11_list() if _x11() else _gnome_list()


def activate(win):
    if _x11():
        p = _run(["wmctrl", "-i", "-a", win["id"]])
        if p.returncode != 0:
            raise WindowError(f"wmctrl could not focus {win['title']!r}: {p.stderr.strip()}")
    else:
        _call("Unminimize", win["id"])
        _call("Activate", win["id"])


def is_minimized(win):
    if _x11():
        if not shutil.which("xprop"):
            return False
        return "_NET_WM_STATE_HIDDEN" in _run(["xprop", "-id", str(win["id"]), "_NET_WM_STATE"]).stdout
    try:
        return bool(json.loads(_call("Details", win["id"])).get("minimized"))
    except (WindowError, ValueError):
        return False


def minimize(win):
    if _x11():
        if shutil.which("xdotool"):
            _run(["xdotool", "windowminimize", str(int(str(win["id"]), 16))])
        return
    _call("Minimize", win["id"])


def frame(win):
    if _x11():
        for w in _x11_list():
            if w["id"] == win["id"]:
                return {k: w[k] for k in ("x", "y", "width", "height")}
        return {k: win[k] for k in ("x", "y", "width", "height")}
    return json.loads(_call("GetFrameRect", win["id"]))


# ---------------------------------------------------------------- launching apps

APP_DIRS = ["~/.local/share/applications", "~/.local/share/flatpak/exports/share/applications",
            "/var/lib/flatpak/exports/share/applications", "/var/lib/snapd/desktop/applications",
            "/usr/local/share/applications", "/usr/share/applications"]


def _norm(s):
    return (s or "").casefold()


def desktop_entries():
    """Every launchable .desktop entry: {"id", "path", "name", "wm_class", "exec"}."""
    seen, out = set(), []
    for d in APP_DIRS:
        for path in sorted(glob.glob(os.path.join(os.path.expanduser(d), "*.desktop"))):
            did = os.path.basename(path)[:-len(".desktop")]
            if did in seen:
                continue
            seen.add(did)
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(path, encoding="utf-8")
                e = cp["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if e.get("Type", "Application") != "Application" or e.get("Hidden", "").lower() == "true":
                continue
            out.append({"id": did, "path": path, "name": e.get("Name", ""), "wm_class": e.get("StartupWMClass", ""),
                        "exec": e.get("Exec", ""), "nodisplay": e.get("NoDisplay", "").lower() == "true"})
    return out


def find_entry(app):
    """The best .desktop entry for an app name like "code", "vscode", "chrome" or "Visual Studio Code"."""
    a = _norm(app)
    best = None
    for e in desktop_entries():
        did, name, cls = _norm(e["id"]), _norm(e["name"]), _norm(e["wm_class"])
        exe = _norm(os.path.basename((e["exec"].split() or [""])[0]))
        if a in (did, cls, exe):
            rank = 0
        elif a == did.split(".")[-1] or a == name:
            rank = 1
        elif a in did or a in name or a in cls:
            rank = 2
        else:
            continue
        rank += 0.5 if e["nodisplay"] else 0  # prefer the visible launcher over URL handlers etc.
        if best is None or rank < best[0]:
            best = (rank, e)
    return best[1] if best else None


def launch(app, command=None):
    """Start an app. Returns {"how", "target", "hints"}; hints are extra app ids / titles
    the new window may carry (from the .desktop entry)."""
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    if command:
        subprocess.Popen(command, shell=True, **kw)
        return {"how": "command", "target": command, "hints": []}
    entry = find_entry(app)
    if entry:
        if shutil.which("gio"):
            subprocess.Popen(["gio", "launch", entry["path"]], **kw)
        elif shutil.which("gtk-launch"):
            subprocess.Popen(["gtk-launch", entry["id"]], **kw)
        else:
            raise WindowError("neither gio nor gtk-launch is installed to start .desktop apps")
        hints = [h for h in (entry["wm_class"], entry["id"], entry["name"]) if h]
        return {"how": "desktop-entry", "target": entry["path"], "hints": hints}
    exe = shutil.which(app)
    if exe:
        subprocess.Popen([exe], **kw)
        return {"how": "executable", "target": exe, "hints": []}
    raise WindowError(f"no app called {app!r} was found (no .desktop entry, not on PATH); pass --cmd to say how to start it")
