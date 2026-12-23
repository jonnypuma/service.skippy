# -*- coding: utf-8 -*-
"""The pictures of the designs of round 7 (``skip_canvas_round7``, ``next_canvas_round7``): the film leader, the ticket,
the line round the picture, the station board and the corner of a page. ``gen_skip_canvas.py`` writes them.

Most are white and tinted when drawn. The names are the ones the two modules ask for. Measures are the mockups' own.
"""
from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import next_canvas_round7 as nr7
import skip_canvas as cv
import skip_canvas_round7 as r7

BIG = 4  # painted this much larger, then made small


def white(mask):
    out = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    out.putalpha(mask)
    return out


def small(mask, size):
    return mask.resize((int(size[0]), int(size[1])), Image.LANCZOS)


def undo_icon() -> dict:
    """The arrow of Undo, from the mockup's own outline (24 units)."""
    s = 16
    mask = Image.new("L", (24 * s, 24 * s), 0)
    draw, wide = ImageDraw.Draw(mask), int(round(2.4 * s))
    around = [(15 + 5 * math.cos(math.radians(a)), 17 + 5 * math.sin(math.radians(a))) for a in range(-90, 91, 3)]
    for points in ([(9, 7), (4, 12), (9, 17)], [(4.5, 12), (15, 12)] + around + [(13, 22)]):
        pts = [(x * s, (y - 2.0) * s) for x, y in points]
        draw.line(pts, fill=255, width=wide, joint="curve")
        for x, y in pts:
            draw.ellipse((x - wide / 2.0, y - wide / 2.0, x + wide / 2.0, y + wide / 2.0), fill=255)
    return {"cv_ic_back.png": white(small(mask, (96, 96)))}


# --- the film leader ------------------------------------------------------------------------------
GATE, DISC = (496, 372), (296, 296)  # the frame of the full form; the round one is shown at 148 and 88


def _card_shape(kind, size):
    mask = Image.new("L", (size[0] * BIG, size[1] * BIG), 0)
    draw = ImageDraw.Draw(mask)
    if kind == "disc":
        draw.ellipse((0, 0, mask.width - 1, mask.height - 1), fill=255)
    elif kind == "gate":
        draw.rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), 14 * BIG, fill=255)
    else:
        draw.rectangle((0, 0, mask.width, mask.height), fill=255)
    return mask


def _dark_edge(size, least):
    """Grey: white in the middle, ``least`` (0-1) of it at the corners."""
    out = Image.new("L", size)
    px, (w, h) = out.load(), size
    for y in range(h):
        for x in range(w):
            far = math.hypot(x / (w - 1.0) - 0.5, y / (h - 1.0) - 0.5) / 0.75
            px[x, y] = int(round(255 * (1.0 - (1.0 - least) * min(1.0, max(0.0, (far - 0.25) / 0.75)))))
    return out


