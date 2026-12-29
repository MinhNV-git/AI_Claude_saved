"""Image engines for the edit layer.

Uses Pillow when it is installed. Otherwise falls back to a small pure-Python
PNG reader/writer (standard library only: slower, a few seconds for a 4K
screenshot, but needs nothing installed). Both engines offer the same five
operations, which is all the edit layer needs:

    open(path) -> img        size(img) -> (w, h)        crop(img, x, y, w, h) -> img
    scale(img, factor) -> img                          fill_rect(img, x0, y0, x1, y1, rgb)
    save(img, path)
"""

import struct
import zlib

try:
    from PIL import Image as _PIL
except ImportError:  # pragma: no cover - depends on the machine
    _PIL = None


class PillowEngine:
    name = "pillow"

    def open(self, path):
        img = _PIL.open(path)
        img.load()
        return img.convert("RGBA" if "A" in img.getbands() else "RGB")

    def size(self, img):
        return img.size

    def crop(self, img, x, y, w, h):
        return img.crop((x, y, x + w, y + h))

    def scale(self, img, factor):
        w, h = img.size
        return img.resize((max(1, round(w * factor)), max(1, round(h * factor))), _PIL.LANCZOS)

    def fill_rect(self, img, x0, y0, x1, y1, rgb):
        w, h = img.size
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        if x1 > x0 and y1 > y0:
            color = rgb + (255,) if img.mode == "RGBA" else rgb
            img.paste(color, (x0, y0, x1, y1))

    def save(self, img, path):
        img.save(path)


class _Raw:
    __slots__ = ("w", "h", "ch", "rows")

    def __init__(self, w, h, ch, rows):
        self.w, self.h, self.ch, self.rows = w, h, ch, rows


class PurePngEngine:
    """8-bit, non-interlaced PNG (gray, RGB, palette, gray+alpha, RGBA).
    That covers what every screenshot tool writes."""

    name = "pure-python"

    def open(self, path):
        with open(path, "rb") as f:
            data = f.read()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"{path} is not a PNG")
        pos, idat, palette, trns = 8, [], None, None
        while pos < len(data):
            length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
            body = data[pos + 8:pos + 8 + length]
            pos += 12 + length
            if ctype == b"IHDR":
                w, h, depth, color, _c, _f, interlace = struct.unpack(">IIBBBBB", body)
            elif ctype == b"PLTE":
                palette = body
            elif ctype == b"tRNS":
                trns = body
            elif ctype == b"IDAT":
                idat.append(body)
            elif ctype == b"IEND":
                break
        if depth != 8 or interlace:
            raise ValueError("only 8-bit non-interlaced PNG is supported without Pillow (pip install pillow)")
        src_ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
        raw = zlib.decompress(b"".join(idat))
        stride = w * src_ch
        rows, prev, p = [], bytearray(stride), 0
        for _ in range(h):
            ftype = raw[p]
            line = bytearray(raw[p + 1:p + 1 + stride])
            p += 1 + stride
            _unfilter(ftype, line, prev, src_ch)
            rows.append(line)
            prev = line
        # normalise to RGB or RGBA
        if color == 2 or color == 6:
            return _Raw(w, h, src_ch, rows)
        out = []
        if color == 0:
            for r in rows:
                out.append(bytearray(b for v in r for b in (v, v, v)))
            return _Raw(w, h, 3, out)
        if color == 4:
            for r in rows:
                out.append(bytearray(b for i in range(0, len(r), 2) for b in (r[i], r[i], r[i], r[i + 1])))
            return _Raw(w, h, 4, out)
        # palette
        has_alpha = trns is not None
        lut = []
        for i in range(len(palette) // 3):
            rgb = bytes(palette[i * 3:i * 3 + 3])
            lut.append(rgb + bytes([trns[i] if has_alpha and i < len(trns) else 255]) if has_alpha else rgb)
        for r in rows:
            out.append(bytearray(b"".join(lut[v] for v in r)))
        return _Raw(w, h, 4 if has_alpha else 3, out)

    def size(self, img):
        return img.w, img.h

    def crop(self, img, x, y, w, h):
        ch = img.ch
        rows = [bytearray(img.rows[r][x * ch:(x + w) * ch]) for r in range(y, y + h)]
        return _Raw(w, h, ch, rows)

    def scale(self, img, factor):  # nearest neighbour
        ch = img.ch
        nw, nh = max(1, round(img.w * factor)), max(1, round(img.h * factor))
        xs = [min(img.w - 1, int(i / factor)) for i in range(nw)]
        rows = []
        for j in range(nh):
            src = img.rows[min(img.h - 1, int(j / factor))]
            rows.append(bytearray(b"".join(bytes(src[x * ch:x * ch + ch]) for x in xs)))
        return _Raw(nw, nh, ch, rows)

    def fill_rect(self, img, x0, y0, x1, y1, rgb):
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(img.w, x1), min(img.h, y1)
        if x1 <= x0 or y1 <= y0:
            return
        px = bytes(rgb) + (b"\xff" if img.ch == 4 else b"")
        seg = px * (x1 - x0)
        for r in range(y0, y1):
            img.rows[r][x0 * img.ch:x1 * img.ch] = seg

    def save(self, img, path):
        color = 6 if img.ch == 4 else 2
        raw = b"".join(b"\x00" + bytes(r) for r in img.rows)

        def chunk(t, body):
            return struct.pack(">I", len(body)) + t + body + struct.pack(">I", zlib.crc32(t + body) & 0xFFFFFFFF)

        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
            f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", img.w, img.h, 8, color, 0, 0, 0)))
            f.write(chunk(b"IDAT", zlib.compress(raw, 6)))
            f.write(chunk(b"IEND", b""))


def _unfilter(ftype, line, prev, bpp):
    n = len(line)
    if ftype == 0:
        return
    if ftype == 1:  # Sub
        for i in range(bpp, n):
            line[i] = (line[i] + line[i - bpp]) & 0xFF
    elif ftype == 2:  # Up
        line[:] = bytes((a + b) & 0xFF for a, b in zip(line, prev))
    elif ftype == 3:  # Average
        for i in range(bpp):
            line[i] = (line[i] + (prev[i] >> 1)) & 0xFF
        for i in range(bpp, n):
            line[i] = (line[i] + ((line[i - bpp] + prev[i]) >> 1)) & 0xFF
    elif ftype == 4:  # Paeth
        for i in range(bpp):
            line[i] = (line[i] + prev[i]) & 0xFF
        for i in range(bpp, n):
            a, b, c = line[i - bpp], prev[i], prev[i - bpp]
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
            line[i] = (line[i] + pred) & 0xFF
    else:
        raise ValueError(f"bad PNG filter type {ftype}")


def get_engine(prefer=None):
    if prefer == "pure" or (_PIL is None and prefer != "pillow"):
        return PurePngEngine()
    if _PIL is None:
        raise RuntimeError("Pillow is not installed (pip install pillow)")
    return PillowEngine()
