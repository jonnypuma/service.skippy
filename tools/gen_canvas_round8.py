# -*- coding: utf-8 -*-
"""The pictures of the round 8 designs (skip_canvas_round8.py, next_canvas_round8.py), from the mockups' own drawings.

Run after changing a drawing here:  python tools/gen_canvas_round8.py
It needs Chrome or Edge on this machine (they paint the drawings, among them the edge of a brush stroke) and Pillow. The
pictures are committed, together with ``canvas_round8.json``, which says from which drawing each was made; ``--check``
(and the tests) only compare those, so nothing else is needed to use the add-on or to run its tests.

Most pictures are white, or grey where they have light and shade, and get their colour when they are drawn. Black stays
black then, so a shadow or a rib can be part of a picture that is coloured.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MEDIA = os.path.join(ROOT, "resources", "skins", "default", "media")
RECORD = os.path.join(HERE, "canvas_round8.json")
BROWSERS = (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "google-chrome", "chromium", "microsoft-edge")
SHEET = 3000


def grey(share) -> str:
    v = int(round(255 * share))
    return "#%02x%02x%02x" % (v, v, v)


def _gradient(name, stops, across=False) -> str:
    return '<linearGradient id="%s" x1="0" y1="0" x2="%d" y2="%d">%s</linearGradient>' % (
        name, 1 if across else 0, 0 if across else 1, "".join('<stop offset="%.3f" stop-color="%s"/>' % stop for stop in stops))


# --- A · Videotape ---------------------------------------------------------------------------------
WINDOW = (0.134375, 0.55, 0.73125, 0.36)  # of a cassette: the window with the reels (left, top, width, height)


def cassette(w, h, r):
    """``(body, edge, label, bar 1, 2, 3)``. The body has a hole where the window is: the reels turn under it."""
    s = w / 640.0
    wx, wy, ww, wh = WINDOW[0] * w, WINDOW[1] * h, WINDOW[2] * w, WINDOW[3] * h
    wr = 10 if r else 0
    hole = "M%.2f %.2fh%.2fa%d %d 0 0 1 %d %dv%.2fa%d %d 0 0 1 -%d %dh-%.2fa%d %d 0 0 1 -%d -%dv-%.2fa%d %d 0 0 1 %d -%dz" % (
        wx + wr, wy, ww - 2 * wr, wr, wr, wr, wr, wh - 2 * wr, wr, wr, wr, wr, ww - 2 * wr, wr, wr, wr, wr, wh - 2 * wr, wr, wr, wr, wr)
    outer = "M%d 0H%da%d %d 0 0 1 %d %dV%da%d %d 0 0 1 -%d %dH%da%d %d 0 0 1 -%d -%dV%da%d %d 0 0 1 %d -%dz" % (
        r, w - r, r, r, r, r, h - r, r, r, r, r, r, r, r, r, r, r, r, r, r, r)
    body = '<defs>%s</defs><path fill-rule="evenodd" d="%s%s" fill="url(#g)"/>' % (_gradient("g", ((0, grey(1)), (1, grey(.44)))), outer, hole)
    edge = '<rect x="1" y="1" width="%d" height="%d" rx="%d" fill="none" stroke="#fff" stroke-width="2"/>' % (w - 2, h - 2, max(0, r - 1))
    edge += '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%d" fill="none" stroke="#fff" stroke-width="2"/>' % (wx, wy, ww, wh, wr)
    for x in (16 * s, w - 56 * s):
        for i in range(7):
            y = h * .58 + i * 13 * s
            edge += '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#000" opacity=".38"/><rect x="%.2f" y="%.2f" width="%.2f" height="1" fill="#fff" opacity=".12"/>' % (
                x, y, 40 * s, 5 * s, x, y + 5 * s, 40 * s)
    lw, lh = w - 60 * s, h * .36
    out = [("grey", w, h, body), ("mask", w, h, edge), ("mask", lw, lh, '<rect width="%.2f" height="%.2f" rx="%d"/>' % (lw, lh, 7 if r else 0))]
    for i in range(3):
        out.append(("mask", lw, lh, '<defs><clipPath id="c"><rect width="%.2f" height="%.2f" rx="%d"/></clipPath></defs><rect clip-path="url(#c)" y="%.2f" width="%.2f" height="%.2f"/>' % (
            lw, lh, 7 if r else 0, lh - 18 * s + i * 6 * s, lw, 6 * s + (.5 if i < 2 else 0))))
    return out


def tape(out):
    for size, w, h in (("l", 640, 356), ("s", 330, 184)):
        for corner, r in (("", 16), ("_h", 0)):
            for part, made in zip(("body", "edge", "label", "bar1", "bar2", "bar3"), cassette(w, h, r)):
                out["cv8_tape_%s_%s%s" % (part, size, corner)] = made
    # the tape on a reel, with the faint rings light makes on it, and the hub with its teeth
    out["cv8_reel"] = ("grey", 256, 256, '<circle cx="128" cy="128" r="127" fill="%s"/>%s' % (grey(.84), "".join(
        '<circle cx="128" cy="128" r="%d" fill="none" stroke="#fff" stroke-width="3"/>' % r for r in (62, 86, 110))))
    teeth = "".join('<rect x="70.4" y="22.4" width="19.2" height="27.2" fill="#000" transform="rotate(%d 80 80)"/>' % a for a in range(0, 360, 60))
    out["cv8_hub"] = ("full", 160, 160, '<circle cx="80" cy="80" r="79" fill="#fff"/>%s<circle cx="80" cy="80" r="24" fill="#000"/>' % teeth)
    # the small form: the left end of its strip, with the window in it
    for corner, r in (("", 6), ("_h", 0)):
        d = "M%d 0H176V76H%da%d %d 0 0 1 -%d -%dV%da%d %d 0 0 1 %d -%dz" % ((r, r) + (r,) * 9)
        hole = "M%d 9h%da%d %d 0 0 1 %d %dv%da%d %d 0 0 1 -%d %dh-%da%d %d 0 0 1 -%d -%dv-%da%d %d 0 0 1 %d -%dz" % (
            10 + r, 150 - 2 * r, r, r, r, r, 58 - 2 * r, r, r, r, r, 150 - 2 * r, r, r, r, r, 58 - 2 * r, r, r, r, r)
        out["cv8_tape_strip%s" % corner] = ("mask", 176, 76, '<path fill-rule="evenodd" d="%s%s"/>' % (d, hole))
        out["cv8_tape_end%s" % corner] = ("mask", 12, 76, '<path d="M0 0H%da%d %d 0 0 1 %d %dV%da%d %d 0 0 1 -%d %dH0z"/>' % (
            12 - r, r, r, r, r, 76 - r, r, r, r, r))
    # the light on the edge of the sleeve
    out["cv8_sleeve_edge"] = ("mask", 10, 16, '<defs><linearGradient id="g"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient></defs><rect width="10" height="16" fill="url(#g)"/>')
    out["cv8_sleeve_shade"] = ("full", 16, 384, '<defs><linearGradient id="g" x2="0" y2="1"><stop offset=".3" stop-opacity=".03"/><stop offset="1" stop-opacity=".86"/></linearGradient></defs><rect width="16" height="384" fill="url(#g)"/>')
    out["cv8_side_shade"] = ("full", 40, 16, '<defs><linearGradient id="g"><stop offset="0" stop-opacity=".62"/><stop offset="1" stop-opacity="0"/></linearGradient></defs><rect width="40" height="16" fill="url(#g)"/>')


# --- B · Clapperboard -------------------------------------------------------------------------------
STICKS = ((620, 58), (500, 34), (270, 26), (1000, 64), (680, 34))
BARS = ("#f2f2f2", "#f3e02f", "#28c8d8", "#36b44a", "#d23fb0", "#e23b2e", "#2f55d4")


def stick(w, h, upper, bars):
    """The slanted stripes of a stick; what lies under them is drawn as a plain shape. The upper stick leans the other way
    and has round corners, and two clear pixels round it, for it is turned."""
    out, step, r = "", h * 1.35, h * .12 if upper else 0
    pad = 2 if upper else 0
    lean = -h * .75 if upper else h * .75
    for i in range(-1, int(w / step) + 3):
        if not bars and not i % 2:
            continue
        x = i * step
        out += '<path d="M%.1f 0H%.1fL%.1f %dH%.1fZ" fill="%s"/>' % (x + lean, x + lean + step + .6, x + step + .6, h, x, BARS[i % 7] if bars else "#fff")
    return ("full", w + 2 * pad, h + 2 * pad,
            '<defs><clipPath id="c"><rect width="%d" height="%d" rx="%.1f"/></clipPath></defs><g transform="translate(%d %d)"><g clip-path="url(#c)">%s</g>'
            '<rect x="1" y="1" width="%d" height="%d" rx="%.1f" fill="none" stroke="#000" stroke-opacity=".6" stroke-width="2"/></g>' % (w, h, r, pad, pad, out, w - 2, h - 2, r))


def slate(out):
    for w, h in STICKS:
        for upper in (True, False):
            for bars in (False, True):
                out["cv8_stick_%d_%s%s" % (w, "u" if upper else "l", "_tv" if bars else "")] = stick(w, h, upper, bars)
        out["cv8_stick_%d_b" % w] = ("grey", w + 4, h + 4, '<rect x="2" y="2" width="%d" height="%d" rx="%.1f" fill="#fff"/>' % (w, h, h * .12))
    out["cv8_pin"] = ("full", 64, 64, '<circle cx="32" cy="32" r="28" fill="#c9ccd1" stroke="#4d5157" stroke-width="7"/>')


# --- C · Marquee --------------------------------------------------------------------------------------
def marquee(out):
    out["cv8_tip"] = ("mask", 126, 300, '<path d="M0 0L126 150L0 300Z"/>')


# --- D · Comic ----------------------------------------------------------------------------------------
BURSTS = {"skip_l": (348, 230, 3, .76), "skip_m": (250, 164, 3, .76), "skip_s": (208, 136, 3, .76), "play_l": (330, 220, 5, .76),
          "play_m": (238, 156, 5, .76), "zap": (330, 216, 9, .76)}


def burst(w, h, seed, inner, points=17):
    def star(scale):
        rnd, pts = random.Random(seed), []
        for i in range(points * 2):
            f = (1.0 if i % 2 == 0 else inner) * (rnd.uniform(.92, 1.04) if i % 2 == 0 else 1)
            a = math.pi * i / points
            pts.append("%.1f,%.1f" % (w / 2.0 + w / 2.0 * f * scale * math.sin(a), h / 2.0 - h / 2.0 * f * scale * math.cos(a)))
        return " ".join(pts)
    pad = 14  # its points reach past its measure, and it leans
    wrap = '<g transform="translate(%d %d)">%%s</g>' % (pad, pad)
    outer, middle = star(1), star(.86)
    return (("mask", w + 2 * pad, h + 2 * pad, wrap % ('<polygon points="%s" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round"/>' % outer)),
            ("mask", w + 2 * pad, h + 2 * pad, wrap % ('<polygon points="%s"/>' % outer)),
            ("mask", w + 2 * pad, h + 2 * pad, wrap % ('<polygon points="%s"/>' % middle)))


def comic(out):
    for name, (w, h, seed, inner) in BURSTS.items():
        for part, made in zip("abc", burst(w, h, seed, inner)):
            out["cv8_burst_%s_%s" % (name, part)] = made
    rows, step, w, h = "", 15, 626, 326
    for j in range(int(h / step) + 2):
        r = step * .62 * (j / (h / float(step)))
        for i in range(int(w / step) + 2):
            rows += '<circle cx="%.1f" cy="%.1f" r="%.1f"/>' % (i * step + (step / 2.0 if j % 2 else 0), j * step, r)
    out["cv8_dots"] = ("mask", w, h, rows)
    shape = '<ellipse cx="160" cy="68" rx="157" ry="65" %s/><path d="M180 128 L242 128 L264 184 Z" %s stroke-linejoin="round"/>'
    out["cv8_bubble_a"] = ("mask", 320, 192, shape % (('stroke="#fff" stroke-width="6"',) * 2))
    out["cv8_bubble_b"] = ("mask", 320, 192, '<ellipse cx="160" cy="68" rx="154" ry="62"/><path d="M184 118 L239 118 L261 179 Z"/>')


# --- E · Instant photo ---------------------------------------------------------------------------------
PHOTO = 400  # the picture is made at this width and drawn smaller
PHOTO_PAD = 60


def photo(out):
    w, h, p, pad = PHOTO, int(PHOTO * 1.22), PHOTO * .062, PHOTO_PAD
    i = w - 2 * p
    for corner, r in (("", 6), ("_h", 0)):
        shape = "M%d 0H%da%d %d 0 0 1 %d %dV%da%d %d 0 0 1 -%d %dH%da%d %d 0 0 1 -%d -%dV%da%d %d 0 0 1 %d -%dz" % (
            r, w - r, r, r, r, r, h - r, r, r, r, r, r, r, r, r, r, r, r, r, r, r)
        hole = "M%.1f %.1fh%.1fv%.1fh-%.1fz" % (p, p, i, i, i)
        out["cv8_photo%s" % corner] = ("full", w + 2 * pad, h + 2 * pad, (
            '<defs>%s<filter id="b" x="-30%%" y="-30%%" width="160%%" height="160%%"><feGaussianBlur stdDeviation="15"/></filter></defs><g transform="translate(%d %d)">'
            '<g clip-path="url(#c)"><g filter="url(#b)" opacity=".55"><path d="%s" transform="translate(0 16)"/></g></g><path fill-rule="evenodd" d="%s%s" fill="url(#g)"/></g>') % (
                _gradient("g", ((0, "#fff"), (1, "#efebe4" if r else "#fff")))
                + '<clipPath id="c"><path clip-rule="evenodd" d="M-60 -60H%dV%dH-60z%s"/></clipPath>' % (w + 60, h + 60, hole),  # no shadow on the picture
                pad, pad, shape, shape, hole))
    out["cv8_photo_gloss"] = ("full", 100, 100, '<defs><linearGradient id="g" x2="1" y2=".7"><stop offset="0" stop-color="#fff" stop-opacity=".2"/><stop offset=".38" stop-color="#fff" stop-opacity="0"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/>')
    out["cv8_photo_tape"] = ("mask", 132, 44, '<path d="M2 2H130V42H2Z"/>')
    band = ("#e5453a", "#f0922e", "#f3cd44", "#4fae5b", "#3f86d0")
    out["cv8_photo_band"] = ("full", 64, 88, "".join('<rect x="%.1f" width="13.2" height="88" fill="%s"/>' % (n * 12.8, c) for n, c in enumerate(band)))


# --- F · Ribbon -------------------------------------------------------------------------------------------
RIBBONS = {"l": (272, 640), "m": (150, 290), "s": (92, 216), "nl": (420, 830), "nm": (196, 312)}  # width, and height when it hangs out
FOLDS = (.97, .42, 0, .68, .26, 1.0)  # how deep the cloth folds, from its left side to its right: a second colour over the first


def ribbon(out):
    for name, (w, h) in RIBBONS.items():
        notch, pad, top = w * .26, 30, 0
        path = "M0 -%dH%dV%dL%.0f %.0fL0 %dZ" % (top, w, h, w / 2.0, h - notch, h)
        out["cv8_ribbon_%s" % name] = ("full", w + 2 * pad, h + top + pad, (
            '<defs><filter id="b" x="-30%%" y="-10%%" width="160%%" height="125%%"><feGaussianBlur stdDeviation="9"/></filter></defs><g transform="translate(%d %d)">'
            '<path d="%s" transform="translate(0 10)" filter="url(#b)" opacity=".5"/><path d="%s" fill="#fff"/></g>') % (pad, top, path, path))
        folds = "".join('<stop offset="%.1f" stop-color="#fff" stop-opacity="%.2f"/>' % (i / 5.0, v) for i, v in enumerate(FOLDS))
        out["cv8_fold_%s" % name] = ("mask", w + 2 * pad, h + top + pad, '<defs><linearGradient id="g">%s</linearGradient></defs><g transform="translate(%d %d)"><path d="%s" fill="url(#g)"/></g>' % (
            folds, pad, top, path))
        stitch = "M10 -%dV%.0fL%.0f %.0fL%d %.0fV-%d" % (top, h - 19, w / 2.0, h - notch - 14, w - 10, h - 19, top)
        out["cv8_stitch_%s" % name] = ("mask", w + 2 * pad, h + top + pad, '<g transform="translate(%d %d)"><path d="%s" fill="none" stroke="#fff" stroke-width="2.5" stroke-dasharray="8 6"/></g>' % (pad, top, stitch))
    out["cv8_stitch_box"] = ("mask", 368, 222, '<rect x="1.5" y="1.5" width="365" height="219" fill="none" stroke="#fff" stroke-width="3" stroke-dasharray="9 7"/>')


# --- G · Camcorder ------------------------------------------------------------------------------------------
def camcorder(out):
    out["cv8_scan"] = ("full", 8, 1080, "".join('<rect y="%d" width="8" height="2" fill="#000"/>' % y for y in range(0, 1080, 5)))
    for size, arm, sw in (("l", 90, 6), ("m", 60, 6), ("s", 34, 5)):
        side = arm + 8
        turns = {"tl": "", "tr": "translate(%d 0) scale(-1 1)" % side, "bl": "translate(0 %d) scale(1 -1)" % side, "br": "translate(%d %d) scale(-1 -1)" % (side, side)}
        d = "M%.1f %dV%.1fH%d" % (sw / 2.0 + 1.5, arm, sw / 2.0 + 1.5, arm)
        for name, turn in turns.items():
            out["cv8_corner_%s_%s" % (size, name)] = ("full", side, side, '<g transform="%s"><path d="%s" fill="none" stroke="#000" stroke-opacity=".5" stroke-width="%d"/><path d="%s" fill="none" stroke="#fff" stroke-width="%d"/></g>' % (
                turn or "translate(0 0)", d, sw + 3, d, sw))
    for w, h in ((150, 58), (112, 42), (104, 44), (130, 50)):
        out["cv8_battery_%d" % w] = ("full", w + 4, h + 4, '<g transform="translate(2 2)"><rect x="1.5" y="1.5" width="%d" height="%d" fill="#000" fill-opacity=".25" stroke="#fff" stroke-width="3"/><rect x="%d" y="%.1f" width="8" height="%.1f" fill="#fff"/></g>' % (
            w - 13, h - 3, w - 11, h * .3, h * .4))
    out["cv8_patch"] = ("full", 256, 128, '<defs><radialGradient id="g"><stop offset="0" stop-opacity=".62"/><stop offset=".6" stop-opacity=".4"/><stop offset="1" stop-opacity="0"/></radialGradient></defs><rect width="256" height="128" fill="url(#g)"/>')
    out["cv8_wind"] = ("mask", 96, 48, '<path d="M3 2L43 24L3 46ZM53 2L93 24L53 46Z"/>')


# --- H · Brush stroke -----------------------------------------------------------------------------------------
STROKES = {"l": (960, 270, 4), "m": (560, 150, 7), "s": (330, 100, 9), "nl": (1390, 310, 5), "nm": (600, 156, 8)}
STROKE_PAD = 30


def brush(out):
    pad = STROKE_PAD
    for name, (w, h, seed) in STROKES.items():
        path = "M%.0f %.0f C%.0f %.0f %.0f %.0f %.0f %.0f L%.0f %.0f C%.0f %.0f %.0f %.0f %.0f %.0f Z" % (
            w * .02, h * .30, w * .3, h * .10, w * .7, h * .16, w * .985, h * .06, w * .955, h * .86, w * .7, h * .93, w * .3, h * .86, w * .035, h * .95)
        out["cv8_stroke_%s" % name] = ("mask", w + 2 * pad, h + 2 * pad, (
            '<defs><filter id="u" x="-6%%" y="-16%%" width="112%%" height="132%%"><feTurbulence type="fractalNoise" baseFrequency="0.012 0.05" numOctaves="3" seed="%d"/>'
            '<feDisplacementMap in="SourceGraphic" scale="%.0f" xChannelSelector="R" yChannelSelector="G"/></filter>'
            '<filter id="e" x="0" y="0" width="100%%" height="100%%"><feTurbulence type="fractalNoise" baseFrequency="0.0022 0.16" numOctaves="2" seed="%d"/>'
            '<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 14 0 0 -7.9"/></filter>'
            '<linearGradient id="g"><stop offset="0" stop-color="#000"/><stop offset=".66" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            '<mask id="n" maskUnits="userSpaceOnUse" x="0" y="0" width="%d" height="%d"><rect width="%d" height="%d" fill="url(#g)"/></mask>'
            '<mask id="m" maskUnits="userSpaceOnUse" x="-60" y="-60" width="%d" height="%d"><rect x="-60" y="-60" width="%d" height="%d" fill="#fff"/>'
            '<g mask="url(#n)"><rect width="%d" height="%d" filter="url(#e)"/></g></mask></defs>'
            '<g transform="translate(%d %d)"><g mask="url(#m)"><path d="%s" fill="#fff" filter="url(#u)"/></g></g>') % (
                seed, h * .16, seed + 3, w, h, w, h, w + 120, h + 120, w + 120, h + 120, w, h, pad, pad, path))
    out["cv8_grain"] = ("noise", 480, 160, '<defs><filter id="e" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.0044 0.13" numOctaves="3" seed="6"/><feColorMatrix values="0 2.6 0 0 -.8  0 2.6 0 0 -.8  0 2.6 0 0 -.8  0 0 0 0 1"/></filter></defs><rect width="480" height="160" filter="url(#e)"/>')
    out["cv8_torn"] = ("mask", 520, 330, '<defs><filter id="u" x="-6%" y="-10%" width="112%" height="120%"><feTurbulence type="fractalNoise" baseFrequency="0.012 0.04" numOctaves="3" seed="12"/><feDisplacementMap in="SourceGraphic" scale="46" xChannelSelector="R" yChannelSelector="G"/></filter></defs><rect x="18" y="22" width="480" height="280" fill="#fff" filter="url(#u)"/>')


# --- J · Slant ---------------------------------------------------------------------------------------------------
SLANT_LEAN, SLANT_EDGE = 330, 26  # Up Next, Full: how far the edge leans over the height of the screen, and the line along it


def slant(out):
    out["cv8_tri_l"] = ("mask", 64, 200, '<path d="M64 0V200H0Z"/>')
    out["cv8_tri_r"] = ("mask", 64, 200, '<path d="M0 0H64L0 200Z"/>')
    out["cv8_slant_edge"] = ("mask", 100, 232, '<path d="M74 0H100L26 232H0Z"/>')
    # the edge of the next episode's picture: the line along it, the shade at its foot, and the mask of the picture
    out["cv8_slant_line"] = ("mask", (SLANT_LEAN + SLANT_EDGE + 4) / 2, 540, '<path d="M%d 0H%dL%d 540H1Z"/>' % (1 + SLANT_LEAN / 2, 1 + (SLANT_LEAN + SLANT_EDGE) / 2 + 1, 1 + SLANT_EDGE / 2 + 1))
    fade = '<linearGradient id="g" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-opacity=".86"/><stop offset=".45" stop-opacity=".25"/><stop offset=".7" stop-opacity="0"/></linearGradient>'
    for name, wide in (("", 1500), ("_p", 910)):  # (the second: for the small screen of the Studio, where nothing may stick out)
        lean = SLANT_LEAN / 2.0
        path = '<path d="M%.1f 0H%dV540H0Z" %s/>' % (lean, wide / 2, "%s")
        out["cv8_mask_slant%s" % name] = ("mask", wide // 2, 540, path % "")
        out["cv8_slant_shade%s" % name] = ("full", wide // 2, 540, "<defs>%s</defs>" % fade + path % 'fill="url(#g)"')


# --- shapes that keep their corners at any size (nine parts, one picture for each skin folder) -------------------------
def nine(out):
    size = 56

    def box(r, fill="#fff", extra="", top=False):
        if top:  # square at the foot
            return '<path d="M0 56V%da%d %d 0 0 1 %d -%dH%da%d %d 0 0 1 %d %dV56Z" fill="%s"/>%s' % (r, r, r, r, r, size - r, r, r, r, r, fill, extra)
        return '<rect width="56" height="56" rx="%s" fill="%s"/>%s' % (r, fill, extra)
    for r in (6, 8, 10):
        out["cv8_key%d" % r] = ("nine", size, size, box(r))
    out["cv8_key8_lip"] = ("nine", size, size, '<defs><clipPath id="c"><rect width="56" height="56" rx="8"/></clipPath></defs>%s<rect y="50" width="56" height="6" fill="%s" clip-path="url(#c)"/>' % (box(8), grey(.82)))
    out["cv8_line8"] = ("nine", size, size, '<rect x="1" y="1" width="54" height="54" rx="7" fill="none" stroke="#fff" stroke-width="2"/>')
    out["cv8_line0"] = ("nine", size, size, '<rect x="1" y="1" width="54" height="54" fill="none" stroke="#fff" stroke-width="2"/>')
    out["cv8_foot12"] = ("nine", size, size, '<path d="M0 0H56V44a12 12 0 0 1 -12 12H12a12 12 0 0 1 -12 -12Z" fill="#fff"/>')
    out["cv8_tab16"] = ("nine", size, size, box(16, top=True))
    out["cv8_sign"] = ("nine", size, size, "<defs>%s</defs>" % _gradient("g", ((0, "#fff"), (1, grey(.66)))) + box(22, "url(#g)"))
    out["cv8_sign_h"] = ("nine", size, size, "<defs>%s</defs>" % _gradient("g", ((0, "#fff"), (1, grey(.66)))) + box(0, "url(#g)"))
    inner = "<defs>%s</defs>%%s" % _gradient("g", ((0, "#fff"), (1, grey(.95))))
    rim = "".join('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%%s" fill="none" stroke="#000" stroke-width="2" stroke-opacity="%.3f"/>' % (
        i + 1, i + 1, 54 - 2 * i, 54 - 2 * i, .16 * (1 - i / 20.0) ** 2) for i in range(0, 20, 2))
    out["cv8_board"] = ("nine", size, size, inner % box(8, "url(#g)", rim.replace("%s", "7")))
    out["cv8_board_h"] = ("nine", size, size, inner % box(0, "url(#g)", rim.replace("%s", "0")))


def drawings() -> dict:
    out = {}
    for part in (tape, slate, marquee, comic, photo, ribbon, camcorder, brush, slant, nine):
        part(out)
    return out


# --- painting ------------------------------------------------------------------------------------------------------------
def _browser():
    for path in BROWSERS:
        found = path if os.path.isfile(path) else shutil.which(path)
        if found:
            return found
    raise SystemExit("Chrome or Edge is needed to paint these pictures.")


def _paint(todo) -> dict:
    """``{name: picture}``: every drawing painted by the browser, many on one page."""
    from PIL import Image

    pages, x, y, high = [[]], 0, 0, 0
    for name, (_kind, w, h, inner) in sorted(todo.items(), key=lambda item: -item[1][2]):
        wide, tall = int(math.ceil(w)), int(math.ceil(h))
        if x + wide > SHEET:
            x, y, high = 0, y + high + 4, 0
        if y + tall > SHEET:
            pages.append([])
            x, y, high = 0, 0, 0
        pages[-1].append((name, x, y, wide, tall, inner))
        x, high = x + wide + 4, max(high, tall)
    out, home = {}, tempfile.mkdtemp(prefix="skippy_round8_")
    jobs = []
    for index, page in enumerate(pages):
        body = ""
        for name, left, top, wide, tall, inner in page:
            for word in ("c", "g", "b", "u", "e", "n", "m"):  # every drawing has names of its own
                inner = inner.replace('id="%s"' % word, 'id="%s_%s"' % (name, word)).replace("url(#%s)" % word, "url(#%s_%s)" % (name, word))
            body += '<svg style="position:absolute;left:%dpx;top:%dpx" width="%d" height="%d" viewBox="0 0 %d %d" shape-rendering="geometricPrecision">%s</svg>' % (
                left, top, wide, tall, wide, tall, inner if "mask" not in todo[name][0] else '<g fill="#fff">%s</g>' % inner)
        source, picture = os.path.join(home, "p%d.html" % index), os.path.join(home, "p%d.png" % index)
        with open(source, "w", encoding="utf-8") as handle:
            handle.write('<!doctype html><body style="margin:0;background:transparent">%s</body>' % body)
        jobs.append((page, picture, subprocess.Popen(
            [_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--default-background-color=00000000",
             "--user-data-dir=" + os.path.join(home, "u%d" % index), "--window-size=%d,%d" % (SHEET, SHEET + 200), "--screenshot=" + picture,
             "file:///" + source.replace("\\", "/")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    for page, picture, process in jobs:
        process.wait(90)
        with Image.open(picture) as sheet:
            sheet = sheet.convert("RGBA")
            for name, left, top, wide, tall, _inner in page:
                out[name] = sheet.crop((left, top, left + wide, top + tall))
    shutil.rmtree(home, ignore_errors=True)
    return out


def _finish(kind, picture):
    """White (or grey) also where a picture is clear, so that no dark edge shows when it is drawn at another size."""
    from PIL import Image

    alpha = picture.getchannel("A")
    if kind == "mask":
        out = Image.new("RGBA", picture.size, (255, 255, 255, 0))
        out.putalpha(alpha)
        return out
    if kind == "noise":
        return picture.convert("L")
    if kind in ("grey", "nine"):
        solid = Image.new("RGBA", picture.size, (255, 255, 255, 255))
        solid.paste(picture.convert("RGB"), (0, 0), alpha.point(lambda v: 255 if v > 200 else 0))
        if kind == "grey":  # the shade at the edge of a shape goes on past it
            solid = _bleed(picture, alpha)
        solid.putalpha(alpha)
        return solid
    return picture


def _bleed(picture, alpha):
    from PIL import Image, ImageFilter

    out = picture.convert("RGB")
    seen = alpha.point(lambda v: 255 if v > 250 else 0)
    for _round in range(3):
        wider = Image.composite(out, Image.new("RGB", out.size, 0), seen).filter(ImageFilter.MaxFilter(3))
        grown = seen.filter(ImageFilter.MaxFilter(3))
        out = Image.composite(out, wider, seen)
        seen = grown
    return Image.composite(out, Image.new("RGB", out.size, (255, 255, 255)), seen).convert("RGBA")


def files_of(name, kind) -> tuple:
    return ("%s_1080.png" % name, "%s_720.png" % name) if kind == "nine" else ("%s.png" % name,)


def fingerprint(drawing) -> str:
    return hashlib.md5(json.dumps(drawing).encode("utf-8")).hexdigest()


def record() -> dict:
    try:
        with open(RECORD, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def stale() -> list:
    """The names of the drawings whose pictures are not there or were made from another drawing."""
    made = record()
    return [name for name, drawing in drawings().items()
            if made.get(name) != fingerprint(drawing) or any(not os.path.exists(os.path.join(MEDIA, f)) for f in files_of(name, drawing[0]))]


def pictures() -> dict:
    """``{file name: picture}`` of what is committed, for the other tools."""
    from PIL import Image

    out = {}
    for name, drawing in drawings().items():
        for file_name in files_of(name, drawing[0]):
            with Image.open(os.path.join(MEDIA, file_name)) as found:
                out[file_name] = found.copy()
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    all_of, todo = drawings(), stale()
    if "--all" in argv:
        todo = list(all_of)
    if "--check" in argv:
        for name in todo:
            print("stale or missing:", name)
        return 1 if todo else 0
    if todo:
        from PIL import Image

        painted = _paint({name: all_of[name] for name in todo})
        for name in todo:
            kind = all_of[name][0]
            picture = _finish(kind, painted[name])
            for file_name in files_of(name, kind):
                one = picture
                if file_name.endswith("_720.png") and kind == "nine":
                    # its borders are 16 pixels there
                    one = picture.resize((int(round(picture.width * 2 / 3.0)),) * 2, Image.LANCZOS)
                one.save(os.path.join(MEDIA, file_name), "PNG", optimize=True)
        with open(RECORD, "w", encoding="utf-8", newline="\n") as handle:
            json.dump({name: fingerprint(drawing) for name, drawing in sorted(all_of.items())}, handle, indent=0)
            handle.write("\n")
    print("%d drawings, %d painted" % (len(all_of), len(todo)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
