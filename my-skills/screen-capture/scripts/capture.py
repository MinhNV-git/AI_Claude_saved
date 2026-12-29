#!/usr/bin/env python3
"""Low level: grab the whole desktop (every monitor) into one PNG and keep it.

Normally use shot.py, which captures, crops and deletes the full screenshot.
Use this when you need the full image to read coordinates first (with
image_tool.py grid), and delete it afterwards.

Writes <name>.png and a sidecar <name>.png.json saying where each monitor sits
in the image, then prints that JSON.

    capture.py --out /tmp/sc-full.png    # exact file (overwritten)
    capture.py --dir /tmp                # <dir>/<time>.png
    capture.py                           # default folder: $SCREEN_CAPTURE_DIR or <Pictures>/screen-capture
    capture.py --delay 3                 # wait 3 s first
    capture.py --method portal           # force one method
    capture.py --monitors                # only print the monitor layout

Methods: Linux Wayland portal, gnome-screenshot, grim, spectacle; Linux X11
pillow, maim, scrot, import, ffmpeg; Windows pillow, powershell.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screencap import capture, paths  # noqa: E402
from screencap.cli import emit, non_negative_float, parser, run  # noqa: E402


def main():
    ap = parser(__doc__)
    ap.add_argument("--out", help="output PNG path (overwritten)")
    ap.add_argument("--dir", help="output folder")
    ap.add_argument("--delay", type=non_negative_float, default=0, help="seconds to wait before capturing")
    ap.add_argument("--method", help="force a capture method")
    ap.add_argument("--monitors", action="store_true", help="only print the monitor layout")
    args = ap.parse_args()

    if args.monitors:
        emit({"monitors": capture.list_monitors()})
        return 0
    out = paths.resolve_out(out=args.out, folder=args.dir)
    if args.delay:
        time.sleep(args.delay)
    info = capture.grab(out, args.method)
    if info.get("warning"):
        print(f"capture warning: {info['warning']}", file=sys.stderr)
    with open(out + ".json", "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    emit(info)
    return 0


if __name__ == "__main__":
    run(main, "capture")
