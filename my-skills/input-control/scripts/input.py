#!/usr/bin/env python3
"""Simulate mouse and keyboard input on GNOME (Wayland), aimed at one window.

    input.py click 300 200 --app gedit                 # left click, x,y inside the window
    input.py click 300 200 --button right --app gedit
    input.py click 300 200 --count 2 --mods ctrl --app gedit
    input.py move 300 200 --app gedit
    input.py drag 100 100 400 300 --app gedit
    input.py scroll 5 --at 300 200 --app gedit         # 5 notches down, -5 = up
    input.py key ctrl+a delete --app gedit             # chords, pressed one after the other
    input.py type "Xin chào" --app gedit               # pasted, so any language works
    input.py run steps.json --app gedit                # several steps ("-" = stdin)

Steps for `run`, a JSON list:
    [{"click": [300, 200], "button": "left", "count": 1, "mods": "ctrl"},
     {"move": [300, 200]}, {"drag": [100, 100, 400, 300]},
     {"scroll": 5, "at": [300, 200], "horizontal": false},
     {"key": "ctrl+a"}, {"type": "text", "method": "paste"}, {"wait": 0.5}]

Target: --app / --title pick the window, which is brought to the front; x,y count
from its top left corner. --desktop means no window: x,y are desktop coordinates
and keys go to whatever has the focus.

Prints JSON. Exit 0 done, 2 error, 3 no window matched, 4 stopped part-way because
the focus left the target window ("done" says how many steps ran).
"""

import argparse
import json
import os
import select
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CAPTURE = os.path.join(HERE, "..", "..", "screen-capture", "scripts")
sys.path.insert(0, CAPTURE)
try:
    from screencap import NotFound, WindowError, window
except ImportError:
    sys.exit(f"input: the screen-capture skill is needed next to this one ({os.path.normpath(CAPTURE)})")
try:
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
except (ImportError, ValueError):
    sys.exit("input: python3-gi is needed (sudo apt install python3-gi)")

RD = "org.gnome.Mutter.RemoteDesktop"
SC = "org.gnome.Mutter.ScreenCast"
BUTTONS = {"left": 0x110, "right": 0x111, "middle": 0x112, "back": 0x113, "forward": 0x114}
CLICK_GAP = 0.45  # longer than GNOME's double-click time (0.4), so separate clicks stay separate
TEXT_TYPES = ["text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING", "TEXT"]
TERMINALS = ("terminal", "ptyxis", "kgx", "console", "kitty", "alacritty", "konsole", "xterm", "tilix", "foot")


class InputError(Exception):
    pass


class FocusLost(InputError):
    pass


# ------------------------------------------------------------------ keys (evdev codes, US positions)

def _keys():
    k = {}
    for first, row in ((2, "1234567890-="), (16, "qwertyuiop[]"), (30, "asdfghjkl;'`"), (43, "\\zxcvbnm,./")):
        k.update({c: first + i for i, c in enumerate(row)})
    k.update({f"f{i}": 58 + i for i in range(1, 11)})
    k.update(f11=87, f12=88, esc=1, escape=1, backspace=14, tab=15, enter=28, space=57, capslock=58,
             plus=13, minus=12, home=102, up=103, pageup=104, left=105, right=106, end=107, down=108,
             pagedown=109, insert=110, delete=111, printscreen=99, menu=127,
             volumeup=115, volumedown=114, mute=113, playpause=164,
             ctrl=29, control=29, shift=42, alt=56, super=125, win=125, meta=125, altgr=100, rctrl=97, rshift=54)
    k["return"] = 28
    k["del"] = 111
    return k


KEYS = _keys()
MODS = {"ctrl", "control", "shift", "alt", "super", "win", "meta", "altgr"}


def chord(text):
    names = [n.strip().lower() for n in str(text).split("+")]
    bad = [n for n in names if n not in KEYS]
    if bad or not names:
        raise InputError(f"unknown key {bad[0]!r} in {text!r}; known: {' '.join(sorted(KEYS))}")
    return [KEYS[n] for n in names]