def leader() -> dict:
    out = {}
    for kind, size in (("gate", GATE), ("edge", GATE), ("disc", DISC)):
        shape = small(_card_shape(kind, size), size)
        for name, least in (("a", 0.74), ("b", 0.42)):
            grey = _dark_edge(size, least)
            out["cv_ld_%s_%s.png" % (kind, name)] = Image.merge("RGBA", (grey, grey, grey, shape))
    for kind, size in (("gate", GATE), ("disc", DISC)):
        w, h = size[0] * BIG, size[1] * BIG
        shape = _card_shape(kind, size)
        cx, cy, far, least = w / 2.0, h / 2.0, math.hypot(w, h), min(w, h)
        # what the hand has swept, and the hand
        for step in range(r7.SWEEP_FRAMES):
            turn = step / float(r7.SWEEP_FRAMES)
            mask = Image.new("L", (w, h), 0)
            draw = ImageDraw.Draw(mask)
            if step:
                draw.pieslice((cx - far, cy - far, cx + far, cy + far), -90, -90 + 360.0 * turn, fill=77)
            ex, ey = cx + far * math.sin(2 * math.pi * turn), cy - far * math.cos(2 * math.pi * turn)
            draw.line((cx, cy, ex, ey), fill=255, width=int(round(least / 110.0 * 1.4)))
            out["cv_ld_%s_s%02d.png" % (kind, step)] = white(small(ImageChops.multiply(mask, shape), size))
        # the circles and the cross hairs; "s" is for a leader shown small: heavier lines
        for name, cross, heavy in (("l", True, 1.0), ("ls", True, 1.9), ("c", False, 1.0), ("cs", False, 1.9)):
            mask = Image.new("L", (w, h), 0)
            draw = ImageDraw.Draw(mask)
            line = least / 110.0 * heavy
            if cross:
                draw.line((0, cy, w, cy), fill=190, width=int(round(line * 0.8)))
                draw.line((cx, 0, cx, h), fill=190, width=int(round(line * 0.8)))
            for reach, thick in ((0.43, 1.4), (0.36, 1.0)):
                r = least * reach + line * thick / 2.0
                draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=int(round(line * thick)))
            out["cv_ld_%s_%s.png" % (kind, name)] = white(small(ImageChops.multiply(mask, shape), size))
    rim = Image.new("L", (320 * BIG, 320 * BIG), 0)
    ImageDraw.Draw(rim).ellipse((0, 0, rim.width - 1, rim.height - 1), fill=255)
    out["cv_ld_rim.png"] = white(small(rim, (320, 320)))
    for end, radius in (("", 16), ("_h", 2)):
        out["cv_ld_strip%s.png" % end] = strip(600, 506, 9, (16, 564), radius=radius)
    # Up Next: a strip through the whole height, with a window for each of its four frames
    for end, radius in (("", 10), ("_h", 0)):
        out["cv_ld_reel%s.png" % end] = strip(504, 1080, 20, (16, 468), windows=nr7.REEL_FRAMES, corner=radius)
    return out


def strip(w, h, holes, columns, radius=0, windows=(), corner=0):
    """A piece of film: black, with its perforation."""
    shape = Image.new("L", (w * BIG, h * BIG), 0)
    draw = ImageDraw.Draw(shape)
    draw.rounded_rectangle((0, 0, w * BIG - 1, h * BIG - 1), radius * BIG, fill=255)
    for x, y, ww, wh in windows:
        draw.rounded_rectangle((x * BIG, y * BIG, (x + ww) * BIG - 1, (y + wh) * BIG - 1), corner * BIG, fill=0)
    light = Image.new("L", shape.size, 0)
    draw = ImageDraw.Draw(light)
    step = h / float(holes)
    for x in columns:
        for index in range(holes):
            y = step * (index + 0.5) - 13
            draw.rounded_rectangle((x * BIG, y * BIG, (x + 20) * BIG - 1, (y + 26) * BIG - 1), 5 * BIG, fill=209)
    shape, light = small(shape, (w, h)), small(light, (w, h))
    out = Image.composite(Image.new("RGB", (w, h), (255, 255, 255)), Image.new("RGB", (w, h), r7.BLACK[:3]), light).convert("RGBA")
    out.putalpha(shape)
    return out


# --- the ticket -----------------------------------------------------------------------------------
def _ticket_part(size, scale, body, bite, inset=0.0):
    """The shape of the ticket's body or stub: round outer corners, a half round bitten out at the perforation.
    ``inset``: the same shape this much smaller on all sides (for the line round it)."""
    k = BIG * scale
    w = h = size * BIG
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    i = inset * k
    r = max(0.0, (10 - inset) * k) if bite else 0
    joint = w - 1 if body else 0
    draw.rounded_rectangle((i, i, w - 1 - i, h - 1 - i), r, fill=255)
    middle = w // 2
    draw.rectangle((middle, i, w - 1 - i, h - 1 - i) if body else (i, i, middle, h - 1 - i), fill=255)
    if bite:
        reach = (r7.BITE + inset) * k
        for y in (0, h - 1):
            draw.ellipse((joint - reach, y - reach, joint + reach, y + reach), fill=0)
    return mask


