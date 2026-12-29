"""Edit layer: crop, zoom and draw coordinate grids. Same on every OS.

Coordinates: a box is (x, y, w, h) in pixels relative to a frame. The frame is
the whole image, one monitor (from the capture layout), or any rectangle the
caller gives (shot.py uses the window's frame). Boxes and padding are clamped
to the frame, so a crop never spills onto the next monitor or window.
"""

from . import ImageError
from .image_engine import get_engine

MIN_LINE_GAP = 8      # output pixels between grid lines
MAX_SIDE = 16000      # largest output image side, in pixels

# 3x5 bitmap font, enough for coordinate labels
FONT = {
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "001", "001", "001"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    ",": ["000", "000", "000", "010", "100"], "-": ["000", "000", "111", "000", "000"],
}


def parse_box(text, what="--box"):
    try:
        x, y, w, h = (int(round(float(v))) for v in text.split(","))
    except ValueError:
        raise ImageError(f"{what} must be x,y,w,h, got {text!r}")
    if w <= 0 or h <= 0:
        raise ImageError(f"{what} width and height must be > 0")
    return x, y, w, h


def pick_monitor(layout, key):
    mons = (layout or {}).get("monitors") or []
    if not mons:
        raise ImageError("no monitor layout for this image (missing <image>.png.json); use --box on the whole image")
    key = str(key)
    if key == "primary":
        found = [m for m in mons if m.get("primary")]
    elif key.isdigit():
        found = [m for m in mons if m["index"] == int(key)]
    else:
        found = [m for m in mons if m["name"].lower() == key.lower()]
    if not found:
        names = ", ".join(f'{m["index"]}={m["name"]}' for m in mons)
        raise ImageError(f"no monitor {key!r}; available: {names}, primary")
    m = found[0]
    return (m["x"], m["y"], m["width"], m["height"])


def resolve(img_w, img_h, frame=None, box=None, pad=0):
    """Return the region (x, y, w, h) in image pixels: box (relative to frame, default
    the whole frame) plus padding, clamped to the frame and the image."""
    fx, fy, fw, fh = frame or (0, 0, img_w, img_h)
    bx, by, bw, bh = box if box else (0, 0, fw, fh)
    x0, y0 = max(0, bx - pad), max(0, by - pad)
    x1, y1 = min(fw, bx + bw + pad), min(fh, by + bh + pad)
    x0, y0 = max(0, fx + x0), max(0, fy + y0)
    x1, y1 = min(img_w, fx + x1), min(img_h, fy + y1)
    if x1 <= x0 or y1 <= y0:
        raise ImageError(f"the box is outside the frame (frame size {fw}x{fh})")
    return x0, y0, x1 - x0, y1 - y0


def check_scaled_size(w, h, scale):
    if max(w, h) * scale > MAX_SIDE:
        raise ImageError(f"--scale {scale:g} would make a {round(w * scale)}x{round(h * scale)} image "
                         f"(limit {MAX_SIDE} px a side); crop a smaller --box first")


def crop(src, out, frame=None, box=None, pad=0, scale=1.0, engine=None):
    """Cut region (box in frame) out of src and save it to out. Returns a result dict."""
    eng = get_engine(engine)
    img = eng.open(src)
    w, h = eng.size(img)
    x, y, cw, ch = resolve(w, h, frame, box, pad)
    check_scaled_size(cw, ch, scale)
    part = eng.crop(img, x, y, cw, ch)
    if scale != 1:
        part = eng.scale(part, scale)
    eng.save(part, out)
    ow, oh = eng.size(part)
    fx, fy = (frame or (0, 0))[:2]
    return {"path": out, "width": ow, "height": oh, "region_in_image": [x, y, cw, ch],
            "region_in_frame": [x - fx, y - fy, cw, ch], "engine": eng.name}


def _draw_text(eng, img, x, y, text, px, fg, bg):
    width = len(text) * 4 * px + px
    eng.fill_rect(img, x, y, x + width, y + 7 * px, bg)
    for i, ch in enumerate(text):
        glyph = FONT.get(ch)
        if not glyph:
            continue
        ox = x + px + i * 4 * px
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    eng.fill_rect(img, ox + c * px, y + px + r * px, ox + (c + 1) * px, y + px + (r + 1) * px, fg)


def grid(src, out, frame=None, box=None, step=100, scale=1.0, engine=None):
    """Save the region with a labelled grid; labels are in frame coordinates, so a
    box read off it can be passed to crop() with the same frame."""
    if step * scale < MIN_LINE_GAP:
        raise ImageError(f"--step {step} at --scale {scale:g} puts grid lines {step * scale:g} px apart; "
                         f"use a step of at least {-(-MIN_LINE_GAP // scale):g}")
    eng = get_engine(engine)
    img = eng.open(src)
    w, h = eng.size(img)
    x, y, rw, rh = resolve(w, h, frame, box)
    check_scaled_size(rw, rh, scale)
    part = eng.crop(img, x, y, rw, rh)
    if scale != 1:
        part = eng.scale(part, scale)
    pw, ph = eng.size(part)
    fx, fy = (frame or (0, 0))[:2]
    ox, oy = x - fx, y - fy  # region origin, in frame coordinates
    label_every = max(1, -(-200 // round(step * scale)))  # keep labels >= ~200 px apart
    line, fg, bg = (255, 0, 255), (255, 255, 255), (0, 0, 0)
    xs = list(range(-(-ox // step) * step, ox + rw, step))
    ys = list(range(-(-oy // step) * step, oy + rh, step))
    for gx in xs:
        cx = round((gx - ox) * scale)
        eng.fill_rect(part, cx, 0, cx + 1, ph, line)
    for gy in ys:
        cy = round((gy - oy) * scale)
        eng.fill_rect(part, 0, cy, pw, cy + 1, line)
    for j, gy in enumerate(ys):
        for i, gx in enumerate(xs):
            if i % label_every == 0 and j % label_every == 0:
                _draw_text(eng, part, round((gx - ox) * scale) + 2, round((gy - oy) * scale) + 2,
                           f"{gx},{gy}", 2, fg, bg)
    eng.save(part, out)
    return {"path": out, "width": pw, "height": ph, "step": step, "scale": scale,
            "region_in_frame": [ox, oy, rw, rh]}


def info(src, engine=None):
    eng = get_engine(engine)
    w, h = eng.size(eng.open(src))
    return {"width": w, "height": h, "engine": eng.name}
