# -*- coding: utf-8 -*-
"""Paints a drawing of the canvas engine with its real pictures and letters, for the miniatures of the designs that have
letters and shapes of their own (skip_canvas_round8). What moves is shown as it is at the start."""

import math
import os
import re

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "resources", "skins", "default", "media")
FONT = os.path.join(ROOT, "resources", "fonts", "Figtree-Bold.ttf")
_READ = {}


def _load(name):
    path = name if os.path.isabs(str(name)) else os.path.join(MEDIA, str(name))
    if path not in _READ:
        if len(_READ) > 400:
            _READ.clear()
        try:
            with Image.open(path) as found:
                _READ[path] = found.convert("RGBA")
        except OSError:
            return None
    return _READ[path]


def _nine(source, width, height, border):
    sw, sh = source.size
    b = max(0, min(int(border), sw // 2 - 1, sh // 2 - 1, width // 2, height // 2))
    out = Image.new("RGBA", (width, height))
    for sx0, sx1, dx0, dx1 in ((0, b, 0, b), (b, sw - b, b, width - b), (sw - b, sw, width - b, width)):
        for sy0, sy1, dy0, dy1 in ((0, b, 0, b), (b, sh - b, b, height - b), (sh - b, sh, height - b, height)):
            if sx1 > sx0 and sy1 > sy0 and dx1 > dx0 and dy1 > dy0:
                out.paste(source.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.BILINEAR), (dx0, dy0))
    return out


def _tinted(picture, colour):
    parts = [band.point(lambda v, m=int(share): v * m // 255) for band, share in zip(picture.split(), colour[:4])]
    return Image.merge("RGBA", parts)


def _filled(source, width, height):
    scale = max(width / float(source.width), height / float(source.height))
    big = source.resize((max(width, int(source.width * scale + .99)), max(height, int(source.height * scale + .99))), Image.BILINEAR)
    left, top = (big.width - width) // 2, (big.height - height) // 2
    return big.crop((left, top, left + width, top + height))


def _put(big, layer, op, x, y):
    turn = (op.get("turn") or 0) if op.get("pivot") else 0
    if turn:
        px, py = op["pivot"]
        t, dx, dy = math.radians(turn), x + layer.width / 2.0 - px, y + layer.height / 2.0 - py
        layer = layer.rotate(-turn, Image.BICUBIC, expand=True)
        x = px + dx * math.cos(t) - dy * math.sin(t) - layer.width / 2.0
        y = py + dx * math.sin(t) + dy * math.cos(t) - layer.height / 2.0
    x, y = int(round(x)), int(round(y))
    if x > -layer.width and y > -layer.height and x < big.width and y < big.height:
        big.alpha_composite(layer, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))


def _colour(op, look, cv, focus):
    if op.get("two"):
        return op["two"][1 if op["two"][0] == focus else 2]
    if op.get("ink"):
        return cv.ink(look, op["ink"], op["ink"] == focus)
    return op.get("color") or look["ink"]


def _digits(big, op, colour):
    figures, shown = op.get("figures"), [ch for ch in str(op["text"]) if ch.isdigit() or ch == ":"]
    if not figures:
        return

    def wide(ch):
        return figures[":"][1] if ch == ":" else figures["figure"]

    x, y, w, h = op["rect"]
    total = sum(wide(ch) for ch in shown)
    at = x + (w - total) / 2.0 if op.get("centre") else x + w - total if op.get("right") else x
    for ch in shown:
        path, own = figures[ch][:2]
        own += 2 * figures["margin"]
        picture = _load(path)
        if picture:
            _put(big, _tinted(picture.resize((max(1, int(own)), max(1, int(h))), Image.BILINEAR), colour), op, at + (wide(ch) - own) / 2.0, y)
        at += wide(ch)


def _words(big, op, colour):
    text = re.sub(r"\[/?[A-Z][^\]]*\]", "", str(op["text"]))
    face = ImageFont.truetype(FONT, max(8, int(round(op["size"]))))
    x, y, w, h = op["rect"]
    wide = min(w, face.getlength(text))
    layer = Image.new("RGBA", (max(1, int(w)), max(1, int(h) + 10)), tuple(colour[:3]) + (0,))
    left = {"r": w - wide, "c": (w - wide) / 2.0}.get(op.get("align", "l"), 0.0)
    ImageDraw.Draw(layer).text((left, h / 2.0), text, font=face, fill=tuple(int(v) for v in colour[:4]), anchor="lm")
    _put(big, layer, op, x, y)


def paint(big, drawing, options, cv, look, focus="skip"):
    """Paint ``drawing`` on ``big`` (1920 x 1080, RGBA)."""
    borders = cv.BORDERS["1080"]
    for op in drawing.ops:
        kind, (x, y, w, h), live = op["t"], op["rect"], op.get("live") or {}
        if op.get("hidden") or op.get("answers") or op.get("unless") == focus or op.get("when", focus) != focus or live.get("kind") == "after":
            continue
        wide, high, colour = max(1, int(round(w))), max(1, int(round(h))), _colour(op, look, cv, focus)
        if live.get("kind") == "fade":
            colour = tuple(colour[:3]) + (live["to"],)  # Instant photo: the picture as it is at the end
        if kind == "slot":
            name, slot = op.get("tex"), op["slot"]
            if name == "shadow":
                small = slot.startswith("shadow_s")
                found = _load("cv_shadow%s%s_1080.png" % ("_s" if small else "", "_h" if look["r"] == 0 else ""))
                if found:
                    _put(big, _nine(found, wide, high, borders["shadow_s" if small else "shadow"]), {}, x, y)
            elif slot.startswith("cut") and name:
                found = _load(name + "_1080.png")
                if found:
                    _put(big, _tinted(_nine(found, wide, high, borders["cut"]), colour), op, x, y)
            elif name and _load(name):
                _put(big, _tinted(_load(name).resize((wide, high), Image.BILINEAR), colour), op, x, y)
        elif kind == "rect":
            _put(big, Image.new("RGBA", (wide, high), tuple(int(v) for v in colour[:4])), op, x, y)
        elif kind == "img" and _load(op.get("tex")):
            _put(big, _tinted(_load(op["tex"]).resize((wide, high), Image.LANCZOS), colour), op, x, y)
        elif kind in ("pic", "frame") and op.get("src") and _load(op["src"]):
            _put(big, _filled(_load(op["src"]), wide, high), op, x, y)
        elif kind == "digits":
            _digits(big, op, colour)
        elif kind == "text":
            for dx, dy in ((-2, -2), (2, -2), (-2, 2), (2, 2)) if op.get("rim") else ():
                _words(big, dict(op, rect=(x + dx, y + dy, w, h)), op["rim"])
            _words(big, op, colour)
