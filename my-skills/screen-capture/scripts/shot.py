#!/usr/bin/env python3
"""Screenshot an app's window (or the screen) and keep only the part asked for.

Steps: bring the window to the front (launching the app if it is not running),
capture the desktop, give the focus back to the window that had it before,
crop, save only the crop. The full screenshot is a temporary file and is
always deleted.

    shot.py --app code                         # the whole VS Code window
    shot.py --title "Zalo"                     # a window whose title contains "Zalo"
    shot.py --app google-chrome --box 0,80,1200,700      # part of the window (x,y,w,h in the window)
    shot.py --screen --monitor primary         # a whole monitor, no window
    shot.py --app code --dir ~/shots --name vscode       # -> ~/shots/vscode.png
    shot.py --app code --out /tmp/vscode.png             # exact file

Saved to --out, or <--dir or the default folder>/<--name or app>-<time>.png.
Default folder: $SCREEN_CAPTURE_DIR, else <Pictures>/screen-capture.
Prints JSON with "path". Exit 0 done, 2 error, 3 no window matched.

A browser tab: its window title is the title of the tab that is active in that
window, so use --title with the tab's title (switch to the tab first if it is
not the active one, e.g. with Claude in Chrome).
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screencap import capture, image, paths, window  # noqa: E402
from screencap.cli import (emit, non_negative_float, non_negative_int, parser, positive_float,  # noqa: E402
                           run)


def output_path(args):
    if args.out:
        return paths.resolve_out(out=args.out)
    folder = os.path.abspath(os.path.expanduser(args.dir)) if args.dir else paths.default_dir()
    os.makedirs(folder, exist_ok=True)
    if args.name:
        stem = os.path.join(folder, paths.slug(args.name, 80))
        path, n = stem + ".png", 2
        while os.path.exists(path):
            path, n = f"{stem}-{n}.png", n + 1
        return path
    return paths.unique_path(folder, paths.slug(args.app or args.title or "screen"))


def main():
    ap = parser(__doc__)
    t = ap.add_argument_group("what to capture (one of)")
    g = t.add_mutually_exclusive_group()
    g.add_argument("--app", help="app name or id: code, vscode, google-chrome, chrome.exe, Zalo ...")
    g.add_argument("--title", help="text in the window title (case-insensitive unless --exact)")
    g.add_argument("--screen", action="store_true", help="no window: the whole desktop, or --monitor")
    t.add_argument("--exact", action="store_true", help="--title must equal the whole title")
    t.add_argument("--monitor", help="with --screen: monitor index, name or 'primary'")

    p = ap.add_argument_group("which part")
    p.add_argument("--box", help="x,y,w,h inside the window (or the screen/monitor); default: all of it")
    p.add_argument("--pad", type=non_negative_int, default=0, help="extra pixels around the box")
    p.add_argument("--scale", type=positive_float, default=1.0, help="resize the result (e.g. 0.5)")

    o = ap.add_argument_group("where to save")
    o.add_argument("--out", help="exact output file (overwritten)")
    o.add_argument("--dir", help="output folder (default: $SCREEN_CAPTURE_DIR or <Pictures>/screen-capture)")
    o.add_argument("--name", help="file name in that folder, without .png (default: <app>-<time>)")

    b = ap.add_argument_group("behaviour")
    b.add_argument("--no-launch", action="store_true", help="fail instead of starting the app when it is not open")
    b.add_argument("--cmd", help="command that starts the app, when its name is not enough")
    b.add_argument("--no-restore", action="store_true", help="leave the captured window in front afterwards")
    b.add_argument("--timeout", type=positive_float, default=20, help="seconds to wait for a launched app (20)")
    b.add_argument("--settle", type=non_negative_float, default=0.5,
                   help="seconds to wait after focusing, so the window is redrawn (0.5)")
    b.add_argument("--delay", type=non_negative_float, default=0, help="extra seconds before capturing")
    b.add_argument("--method", help="force a capture method (see capture.py)")
    b.add_argument("--engine", choices=["pillow", "pure"], help="force an image engine")
    args = ap.parse_args()

    if args.monitor is not None and (args.app or args.title):
        ap.error("--monitor goes with --screen, not with --app/--title")
    if args.exact and not args.title:
        ap.error("--exact goes with --title")
    box = image.parse_box(args.box) if args.box else None
    out = output_path(args)

    focus = None
    if args.app or args.title:
        focus = window.open_window(app=args.app, title=args.title, exact=args.exact, launch=not args.no_launch,
                                   command=args.cmd, timeout=args.timeout, settle=args.settle)
    tmp = paths.temp_png()
    restored = None
    try:
        if args.delay:
            time.sleep(args.delay)
        try:
            layout = capture.grab(tmp, args.method)
        finally:
            if focus and not args.no_restore:
                restored = window.restore(focus)
        if focus:
            frame = capture.desktop_to_image(layout, [focus["frame"][k] for k in ("x", "y", "width", "height")])
        elif args.monitor is not None:
            frame = image.pick_monitor(layout, args.monitor)
        else:
            frame = None
        result = image.crop(tmp, out, frame=frame, box=box, pad=args.pad, scale=args.scale, engine=args.engine)
    except BaseException:
        if os.path.exists(out) and os.path.getsize(out) == 0:
            os.remove(out)
        raise
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

    report = {"path": result["path"], "width": result["width"], "height": result["height"],
              "region": result["region_in_frame"], "capture_method": layout["method"]}
    if focus:
        report.update(window.public(focus))
        report["restored"] = restored or ["not restored (--no-restore)"]
    if layout.get("warning"):
        report["warning"] = layout["warning"]
        print(f"shot warning: {layout['warning']}", file=sys.stderr)
    emit(report)
    return 0


if __name__ == "__main__":
    run(main, "shot")
