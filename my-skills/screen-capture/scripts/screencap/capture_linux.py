"""Linux capture backend.

Wayland: xdg-desktop-portal (via python3-gi, nothing extra to install on
GNOME/KDE), then gnome-screenshot, grim or spectacle if one is installed.
X11: Pillow ImageGrab, maim, scrot, ImageMagick import, ffmpeg x11grab.
"""

import os
import re
import shutil
import subprocess
import time
import urllib.parse

from . import CaptureError


def session_type():
    st = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if st in ("wayland", "x11"):
        return st
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def _run(cmd, timeout=30):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
    if p.returncode != 0:
        raise CaptureError(f"{cmd[0]} failed ({p.returncode}): {p.stderr.strip()[:300]}")
    return p.stdout


def _check_file(path):
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise CaptureError(f"no image was written to {path}")


# ---------------------------------------------------------------- methods

def _portal(out_path, interactive=False, timeout=60):
    """org.freedesktop.portal.Screenshot. GNOME may ask for permission the
    first time (a dialog on screen); the answer is remembered."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError) as e:
        raise CaptureError(f"python3-gi is not available ({e}); install python3-gi or a screenshot tool")

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    sender = bus.get_unique_name()[1:].replace(".", "_")
    token = f"screencap_{os.getpid()}_{int(time.time() * 1000)}"
    request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

    loop = GLib.MainLoop()
    result = {}

    def on_response(_conn, _sender, _path, _iface, _signal, params):
        code, results = params.unpack()
        result["code"] = code
        result["uri"] = results.get("uri")
        loop.quit()

    def on_timeout():
        result.setdefault("code", "timeout")
        loop.quit()
        return False

    sub = bus.signal_subscribe(
        "org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
        request_path, None, Gio.DBusSignalFlags.NONE, on_response)
    try:
        bus.call_sync(
            "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Screenshot", "Screenshot",
            GLib.Variant("(sa{sv})", ("", {
                "handle_token": GLib.Variant("s", token),
                "interactive": GLib.Variant("b", interactive),
            })),
            GLib.VariantType("(o)"), Gio.DBusCallFlags.NONE, -1, None)
        GLib.timeout_add_seconds(timeout, on_timeout)
        loop.run()
    finally:
        bus.signal_unsubscribe(sub)

    code = result.get("code")
    if code == "timeout":
        raise CaptureError(f"portal did not answer within {timeout}s. Check the screen for a permission dialog "
                           "waiting for an answer; also check that no other screenshot app is busy")
    if code == 1:
        raise CaptureError("portal: the screenshot was cancelled or permission was denied")
    if code != 0 or not result.get("uri"):
        raise CaptureError(f"portal failed (response {code})")

    src = urllib.parse.unquote(urllib.parse.urlparse(result["uri"]).path)
    shutil.move(src, out_path)  # the portal saves into ~/Pictures; move it out
    _check_file(out_path)


def _gnome_screenshot(out_path):
    _run(["gnome-screenshot", "-f", out_path])
    _check_file(out_path)


def _grim(out_path):
    _run(["grim", out_path])
    _check_file(out_path)


def _spectacle(out_path):
    _run(["spectacle", "-b", "-n", "-f", "-o", out_path])
    _check_file(out_path)


def _pillow_x11(out_path):
    try:
        from PIL import ImageGrab
    except ImportError:
        raise CaptureError("Pillow is not installed")
    ImageGrab.grab(xdisplay=os.environ.get("DISPLAY")).save(out_path)
    _check_file(out_path)


def _maim(out_path):
    _run(["maim", out_path])
    _check_file(out_path)


def _scrot(out_path):
    _run(["scrot", "-o", out_path])
    _check_file(out_path)


def _import(out_path):
    _run(["import", "-window", "root", out_path])
    _check_file(out_path)


def _ffmpeg_x11(out_path):
    display = os.environ.get("DISPLAY", ":0")
    _run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-i", display, "-frames:v", "1", out_path])
    _check_file(out_path)


METHODS = {
    "portal": (_portal, None),
    "gnome-screenshot": (_gnome_screenshot, "gnome-screenshot"),
    "grim": (_grim, "grim"),
    "spectacle": (_spectacle, "spectacle"),
    "pillow": (_pillow_x11, None),
    "maim": (_maim, "maim"),
    "scrot": (_scrot, "scrot"),
    "import": (_import, "import"),
    "ffmpeg": (_ffmpeg_x11, "ffmpeg"),
}

ORDER = {
    # X11 grabbers only see the XWayland layer on Wayland, so they are not tried there.
    "wayland": ["portal", "gnome-screenshot", "grim", "spectacle"],
    "x11": ["pillow", "maim", "scrot", "import", "ffmpeg", "portal", "gnome-screenshot"],
    "unknown": ["portal", "gnome-screenshot", "grim", "spectacle", "pillow", "maim", "scrot", "import"],
}


X11_ONLY = {"pillow", "maim", "scrot", "import", "ffmpeg"}


def capture(out_path, method=None):
    session = session_type()
    if method in X11_ONLY and session == "wayland":
        raise CaptureError(f"--method {method} only works in an X11 session; on Wayland it sees only the XWayland "
                           f"layer and gives a black or partial image. Use one of: {', '.join(ORDER['wayland'])}")
    names = [method] if method else ORDER[session]
    errors = []
    for name in names:
        if name not in METHODS:
            raise CaptureError(f"unknown method {name!r}; choose from {', '.join(METHODS)}")
        fn, binary = METHODS[name]
        if binary and not shutil.which(binary):
            errors.append(f"{name}: not installed")
            continue
        try:
            fn(out_path)
            return name
        except CaptureError as e:
            errors.append(f"{name}: {e}")
        except Exception as e:  # keep trying the next method
            errors.append(f"{name}: {type(e).__name__}: {e}")
    raise CaptureError("every capture method failed:\n  " + "\n  ".join(errors))


# ---------------------------------------------------------------- monitors

def _monitors_mutter():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    reply = bus.call_sync(
        "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
        "org.gnome.Mutter.DisplayConfig", "GetCurrentState",
        None, None, 0, 2000, None)
    _serial, monitors, logical, props = reply.unpack()
    logical_layout = props.get("layout-mode", 1) == 1  # 1 = logical, 2 = physical

    modes = {}
    for (connector, _v, _p, _s), mode_list, _mprops in monitors:
        for _id, w, h, _rate, _pref, _scales, mprops in mode_list:
            if mprops.get("is-current"):
                modes[connector] = (w, h)

    out = []
    for x, y, scale, transform, primary, mons, _lprops in logical:
        connector = mons[0][0]
        if connector not in modes:
            continue
        w, h = modes[connector]
        if transform in (1, 3, 5, 7):  # 90 / 270 degree rotations
            w, h = h, w
        if logical_layout:
            w, h = round(w / scale), round(h / scale)
        out.append({"name": connector, "x": x, "y": y, "width": w, "height": h,
                    "primary": bool(primary), "scale": scale})
    return out


def _monitors_xrandr():
    text = _run(["xrandr", "--listmonitors"], timeout=5)
    out = []
    for line in text.splitlines()[1:]:
        m = re.search(r"(\*?)(\S+)\s+(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)\s+(\S+)", line)
        if m:
            out.append({"name": m.group(7), "x": int(m.group(5)), "y": int(m.group(6)),
                        "width": int(m.group(3)), "height": int(m.group(4)),
                        "primary": "*" in line.split()[1], "scale": 1.0})
    return out


def list_monitors():
    for fn in (_monitors_mutter, _monitors_xrandr):
        try:
            mons = fn()
            if mons:
                return sorted(mons, key=lambda m: (m["x"], m["y"]))
        except Exception:
            continue
    return []