def ticket() -> dict:
    out = {}
    for folder, scale in (("1080", 1.0), ("720", 2.0 / 3.0)):
        size = 2 * cv.BORDERS[folder]["cut"] + 8
        for part in ("body", "stub"):
            for end, bite in (("", True), ("_h", False)):
                whole = _ticket_part(size, scale, part == "body", bite)
                out["cv_tk_%s%s_%s.png" % (part, end, folder)] = white(small(whole, (size, size)))
                for thick in sorted({kind["thick"] for kind in r7.TICKETS.values() if kind["thick"]}):
                    inner = _ticket_part(size, scale, part == "body", bite, thick)
                    out["cv_tk_%s%s_l%d_%s.png" % (part, end, thick, folder)] = white(small(ImageChops.subtract(whole, inner), (size, size)))
    code = Image.new("L", (130 * BIG, 38 * BIG), 0)
    draw, x, k = ImageDraw.Draw(code), 0, 3
    while x < 130 - 6:
        k = (k * 37 + 11) % 101
        wide = 2 + k % 4
        draw.rectangle((x * BIG, 0, (x + wide) * BIG - 1, 38 * BIG), fill=255)
        x += wide + 2 + (k // 7) % 4
    out["cv_tk_bars.png"] = white(small(code, (130, 38)))
    # its picture: round at the left, where the paper is
    for name, (w, h) in (("cv_mask_t1.png", (173, 260)), ("cv_mask_t2.png", (440, 280)), ("cv_mask_t3.png", (190, 128))):
        mask = Image.new("L", (w * BIG, h * BIG), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, (w + 40) * BIG, h * BIG - 1), 10 * BIG, fill=255)
        out[name] = white(small(mask, (w, h)))
    mask = Image.new("L", (277 * BIG, 156 * BIG), 0)  # the Island's
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), 40 * BIG, fill=255)
    out["cv_mask_i.png"] = white(small(mask, (277, 156)))
    return out


# --- the line round the picture -------------------------------------------------------------------
def frame() -> dict:
    out = {}
    i, w, h = r7.INSET, 1920, 1080
    for end, bend in (("", r7.BEND), ("_h", 0.0)):
        # the track, on a soft shade that keeps it seen on a bright picture
        k = 2
        def line(half):
            mask = Image.new("L", (w * k, h * k), 0)
            draw = ImageDraw.Draw(mask)
            draw.rounded_rectangle(((i - half) * k, (i - half) * k, (w - i + half) * k - 1, (h - i + half) * k - 1),
                                   (bend + half) * k if bend else 0, fill=255)
            draw.rounded_rectangle(((i + half) * k, (i + half) * k, (w - i - half) * k - 1, (h - i - half) * k - 1),
                                   max(0.0, bend - half) * k if bend else 0, fill=0)
            return small(mask, (w, h))
        shade = line(5.0).filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * 0.45))
        track = line(1.5).point(lambda v: int(v * 0.30))
        picture = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        picture.putalpha(shade)
        over = white(track)
        out["cv_fr_track%s.png" % end] = Image.alpha_composite(picture, over)
    for thick in (r7.THIN, r7.THICK, r7.LAST):
        reach = r7.BEND + thick / 2.0
        size = int(round(reach))
        k = 8
        mask = Image.new("L", (size * k, size * k), 0)
        draw = ImageDraw.Draw(mask)
        far, near = reach * k, (reach - thick) * k
        draw.ellipse((-far, -far, far, far), fill=255)
        draw.ellipse((-near, -near, near, near), fill=0)
        br = small(mask, (size, size))  # its centre is at the top left: the bottom right corner of the line
        out["cv_fr_%02d_br.png" % thick] = white(br)
        out["cv_fr_%02d_bl.png" % thick] = white(br.transpose(Image.FLIP_LEFT_RIGHT))
        out["cv_fr_%02d_tr.png" % thick] = white(br.transpose(Image.FLIP_TOP_BOTTOM))
        out["cv_fr_%02d_tl.png" % thick] = white(br.transpose(Image.ROTATE_180))
    return out


# --- the station board ----------------------------------------------------------------------------
def board() -> dict:
    out = {}
    for folder, scale in (("1080", 1.0), ("720", 2.0 / 3.0)):
        size = 2 * cv.BORDERS[folder]["cut"] + 8
        for radius in sorted({kind["r"] for kind in nr7.BOARDS.values()}):
            for name, reach, stroke in (("panel", 3 * radius, 0), ("frame", 2 * radius, 4)):
                mask = Image.new("L", (size * BIG, size * BIG), 0)
                draw = ImageDraw.Draw(mask)
                box = (0, 0, size * BIG - 1, size * BIG - 1)
                if stroke:
                    draw.rounded_rectangle(box, reach * scale * BIG, outline=255, width=max(1, int(round(stroke * scale * BIG))))
                else:
                    draw.rounded_rectangle(box, reach * scale * BIG, fill=255)
                out["cv_bd_%s%d_%s.png" % (name, radius, folder)] = white(small(mask, (size, size)))
    return out


