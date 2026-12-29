#!/usr/bin/env python3
"""Edit any PNG: labelled grid to read coordinates, crop, info. Same on every OS.

Every --box is "x,y,w,h" in pixels relative to the frame: the whole image, or
one monitor with --monitor (needs the <image>.png.json that capture.py writes).
Grid labels use the same frame, so a box read off a grid can be passed straight
to crop with the same --monitor.

    image_tool.py grid  shot.png --out /tmp/sc-grid.png              # grid over the whole image
    image_tool.py grid  shot.png --monitor 1 --out /tmp/sc-grid.png  # one monitor of a capture.py image
    image_tool.py grid  shot.png --box 600,200,500,400 --scale 2 --step 50 --out /tmp/sc-zoom.png
    image_tool.py crop  shot.png --box 40,60,800,500 --replace       # keep only that part, in place
    image_tool.py crop  full.png --monitor primary --box 640,220,420,300 --out part.png
    image_tool.py crop  full.png --desktop-box 1920,30,1920,1050 --out win.png   # a window frame from open_app.py
    image_tool.py info  shot.png
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screencap import ImageError, capture, image  # noqa: E402
from screencap.cli import emit, non_negative_int, parser, positive_float, positive_int, run  # noqa: E402


def load_sidecar(path):
    import json
    try:
        with open(path + ".json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def default_out(src, suffix):
    stem, _ = os.path.splitext(src)
    return f"{stem}-{suffix}.png"


def frame_for(args, side):
    if args.monitor is not None:
        return image.pick_monitor(side, args.monitor)
    return None


def cmd_info(args):
    side = load_sidecar(args.image) or {}
    return {"path": os.path.abspath(args.image), **image.info(args.image, args.engine),
            "monitors": side.get("monitors")}


def cmd_crop(args):
    side = load_sidecar(args.image)
    if args.desktop_box:
        if args.monitor is not None or args.box:
            raise ImageError("--desktop-box cannot be combined with --monitor or --box")
        if not side:
            raise ImageError("--desktop-box needs the <image>.png.json sidecar written by capture.py")
        frame, box = None, capture.desktop_to_image(side, image.parse_box(args.desktop_box, "--desktop-box"))
    else:
        frame, box = frame_for(args, side), (image.parse_box(args.box) if args.box else None)
    if args.replace and args.out:
        raise ImageError("use --replace or --out, not both")
    out = args.image if args.replace else (args.out or default_out(args.image, "crop"))
    tmp = out + ".part.png" if args.replace else out
    res = image.crop(args.image, tmp, frame=frame, box=box, pad=args.pad, scale=args.scale, engine=args.engine)
    if args.replace:
        os.replace(tmp, out)
        if os.path.exists(args.image + ".json"):
            os.remove(args.image + ".json")  # the layout no longer describes the image
    res["path"] = os.path.abspath(out)
    return res


def cmd_grid(args):
    side = load_sidecar(args.image)
    out = args.out or default_out(args.image, "grid")
    res = image.grid(args.image, out, frame=frame_for(args, side), box=image.parse_box(args.box) if args.box else None,
                     step=args.step, scale=args.scale, engine=args.engine)
    res["path"] = os.path.abspath(out)
    res["frame"] = f"monitor {args.monitor}" if args.monitor is not None else "image"
    return res


def main():
    ap = parser(__doc__)
    ap.add_argument("--engine", choices=["pillow", "pure"], help="force an image engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("info", help="size, engine and monitor layout")
    p.add_argument("image")

    for name, helptext in (("crop", "cut out a monitor and/or a box"),
                           ("grid", "draw a labelled coordinate grid to read positions")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("image")
        p.add_argument("--monitor", help="monitor index, name, or 'primary' (sets the frame)")
        p.add_argument("--box", help="x,y,w,h inside the frame")
        p.add_argument("--scale", type=positive_float, default=1.0,
                       help="resize the result, > 0 (e.g. 2 to zoom in, 0.5 to shrink)")
        p.add_argument("--out", help="output PNG path")
        if name == "crop":
            p.add_argument("--desktop-box", help="x,y,w,h in desktop coordinates, e.g. a frame from open_app.py")
            p.add_argument("--pad", type=non_negative_int, default=0,
                           help="extra pixels around the box (kept inside the frame)")
            p.add_argument("--replace", action="store_true", help="overwrite the input with the crop")
        else:
            p.add_argument("--step", type=positive_int, default=100, help="grid spacing in frame pixels")

    args = ap.parse_args()
    emit({"info": cmd_info, "crop": cmd_crop, "grid": cmd_grid}[args.cmd](args))
    return 0


if __name__ == "__main__":
    run(main, "image_tool")
