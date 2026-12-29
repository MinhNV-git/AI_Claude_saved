"""Where images go: the default output folder and unique file names."""

import datetime
import os
import re
import tempfile


def pictures_dir():
    """The user's Pictures folder (XDG_PICTURES_DIR on Linux, the shell folder on Windows)."""
    home = os.path.expanduser("~")
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x27, None, 0, buf) == 0:  # CSIDL_MYPICTURES
                return buf.value
        except Exception:
            pass
        return os.path.join(home, "Pictures")
    cfg = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config")), "user-dirs.dirs")
    try:
        with open(cfg, encoding="utf-8") as f:
            for line in f:
                if line.startswith("XDG_PICTURES_DIR="):
                    value = line.split("=", 1)[1].strip().strip('"').replace("$HOME", home)
                    if value:
                        return value
    except OSError:
        pass
    return os.path.join(home, "Pictures")


def default_dir():
    """Default folder for saved images: $SCREEN_CAPTURE_DIR, else <Pictures>/screen-capture."""
    return os.path.expanduser(os.environ.get("SCREEN_CAPTURE_DIR") or os.path.join(pictures_dir(), "screen-capture"))


def slug(text, limit=40):
    """A short, file-name-safe version of a window title or app name."""
    s = re.sub(r"[^\w.-]+", "-", (text or "").strip(), flags=re.UNICODE).strip("-.").lower()
    return s[:limit].rstrip("-.") or "screen"


def unique_path(folder, prefix=None):
    """<folder>/[<prefix>-]<YYYYmmdd-HHMMSS-mmm>.png, with -2, -3... if the name is taken."""
    now = datetime.datetime.now()
    stamp = now.strftime("%Y%m%d-%H%M%S-") + f"{now.microsecond // 1000:03d}"
    base = os.path.join(folder, f"{prefix}-{stamp}" if prefix else stamp)
    path, n = base + ".png", 2
    while os.path.exists(path):
        path, n = f"{base}-{n}.png", n + 1
    return path


def resolve_out(out=None, folder=None, prefix=None):
    """The output file: --out as given, else a unique name in --dir or the default folder.
    Creates the folder."""
    if out:
        path = os.path.abspath(os.path.expanduser(out))
        if not path.lower().endswith(".png"):
            path += ".png"
    else:
        path = unique_path(os.path.abspath(os.path.expanduser(folder)) if folder else default_dir(), prefix)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def temp_png(tag="full"):
    """A new, empty temporary PNG path (the caller deletes it)."""
    fd, path = tempfile.mkstemp(prefix=f"screen-capture-{tag}-", suffix=".png")
    os.close(fd)
    return path
