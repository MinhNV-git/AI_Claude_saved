"""Window layer: find an app's window, open it (launching the app if needed),
bring it to the front, and put the desktop back the way it was afterwards.

OS backends (window_linux.py, window_windows.py) each expose:

    list_windows() -> [{"id", "title", "app", "app_instance", "pid", "focused",
                        "x", "y", "width", "height"}]     frames in desktop coordinates
    activate(win)        bring to the front (un-minimising it)
    is_minimized(win) -> bool
    minimize(win)
    frame(win) -> {"x", "y", "width", "height"}
    launch(app, command=None) -> {"how", "target", "hints"}

A browser tab is reached through its browser window: the window title is the
title of the tab that is active in that window.
"""

import time

from . import NotFound, WindowError, system


def backend():
    if system() == "Linux":
        from . import window_linux as b
    else:
        from . import window_windows as b
    return b


def _norm(s):
    return (s or "").casefold()


def match(windows, title=None, exact=False, app=None):
    """Windows matching the request, best first: exact app id, then the last part of a
    reverse-DNS id ("vscode" for com.microsoft.VSCode), then part of the id; ties go to
    the focused window, then the larger one."""
    out = []
    for w in windows:
        rank = None
        if app is not None:
            names = [_norm(w.get("app")), _norm(w.get("app_instance")), _norm(w.get("app")).removesuffix(".exe")]
            a = _norm(app).removesuffix(".exe")
            if a in names:
                rank = 0
            elif any(n.split(".")[-1] == a for n in names if n):
                rank = 1
            elif any(a in n for n in names if n):
                rank = 2
        elif exact:
            rank = 0 if w.get("title") == title else None
        elif _norm(title) in _norm(w.get("title")):
            rank = 0
        if rank is not None:
            out.append((rank, w))
    out.sort(key=lambda rw: (rw[0], not rw[1].get("focused"), -(rw[1].get("width", 0) * rw[1].get("height", 0))))
    return [w for _r, w in out]


def describe(win):
    return {k: win.get(k) for k in ("id", "title", "app")}


def _wait_for_window(b, app, title, exact, hints, known_ids, timeout):
    """Poll until a window for the launched app appears; prefer a window that is new."""
    deadline = time.monotonic() + timeout
    while True:
        windows = b.list_windows()
        found = match(windows, title=title, exact=exact, app=app)
        if not found and app is not None:
            for h in hints:  # the .desktop / shortcut names, e.g. StartupWMClass or "Visual Studio Code"
                found = match(windows, app=h) or match(windows, title=h)
                if found:
                    break
        new = [w for w in found if w["id"] not in known_ids]
        if new or (found and time.monotonic() > deadline - timeout / 2):
            return (new or found)[0]
        if time.monotonic() > deadline:
            return None
        time.sleep(0.3)


def open_window(app=None, title=None, exact=False, launch=True, command=None, timeout=20.0, settle=0.5):
    """Bring the requested window to the front, launching the app when no window
    matches (and launch is true). Returns a dict with the window, its frame, how it
    was reached, and the state needed by restore()."""
    if app is None and title is None:
        raise WindowError("give an app name or a window title")
    b = backend()
    windows = b.list_windows()
    previous = next((w for w in windows if w.get("focused")), None)
    found = match(windows, title=title, exact=exact, app=app)
    launched = None
    if found:
        win = found[0]
        was_minimized = b.is_minimized(win)
    else:
        if not (launch and (app or command)):
            raise NotFound(f"no window matches {app or title!r}; run open_app.py --list to see the windows")
        launched = b.launch(app or title, command)
        win = _wait_for_window(b, app, title, exact, launched["hints"], {w["id"] for w in windows}, timeout)
        if win is None:
            raise NotFound(f"started {launched['target']} but no matching window appeared within {timeout:g}s")
        was_minimized = False
    b.activate(win)
    time.sleep(settle)
    result = {"window": describe(win), "frame": b.frame(win),
              "state": "launched" if launched else ("restored-from-minimized" if was_minimized else "focused"),
              "matches": len(found)}
    if launched:
        result["launched"] = {k: launched[k] for k in ("how", "target")}
    if len(found) > 1:
        result["other_matches"] = [w["title"] for w in found[1:6]]
    result["_restore"] = {"previous": previous, "target": win, "was_minimized": was_minimized,
                          "launched": bool(launched)}
    return result


def restore(info):
    """Undo open_window(): minimise the target again if it was minimised, then give the
    focus back to the window that had it. A launched app is left open. Best effort:
    returns what was done (or why not)."""
    r = info.get("_restore") or {}
    b = backend()
    done = []
    target, previous = r.get("target"), r.get("previous")
    try:
        if target and r.get("was_minimized"):
            b.minimize(target)
            done.append("minimized target again")
        if previous and (not target or previous["id"] != target["id"]):
            b.activate(previous)
            done.append(f"focused {previous['title']!r} again")
    except WindowError as e:
        done.append(f"could not restore: {e}")
    return done or ["nothing to restore"]


def public(info):
    """open_window() result without the internal restore state (for printing)."""
    return {k: v for k, v in info.items() if not k.startswith("_")}