def mods(text):
    if not text:
        return []
    bad = [n for n in text.lower().split("+") if n not in MODS]
    if bad:
        raise InputError(f"{bad[0]!r} is not a modifier key; use {' '.join(sorted(MODS))}")
    return chord(text)


# ------------------------------------------------------------------ the GNOME session

def _bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def _dbus(bus, dest, path, iface, method, args=None):
    try:
        r = bus.call_sync(dest, path, iface, method, args, None, Gio.DBusCallFlags.NONE, 5000, None)
    except GLib.Error as e:
        raise InputError(f"{iface}.{method} failed: {e.message}")
    return r.unpack()


def monitors(bus):
    _serial, _mons, logical, props = _dbus(bus, "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                                           "org.gnome.Mutter.DisplayConfig", "GetCurrentState")
    sizes = {}
    for spec, modes, _p in _mons:
        for m in modes:
            if m[6].get("is-current"):
                sizes[spec[0]] = (m[1], m[2])
    out = []
    for x, y, scale, transform, _primary, specs, _p in logical:
        w, h = sizes[specs[0][0]]
        if transform % 2:
            w, h = h, w
        if props.get("layout-mode", 1) == 1:
            w, h = w / scale, h / scale
        else:
            scale = 1.0
        out.append({"connector": specs[0][0], "x": x, "y": y, "width": w, "height": h, "scale": scale})
    return out


def screen_locked(bus):
    return _dbus(bus, "org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver", "GetActive")[0]


def wait_idle(bus, idle, limit=30):
    """Wait until the user has not touched mouse or keyboard for `idle` seconds."""
    end = time.monotonic() + limit
    while idle > 0:
        ms = _dbus(bus, "org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core",
                   "org.gnome.Mutter.IdleMonitor", "GetIdletime")[0]
        if ms >= idle * 1000:
            return
        if time.monotonic() > end:
            raise InputError(f"the mouse or keyboard was in use for {limit}s; nothing was sent (--idle 0 skips this check)")
        time.sleep(0.1)


def input_method_active():
    """True when the current input source is an IBus engine (Unikey ...), which rewrites typed letters."""
    s = Gio.Settings.new("org.gnome.desktop.input-sources")
    src = s.get_value("mru-sources").unpack() or s.get_value("sources").unpack()
    return bool(src) and src[0][0] == "ibus"


class Session:
    """A Mutter remote-desktop session. Everything held down is released on exit."""

    def __init__(self, bus, pointer):
        self.bus, self.streams, self.down, self.started = bus, [], [], False
        self.offers, self.data, self.owner_types, self.subs = {}, {}, None, []
        self.last_click = 0.0
        self.own, self.previous = False, {}  # do we hold the clipboard, and what the user had in it
        self.path = _dbus(bus, RD, "/org/gnome/Mutter/RemoteDesktop", RD, "CreateSession")[0]
        if pointer:  # absolute positions are given relative to a monitor stream; nothing is recorded
            sid = _dbus(bus, RD, self.path, "org.freedesktop.DBus.Properties", "Get",
                        GLib.Variant("(ss)", (RD + ".Session", "SessionId")))[0]
            cast = _dbus(bus, SC, "/org/gnome/Mutter/ScreenCast", SC, "CreateSession",
                         GLib.Variant("(a{sv})", ({"remote-desktop-session-id": GLib.Variant("s", sid)},)))[0]
            for m in monitors(bus):
                stream = _dbus(bus, SC, cast, SC + ".Session", "RecordMonitor",
                               GLib.Variant("(sa{sv})", (m["connector"], {})))[0]
                self.streams.append((m, stream))

    def call(self, method, sig=None, *args):
        return _dbus(self.bus, RD, self.path, RD + ".Session", method, GLib.Variant(sig, args) if sig else None)

    def __enter__(self):
        self.call("Start")
        self.started = True
        time.sleep(0.15)  # the virtual devices need a moment
        return self

    def __exit__(self, *_exc):
        for release in reversed(list(self.down)):
            try:
                self._set(release, False)
            except InputError:
                pass
        for s in self.subs:
            self.bus.signal_unsubscribe(s)
        try:
            self.call("Stop")
        except InputError:
            pass

    # -- keys and buttons
    def _set(self, what, on):
        kind, code = what
        if kind == "key":
            self.call("NotifyKeyboardKeycode", "(ub)", code, on)
        elif kind == "sym":
            self.call("NotifyKeyboardKeysym", "(ub)", code, on)
        else:
            self.call("NotifyPointerButton", "(ib)", code, on)
        if on:
            self.down.append(what)
        elif what in self.down:
            self.down.remove(what)
        time.sleep(0.012)

    def press(self, codes):
        for c in codes:
            self._set(("key", c), True)

    def release(self, codes):
        for c in reversed(codes):
            self._set(("key", c), False)

    def chord(self, codes):
        self.press(codes)
        time.sleep(0.02)
        self.release(codes)

    def button(self, code, on):
        self._set(("button", code), on)

    def symbols(self, text):
        for ch in text:
            sym = {"\n": 0xFF0D, "\t": 0xFF09}.get(ch, ord(ch))
            self._set(("sym", sym), True)
            self._set(("sym", sym), False)

    # -- pointer
    def move(self, x, y):
        for m, stream in self.streams:
            if m["x"] <= x < m["x"] + m["width"] and m["y"] <= y < m["y"] + m["height"]:
                self.call("NotifyPointerMotionAbsolute", "(sdd)", stream,
                          (x - m["x"]) * m["scale"], (y - m["y"]) * m["scale"])
                time.sleep(0.05)
                return
        raise InputError(f"{x:g},{y:g} is not on any monitor")

    def scroll(self, steps, horizontal):
        for _ in range(abs(steps)):
            self.call("NotifyPointerAxisDiscrete", "(ui)", 1 if horizontal else 0, 1 if steps > 0 else -1)
            time.sleep(0.03)

    # -- clipboard
    def pump(self, seconds, until=None):
        ctx, end = GLib.MainContext.default(), time.monotonic() + seconds
        while time.monotonic() < end and not (until and until()):
            if not ctx.iteration(False):
                time.sleep(0.005)

    def _fd_call(self, method, args):
        try:
            r, fds = self.bus.call_with_unix_fd_list_sync(RD, self.path, RD + ".Session", method, args, None,
                                                          Gio.DBusCallFlags.NONE, 5000, None, None)
        except GLib.Error as e:
            raise InputError(f"{method} failed: {e.message}")
        return fds.get(r.unpack()[0])

    def _on_signal(self, _bus, _sender, _path, _iface, name, params):
        if name == "SelectionOwnerChanged":
            opts = params.unpack()[0]
            types = opts.get("mime-types", [])
            types = types[0] if isinstance(types, tuple) else types
            if not opts.get("session-is-owner"):
                self.owner_types, self.own = list(types), False
            return
        mime, serial = params.unpack()
        data, ok = self.data.get(mime), False
        if data is not None:
            try:
                fd = self._fd_call("SelectionWrite", GLib.Variant("(u)", (serial,)))
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                ok = True
                self.offers[mime] = self.offers.get(mime, 0) + 1
            except (InputError, OSError):
                pass
        try:
            self.call("SelectionWriteDone", "(ub)", serial, ok)
        except InputError:
            pass

    def clipboard_open(self):
        if self.subs:
            return
        for name in ("SelectionOwnerChanged", "SelectionTransfer"):
            self.subs.append(self.bus.signal_subscribe(RD, RD + ".Session", name, self.path, None,
                                                       Gio.DBusSignalFlags.NONE, self._on_signal))
        self.call("EnableClipboard", "(a{sv})", {})
        self.pump(0.3, lambda: self.owner_types is not None)

    def clipboard_read(self):
        """The current contents as {mime: bytes}: text if there is any, else a PNG. None = something else."""
        types = self.owner_types or []
        if not types:
            return {}
        mime = next((t for t in TEXT_TYPES + ["image/png"] if t in types), None)
        if mime is None:
            return None
        fd = self._fd_call("SelectionRead", GLib.Variant("(s)", (mime,)))
        chunks = []
        try:
            os.set_blocking(fd, False)
            while True:
                if not select.select([fd], [], [], 2)[0]:
                    return None
                b = os.read(fd, 65536)
                if not b:
                    break
                chunks.append(b)
        finally:
            os.close(fd)
        data = b"".join(chunks)
        return {t: data for t in TEXT_TYPES} if mime in TEXT_TYPES else {mime: data}

    def clipboard_set(self, data):
        self.data, self.offers, self.own = data, {}, True
        self.call("SetSelection", "(a{sv})", {"mime-types": GLib.Variant("as", list(data))})
        # GNOME's clipboard manager copies it at once, so it also outlives this session
        self.pump(0.4)

    def paste(self, text, codes):
        """Paste text; returns whether the previous clipboard contents were put back."""
        self.clipboard_open()
        self.pump(0.05)  # notice a copy made by an earlier step
        if not self.own:
            self.previous = self.clipboard_read()
        old = self.previous
        self.clipboard_set({t: text.encode() for t in TEXT_TYPES})
        self.offers = {}
        self.chord(codes)
        self.pump(1.5, lambda: self.offers)
        taken = bool(self.offers)
        self.pump(0.2)
        if old:
            self.clipboard_set(old)
        return {"clipboard_restored": bool(old), "app_read_clipboard": taken}


# ------------------------------------------------------------------ steps

ACTIONS = {"click": {"button", "count", "mods", "hold"}, "move": set(), "drag": {"button", "mods", "duration"},
           "scroll": {"at", "horizontal", "mods"}, "key": set(), "type": {"method", "paste_key"}, "wait": set()}


def _numbers(v, n, what):
    if not (isinstance(v, (list, tuple)) and len(v) == n
            and all(isinstance(i, (int, float)) and not isinstance(i, bool) for i in v)):
        raise InputError(f"{what} needs {n} numbers, not {v!r}")


def check(steps):
    """Validate every step before anything is sent."""
    if not isinstance(steps, list) or not steps:
        raise InputError("steps must be a non-empty JSON list")
    for i, s in enumerate(steps, 1):
        names = [a for a in ACTIONS if isinstance(s, dict) and a in s]
        if len(names) != 1:
            raise InputError(f"step {i} needs exactly one of {', '.join(ACTIONS)}: {s!r}")
        a = names[0]
        extra = set(s) - {a} - ACTIONS[a]
        if extra:
            raise InputError(f"step {i} ({a}): unknown option {sorted(extra)[0]!r}")
        if a in ("click", "move"):
            _numbers(s[a], 2, f"step {i} ({a})")
        elif a == "drag":
            _numbers(s[a], 4, f"step {i} (drag)")
        elif a == "scroll":
            if not isinstance(s[a], int) or isinstance(s[a], bool) or not 1 <= abs(s[a]) <= 100:
                raise InputError(f"step {i}: scroll needs a whole number of notches, 1 to 100 (minus = up)")
            _numbers(s.get("at"), 2, f"step {i} (scroll) \"at\"")
        elif a == "key":
            chord(s[a])
        elif a == "wait":
            if not isinstance(s[a], (int, float)) or not 0 <= s[a] <= 60:
                raise InputError(f"step {i}: wait needs 0 to 60 seconds")
        elif a == "type":
            if not isinstance(s[a], str) or not s[a]:
                raise InputError(f"step {i}: type needs a text")
            method = s.get("method", "paste")
            if method not in ("paste", "keys"):
                raise InputError(f"step {i}: method is paste or keys")
            if method == "keys" and any(not (32 <= ord(c) < 127 or c in "\n\t") for c in s[a]):
                raise InputError(f"step {i}: method keys can only type plain ASCII; use paste")
            if s.get("paste_key"):
                chord(s["paste_key"])
        mods(s.get("mods"))
        if s.get("button", "left") not in BUTTONS:
            raise InputError(f"step {i}: button is one of {', '.join(BUTTONS)}")
        if not isinstance(s.get("count", 1), int) or not 1 <= s.get("count", 1) <= 10:
            raise InputError(f"step {i}: count is 1 to 10")
        for opt in ("hold", "duration"):
            if not isinstance(s.get(opt, 0), (int, float)) or not 0 <= s.get(opt, 0) <= 10:
                raise InputError(f"step {i}: {opt} is 0 to 10 seconds")


class Target:
    def __init__(self, info):
        self.info = info
        self.win = info["_restore"]["target"] if info else None
        self.backend = window.backend()

    def verify(self):
        """The target must still have the focus. Returns its frame (None in --desktop mode)."""
        if not self.win:
            return None
        wins = self.backend.list_windows()
        now = next((w for w in wins if w.get("focused")), None)
        if not now or now["id"] != self.win["id"]:
            where = repr(now["title"]) if now else "a dialog, menu or the desktop"
            raise FocusLost(f"the focus is on {where}, not on {self.win['title']!r}")
        return {k: now[k] for k in ("x", "y", "width", "height")}

    def terminal(self):
        return bool(self.win) and any(t in (self.win.get("app") or "").lower() for t in TERMINALS)


def point(frame, x, y):
    if frame is None:
        return x, y
    if not (0 <= x < frame["width"] and 0 <= y < frame["height"]):
        raise InputError(f"{x:g},{y:g} is outside the window ({frame['width']}x{frame['height']})")
    return frame["x"] + x, frame["y"] + y


def do(s, step, target):
    if "wait" in step:
        s.pump(step["wait"])
        return None
    frame = target.verify()
    held = mods(step.get("mods"))
    button = BUTTONS[step.get("button", "left")]
    if "key" in step:
        s.chord(chord(step["key"]))
    elif "type" in step:
        if step.get("method", "paste") == "keys":
            if input_method_active():
                raise InputError("an input method (Unikey ...) is active and would rewrite the letters; "
                                 "use method paste, or switch the input source first (key super+space)")
            s.symbols(step["type"])
        else:
            keys = step.get("paste_key") or ("ctrl+shift+v" if target.terminal() else "ctrl+v")
            return s.paste(step["type"], chord(keys))
    elif "move" in step:
        s.move(*point(frame, *step["move"]))
    elif "click" in step:
        time.sleep(max(0, s.last_click + CLICK_GAP - time.monotonic()))
        s.move(*point(frame, *step["click"]))
        s.press(held)
        for _ in range(step.get("count", 1)):
            s.button(button, True)
            time.sleep(step.get("hold", 0.03))
            s.button(button, False)
            time.sleep(0.05)
        s.last_click = time.monotonic()
        s.release(held)
    elif "drag" in step:
        x1, y1, x2, y2 = step["drag"]
        start, end = point(frame, x1, y1), point(frame, x2, y2)
        s.move(*start)
        s.press(held)
        s.button(button, True)
        n = max(5, int(step.get("duration", 0.5) / 0.05))
        for i in range(1, n + 1):
            s.move(*(a + (b - a) * i / n for a, b in zip(start, end)))
        time.sleep(0.05)
        s.button(button, False)
        s.release(held)
    elif "scroll" in step:
        s.move(*point(frame, *step["at"]))
        s.press(held)
        s.scroll(step["scroll"], step.get("horizontal", False))
        s.release(held)
    return None


# ------------------------------------------------------------------ command line

def arguments():
    common = argparse.ArgumentParser(add_help=False)
    g = common.add_mutually_exclusive_group(required=True)
    g.add_argument("--app", help="app id of the target window (code, google-chrome ...)")
    g.add_argument("--title", help="text in the title of the target window")
    g.add_argument("--desktop", action="store_true", help="no target window: desktop coordinates, current focus")
    common.add_argument("--exact", action="store_true", help="--title must equal the whole title")
    common.add_argument("--restore", action="store_true", help="give the focus back to the previous window afterwards")
    common.add_argument("--idle", type=float, default=1.0,
                        help="first wait until the user has left mouse and keyboard alone this long (1 s; 0 = off)")
    common.add_argument("--dry-run", action="store_true", help="check the steps and the target, send nothing")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)

    def add(name):
        return sub.add_parser(name, parents=[common])

    p = add("click")
    p.add_argument("xy", nargs=2, type=float, metavar=("X", "Y"))
    p.add_argument("--button", default="left", choices=list(BUTTONS))
    p.add_argument("--count", type=int, default=1, help="2 = double click")
    p.add_argument("--mods", help="keys held meanwhile, e.g. ctrl+shift")
    p.add_argument("--hold", type=float, default=0.03, help="seconds to keep the button down")
    p = add("move")
    p.add_argument("xy", nargs=2, type=float, metavar=("X", "Y"))
    p = add("drag")
    p.add_argument("xy", nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"))
    p.add_argument("--button", default="left", choices=list(BUTTONS))
    p.add_argument("--mods")
    p.add_argument("--duration", type=float, default=0.5)
    p = add("scroll")
    p.add_argument("steps", type=int, help="notches; positive = down (or right), negative = up (or left)")
    p.add_argument("--at", nargs=2, type=float, required=True, metavar=("X", "Y"))
    p.add_argument("--horizontal", action="store_true")
    p.add_argument("--mods")
    p = add("key")
    p.add_argument("chords", nargs="+", help="enter, ctrl+s, alt+f4 ...")
    p = add("type")
    p.add_argument("text", help='the text, or "-" to read it from stdin')
    p.add_argument("--method", default="paste", choices=["paste", "keys"])
    p.add_argument("--paste-key", help="default ctrl+v, ctrl+shift+v in terminals")
    p = add("run")
    p.add_argument("file", help='JSON list of steps, "-" = stdin')
    return ap.parse_args()


def to_steps(a):
    if a.action == "run":
        try:
            if a.file == "-":
                return json.load(sys.stdin)
            with open(a.file, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError) as e:
            raise InputError(f"cannot read the steps: {e}")
    if a.action == "key":
        return [{"key": c} for c in a.chords]
    if a.action == "type":
        step = {"type": sys.stdin.read() if a.text == "-" else a.text, "method": a.method}
        return [dict(step, paste_key=a.paste_key) if a.paste_key else step]
    if a.action == "scroll":
        return [{"scroll": a.steps, "at": a.at, "horizontal": a.horizontal, "mods": a.mods}]
    if a.action == "move":
        return [{"move": a.xy}]
    if a.action == "drag":
        return [{"drag": a.xy, "button": a.button, "mods": a.mods, "duration": a.duration}]
    return [{"click": a.xy, "button": a.button, "count": a.count, "mods": a.mods, "hold": a.hold}]


def main():
    a = arguments()
    steps = to_steps(a)
    check(steps)
    bus = _bus()
    if screen_locked(bus):
        raise InputError("the screen is locked")
    out = {"steps": len(steps), "done": 0}
    if a.dry_run:
        if not a.desktop:
            wins = window.match(window.backend().list_windows(), title=a.title, exact=a.exact, app=a.app)
            if not wins:
                raise NotFound(f"no window matches {a.app or a.title!r}")
            out["window"] = window.describe(wins[0])
        print(json.dumps(dict(out, dry_run=True), ensure_ascii=False, indent=2))
        return 0

    wait_idle(bus, a.idle)
    info = None
    if not a.desktop:
        info = window.open_window(app=a.app, title=a.title, exact=a.exact, launch=False, settle=0.3)
        out.update({k: info[k] for k in ("window", "frame", "other_matches") if k in info})
    target, code = Target(info), 0
    try:
        with Session(bus, any(k in s for s in steps for k in ("click", "move", "drag", "scroll"))) as s:
            for step in steps:
                r = do(s, step, target)
                if r:
                    out.update(r)
                out["done"] += 1
    except InputError as e:
        out["error"] = str(e)
        code = 4 if isinstance(e, FocusLost) else 2
    if a.restore and info:
        time.sleep(0.1)
        out["restored"] = window.restore(info)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except NotFound as e:
        print(f"input: {e}", file=sys.stderr)
        sys.exit(3)
    except (InputError, WindowError) as e:
        print(f"input: {e}", file=sys.stderr)
        sys.exit(2)