# --- the corner of the page -----------------------------------------------------------------------
def _curve(a, b, c, steps=24):
    """Points of a quadratic curve from ``a`` to ``c`` that bends to ``b``."""
    return [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * b[0] + t * t * c[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * b[1] + t * t * c[1])
            for t in (index / float(steps) for index in range(steps + 1))]


def page() -> dict:
    """The fold, 700 along both edges, with ``PAGE_MARGIN`` of shade at its left and top. The paper is grey and takes the
    colour of the look: ``a`` darkens towards the fold as a light paper does, ``b`` as a dark one; ``_h`` has straight edges."""
    out = {}
    s, m = 700.0, 700.0 * nr7.PAGE_MARGIN
    k, side = 3, int(round(s + m))
    big = side * k
    for curl in (True, False):
        bend = s * 0.045 if curl else 0.0
        tip = (m + bend * 0.6, m + bend * 0.6)
        points = _curve((m, m + s), (m - bend, m + s * 0.5), tip) + _curve(tip, (m + s * 0.5, m - bend), (m + s, m))
        flap = Image.new("L", (big, big), 0)
        ImageDraw.Draw(flap).polygon([(x * k, y * k) for x, y in points], fill=255)
        flap = small(flap, (side, side))
        # its shade: on the picture that is playing, and on the page under it, where it is dark along the fold
        shade = Image.new("L", (side, side), 0)
        shade.paste(flap, (int(-s * 0.015), int(s * 0.01)))
        shade = shade.filter(ImageFilter.GaussianBlur(s * 0.035)).point(lambda v: int(v * 0.6))
        px = shade.load()
        for y in range(side):
            for x in range(side):
                along = ((x - m) + (y - m) - s) / s
                if along > 0:
                    px[x, y] = int(round(255 * 0.8 * max(0.0, 1.0 - along / 0.36)))
        under = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        under.putalpha(ImageChops.multiply(shade, ImageChops.invert(flap)))
        for name, mid, dark in (("a", 0.86, 0.57), ("b", 0.67, 0.27)):
            greys = ((0.0, 1.0), (0.62, 1.0), (0.86, mid), (0.95, dark), (1.0, mid))
            table = []
            for step in range(1025):
                t = step / 1024.0
                at, one, to, two = next((p[0], p[1], q[0], q[1]) for p, q in zip(greys, greys[1:]) if p[0] <= t <= q[0])
                table.append(int(round(255 * (one + (two - one) * (t - at) / (to - at)))))
            lit = Image.new("L", (side, side))
            px = lit.load()
            for y in range(side):
                for x in range(side):
                    px[x, y] = table[int(max(0.0, min(1.0, ((x - m) + (y - m)) / s)) * 1024)]
            paper = Image.merge("RGBA", (lit, lit, lit, flap))
            out["cv_pg_%s%s.png" % (name, "" if curl else "_h")] = Image.alpha_composite(under, paper)
    # what is under the fold: the picture is shown a little past the screen, so that its middle is in the open corner
    w, h = 512, int(round(512 * nr7.PAGE_REACH[1] / nr7.PAGE_REACH[0]))
    side = 512 * BIG / nr7.PAGE_REACH[0]
    mask = Image.new("L", (w * BIG, h * BIG), 0)
    ImageDraw.Draw(mask).polygon([(0, side), (side, 0), (w * BIG, 0), (w * BIG, h * BIG), (0, h * BIG)], fill=255)
    out["cv_mask_f.png"] = white(small(mask, (w, h)))
    # the same up to the edge of the screen: in a preview the picture would stand out of its small screen
    edge = Image.new("L", (512 * BIG, 512 * BIG), 0)
    ImageDraw.Draw(edge).polygon([(0, 512 * BIG), (512 * BIG, 0), (512 * BIG, 512 * BIG)], fill=255)
    out["cv_mask_fe.png"] = white(small(edge, (512, 512)))
    return out


def pictures() -> dict:
    out = {}
    for make in (undo_icon, leader, ticket, frame, board, page):
        out.update(make())
    return out
