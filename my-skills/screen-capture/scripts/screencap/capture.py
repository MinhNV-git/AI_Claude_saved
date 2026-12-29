"""Capture layer: grab the whole desktop (every monitor) into one PNG.

OS backends (capture_linux.py, capture_windows.py) each expose:

    capture(out_path, method=None) -> str   name of the method used
    list_monitors() -> list[dict]            {"name", "x", "y", "width", "height", "primary", "scale"}
                                             in desktop coordinates, [] when unknown
"""

import datetime
import getpass
import os
import struct
import tempfile
import time

from . import CaptureError, system


def backend():
    if system() == "Linux":
        from . import capture_linux as b
    else:
        from . import capture_windows as b
    return b


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise CaptureError(f"{path} is not a PNG")
    return struct.unpack(">II", head[16:24])


class capture_lock:
    """One capture at a time per user. Screenshot services (the GNOME portal
    in particular) do not answer a second request while one is running."""

    def __init__(self, timeout=120):
        self.path = os.path.join(tempfile.gettempdir(), f"screen-capture-{getpass.getuser()}.lock")
        self.timeout = timeout

    def __enter__(self):
        self.f = open(self.path, "a+")
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.monotonic() > deadline:
                    self.f.close()
                    raise CaptureError(f"another capture has been running for over {self.timeout}s ({self.path})")
                time.sleep(0.1)

    def __exit__(self, *exc):
        try:
            if os.name == "nt":
                import msvcrt
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
        finally:
            self.f.close()


def looks_blank(path, width, height):
    """A PNG of one flat colour compresses to almost nothing. Cheap check that
    catches black images from grabbers that cannot see the screen."""
    return os.path.getsize(path) < max(2048, width * height // 400)


def monitors_in_image(monitors, width, height):
    """Map desktop coordinates to image pixels (handles negative origins and
    images saved at a different scale than the logical layout)."""
    if not monitors:
        return [{"index": 0, "name": "all", "x": 0, "y": 0, "width": width, "height": height, "primary": True}]
    minx = min(m["x"] for m in monitors)
    miny = min(m["y"] for m in monitors)
    maxx = max(m["x"] + m["width"] for m in monitors)
    maxy = max(m["y"] + m["height"] for m in monitors)
    sx, sy = width / (maxx - minx), height / (maxy - miny)
    return [{"index": i, "name": m["name"], "primary": m["primary"],
             "x": round((m["x"] - minx) * sx), "y": round((m["y"] - miny) * sy),
             "width": round(m["width"] * sx), "height": round(m["height"] * sy)}
            for i, m in enumerate(monitors)]


def desktop_to_image(layout, box):
    """Convert a box in desktop coordinates (a window frame) to image pixels,
    using the layout returned by grab()."""
    desk = layout.get("desktop_monitors") or []
    img = {m["name"]: m for m in layout.get("monitors") or []}
    if not desk or not img:
        return tuple(box)  # no layout known: assume the image is the desktop
    minx, miny = min(m["x"] for m in desk), min(m["y"] for m in desk)
    ref = desk[0]
    sx = img[ref["name"]]["width"] / ref["width"]
    sy = img[ref["name"]]["height"] / ref["height"]
    x, y, w, h = box
    return round((x - minx) * sx), round((y - miny) * sy), round(w * sx), round(h * sy)


def list_monitors():
    return backend().list_monitors()


def grab(out_path, method=None):
    """Capture every monitor into out_path. Returns the layout dict:
    {path, width, height, method, captured_at, monitors (image pixels),
    desktop_monitors (desktop coordinates)[, warning]}."""
    b = backend()
    monitors = b.list_monitors()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with capture_lock():
        used = b.capture(out_path, method)
    width, height = png_size(out_path)
    info = {"path": os.path.abspath(out_path), "width": width, "height": height, "method": used,
            "captured_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "monitors": monitors_in_image(monitors, width, height), "desktop_monitors": monitors}
    if looks_blank(out_path, width, height):
        info["warning"] = ("the image is almost one flat colour (often all black): this method may not see "
                           "the screen. Open it to check, or try another --method.")
    return info
