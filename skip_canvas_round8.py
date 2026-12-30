# -*- coding: utf-8 -*-
"""Nine drawn designs for the skip dialog (the mockups of round 8, 2026-12-30), registered into ``skip_canvas``.

Videotape (the tape winds from reel to reel), Clapperboard (its stick comes down), Marquee (the bulbs of a cinema sign go
out), Comic, Instant photo (it develops), Ribbon (it hangs from the upper edge and is drawn up), Camcorder, Brush stroke
(it dries away) and Slant. Their Up Next versions, and the Front page, are in ``next_canvas_round8.py`` and use the parts
here. Values are pixels of a 1920 x 1080 screen. No Kodi needed.

Each design has colours of its own, made for some looks and worked out from the look for the others (``palette``). The
pictures come from ``tools/gen_canvas_round8.py``; what depends on a text, the time or the library is painted when it is
needed (``canvas_paint``), and there is a plain form of every part for when that cannot be done.
"""

from __future__ import annotations

import math

import canvas_paint as paint
import canvas_type as ct
import skip_canvas as cv
import skip_canvas_ideas as si
import skip_canvas_looks as looks
import skip_canvas_round7 as r7

NAMES = (("Tape", "Videotape"), ("Slate", "Clapperboard"), ("Marquee", "Marquee"), ("Comic", "Comic"), ("Photo", "Instant photo"),
         ("Ribbon", "Ribbon"), ("Cam", "Camcorder"), ("Brush", "Brush stroke"), ("Slant", "Slant"))
WHITE, CLEAR = (255, 255, 255, 255), (255, 255, 255, 0)
GOLD = (232, 176, 75, 255)
SKIP_I, PLAY_I, CLOSE_I = "cv_ic_skip.png", "cv_ic_play.png", "cv_ic_close.png"
PLAIN = "sl_white.png"
EDGE = 96  # how far a design may reach past its own measure (a burst's points, a stick that stands up) and still be on screen


def rgb(text, alpha=1.0):
    return looks.rgb(text, alpha)


def white(alpha):
    return looks.white(alpha)


def mix(one, two, share) -> tuple:
    """A colour between two: ``share`` 0 is the first, 1 the second."""
    return tuple(int(round(a + (b - a) * share)) for a, b in zip(one[:3], two[:3])) + (255,)


def bright(colour) -> float:
    return (0.299 * colour[0] + 0.587 * colour[1] + 0.114 * colour[2]) / 255.0


def _light(colour) -> float:
    parts = [value / 255.0 for value in colour[:3]]
    parts = [value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4 for value in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(one, two) -> float:
    """How well one colour is read on the other: 1 is not at all, 21 is black on white."""
    a, b = sorted((_light(one), _light(two)))
    return (b + 0.05) / (a + 0.05)


def legible(colour, ground, least=3.2) -> tuple:
    """A chosen colour as letters on ``ground``: darker, or lighter on a dark one, until it can be read."""
    to = (0, 0, 0) if _light(ground) > 0.18 else (255, 255, 255)
    for step in range(20):
        found = mix(colour, to, step * 0.05)
        if contrast(found, ground) >= least:
            break
    return found


# --- the colours ---------------------------------------------------------------------------------
# what a look's card is made of where its picture has more than one colour, or none
_GROUND = {"sunset": "7A1F4E", "ocean": "123A8F", "gloss": "2A2F39", "line": "0B0C0E", "vhs": "0A0A3A", "agl": "22252E", "fgs": "07080A"}
_HOT = {"gloss": ("1B6FE0", "FFFFFF")}


def own(options) -> dict:
    """The colours of the look in the words of these designs: its ground, its ink, its accent, the button in focus."""
    look = looks.look(options.look, options.corners)
    ground = rgb(_GROUND[options.look]) if options.look in _GROUND else tuple(look["plate"][:3]) + (255,)
    ink = tuple(look["ink"][:3]) + (255,)
    hot, hi = tuple(look["foc"]), tuple(look["foc_ink"][:3]) + (255,)
    if options.look in _HOT:
        hot, hi = (rgb(value) for value in _HOT[options.look])
    elif hot[3] < 128:
        hot, hi = ink, ground
    return dict(bg=ground, ink=ink, soft=mix(ink, ground, 0.28), acc=tuple(look["acc"][:3]) + (255,), hot=hot[:3] + (255,), hi=hi,
                line=ink[:3] + (120,))


def square(options) -> bool:
    return looks.look(options.look, options.corners)["r"] == 0


def palette(options, table, kinds, made, accents=()) -> dict:
    """The colours of a design: a set of ``table`` where ``kinds`` names one for the look, else ``made`` from the look's own.
    A chosen Accent takes the place of those in ``accents``."""
    kind = kinds.get(options.look)
    k = dict(table[kind]) if kind else made(own(options))
    if options.accent:
        k.update({name: tuple(options.accent) for name in accents})
    k["square"] = square(options)
    accent = tuple(options.accent) if options.accent else own(options)["acc"]
    if options.focus_style == "Accent":
        k["hot"], k["hi"] = accent, rgb("111318") if bright(accent) > 0.5 else WHITE
    k.setdefault("btn", CLEAR)
    k.setdefault("bi", k["ink"])
    k.setdefault("line", k["ink"][:3] + (120,))
    return k


def dim(colour, share=0.45) -> tuple:
    """A button that lies on the video, without the focus."""
    return colour[:3] + (int(colour[3] * share),)


# --- parts ---------------------------------------------------------------------------------------
def gone_of(texts, options) -> float:
    """How much of the time has run, 0 to 1."""
    share = max(0.0, min(1.0, float(texts.percent or 0.0) / 100.0))
    return 1.0 - share if options.falling else share


def img(ops, tex, rect, color=WHITE, **more):
    ops.append(dict({"t": "img", "tex": tex, "rect": rect, "color": color}, **more))


def box(ops, rect, color, **more):
    ops.append(dict({"t": "rect", "rect": rect, "color": color}, **more))


def moved(op, right):
    """A part moved to the right (what a pile without its first photos leaves empty is taken off)."""
    x, y, w, h = op["rect"]
    op["rect"] = (x + right, y, w, h)
    if "pivot" in op:
        op["pivot"] = (op["pivot"][0] + right, op["pivot"][1])


def shade(ops, x, y, w, h, colour=WHITE):
    """The place of a design that is made of several parts, for the shade under it. None under one that is see-through."""
    if colour[3] > 150:
        ops.append({"t": "shade", "rect": (x, y, w, h), "casts": True})


def lines_of(value, font, size, room, most=2, track=0.0, **more) -> tuple:
    """``(lines, size)`` of a title in one of Skippy's own typefaces, or in the font of the skin (``font`` "")."""
    if font and ct.can_write(str(value or ""), font):
        return ct.broken(value, size, room, lambda words, high: ct.width(words, font, high, track), most, **more)
    return ct.broken(value, size, room, plain_width if not font else lambda words, high: plain_width(words, high * 0.72), most, **more)


def shorter(value, font, size, room, track=0.0) -> str:
    """The text, or as much of it as there is room for. A little too long is fine: the letters come out narrower."""
    if not ct.can_write(value, font) or ct.width(value, font, size, track) <= room * 1.2:
        return value
    return ct.cut_short(value, size, room, lambda words, high: ct.width(words, font, high, track), "\u2026" if ct.can_write("\u2026", font) else "...")


def letter(ops, x, y, value, font, size, color, align="l", line=1.1, room=None, track=0.0, stroke=0, least=0.45, **more) -> float:
    """A text in one of Skippy's own typefaces from ``x`` (its left edge, right edge or middle), no wider than ``room``: a
    smaller size first, then narrower letters. Returns its width. A label stands in when it cannot be painted."""
    value = str(value or "")
    if not value:
        return 0.0
    if room:
        wide = ct.width(value, font, size, track)
        smaller = size if wide <= room else max(size * least, size * room / wide)
        y += (size - smaller) * line / 2.0
        size = smaller
        value = shorter(value, font, size, room, track)
    found = ct.word(value, font, size, line, track, stroke, True) if ct.can_write(value, font) else None
    if found is None:
        plain = size * 0.72
        wide = plain_width(value, plain)
        if room and wide > room:
            plain, wide = max(plain * 0.45, plain * room / wide), room
        if not stroke:
            left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
            si.text(ops, (left, y, wide, size * line), value, plain, color, bold=True, align=align, **more)
        return wide
    wide, margin = float(found["width"]), float(found["margin"])
    if room and wide > room:
        wide = float(room)
    left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
    if not stroke:  # (the line round letters says nothing of its own)
        more["reads"] = value
    img(ops, found["path"], (left - margin, y - found["rise"], wide + 2 * margin, found["height"]), color, **more)
    return wide


def width_of(value, font, size, track=0.0) -> float:
    if not ct.can_write(str(value or ""), font):
        return plain_width(value, size * 0.72)
    return ct.width(value, font, size, track)


def time_width(countdown, font, size) -> float:
    """How wide the time left is, as figures that are all as wide as each other."""
    figures = ct.figures(font, max(6, int(round(size))), 1.1)
    if not figures:
        return plain_width(countdown, size * 0.72)
    return float(sum(figures[":"][1] if ch == ":" else figures["figure"] for ch in r7.clock_text("time", r7.seconds_of(countdown))))


def time(ops, x, y, countdown, font, size, color, key, align="l", line=1.1, figures=None, **more) -> float:
    """The time left in one of Skippy's typefaces: figures that change by themselves. Returns their width."""
    figures = figures or ct.figures(font, max(6, int(round(size))), line, more.pop("stroke", 0))
    wide = time_width(countdown, font, size) if more.get("wide") is None else more.pop("wide")
    left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
    if not figures:
        si.text(ops, (left, y, wide, size * line), countdown, size * 0.72, color, bold=True, align=align, key=key, clock="time", **more)
        return wide
    ops.append(dict({"t": "digits", "rect": (left, y, wide, float(figures["height"])), "text": r7.clock_text("time", r7.seconds_of(countdown)),
                     "color": color, "key": key, "clock": "time", "figures": figures, "centre": align == "c", "right": align == "r"}, **more))
    return wide


STOPS = "\u2026,.;:!?)"  # no space before these


def timed_width(template, countdown, font, size, track=0.0) -> float:
    before, _time, after = str(template).partition("%s")
    gap = size * 0.24
    wide = time_width(countdown, font, size) if "%s" in template else 0.0
    for part in (before, after):
        if part.strip():
            wide += width_of(part.strip(), font, size, track) + (0 if part is after and part.strip()[0] in STOPS else gap)
    return wide


def timed(ops, x, y, template, countdown, font, size, color, key, align="l", line=1.1, track=0.0, room=None, make=None, least=0.4, **more) -> float:
    """A sentence with the time in it (``%s``), wherever a language puts it: its words are lettering, its time figures."""
    template = str(template)
    wide = timed_width(template, countdown, font, size, track)
    if room and wide > room:
        smaller = max(size * least, size * room / wide)
        y += (size - smaller) * line / 2.0
        size, wide = smaller, timed_width(template, countdown, font, smaller, track)
        name = template.partition("%s")[0].strip()
        if wide > room * 1.02 and name and "%s" in template:  # (a title before the time: shorter)
            template = shorter(name, font, size, max(size, (room - wide + width_of(name, font, size, track)) / 1.2), track) \
                + template[len(template.partition("%s")[0].rstrip()):]
            wide = timed_width(template, countdown, font, size, track)
    at = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
    before, has_time, after = template.partition("%s")
    gap, write = size * 0.24, make or (lambda left, words: letter(ops, left, y, words, font, size, color, line=line, track=track, **more))
    if not ct.can_write(before + after, font):
        plain = size * 0.72
        si.text(ops, (at, y, wide + 8, size * line), template.replace("%s", countdown), plain, color, bold=True, key=key,
                fmt=template.replace("%s", "{cd}"), **more)
        return wide
    if before.strip():
        at += write(at, before.strip()) + gap
    if has_time:
        at += time(ops, at, y, countdown, font, size, color, key, line=line, **more)
    if after.strip():
        write(at + (0 if after.strip()[0] in STOPS else gap), after.strip())
    return wide


def plain_width(value, size, bold=True) -> float:
    """How wide a text is at most in the font of the skin: a tenth more than in Skippy's own Figtree. Without it, or in
    Greek, about (Greek letters are wider than the ones ``estimate`` was made for)."""
    value = str(value or "")
    if value and ct.can_write(value, "figtree"):
        return ct.width(value, "figtree", size) * (1.1 if bold else 1.04) * cv._TEXT + 6
    other = sum(1 for ch in value if ord(ch) > 0x24F and ch.isalpha())
    return cv.estimate(value, size, bold) * (1.0 + 0.19 * other / max(1, len(value))) + 6


def say(ops, x, y, w, value, size, color, align="l", bold=False, key=None, high=1.1, **more):
    """A line in the font of the skin, in a smaller size when it is too long for its place."""
    if not value:
        return
    wide = plain_width(value, size, bold)
    fitted = size if wide <= w else max(size * 0.45, size * w / wide)
    si.text(ops, (x, y, w, size * high), value, fitted, color, bold=bold, align=align, key=key, **more)


def key_width(label, size, options, icon=True, pad=30.0, font="", gap=12.0) -> float:
    wide = (width_of(label, font, size) if font else plain_width(label, size)) if label else 0.0
    if icon and (options.icons or not label):
        wide += size + (gap if label else 0)
    return wide + 2 * pad


def key(ops, which, x, y, w, h, k, options, label="", icon="", size=28.0, r=8.0, lip=0, font="", stack=False, line=False, gap=12.0,
        off=None, ink_off=None, bare=True, **more):
    """A button in the design's own colours: ``hot`` and ``hi`` with the focus, ``btn`` and ``bi`` without. ``stack``: the
    icon over the word. ``line``: an edge round it while it has no focus."""
    r, lip = (0.0, 0) if k["square"] else (min(r, h / 2.0), lip)
    on, ink_on = k["hot"], k["hi"]
    off, ink_off = k["btn"] if off is None else off, k["bi"] if ink_off is None else ink_off
    ops.append({"t": "button", "which": which, "rect": (x, y, w, h), "bare": bare})
    outline = options.focus_style == "Outline"
    if outline:
        on, ink_on = (off if off[3] > 60 else k.get("ground", off)), ink_off
    face = paint.key(w, h, r, lip) if r or lip else None
    if on[3] or off[3]:
        img(ops, face or PLAIN, (x, y, w, h), on, two=(which, on, off), key=which + "_plate", **more)
    if line or outline:
        thick = 4 if outline else 2
        ring = paint.key(w, h, r, 0, thick)
        if ring:
            img(ops, ring, (x, y, w, h), k["line"], two=(which, ink_off if outline else CLEAR, k["line"] if line else CLEAR), key=which + "_ring", **more)
    colours = dict(more, two=(which, ink_on, ink_off))
    mark = size if icon and (options.icons or not label) else 0.0
    if stack:
        mark = size * 1.45
        high = mark + 8 + size * 1.1
        top = y + (h - high) / 2.0
        img(ops, icon, (x + (w - mark) / 2.0, top, mark, mark), ink_on, key=which + "_icon", **colours)
        say(ops, x + 6, top + mark + 8, w - 12, label, size, ink_on, "c", True, which + "_label", **colours)
        return
    room = w - 2 * max(8.0, r * 0.45) - (mark + gap if mark and label else mark)
    wide = min(room, (width_of(label, font, size) if font else plain_width(label, size)) if label else 0.0)
    seen = wide if font or not label or not ct.can_write(label, "figtree") else (wide - 6) / 1.08  # (as wide as it will look)
    at = x + (w - seen - (mark + (gap if label else 0) if mark else 0)) / 2.0
    if mark:
        img(ops, icon, (at, y + (h - mark) / 2.0, mark, mark), ink_on, key=which + "_icon", **colours)
        at += mark + gap
    if not label:
        return
    if font:
        letter(ops, at, y + (h - size * 1.1) / 2.0, label, font, size, ink_on, room=room, key=which + "_label", **colours)
    else:
        say(ops, at, y, wide + 1, label, size, ink_on, "l", True, which + "_label", high=h / float(size), **colours)


def cross(ops, x, y, w, h, k, options, size=28.0, r=8.0, lip=0, line=True, **more):
    """Close as a cross on a key."""
    key(ops, "close", x, y, w, h, k, options, "", CLOSE_I, size, r, lip, line=line, **more)


def still(ops, source, rect, way="plain", radius=0, corners=(True, True, True, True), **more) -> bool:
    """A picture of the library that lies over other parts made here (those of the skin file lie under them all)."""
    if not source:
        return False
    found = paint.printed(source, rect[2], rect[3], way, radius, corners)
    if found:
        img(ops, found, rect, WHITE, **more)
    else:
        ops.append(dict({"t": "frame", "src": source, "rect": rect, "dim": 0.45 if way.endswith("half") else 1.0, "crop": True}, **more))
        if way.startswith("sleeve"):
            img(ops, "cv8_sleeve_shade.png", rect, WHITE, **more)
    return True


def named(texts) -> str:
    """The name of the segment: Intro."""
    return texts.kicker or texts.skip


def landing(texts, options) -> str:
    return r7.land_line({"caps": False}, texts, options)


def lands_at(texts, options) -> str:
    """The time Skip goes to, "" when the dialog does not say it."""
    return texts.nested_time if options.nested and texts.nested_time else ""


# --- A · Videotape -------------------------------------------------------------------------------
TAPE = {
    "black": dict(b1=rgb("34363c"), edge=rgb("4a4d55"), lab=rgb("f4ecd9"), ink=rgb("201c17"), soft=rgb("7b7264"),
                  bars=(rgb("d8402f"), rgb("ee9a2f"), rgb("f1cf4a")), hub=rgb("f1efe9"), pack=rgb("462f24"), glass=rgb("08090a"),
                  hot=WHITE, hi=rgb("15171b"), btn=rgb("2a2c32"), bi=WHITE, num=WHITE),
    "clear": dict(b1=rgb("bed2eb", .42), edge=white(.55), lab=white(.88), ink=rgb("14181f"), soft=rgb("5b6573"),
                  bars=(rgb("2f7de0"), rgb("5fb0ff"), rgb("b6dcff")), hub=WHITE, pack=rgb("362b25"), glass=rgb("0a0e14", .6),
                  hot=WHITE, hi=rgb("15171b"), btn=rgb("1e242e", .7), bi=WHITE, num=WHITE),
    "aeon": dict(b1=rgb("1b1e23"), edge=rgb("2c3038"), lab=WHITE, ink=rgb("0c0d10"), soft=rgb("666c76"), bars=(GOLD, GOLD, GOLD),
                 hub=WHITE, pack=rgb("383b42"), glass=rgb("000000"), hot=WHITE, hi=rgb("0c0d10"), btn=rgb("15171b"), bi=WHITE, num=GOLD),
    "neon": dict(b1=rgb("150b33"), edge=rgb("19e3ff"), lab=rgb("120a2c"), ink=rgb("eafcff"), soft=rgb("8fdcea"),
                 bars=(rgb("ff3df0"), rgb("a03dff"), rgb("19e3ff")), hub=rgb("ff3df0"), pack=rgb("371b78"), glass=rgb("03010b"),
                 hot=rgb("19e3ff"), hi=rgb("04121a"), btn=rgb("150b33"), bi=rgb("eafcff"), num=rgb("19e3ff")),
    "oled": dict(b1=rgb("050505"), edge=white(.2), lab=rgb("0d0d0d"), ink=white(.6), soft=white(.38), bars=(rgb("5a4a22"),) * 3,
                 hub=rgb("5c5c5c"), pack=rgb("1f1a16"), glass=rgb("000000"), hot=rgb("1a160c"), hi=rgb("B79A57"), btn=rgb("080808"),
                 bi=white(.5), num=rgb("8A6F32")),
}
_TAPE_OF = {"fgf": "black", "fgd": "black", "mono": "aeon", "fgc": "clear", "gloss": "clear", "aeo": "aeon", "agl": "aeon", "fgs": "aeon",
            "neon": "neon", "oled": "oled"}


def _tape_made(o) -> dict:
    dark = bright(o["bg"]) < 0.5
    return dict(b1=mix(o["bg"], WHITE, 0.16) if dark else o["bg"], edge=o["line"], lab=o["ink"] if dark else mix(o["bg"], WHITE, 0.75),
                ink=o["bg"] if dark else o["ink"], soft=mix(o["ink"], o["bg"], 0.62), bars=(o["acc"], mix(o["acc"], o["bg"], .3), mix(o["acc"], o["bg"], .55)),
                hub=o["ink"] if dark else WHITE, pack=rgb("462f24"), glass=rgb("08090a"), hot=o["hot"], hi=o["hi"], btn=o["bg"], bi=o["ink"], num=WHITE)


def tape_of(options) -> dict:
    k = palette(options, TAPE, _TAPE_OF, _tape_made)
    if options.accent:
        k["bars"] = (tuple(options.accent),) * 3
        k["num"] = tuple(options.accent) if bright(options.accent) > 0.35 else k["num"]
    k["line"] = k["edge"]
    return k


REEL = 0.74  # the radius of a full reel, as a share of the height of the window


def reels(ops, x, y, w, h, k, gone, turning=True, full=REEL):
    """The window of a cassette from behind: both reels, their hubs turning. The body lies over them, with a hole."""
    hub = h * 0.27
    least, most = hub * 1.18, h * full
    left, right, middle = x + w * 0.235, x + w * 0.765, y + h / 2.0
    box(ops, (x, y, w, h), k["glass"])
    box(ops, (left, y + h - 6, right - left, 3), k["pack"])
    for cx, rise, spin in ((left, False, 5200), (right, True, 3700)):
        share = gone if rise else 1.0 - gone
        r = math.sqrt(least ** 2 + (most ** 2 - least ** 2) * share)
        img(ops, "cv8_reel.png", (cx - r, middle - r, 2 * r, 2 * r), k["pack"], live={"kind": "disc", "least": least, "most": most, "rise": rise})
        more = {"pivot": (cx, middle), "spin": spin} if turning else {}
        img(ops, "cv8_hub.png", (cx - hub, middle - hub, 2 * hub, 2 * hub), k["hub"], **more)


def cassette(ops, x, y, form, k, title, note, countdown, gone, size):
    """A cassette of 640 x 356 (``l``) or 330 x 184 (``s``) with a title on its label."""
    w, h = (640.0, 356.0) if form == "l" else (330.0, 184.0)
    s, corner = w / 640.0, "_h" if k["square"] else ""
    wx, wy, ww, wh = 0.134375 * w, 0.55 * h, 0.73125 * w, 0.36 * h
    reels(ops, x + wx, y + wy, ww, wh, k, gone)
    img(ops, "cv8_tape_body_%s%s.png" % (form, corner), (x, y, w, h), k["b1"])
    img(ops, "cv8_tape_edge_%s%s.png" % (form, corner), (x, y, w, h), k["edge"])
    lx, ly, lw, lh = x + 30 * s, y + 20 * s, w - 60 * s, h * 0.36
    img(ops, "cv8_tape_label_%s%s.png" % (form, corner), (lx, ly, lw, lh), k["lab"])
    for index, colour in enumerate(k["bars"]):
        img(ops, "cv8_tape_bar%d_%s%s.png" % (index + 1, form, corner), (lx, ly, lw, lh), colour)
    note_w = plain_width(note, 21, True) if note else 0.0
    letter(ops, lx + 22 * s, ly + 8 * s, title, "marker", size, k["ink"], least=0.55,
           room=lw - 44 * s - (note_w + 16 if note else 0))
    if note:
        say(ops, lx + lw - 20 * s - note_w, ly + 14 * s, note_w, note, 21, k["soft"], "r", True)
    middle, high = y + wy + wh / 2.0, 38 * s
    img(ops, "cv_txglow.png", (x + w / 2.0 - 78 * s, middle - 46 * s, 156 * s, 92 * s), (0, 0, 0, 225))
    time(ops, x + w / 2.0, middle - high * 0.55, countdown, "oswald", high, k["num"], "tape_time", "c")


def tape_keys(ops, y, w, k, options, label, icon):
    """The row of keys under a cassette."""
    close = 76.0 if options.close else 0.0
    key(ops, "skip", 0, y, w - (close + 10 if close else 0), 74, k, options, label, icon, 28, 8, 6)
    if close:
        cross(ops, w - close, y, close, 74, k, options, 28, 8, 6)


def tape_full(look, texts, options):
    ops, k = [], tape_of(options)
    shade(ops, 0, 0, 640, 356, k["b1"])
    cassette(ops, 0, 0, "l", k, named(texts), texts.episode, texts.countdown, gone_of(texts, options), 62)
    tape_keys(ops, 370, 640.0, k, options, texts.skip, SKIP_I)
    return cv.Drawing(640.0, 444.0, ops=ops, stop=("under", 14.0))


def stack_width(label) -> float:
    """The button at the end of the small cassette: as wide as its word needs."""
    return round(max(128.0, min(210.0, plain_width(label, 28) * 0.9 + 24)))


def tape_compact(look, texts, options):
    ops, k = [], tape_of(options)
    shade(ops, 0, 0, 330, 184, k["b1"])
    cassette(ops, 0, 0, "s", k, named(texts), "", texts.countdown, gone_of(texts, options), 38)
    wide = stack_width(texts.skip_word)
    key(ops, "skip", 342, 0, wide, 184, k, options, texts.skip_word, SKIP_I, 28, 10, stack=True)
    return cv.Drawing(342.0 + wide, 184.0, ops=ops)


def tape_strip(texts, options, words, countdown):
    """The label alone, with a small window at its left end."""
    ops, k, h = [], tape_of(options), 76.0
    corner = "_h" if k["square"] else ""
    words_w = min(560.0, width_of(words, "marker", 32))
    time_w = time_width(countdown, "oswald", 28)
    width = float(math.ceil(176 + words_w + 16 + time_w + 24))
    shade(ops, 0, 0, width, h)
    reels(ops, 10, 9, 150, 58, k, gone_of(texts, options), full=0.64)
    img(ops, "cv8_tape_strip%s.png" % corner, (0, 0, 176, h), k["lab"])
    box(ops, (176, 0, width - 176 - 12, h), k["lab"])
    img(ops, "cv8_tape_end%s.png" % corner, (width - 12, 0, 12, h), k["lab"])
    letter(ops, 176, (h - 35) / 2.0, words, "marker", 32, k["ink"], room=words_w)
    time(ops, width - 24, (h - 31) / 2.0, countdown, "oswald", 28, k["soft"], "tape_time", "r")
    r7.whole(ops, width, h)
    return cv.Drawing(width, h, ops=ops)


def tape_minimal(look, texts, options):
    return tape_strip(texts, options, texts.skip, texts.countdown)


# --- B · Clapperboard ------------------------------------------------------------------------------
SLATE = {
    "chalk": dict(bg=rgb("1d2125"), ink=rgb("f3f1ea"), soft=rgb("a9afb3"), line=rgb("f3f1ea", .55), s1=rgb("f6f4ee"), s2=rgb("15171a"),
                  font="chalk", hot=rgb("f6f4ee"), hi=rgb("15171a")),
    "white": dict(bg=rgb("f7f6f2"), ink=rgb("17181b"), soft=rgb("6f7276"), line=rgb("17181b", .55), s1=rgb("e23b2e"), s2=rgb("f7f6f2"),
                  font="marker", hot=rgb("17181b"), hi=WHITE),
    "aeon": dict(bg=rgb("090a0c", .95), ink=WHITE, soft=rgb("9ba1ab"), line=white(.3), s1=WHITE, s2=rgb("0b0c0e"), font="oswald", hot=WHITE,
                 hi=rgb("0b0c0e")),
    "rainbow": dict(bg=rgb("1d2125"), ink=WHITE, soft=rgb("a9afb3"), line=white(.4), s1=None, s2=WHITE, font="chalk", hot=WHITE, hi=rgb("15171a")),
    "oled": dict(bg=rgb("000000"), ink=white(.62), soft=white(.36), line=white(.2), s1=rgb("6b5a30"), s2=rgb("000000"), font="chalk",
                 hot=rgb("1a160c"), hi=rgb("B79A57")),
}
_SLATE_OF = {"fgf": "chalk", "fgd": "chalk", "fgc": "white", "paper": "white", "aeo": "aeon", "agl": "aeon", "fgs": "aeon", "mono": "aeon", "vhs": "rainbow",
             "gloss": "rainbow", "oled": "oled"}


def _slate_made(o) -> dict:
    return dict(bg=o["bg"], ink=o["ink"], soft=o["soft"], line=o["line"], s1=o["acc"], s2=mix(o["bg"], (0, 0, 0), 0.4) if bright(o["bg"]) < 0.5 else WHITE,
                font="chalk", hot=o["hot"], hi=o["hi"])


def slate_of(options) -> dict:
    k = palette(options, SLATE, _SLATE_OF, _slate_made, ("s1",))
    k["ground"] = k["bg"]
    return k


OPEN = 15.0  # degrees the upper stick stands up at the start


def raised(w, angle) -> float:
    """The room the open stick needs over the board."""
    return round(w * math.sin(math.radians(angle)) + 4)


def sticks(ops, y, w, h, k, angle, made=0):
    """The two sticks of the board from ``y`` down: the upper one turns round its left end as the time runs, and claps
    shut when the answer is given. ``made``: the width their picture has, for a board that is a little wider."""
    name = "cv8_stick_%d_" % (made or w)
    bars = "" if k["s1"] else "_tv"
    colour = k["s1"] or WHITE
    more = {"pivot": (h * 0.5, y + h), "turn": -angle, "tilt": angle, "shut": True}
    img(ops, name + "b.png", (-2, y - 2, w + 4, h + 4), k["s2"], **more)
    img(ops, "%su%s.png" % (name, bars), (-2, y - 2, w + 4, h + 4), colour, **more)
    box(ops, (0, y + h, w, h), k["s2"])
    img(ops, "%sl%s.png" % (name, bars), (0, y + h, w, h), colour)
    if h > 26:
        img(ops, "cv8_pin.png", (h * 0.28, y + h * 0.78, h * 0.44, h * 0.44), WHITE)


def slate(ops, w, h, body, k, angle, made=0) -> float:
    """The sticks and the board under them. Returns the top of the board."""
    top = raised(w, angle)
    shade(ops, 0, top + h, w, h + body, k["bg"])
    y = top + 2 * h
    if k["square"]:
        box(ops, (0, y, w, body), k["bg"])
    else:
        ops.append({"t": "slot", "slot": "cut", "tex": "cv8_foot12", "rect": (0, y, w, body), "color": k["bg"]})
    sticks(ops, top, w, h, k, angle, made)
    return y


def cell(ops, x, y, w, h, name, value, size, k, options, clock="", last=False, most=1, yields=True):
    """One field of the board: its name and what is written in it. ``clock``: the key of the time left, which goes for
    another word when the board is shut (``yields``)."""
    if not last:
        box(ops, (x + w - 2, y, 2, h), k["line"])
    letter(ops, x + 18, y + 10, name.upper(), "oswald", 20, k["soft"], track=0.06, room=w - 36)
    if not clock:
        lines, fitted = lines_of(value, k["font"], size, w - 34, most) if most > 1 else ([value], size)
        for index, words in enumerate(lines):
            letter(ops, x + 18, y + 36 + index * fitted * 1.05, words, k["font"], size if len(lines) == 1 else fitted, k["ink"], room=w - 34)
        return
    size = min(size, size * (w - 30) / max(1.0, time_width(value, k["font"], size)))
    time(ops, x + 18, y + 36, value, k["font"], size, k["ink"], clock, yields=yields)


def cut(ops, x, y, w, size, texts, k):
    """What stands in the place of the time once the board is shut."""
    letter(ops, x + 18, y + 36, texts.cut_word, k["font"], size, k["ink"], room=w - 34, answers=True)


def scene_of(texts) -> str:
    return texts.episode or texts.t0


def slate_full(look, texts, options):
    ops, k, w, h = [], slate_of(options), 620.0, 58.0
    y = slate(ops, w, h, 342.0, k, OPEN)
    cell(ops, 0, y, 620, 92, texts.production_word, texts.show, 34, k, options, last=True)
    box(ops, (0, y + 90, w, 2), k["line"])
    cell(ops, 0, y + 92, 200, 138, texts.scene_word, scene_of(texts), 62, k, options)
    cell(ops, 200, y + 92, 220, 138, texts.take_word, named(texts), 62, k, options)
    cell(ops, 420, y + 92, 200, 138, texts.roll_word, texts.countdown, 62, k, options, "slate_time", True)
    cut(ops, 420, y + 92, 200, 62, texts, k)
    box(ops, (0, y + 228, w, 2), k["line"])
    close = 76.0 if options.close else 0.0
    key(ops, "skip", 18, y + 246, 584 - (close + 12 if close else 0), 78, k, options, texts.skip, SKIP_I, 30)
    if close:
        cross(ops, 602 - close, y + 246, close, 78, k, options)
    return cv.Drawing(w, y + 342, ops=ops, stop=("under", 14.0))


def slate_compact(look, texts, options):
    ops, k, h = [], slate_of(options), 34.0
    wide = max(140.0, min(240.0, key_width(texts.skip_word, 28, options, pad=14)))
    w = 360.0 + wide
    y = slate(ops, w, h, 112.0, k, OPEN * 0.72, 500)
    cell(ops, 0, y, 178, 112, texts.take_word, named(texts), 46, k, options)
    cell(ops, 178, y, 150, 112, texts.roll_word, texts.countdown, 46, k, options, "slate_time")
    cut(ops, 178, y, 150, 46, texts, k)
    key(ops, "skip", 344, y + 17, wide, 78, k, options, texts.skip_word, SKIP_I, 28)
    return cv.Drawing(w, y + 112, ops=ops)


def small_slate(texts, options, words):
    """The sticks alone and one button under them."""
    ops, k, w, h = [], slate_of(options), 270.0, 26.0
    top = raised(w, OPEN)
    shade(ops, 0, top + h, w, h + 70, k["hot"])
    sticks(ops, top, w, h, k, OPEN)
    y = top + 2 * h + 10
    ops.append({"t": "button", "which": "skip", "rect": (0, y, w, 60), "bare": True})
    img(ops, PLAIN, (0, y, w, 60), k["hot"], two=("skip", k["hot"], mix(k["hot"], (0, 0, 0), 0.35)))
    words = ct.cut_short(words, 18, w - 16 - plain_width(" · 0:00", 18), plain_width)
    label = "%s · {cd}" % words
    wide = plain_width("%s · 0:00" % words, 25)
    si.text(ops, (8, y, w - 16, 60), label.format(cd=texts.countdown), 25 if wide < w - 16 else max(16, 25 * (w - 16) / wide), k["hi"], bold=True,
            align="c", key="skip_label", fmt=label)
    return cv.Drawing(w, y + 60, ops=ops)


def slate_minimal(look, texts, options):
    return small_slate(texts, options, texts.skip)


# --- C · Marquee -----------------------------------------------------------------------------------
MARQUEE = {
    "white": dict(bg=rgb("fffaec"), rail=rgb("5a4628", .28), ink=rgb("141210"), red=rgb("c9281e"), frame=rgb("b3221a"), on=rgb("ffe9a6"),
                  glow=rgb("ffc94d"), off=rgb("5b2a20"), head=rgb("ffe9a6"), hot=rgb("ffc23a"), hi=rgb("2a1206")),
    "night": dict(bg=rgb("20242d"), rail=white(.12), ink=rgb("ffe9b8"), red=rgb("ff7b5c"), frame=rgb("2b303b"), on=rgb("fff1c4"), glow=rgb("ffc94d"),
                  off=rgb("3b3f48"), head=rgb("ffe9b8"), hot=WHITE, hi=rgb("15171b")),
    "aeon": dict(bg=rgb("0b0c0e"), rail=white(.14), ink=WHITE, red=GOLD, frame=rgb("1a1d22"), on=WHITE, glow=GOLD, off=rgb("333842"), head=GOLD,
                 hot=WHITE, hi=rgb("0b0c0e")),
    "neon": dict(bg=rgb("0a0420"), rail=rgb("19e3ff", .2), ink=rgb("eafcff"), red=rgb("ff3df0"), frame=rgb("1a0b40"), on=rgb("9ff4ff"),
                 glow=rgb("19e3ff"), off=rgb("2b1a5c"), head=rgb("ff8df6"), hot=rgb("ff3df0"), hi=rgb("14001a")),
    "oled": dict(bg=rgb("000000"), rail=white(.08), ink=white(.62), red=rgb("8A6F32"), frame=rgb("0b0b0b"), on=rgb("a98b46"), glow=rgb("5a4a22"),
                 off=rgb("1c1c1c"), head=rgb("8A6F32"), hot=rgb("1a160c"), hi=rgb("B79A57")),
}
_MARQUEE_OF = {"fgf": "white", "fgd": "night", "fgc": "night", "aeo": "aeon", "agl": "aeon", "fgs": "aeon", "mono": "aeon", "neon": "neon", "oled": "oled"}


def _marquee_made(o) -> dict:
    dark = bright(o["bg"]) < 0.5
    warm = o["acc"] if bright(o["acc"]) > 0.35 else rgb("ffc94d")
    return dict(bg=o["bg"], rail=o["ink"][:3] + (46,), ink=o["ink"], red=o["acc"] if o["acc"][:3] != o["bg"][:3] else o["ink"],
                frame=mix(o["bg"], WHITE if dark else (0, 0, 0), 0.16 if dark else 0.72), on=mix(warm, WHITE, 0.55), glow=warm,
                off=rgb("3b3f48"), head=mix(warm, WHITE, 0.45), hot=o["hot"], hi=o["hi"])


def marquee_of(options) -> dict:
    k = palette(options, MARQUEE, _MARQUEE_OF, _marquee_made, ("red", "glow"))
    if options.accent:
        k["red"] = legible(k["red"], k["bg"])
    return k


def sign(ops, x, y, w, h, k, gone, pad=30.0, base="cut"):
    """The sign: its frame, the board in it and the bulbs round it, that go out one by one from the upper left."""
    corner = "_h" if k["square"] else ""
    second = {"cut": "cut2", "cut3": "cut4"}[base]
    ops.append({"t": "slot", "slot": base, "tex": "cv8_sign" + corner, "rect": (x, y, w, h), "color": k["frame"]})
    ops.append({"t": "slot", "slot": second, "tex": "cv8_board" + corner, "rect": (x + pad, y + pad, w - 2 * pad, h - 2 * pad), "color": k["bg"]})
    count = len(paint.bulb_places(int(w), int(h)))
    args = (int(w), int(h), k["on"], k["glow"], k["off"])
    first = paint.bulbs(args[0], args[1], int(gone * count), *args[2:])
    if first:
        img(ops, first, (x - 12, y - 12, w + 24, h + 24), WHITE, live={"kind": "made", "what": "bulbs", "args": args, "steps": count})
        return
    for index, (bx, by) in enumerate(paint.bulb_places(int(w), int(h), 80.0)):  # without Pillow: plain dots, half as many
        share = (index + 1) / float(len(paint.bulb_places(int(w), int(h), 80.0)))
        img(ops, "cv_dot.png", (x + bx - 8, y + by - 8, 16, 16), k["off"])
        img(ops, "cv_dot.png", (x + bx - 8, y + by - 8, 16, 16), k["on"], live={"kind": "until", "at": share})


def loose(ops, x, y, words, size, color, seed, align="l", room=None) -> float:
    """Letters put on a rail by hand. Returns their width."""
    words = str(words or "").upper()
    wide = ct.width(words, "anton", size) + 0.04 * size * len(words) if ct.can_write(words, "anton") else 0.0
    if room and wide > room:
        smaller = max(size * 0.4, size * room / wide)
        y += (size - smaller) / 2.0
        size = smaller
        words = shorter(words, "anton", size, room, 0.04)
    found = paint.loose(words, "anton", size, 1.0, seed)
    if not found:
        return letter(ops, x, y, words, "anton", size, color, align, 1.0, room)
    wide, margin = float(found["width"]), found["margin"]
    if room and wide > room:
        wide = float(room)
    left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
    img(ops, found["path"], (left - margin, y - found["rise"], wide + 2 * margin, found["height"]), color, reads=words)
    return wide


def rows(ops, x, y, w, h, lines, k, align="c", space=16.0, inset=26.0):
    """The lines on the board, each on a rail. A line is ``(words, size, colour)``, and how wide it may be where a picture
    stands beside it; one with ``%s`` has the time in it."""
    total = sum(line[1] + space for line in lines)
    top = y + (h - total) / 2.0
    for index, line in enumerate(lines):
        words, size, colour = line[:3]
        room = (line[3] if len(line) > 3 else w) - 2 * inset
        at = x + inset if align == "l" else x + w / 2.0
        base = top + (space - 3) / 2.0
        if "%s" in words:
            before, _time, after = (part.strip() for part in words.partition("%s"))
            timed(ops, at, base, words.upper().replace("%S", "%s"), k["count"], "anton", size, colour, "sign_time", align, 1.0, 0.04, room)
        else:
            loose(ops, at, base, words, size, colour, index + 1, align, room)
        top += size + space
        if index < len(lines) - 1:
            beside = len(line) > 3 and len(lines[index + 1]) > 3  # (the next line stands beside the picture too)
            box(ops, (x, top - 3, line[3] if beside else w, 3), k["rail"])


def arrow_width(label, h, size, options, least, most) -> float:
    """As wide as its word needs, within bounds."""
    return round(max(least, min(most, h * 0.2 + (size * 0.95 + 12 if options.icons else 0) + width_of(label.upper(), "anton", size) + round(h * 0.42) * 0.62 + 6)))


def arrow(ops, which, x, y, w, h, k, options, label, icon, size, countdown=""):
    """The button: a sign in the shape of an arrow."""
    tip, colours = round(h * 0.42), (which, k["hot"], mix(k["hot"], (0, 0, 0), 0.55))
    ops.append({"t": "button", "which": which, "rect": (x, y, w, h), "bare": True})
    img(ops, PLAIN, (x, y, w - tip, h), k["hot"], two=colours)
    img(ops, "cv8_tip.png", (x + w - tip, y, tip, h), k["hot"], two=colours)
    inks = {"two": (which, k["hi"], k["hi"])}
    mark = size * 0.95 if options.icons and icon else 0.0
    left = x + h * 0.2
    if mark:
        img(ops, icon, (left, y + (h - mark) / 2.0, mark, mark), k["hi"], **inks)
        left += mark + 12
    room = x + w - tip * 0.62 - left
    small = size * 0.62
    timed_in = bool(countdown and options.time)
    top = y + (h - size * 1.1 - (small * 1.1 if timed_in else 0)) / 2.0
    letter(ops, left, top, label.upper(), "anton", size, k["hi"], room=room, key=which + "_label", **inks)
    if timed_in:
        time(ops, left, top + size * 1.1, countdown, "oswald", small, looks.with_alpha(k["hi"], .78), "arrow_time")


def head(ops, x, y, w, words, size, k, pad=40.0, countdown="") -> float:
    """The small sign on top, in the middle of ``w``. Returns its height."""
    wide = timed_width(words, countdown, "playhouse", size) if countdown else width_of(words, "playhouse", size)
    wide = min(wide, w - 2 * pad - 60)
    high = float(round(size * 1.1 + 22))
    tab = (x + (w - wide) / 2.0 - pad, y, wide + 2 * pad, high)
    if k["square"]:
        box(ops, tab, k["frame"])
    else:
        ops.append({"t": "slot", "slot": "cut3", "tex": "cv8_tab16", "rect": tab, "color": k["frame"]})
    if countdown:
        timed(ops, x + w / 2.0, y + 10, words, countdown, "playhouse", size, k["head"], "head_time", "c", room=wide + 1)
    else:
        letter(ops, x + w / 2.0, y + 10, words, "playhouse", size, k["head"], "c", room=wide + 1)
    return high


def marquee_full(look, texts, options):
    ops, k = [], dict(marquee_of(options), count=texts.countdown)
    shade(ops, 0, 53, 560, 270)
    high = head(ops, 0, 0, 560, texts.showing_word, 34, k)
    y = high - 6
    sign(ops, 0, y, 560, 270, k, gone_of(texts, options))
    rows(ops, 30, y + 30, 500, 210, ((named(texts), 104.0, k["ink"]), (texts.ends_line, 50.0, k["red"])), k)
    wide = arrow_width(texts.skip_word, 150, 52, options, 264, 400)
    arrow(ops, "skip", 578, y + 60, wide, 150, k, options, texts.skip_word, SKIP_I, 52)
    return cv.Drawing(578.0 + wide, y + 270, ops=ops, stop=("under", 14.0))


def marquee_compact(look, texts, options):
    ops, k = [], dict(marquee_of(options), count=texts.countdown)
    shade(ops, 0, 0, 330, 150)
    sign(ops, 0, 0, 330, 150, k, gone_of(texts, options), 28.0)
    rows(ops, 28, 28, 274, 94, ((named(texts), 66.0, k["ink"]),), k)
    wide = arrow_width(texts.skip_word, 112, 38, options, 210, 310)
    arrow(ops, "skip", 342, 19, wide, 112, k, options, texts.skip_word, SKIP_I, 38, texts.countdown)
    return cv.Drawing(342.0 + wide, 150.0, ops=ops)


def small_sign(texts, options, words, w=300.0):
    """The sign alone, with the word and the time on it."""
    ops, k = [], dict(marquee_of(options), count=texts.countdown)
    line = "%s %%s" % words.replace("%", "")
    w = min(560.0, max(w, 54 + 48 + timed_width(line.upper().replace("%S", "%s"), texts.countdown, "anton", 40, 0.04)))
    shade(ops, 0, 0, w, 108)
    sign(ops, 0, 0, w, 108, k, gone_of(texts, options), 27.0)
    rows(ops, 27, 27, w - 54, 54, ((line, 40.0, k["ink"]),), k, inset=20.0, space=8.0)
    r7.whole(ops, w, 108)
    return cv.Drawing(w, 108.0, ops=ops)


def marquee_minimal(look, texts, options):
    return small_sign(texts, options, texts.skip_word)


# --- D · Comic ---------------------------------------------------------------------------------------
_INK = rgb("0d0d0f")
_BLUE = rgb("2fa8e8")
COMIC = {
    "pop": dict(cap=rgb("ffe04a"), ink=_INK, b1=rgb("ff3b2f"), b2=rgb("ffd21f"), word=WHITE, sky=_BLUE, dot=rgb("1673b5"), bubble=WHITE, line=_INK,
                paper=WHITE, way="comic", other=_BLUE, title=rgb("ffe04a")),
    "noir": dict(cap=WHITE, ink=_INK, b1=_INK, b2=WHITE, word=WHITE, sky=rgb("8c8f94"), dot=rgb("4d5055"), bubble=WHITE, line=_INK, paper=WHITE,
                 way="noir", other=rgb("6d7178"), title=WHITE),
    "aeon": dict(cap=rgb("101216"), ink=WHITE, b1=GOLD, b2=rgb("101216"), word=rgb("101216"), sky=rgb("2a2e36"), dot=rgb("15181d"), bubble=rgb("101216"),
                 line=WHITE, paper=rgb("000000"), way="comic", other=WHITE, title=WHITE),
    "neon": dict(cap=rgb("19e3ff"), ink=rgb("04121a"), b1=rgb("ff3df0"), b2=rgb("19e3ff"), word=rgb("0a0420"), sky=rgb("2a0d66"), dot=rgb("5a1fd0"),
                 bubble=rgb("0a0420"), line=rgb("eafcff"), paper=rgb("000000"), way="comic", other=rgb("19e3ff"), title=rgb("19e3ff")),
    "oled": dict(cap=rgb("0c0a06"), ink=rgb("a98b46"), b1=rgb("1a160c"), b2=rgb("000000"), word=rgb("B79A57"), sky=rgb("050505"), dot=rgb("141414"),
                 bubble=rgb("000000"), line=rgb("5a4a22"), paper=rgb("000000"), way="dim", other=rgb("2c2410"), title=rgb("a98b46")),
}
_COMIC_OF = {"fgf": "pop", "fgd": "pop", "fgc": "pop", "gloss": "pop", "mono": "noir", "aeo": "aeon", "agl": "aeon", "fgs": "aeon", "neon": "neon", "oled": "oled"}


def _comic_made(o) -> dict:
    strong = o["acc"] if abs(bright(o["acc"]) - bright(o["hot"])) > 0.05 or o["acc"][:3] != WHITE[:3] else o["hot"]
    if strong[:3] in (WHITE[:3], (0, 0, 0)) and o["bg"][:3] != (0, 0, 0):
        strong = o["bg"] if bright(o["bg"]) < 0.5 else o["hot"]
    cap = mix(strong, WHITE, 0.78)
    return dict(cap=cap, ink=_INK, b1=strong, b2=mix(strong, WHITE, 0.55), word=WHITE if bright(strong) < 0.62 else _INK, sky=mix(o["bg"], WHITE, 0.25),
                dot=mix(o["bg"], (0, 0, 0), 0.35), bubble=WHITE, line=_INK, paper=WHITE, way="comic", other=_BLUE, title=cap)


def comic_of(options) -> dict:
    k = palette(options, COMIC, _COMIC_OF, _comic_made, ("b1",))
    if options.accent:
        k["word"] = WHITE if bright(k["b1"]) < 0.62 else _INK
    return k


def caption(ops, x, y, template, countdown, size, k, turn=-2.0, pad=(22.0, 10.0, 22.0, 12.0), room=900.0, key_name="caption_time") -> tuple:
    """A box with a sentence, a little askew. Returns its size."""
    if timed_width(template, countdown, "comic", size, 0.04) > room:
        size = max(size * 0.5, size * room / timed_width(template, countdown, "comic", size, 0.04))
    wide = timed_width(template, countdown, "comic", size, 0.04) if "%s" in template else width_of(template, "comic", size, 0.04)
    left, over, right, under = pad
    w, h = float(math.ceil(wide + left + right + 10)), float(round(size * 1.1 + over + under + 10))
    more = {"pivot": (x + w / 2.0, y + h / 2.0), "turn": turn}
    found = paint.plate(w, h, k["cap"], k["line"], 5)
    if found:
        m = found["margin"]
        img(ops, found["path"], (x - m, y - m, w + 2 * m, h + 2 * m), WHITE, **more)
    else:
        box(ops, (x, y, w, h), k["line"], **more)
        box(ops, (x + 5, y + 5, w - 10, h - 10), k["cap"], **more)
    if "%s" in template:
        timed(ops, x + 5 + left, y + 5 + over, template, countdown, "comic", size, k["ink"], key_name, track=0.04, **more)
    else:
        letter(ops, x + 5 + left, y + 5 + over, template, "comic", size, k["ink"], track=0.04, **more)
    return w, h


def burst(ops, form, x, y, k, texts, options, word, size, countdown="", turn=-7.0, close=False):
    """The button: a star with a word in it. It shakes in the last seconds, and says Zap! once it is pressed. With ``close``
    it stands for that button too: it turns blue then and says what Close does."""
    w, h = {"skip_l": (348, 230), "skip_m": (250, 164), "skip_s": (208, 136), "play_l": (330, 220), "play_m": (238, 156)}[form]
    middle = (x + w / 2.0, y + h / 2.0)
    more = {"pivot": middle, "turn": turn, "shake": 4.0}
    place = (x - 14, y - 14, w + 28, h + 28)
    ops.append({"t": "button", "which": "skip", "rect": (x, y, w, h), "bare": True})
    if close and options.close:
        ops.append({"t": "button", "which": "close", "rect": (middle[0], middle[1], 1, 1), "bare": True})
    img(ops, "cv8_burst_%s_b.png" % form, place, k["b2"], **more)
    img(ops, "cv8_burst_%s_a.png" % form, place, k["line"], **more)
    img(ops, "cv8_burst_%s_c.png" % form, place, k["b1"], two=("close", k["other"], k["b1"]) if close else ("skip", k["b1"], mix(k["b1"], (0, 0, 0), 0.45)),
        key="burst", **more)
    small = size * 0.56
    top = middle[1] - (size + (small + 6 if countdown else 0)) / 2.0

    def shout(words, fs, **when):
        when = dict(when, **more)
        room = w * 0.60
        fitted = min(fs, fs * room / max(1.0, width_of(words, "comic", fs, 0.03)))
        at = top + (fs - fitted) / 2.0
        if k["word"][:3] != k["line"][:3]:
            letter(ops, middle[0], at, words, "comic", fitted, k["line"], "c", 1.0, track=0.03, stroke=max(2, int(round(fitted * 0.055))), **when)
        letter(ops, middle[0], at, words, "comic", fitted, k["word"], "c", 1.0, track=0.03, **when)
    shout(word, size, yields=True, **({"unless": "close"} if close else {}))
    if close and options.close:
        shout(texts.watch_shout, size * 0.86, when="close")
    shout(texts.zap, size, answers=True)
    if countdown and options.time:
        if k["word"][:3] != k["line"][:3]:
            time(ops, middle[0], top + size + 6, countdown, "comic", small, k["line"], "burst_line", "c", 1.0, yields=True, stroke=3, **more)
        time(ops, middle[0], top + size + 6, countdown, "comic", small, k["word"], "burst_time", "c", 1.0, yields=True, **more)


def panel(ops, x, y, w, h, k):
    """An empty panel: the white round it, its line and the sky with its dots."""
    box(ops, (x - 7, y - 7, w + 14, h + 14), k["paper"])
    box(ops, (x, y, w, h), k["line"])
    box(ops, (x + 7, y + 7, w - 14, h - 14), k["sky"])
    img(ops, "cv8_dots.png", (x + 7, y + 7, w - 14, h - 14), k["dot"])


def comic_full(look, texts, options):
    ops, k, x, y = [], comic_of(options), 24.0, 44.0
    shade(ops, x - 7, y - 7, 654, 354)
    panel(ops, x, y, 640, 340, k)
    bx, by = x + 41, y + 99
    img(ops, "cv8_bubble_a.png", (bx, by, 320, 192), k["line"])
    img(ops, "cv8_bubble_b.png", (bx, by, 320, 192), k["bubble"])
    ask = texts.ask if "%s" not in texts.ask else texts.ask % named(texts)
    letter(ops, bx + 160, by + 44, ask, "comic", 46, k["ink"] if bright(k["bubble"]) > 0.5 else k["line"], "c", 1.0, 272, track=0.03)
    burst(ops, "skip_l", x + 640 + 22 - 348, y + 340 + 34 - 230, k, texts, options, texts.skip_shout, 92, close=True)
    caption(ops, x - 18, y - 26, texts.until, texts.countdown, 34, k, room=600)
    return cv.Drawing(x + 640 + 28, y + 340 + 40, ops=ops, stop=("under", 10.0))


def comic_compact(look, texts, options):
    ops, k = [], comic_of(options)
    lines = []
    w, h = caption(lines, 4, 41, "%s… %%s" % named(texts).replace("%", ""), texts.countdown, 40, k, pad=(24.0, 16.0, 44.0, 18.0), room=520)
    shade(ops, 4, 41, w, h)
    ops.extend(lines)
    burst(ops, "skip_m", w - 26, 6, k, texts, options, texts.skip_shout, 64, close=True)
    return cv.Drawing(w - 26 + 250 + 6, 176.0, ops=ops)


def small_burst(texts, options, word):
    ops, k = [], comic_of(options)
    shade(ops, 34, 34, 152, 80)
    burst(ops, "skip_s", 6, 6, k, texts, options, word, 46, texts.countdown)
    return cv.Drawing(220.0, 148.0, ops=ops)


def comic_minimal(look, texts, options):
    return small_burst(texts, options, texts.skip_shout)


# --- E · Instant photo -------------------------------------------------------------------------------
_PILL = rgb("101216", .86)
PHOTO = {
    "white": dict(paper=WHITE, ink=rgb("262320"), soft=rgb("6f6a62"), hot=WHITE, hi=rgb("17181b"), tint=rgb("5b5148"), tape=True),
    "black": dict(paper=rgb("2b2d32"), ink=rgb("f3f1ea"), soft=rgb("a9a9a6"), hot=WHITE, hi=rgb("17181b"), tint=rgb("3b352f")),
    "aeon": dict(paper=rgb("0c0d10"), ink=WHITE, soft=rgb("9ba1ab"), hot=WHITE, hi=rgb("0c0d10"), tint=rgb("15171b")),
    "retro": dict(paper=WHITE, ink=rgb("262320"), soft=rgb("6f6a62"), hot=WHITE, hi=rgb("17181b"), tint=rgb("5b5148"), band=True),
    "oled": dict(paper=rgb("080808"), ink=white(.6), soft=white(.38), hot=rgb("1a160c"), hi=rgb("B79A57"), tint=rgb("000000")),
}
_PHOTO_OF = {"fgf": "white", "fgc": "white", "fgd": "black", "aeo": "aeon", "agl": "aeon", "fgs": "aeon", "mono": "aeon", "vhs": "retro", "gloss": "retro",
             "oled": "oled"}


def _photo_made(o) -> dict:
    return dict(paper=o["bg"], ink=o["ink"], soft=o["soft"], hot=o["hot"], hi=o["hi"], tint=mix(o["bg"], rgb("3b352f"), 0.65))


def photo_of(options) -> dict:
    k = palette(options, PHOTO, _PHOTO_OF, _photo_made)
    k.update(btn=_PILL, bi=WHITE, ground=_PILL)
    return k


def photo(ops, x, y, w, source, k, words, turn, size, note="", countdown="", clear=False, key_name="photo_time", crop_to=None):
    """A photo with a line written under it. It comes up with the time, unless it is ``clear`` already."""
    p, s = w * 0.062, w / 400.0
    side, h = w - 2 * p, w * 1.22
    more = {"pivot": (x + w / 2.0, y + h / 2.0), "turn": turn}
    corner = "_h" if k["square"] else ""
    if not still(ops, source, (x + p - 2, y + p - 2, side + 4, side + 4), "photo", **more):
        box(ops, (x + p - 2, y + p - 2, side + 4, side + 4), rgb("0b0b0c"), **more)
    if not clear:
        box(ops, (x + p - 2, y + p - 2, side + 4, side + 4), k["tint"][:3] + (237,), live={"kind": "fade", "from": 237, "to": 0, "power": 1.5}, **more)
    img(ops, "cv8_photo_gloss.png", (x + p, y + p, side, side), WHITE, **more)
    img(ops, "cv8_photo%s.png" % corner, (x - 60 * s, y - 60 * s, 520 * s, 608 * s), k["paper"], **more)
    if k.get("band"):
        img(ops, "cv8_photo_band.png", (x + w * 0.76, y + h - w * 0.22, w * 0.16, w * 0.22), WHITE, **more)
    room = w - 2 * p - (w * 0.3 if k.get("band") else 0)
    middle = x + p + room / 2.0
    top = y + p + side + w * 0.02
    if "%s" in words:
        timed(ops, middle, top, words, countdown, "hand", size, k["ink"], key_name, "c", 1.0, room=room, least=0.62, **more)
    else:
        letter(ops, middle, top, words, "hand", size, k["ink"], "c", 1.0, room, least=0.55, **more)
    if note:
        timed(ops, middle, top + size, note, countdown, "hand", size * 0.62, k["soft"], key_name, "c", 1.1, room=room, **more)


def photo_full(look, texts, options):
    ops, k = [], photo_of(options)
    skip_w = key_width(texts.skip, 28, options, pad=30)
    time_w = time_width(texts.countdown, "figtree", 28) + 52
    row = skip_w + 12 + time_w
    width = max(424.0, row)
    x = (width - 400) / 2.0
    at = lands_at(texts, options)
    photo(ops, x, 22, 400, texts.land_thumb, k, (texts.skip_to % at) if at else texts.skip, -3.5, 56)
    if k.get("tape"):
        img(ops, "cv8_photo_tape.png", (width / 2.0 - 66, 0, 132, 44), rgb("f0e2b2", .74), pivot=(width / 2.0, 22), turn=-4.0)
    y, left = 22 + 488 + 26, (width - row) / 2.0
    key(ops, "skip", left, y, skip_w, 74, k, options, texts.skip, SKIP_I, 28, 40)
    left += skip_w + 12
    img(ops, (paint.key(time_w, 74, 40) if not k["square"] else None) or PLAIN, (left, y, time_w, 74), _PILL)
    time(ops, left + time_w / 2.0, y + 21.6, texts.countdown, "figtree", 28, WHITE, "pill_time", "c")
    return cv.Drawing(width, y + 74, ops=ops, stop=("under", 14.0))


def photo_and_key(texts, options, w, source, words, label, icon, size):
    """The small photo with a button at its left."""
    ops, k = [], photo_of(options)
    skip_w = key_width(label, 27, options, pad=28)
    h = w * 1.22
    key(ops, "skip", 0, (h - 72) / 2.0 + 8, skip_w, 72, k, options, label, icon, 27, 40)
    photo(ops, skip_w + 26, 8, w, source, k, words, 4.0, size, countdown=texts.countdown)
    return cv.Drawing(skip_w + 26 + w + 10, h + 16, ops=ops)


def photo_compact(look, texts, options):
    return photo_and_key(texts, options, 206.0, texts.land_thumb, "%s", texts.skip, SKIP_I, 34)


def small_photo(texts, options, source, words):
    ops, k = [], photo_of(options)
    photo(ops, 8, 6, 150, source, k, words, 4.0, 26, countdown=texts.countdown)
    r7.whole(ops, 166, 195)
    return cv.Drawing(166.0, 195.0, ops=ops)


def photo_minimal(look, texts, options):
    return small_photo(texts, options, texts.land_thumb, "%s %%s" % texts.skip_word.replace("%", ""))


# --- F · Ribbon ----------------------------------------------------------------------------------------
RIBBON = {
    "red": dict(cloth=rgb("e0404a"), deep=rgb("8a121d"), ink=WHITE, soft=white(.82), stitch=white(.55), hot=WHITE, hi=rgb("7c0f1a")),
    "blue": dict(cloth=rgb("3a69bb"), deep=rgb("142c58"), ink=WHITE, soft=white(.82), stitch=white(.5), hot=WHITE, hi=rgb("142c58")),
    "aeon": dict(cloth=rgb("0c0d10"), ink=WHITE, soft=rgb("a7adb7"), stitch=GOLD, hot=WHITE, hi=rgb("0c0d10")),
    "glass": dict(cloth=rgb("46587a", .55), deep=rgb("141e2e", .5), ink=WHITE, soft=white(.9), stitch=white(.75), hot=WHITE, hi=rgb("15171b")),
    "neon": dict(cloth=rgb("0a0420"), ink=rgb("eafcff"), soft=rgb("8fdcea"), stitch=rgb("ff3df0"), hot=rgb("19e3ff"), hi=rgb("04121a")),
    "oled": dict(cloth=rgb("050505"), ink=white(.62), soft=white(.4), stitch=rgb("5a4a22"), hot=rgb("1a160c"), hi=rgb("B79A57")),
}
_RIBBON_OF = {"fgf": "red", "fgd": "blue", "fgc": "glass", "agl": "glass", "aeo": "aeon", "fgs": "aeon", "mono": "aeon", "neon": "neon", "oled": "oled"}


def _ribbon_made(o) -> dict:
    cloth = mix(o["bg"], WHITE, 0.08) if bright(o["bg"]) < 0.5 else o["bg"]
    return dict(cloth=cloth, deep=mix(cloth, (0, 0, 0), 0.4 if bright(cloth) < 0.5 else 0.16), ink=o["ink"], soft=o["soft"], stitch=o["acc"], hot=o["hot"], hi=o["hi"])


def ribbon_of(options) -> dict:
    return palette(options, RIBBON, _RIBBON_OF, _ribbon_made, ("stitch",))


def cloth(ops, name, w, h, k) -> float:
    """The cloth, ``h`` long at its corners. Returns where its notch begins, the foot of what stands on it."""
    notch = w * 0.26
    img(ops, "cv8_ribbon_%s.png" % name, (-30, 0, w + 60, h + 30), k["cloth"])
    if k.get("deep"):
        img(ops, "cv8_fold_%s.png" % name, (-30, 0, w + 60, h + 30), k["deep"])
    img(ops, "cv8_stitch_%s.png" % name, (-30, 0, w + 60, h + 30), k["stitch"])
    return h - notch


def round_key(ops, which, x, y, size, k, icon, mark=30.0):
    """A round button with a picture on it (square in the hard looks)."""
    ops.append({"t": "button", "which": which, "rect": (x, y, size, size), "bare": True})
    img(ops, (paint.key(size, size, size / 2.0) if not k["square"] else None) or PLAIN, (x, y, size, size), k["hot"],
        two=(which, k["hot"], dim(k["hot"])), key=which + "_plate")
    img(ops, icon, (x + (size - mark) / 2.0, y + (size - mark) / 2.0, mark, mark), k["hi"], two=(which, k["hi"], k["hi"]), key=which + "_icon")


def ribbon_full(look, texts, options):
    import canvas_extras

    ops, k, w = [], ribbon_of(options), 272.0
    room = canvas_extras.room_of(texts.extras)
    h = 640.0 + room
    foot = cloth(ops, "l", w, h, k)
    note = landing(texts, options)
    y = foot - 22 - 82 - 22 - (38 if note else 0) - 44 - 4 - 68 - room
    say(ops, 16, y, w - 32, named(texts), 62, k["ink"], "c", True, "title")
    say(ops, 16, y + 72, w - 32, texts.countdown, 40, k["soft"], "c", True, "countdown")
    if note:
        say(ops, 16, y + 128, w - 32, note, 24, k["soft"], "c", key="nested")
    key(ops, "skip", 24, foot - 22 - 82 - room, w - 48, 82, k, options, texts.skip_word if len(texts.skip) > 9 else texts.skip, SKIP_I, 31, 41)
    return cv.Drawing(w, h, ops=ops, climb=(0.0, -390.0), ending={"move": (0.0, -h)},
                      within=(24.0, foot - 22 - 82 - room, w - 48, {"ink": k["ink"], "ink2": k["soft"], "ink3": k["soft"]}))


def ribbon_middle(name, w, h, k, lines, icon, climb):
    """The middle form: a few lines and a round button."""
    ops = []
    foot = cloth(ops, name, w, h, k)
    size = 72.0
    y = foot - 30 + 4 - size
    round_key(ops, "skip", (w - size) / 2.0, y, size, k, icon, 35.0)
    y -= 12
    for words, fs, colour, bold, key_name in reversed(lines):
        y -= fs * 1.1
        say(ops, 12, y, w - 24, words, fs, colour, "c", bold, key_name)
    return cv.Drawing(w, h, ops=ops, climb=(0.0, -climb), ending={"move": (0.0, -h)})


def ribbon_compact(look, texts, options):
    k = ribbon_of(options)
    return ribbon_middle("m", 150.0, 290.0, k, ((named(texts), 34, k["ink"], True, "title"), (texts.countdown, 27, k["soft"], True, "countdown")), SKIP_I, 100.0)


def small_ribbon(texts, options, icon):
    ops, k, w, h = [], ribbon_of(options), 92.0, 216.0
    foot = cloth(ops, "s", w, h, k)
    img(ops, icon, ((w - 38) / 2.0, foot - 24 - 31 - 38, 38, 38), k["ink"])
    say(ops, 4, foot - 24 - 27, w - 8, texts.countdown, 25, k["ink"], "c", True, "countdown")
    r7.whole(ops, w, h)
    return cv.Drawing(w, h, ops=ops, climb=(0.0, -84.0), ending={"move": (0.0, -h)})


def ribbon_minimal(look, texts, options):
    return small_ribbon(texts, options, SKIP_I)


# --- G · Camcorder ---------------------------------------------------------------------------------------
_REC = rgb("ff3b30")
WIND = "cv8_wind.png"
CAM = {
    "tape": dict(ink=WHITE, hot=WHITE, hi=rgb("101010"), rec=_REC, way="tape", dim=.24, still="tube"),
    "green": dict(ink=rgb("7dffa0"), hot=rgb("7dffa0"), hi=rgb("04180a"), rec=rgb("7dffa0"), way="glow", dim=.3, still="tubegreen"),
    "amber": dict(ink=rgb("ffc861"), hot=rgb("ffc861"), hi=rgb("221400"), rec=rgb("ff5a36"), way="glow", dim=.3, still="tube"),
    "aeon": dict(ink=WHITE, hot=WHITE, hi=rgb("0c0d10"), rec=GOLD, way="plain", dim=.2, still="tube"),
    "oled": dict(ink=white(.55), hot=rgb("1a160c"), hi=rgb("B79A57"), rec=rgb("8A6F32"), way="plain", dim=.12, still="tubehalf"),
}
_CAM_OF = {"fgf": "tape", "fgd": "tape", "fgc": "tape", "vhs": "tape", "gloss": "tape", "term": "green", "sunset": "amber", "luxe": "amber", "aeo": "aeon",
           "agl": "aeon", "fgs": "aeon", "mono": "aeon", "line": "aeon", "oled": "oled"}


def _cam_made(o) -> dict:
    hot = o["hot"] if bright(o["hot"]) > 0.35 else o["bg"] if bright(o["bg"]) > 0.35 else WHITE
    return dict(ink=mix(o["ink"], WHITE, 0.2) if bright(o["ink"]) > 0.6 else WHITE, hot=hot, hi=rgb("101010") if bright(hot) > 0.5 else WHITE,
                rec=o["acc"] if bright(o["acc"]) > 0.2 else _REC, way="tape", dim=.24, still="tube")


def cam_of(options) -> dict:
    k = palette(options, CAM, _CAM_OF, _cam_made, ("rec",))
    k["square"] = True  # letters of a screen: everything is a box
    k["bi"] = looks.with_alpha(k["ink"], .85)
    k["ground"] = rgb("000000", .55)
    return k


def on_screen(ops, x, y, words, size, k, align="l", room=None, **more) -> float:
    """A line of the camcorder. Returns its width."""
    words = str(words or "").upper()
    wide = width_of(words, "screen", size, 0.02)
    if room and wide > room:
        smaller = max(size * 0.5, size * room / wide)
        y += (size - smaller) / 2.0
        size, words = smaller, shorter(words, "screen", smaller, room, 0.02)
        wide = min(room, width_of(words, "screen", smaller, 0.02))
    found = paint.on_screen(words, size, k["ink"], k["way"])
    if not found:
        return letter(ops, x, y, words, "screen", size, k["ink"], align, 1.0, room, **dict(more, shadow=True))
    wide = min(float(found["width"]), room or 9999.0)
    left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
    img(ops, found["path"], (left - found["margin"], y - found["rise"], wide + 2 * found["margin"], found["height"]), WHITE, reads=words, **more)
    return wide


def screen_time(ops, x, y, countdown, size, k, key_name="cam_time", align="l", **more) -> float:
    figures = paint.figures_on_screen(size, k["ink"], k["way"])
    if not figures:
        return time(ops, x, y, countdown, "screen", size, k["ink"], key_name, align, 1.0, **more)
    wide = float(sum(figures[":"][1] if ch == ":" else figures["figure"] for ch in r7.clock_text("time", r7.seconds_of(countdown))))
    return time(ops, x, y, countdown, "screen", size, WHITE, key_name, align, 1.0, figures=figures, wide=wide, **more)


def battery(ops, x, y, w, k, gone, cells=5):
    """The battery: a cell less with every fifth of the time, the last one in red."""
    h = {150: 58, 112: 42, 104: 44, 130: 50}[w]
    img(ops, "cv8_battery_%d.png" % w, (x - 2, y - 2, w + 4, h + 4), k["ink"])
    step = (w - 24) / float(cells)
    for index in range(cells):
        box(ops, (x + 8 + index * step, y + 8, step - 5, h - 16), k["ink"],
            live={"kind": "cell", "index": index, "count": cells, "warn": k["rec"] if k["way"] != "glow" or k["rec"] != k["ink"] else _REC})


def corners(ops, x, y, w, h, form, k):
    """The four marks round the picture."""
    side = {"l": 98, "m": 68, "s": 42}[form]
    for name, left, top in (("tl", x, y), ("tr", x + w - side, y), ("bl", x, y + h - side), ("br", x + w - side, y + h - side)):
        img(ops, "cv8_corner_%s_%s.png" % (form, name), (left, top, side, side), k["ink"])


def cam_key_width(label, size, options, pad=22.0, icon=WIND) -> float:
    return width_of(label.upper(), "screen", size, 0.02) + 2 * pad + (size * (1.9 if icon == WIND else 1.25) if options.icons and icon else 0)


def cam_key(ops, which, x, y, size, k, options, label, icon, pad=22.0, room=None, **more) -> float:
    """A button of the camcorder: letters on a plain bar when it has the focus. Returns its width."""
    h, label = size * 1.25, label.upper()
    wide = cam_key_width(label, size, options, pad, icon)
    if room:
        wide = min(wide, room)
    ops.append({"t": "button", "which": which, "rect": (x, y, wide, h), "bare": True})
    on, ink_on = k["hot"], k["hi"]
    if options.focus_style == "Outline":
        on, ink_on = k["ground"], k["ink"]
    img(ops, PLAIN, (x, y, wide, h), on, two=(which, on, CLEAR), key=which + "_plate", **more)
    if options.focus_style == "Outline":
        ring = paint.key(wide, h, 0, 0, 4)
        if ring:
            img(ops, ring, (x, y, wide, h), k["ink"], two=(which, k["ink"], CLEAR), **more)
    colours = dict(more, two=(which, ink_on, k["bi"]))
    at = x + pad
    if options.icons and icon:
        winding = icon == WIND
        high, mark = size * (0.8 if winding else 1.4), size * 1.6
        img(ops, icon, (at if winding else at - high * .27, y + (h - high) / 2.0, mark if winding else high, high), ink_on, key=which + "_icon", **colours)
        at += size * (1.9 if winding else 1.25)
    letter(ops, at, y + (h - size) / 2.0, label, "screen", size, ink_on, line=1.0, room=x + wide - pad - at + 2, track=0.02, key=which + "_label", **colours)
    return wide


def rec(ops, x, y, size, k):
    img(ops, "cv_dot.png", (x, y, size, size), k["rec"], blink=640)


def lines_over(ops, k):
    """The lines of a tube over the whole picture."""
    ops.append({"t": "slot", "slot": "art", "tex": "cv8_scan.png", "rect": (0, 0, 1920.0, 1080.0), "color": (255, 255, 255, int(255 * k["dim"]))})


def winds(ops, right, y, size, k, words, align="r"):
    """After the answer: the tape winds on."""
    wide = width_of(words, "screen", size, 0.02)
    img(ops, WIND, (right - wide - 22 - size * 1.6, y + size * 0.1, size * 1.6, size * 0.8), k["ink"], answers=True, blink=260)
    on_screen(ops, right, y, words, size, k, "r", answers=True)


def cam_full(look, texts, options):
    ops, k = [], cam_of(options)
    lines_over(ops, k)
    corners(ops, 80, 80, 1760, 920, "l", k)
    rec(ops, 130, 122 + 19, 34, k)
    on_screen(ops, 178, 122, named(texts), 72, k, room=900)
    battery(ops, 1790 - 150, 122 + 7, 150, k, gone_of(texts, options))
    screen_time(ops, 1790 - 150 - 24, 122, texts.countdown, 72, k, align="r")
    if options.kicker:
        on_screen(ops, 130, 1080 - 126 - 50, "  ".join(part for part in (texts.episode, texts.playing or texts.show) if part), 50, k, room=820)
    label = texts.skip_to % lands_at(texts, options) if lands_at(texts, options) else texts.skip
    y = 1080 - 120 - 80.0
    right = 1790.0
    if options.close:
        stop_w = cam_key_width(texts.stop_word, 58, cv.dataclasses.replace(options, icons=False), 16)
        cam_key(ops, "close", right + 16 - stop_w, y + 4, 58, k, cv.dataclasses.replace(options, icons=False), texts.stop_word, "", 16, yields=True)
        right -= stop_w + 10
    wide = cam_key_width(label, 64, options, 28)
    cam_key(ops, "skip", right - wide, y, 64, k, options, label, WIND, 28, yields=True)
    winds(ops, 1790.0, y - 14, 90, k, lands_at(texts, options) or "")
    return cv.Drawing(1920.0, 1080.0, ops=ops, over=(990.0, y - 14, 800.0, "r"), stop="before")


def cam_small(texts, options, words, still, label, icon, answer=""):
    """The middle form: the marks round a small patch of the picture."""
    ops, k, h = [], cam_of(options), 196.0
    wide_key = cam_key_width(label, 56, options, icon=icon)
    x = 28.0 + (250 + 24 if still else 0)
    left = 38 if not still else 0
    inner = max(414.0 if not still else 364.0, wide_key + 20 + time_width(texts.countdown, "screen", 56) + 10, left + min(560.0, width_of(words.upper(), "screen", 54, .02)) + 24 + 112)
    w = float(round(x + inner + 28))
    img(ops, "cv8_patch.png", (-40, -40, w + 80, h + 80), WHITE)
    corners(ops, 0, 0, w, h, "s", k)
    if still:
        ops.append({"t": "pic", "shape": "h", "src": still, "rect": (28, 23, 250, 150)})
    else:
        rec(ops, x, 24 + 15, 24, k)
    on_screen(ops, x + left, 24, words, 54, k, room=inner - left - 112 - 20)
    battery(ops, w - 28 - 112, 24 + 6, 112, k, gone_of(texts, options))
    y = 24 + 54 + 16 + 3.0
    cam_key(ops, "skip", x, y, 56, k, options, label, icon)
    screen_time(ops, x + wide_key + 20, y + 7, texts.countdown, 56, k)
    return cv.Drawing(w, h, ops=ops)


def cam_compact(look, texts, options):
    return cam_small(texts, options, named(texts), "", texts.skip_word, WIND)


def cam_tiny(texts, options, label, icon):
    ops, k = [], cam_of(options)
    wide = min(560.0, cam_key_width(label, 46, options, 16, icon))
    cam_key(ops, "skip", 0, 0, 46, k, options, label, icon, 16, room=wide)
    battery(ops, wide + 18, 7, 104, k, gone_of(texts, options))
    return cv.Drawing(wide + 18 + 104, 58.0, ops=ops)


def cam_minimal(look, texts, options):
    return cam_tiny(texts, options, texts.skip_word, WIND)


# --- H · Brush stroke --------------------------------------------------------------------------------------
BRUSH = {
    "ink": dict(paint=rgb("0b0b0d"), ink=WHITE, soft=white(.78), hot=WHITE, hi=rgb("0b0b0d")),
    "red": dict(paint=rgb("b51f1b"), ink=WHITE, soft=white(.86), hot=WHITE, hi=rgb("8c1512")),
    "white": dict(paint=rgb("f6f3ec"), ink=rgb("16130f"), soft=rgb("5d564c"), hot=rgb("16130f"), hi=WHITE),
    "gold": dict(paint=rgb("caa04a"), ink=rgb("17120a"), soft=rgb("4c3b18"), hot=rgb("17120a"), hi=rgb("f6dfa6")),
    "oled": dict(paint=rgb("0a0a0a"), ink=white(.6), soft=white(.4), hot=rgb("1a160c"), hi=rgb("B79A57")),
}
_BRUSH_OF = {"fgf": "ink", "fgd": "ink", "aeo": "ink", "agl": "ink", "fgs": "ink", "mono": "ink", "line": "ink", "fgc": "white", "paper": "white", "luxe": "gold",
             "oled": "oled"}


def _brush_made(o) -> dict:
    return dict(paint=o["bg"], ink=o["ink"], soft=o["soft"], hot=o["hot"], hi=o["hi"])


def brush_of(options) -> dict:
    k = palette(options, BRUSH, _BRUSH_OF, _brush_made)
    if options.accent:
        dark = bright(options.accent) < 0.55
        k.update(paint=tuple(options.accent), ink=WHITE if dark else rgb("16130f"), soft=white(.86) if dark else rgb("16130f", .78),
                 hot=WHITE if dark else rgb("16130f"), hi=rgb("16130f") if dark else WHITE)
    k["btn"], k["bi"] = dim(k["hot"], 0.4), k["hi"]
    k["ground"] = k["btn"]
    return k


DRY_STEPS = 16


def stroke(ops, name, w, h, k, gone, x=0.0, y=0.0):
    """One pull of the brush. It dries away from its left end."""
    tex = "cv8_stroke_%s.png" % name
    step = int(gone * DRY_STEPS + 1e-6)
    img(ops, paint.dried(tex, step, DRY_STEPS) or tex, (x - 30, y - 30, w + 60, h + 60), k["paint"], pulled=True,
        live={"kind": "made", "what": "dried", "args": (tex,), "steps": DRY_STEPS})


def dries_at(x, w) -> float:
    """When the stroke has dried away under what stands at ``x``: the share of the time."""
    return max(0.05, min(1.0, (x / float(w) - paint.DRY_EDGE * 0.35 - paint.DRY_FROM) / (paint.DRY_TO - paint.DRY_FROM)))


def painted(ops, x, y, words, size, k, room, live):
    """Letters on the stroke, with a rim of its paint: that dries last, so they can be read until they go."""
    if ct.can_write(str(words or ""), "brush"):
        letter(ops, x, y, words, "brush", size, k["paint"], track=-0.09, room=room, stroke=max(2, int(round(size * 0.05))), live=dict(live))
        letter(ops, x, y, words, "brush", size, k["ink"], track=-0.09, room=room, live=dict(live))
    else:
        letter(ops, x, y, words, "brush", size, k["ink"], track=-0.09, room=room, rim=k["paint"], live=dict(live))


def pull_key(ops, w, right, h, high, k, options, label, icon, size, pad, lift=0.0, x=0.0, y=0.0) -> float:
    """The button at the end of the stroke. Returns its left edge."""
    wide = key_width(label, size, options, pad=pad)
    key(ops, "skip", x + w - right - wide, y + (h - high - lift) / 2.0, wide, high, k, options, label, icon, size, high / 2.0)
    return x + w - right - wide


def brush_full(look, texts, options):
    ops, k, w, h = [], brush_of(options), 960.0, 270.0
    stroke(ops, "l", w, h, k, gone_of(texts, options))
    left = pull_key(ops, w, 86, h, 82, k, options, texts.skip_word if len(texts.skip) > 14 else texts.skip, SKIP_I, 31, 34)
    dry = dries_at(90 + 130, w)
    until, after = {"kind": "until", "at": dry}, {"kind": "after", "at": dry}
    painted(ops, 90, 66, named(texts), 100, k, left - 90 - 34, live=until)
    at = lands_at(texts, options)
    line = (texts.left_then % ("{cd}", at)) if at else texts.left_line % "{cd}"
    size = 26.0
    wide = plain_width(line.replace("{cd}", texts.countdown), size, False)
    si.text(ops, (90, 178, left - 90 - 20, 29), line.replace("{cd}", texts.countdown), size if wide < left - 110 else max(17, size * (left - 110) / wide), k["soft"],
            key="brush_line", fmt=line, live=dict(until), rim=k["paint"])
    si.text(ops, (left - 150, 0, 126, h), texts.countdown, 30, k["soft"], bold=True, align="r", key="countdown", live=after, rim=k["paint"])
    return cv.Drawing(w, h, ops=ops, stop=("under", 0.0))


def brush_line(texts, options, name, w, h, words, size, label, icon):
    """The middle form: a name, the time and the button in one stroke."""
    ops, k = [], brush_of(options)
    stroke(ops, name, w, h, k, gone_of(texts, options))
    left = pull_key(ops, w, 44, h, 64, k, options, label, icon, 26, 26, 4)
    time_w = plain_width(texts.countdown, 30)
    if options.time:
        si.text(ops, (left - 22 - time_w, 0, time_w, h - 4), texts.countdown, 30, k["soft"], bold=True, align="r", key="countdown",
                live={"kind": "until", "at": dries_at(left - 22, w)}, rim=k["paint"])
    room = left - 22 - 50 - (time_w + 22 if options.time else 0)
    painted(ops, 50, (h - 4 - size * 1.1) / 2.0, words, size, k, room, live={"kind": "until", "at": dries_at(50 + min(room, 120), w)})
    return cv.Drawing(w, h, ops=ops)


def brush_compact(look, texts, options):
    return brush_line(texts, options, "m", 560.0, 150.0, named(texts), 58, texts.skip_word, SKIP_I)


def small_brush(texts, options, words):
    ops, k, h = [], brush_of(options), 100.0
    wide, time_w = min(520.0, width_of(words, "brush", 34, -0.09)), plain_width(texts.countdown, 25)
    w = float(round(max(330.0, wide + 16 + time_w + 76)))
    stroke(ops, "s", w, h, k, gone_of(texts, options))
    x = (w - wide - 16 - time_w) / 2.0
    painted(ops, x, 31, words, 34, k, wide + 1, live={})  # (they are the button: they stay when the paint has gone)
    si.text(ops, (x + wide + 16, 0, time_w + 6, h), texts.countdown, 25, k["soft"], bold=True, key="countdown", rim=k["paint"])
    r7.whole(ops, w, h)
    return cv.Drawing(w, h, ops=ops)


def brush_minimal(look, texts, options):
    return small_brush(texts, options, texts.skip)


# --- J · Slant -----------------------------------------------------------------------------------------------
SLANT = {
    "gold": dict(bg=rgb("0c0e12", .95), edge=GOLD, ink=WHITE, soft=white(.76), hot=WHITE, hi=rgb("101216")),
    "red": dict(bg=rgb("c8201d"), edge=WHITE, ink=WHITE, soft=white(.88), hot=WHITE, hi=rgb("9c1512")),
    "glass": dict(bg=rgb("263248", .62), edge=WHITE, ink=WHITE, soft=white(.9), hot=WHITE, hi=rgb("15171b")),
    "aeon": dict(bg=WHITE, edge=GOLD, ink=rgb("0c0d10"), soft=rgb("565c66"), hot=rgb("0c0d10"), hi=WHITE),
    "oled": dict(bg=rgb("040404"), edge=rgb("5a4a22"), ink=white(.6), soft=white(.4), hot=rgb("1a160c"), hi=rgb("B79A57")),
}
_SLANT_OF = {"fgf": "gold", "fgd": "gold", "fgc": "glass", "agl": "glass", "gloss": "red", "aeo": "aeon", "fgs": "gold", "mono": "aeon", "oled": "oled"}
LEAN = 0.32  # how far a side leans over, as a share of the height


def _slant_made(o) -> dict:
    return dict(bg=o["bg"], edge=o["acc"] if o["acc"][:3] != o["bg"][:3] else o["ink"], ink=o["ink"], soft=o["soft"], hot=o["hot"], hi=o["hi"])


def slant_of(options) -> dict:
    k = palette(options, SLANT, _SLANT_OF, _slant_made, ("edge",))
    k["btn"], k["bi"] = dim(k["ink"], 0.18), k["ink"]
    k["ground"] = k["btn"]
    return k


def slab(ops, x, y, w, h, color, **more):
    """A box whose sides lean to the right."""
    d = float(round(h * LEAN))
    img(ops, "cv8_tri_l.png", (x, y, d, h), color, **more)
    box(ops, (x + d, y, w - 2 * d, h), color, **more)
    img(ops, "cv8_tri_r.png", (x + w - d, y, d, h), color, **more)


def slant_width(label, h, size, options, least, most) -> float:
    """As wide as the word of a slanted button needs, within bounds."""
    return float(round(max(least, min(most, width_of(label.upper(), "race", size) + (size * 0.9 + 12 if options.icons else 0) + 2 * h * LEAN * 0.72 + 14))))


def slant_key(ops, which, x, y, w, h, k, options, label, icon, size):
    ops.append({"t": "button", "which": which, "rect": (x, y, w, h), "bare": True})
    on, ink_on = k["hot"], k["hi"]
    if options.focus_style == "Outline":  # a line under it in place of the colour
        on, ink_on = k["btn"], k["bi"]
    slab(ops, x, y, w, h, on, two=(which, on, k["btn"]))
    if options.focus_style == "Outline":
        d = h * LEAN
        box(ops, (x, y + h - 6, w - d, 6), k["bi"], two=(which, k["bi"], CLEAR))
    colours = {"two": (which, ink_on, k["bi"])}
    label = label.upper()
    mark = size * 0.9 if icon and (options.icons or not label) else 0.0
    room = w - 2 * h * LEAN * 0.72 - (mark + 12 if mark and label else mark)
    wide = min(room, width_of(label, "race", size)) if label else 0.0
    at = x + (w - wide - mark - (12 if mark and label else 0)) / 2.0
    if mark:
        img(ops, icon, (at, y + (h - mark) / 2.0, mark, mark), ink_on, key=which + "_icon", **colours)
        at += mark + 12
    letter(ops, at, y + (h - size * 1.1) / 2.0, label, "race", size, ink_on, room=wide + 1, key=which + "_label", **colours)


def slant_bar(ops, x, y, w, h, texts, options, k):
    """The time as a leaning bar."""
    if options.progress == "Off":
        return
    slab(ops, x, y, w, h, (127, 127, 127, 128))
    share, d = max(0.0, min(100.0, float(texts.percent or 0.0))) / 100.0, float(round(h * LEAN))
    track = (x + d, y, w - 2 * d, h)
    img(ops, "cv8_tri_l.png", (x, y, d, h), k["edge"])
    box(ops, (track[0], y, track[2] * share, h), k["edge"], key="fill", track=track)
    img(ops, "cv8_tri_r.png", (track[0] + track[2] * share, y, d, h), k["edge"], key="fillcap",
        follow={"x0": track[0] + d / 2.0, "span": track[2], "mode": "centre"})


def slant_full(look, texts, options):
    ops, k, w, h, x = [], slant_of(options), 880.0, 232.0, 34.0
    slab(ops, x, 0, w, h, k["bg"])
    img(ops, "cv8_slant_edge.png", (0, 0, 100, h), k["edge"])
    label = texts.skip_word
    skip_w = max(226.0, min(400.0, width_of(label.upper(), "race", 46) + 41 + 12 + 76))
    left = x + w - 56 - skip_w
    letter(ops, x + 92, 27, named(texts).upper(), "race", 118, k["ink"], line=1.0, room=left - x - 92 - 30)
    note = landing(texts, options)
    line = texts.left_line + (" · %s" % note if note else "")
    timed(ops, x + 92, 147, line, texts.countdown, "race", 31, k["soft"], "slant_time", line=1.0, room=left - x - 92 - 20)
    slant_bar(ops, x + 66, 192, 430, 12, texts, options, k)
    slant_key(ops, "skip", left, 68, skip_w, 96, k, options, label, SKIP_I, 46)
    return cv.Drawing(x + w - 20, h, ops=ops, stop=("under", 14.0))


def slant_line(texts, options, w, h, left, words, note, label, icon, key_w, sizes, still="", bar=None):
    """The middle form: words, the time under them, and the button as the end of the slab."""
    ops, k = [], slant_of(options)
    big, small, fs = sizes
    key_w = slant_width(label, h, fs, options, key_w, key_w + 120)
    room = min(620.0, max(width_of(words.upper(), "race", big), timed_width(note, texts.countdown, "race", small)))
    w = float(round(max(w, left + room + 26 + key_w)))
    slab(ops, 0, 0, w, h, k["bg"])
    if still:
        found = paint.slanted(still, 290, h, h * LEAN, 1.0 if options.look != "oled" else 0.45)
        if found:
            img(ops, found, (0, 0, 290, h), WHITE)
        else:
            ops.append({"t": "pic", "shape": "h", "src": still, "rect": (48, 0, 194, h)})
    top = (h - big - small) / 2.0
    letter(ops, left, top, words.upper(), "race", big, k["ink"], line=1.0, room=w - key_w - left - 6)
    timed(ops, left, top + big, note, texts.countdown, "race", small, k["soft"], "slant_time", line=1.0, room=w - key_w - left)
    slant_key(ops, "skip", w - key_w, 0, key_w, h, k, options, label, icon, fs)
    slant_bar(ops, 0, h + 4, w - round(h * LEAN) + 2, 10, texts, options, k)
    return cv.Drawing(w, h + 14, ops=ops)


def slant_compact(look, texts, options):
    return slant_line(texts, options, 470.0, 118.0, 52.0, named(texts), "%s", texts.skip_word, SKIP_I, 186.0, (60, 32, 40))


def small_slant(texts, options, words):
    ops, k, h = [], slant_of(options), 66.0
    wide, time_w = min(560.0, width_of(words.upper(), "race", 34)), time_width(texts.countdown, "race", 30)
    w = float(round(max(300.0, wide + 16 + time_w + 64)))
    slab(ops, 0, 0, w, h, k["bg"])
    x = (w - wide - 16 - time_w) / 2.0
    letter(ops, x, 16, words.upper(), "race", 34, k["ink"], line=1.0, room=wide + 1)
    time(ops, x + wide + 16, 18, texts.countdown, "race", 30, k["soft"], "slant_time", line=1.0)
    slant_bar(ops, 0, h + 6, w - 18, 8, texts, options, k)
    r7.whole(ops, w, h + 14)
    return cv.Drawing(w, h + 14, ops=ops)


def slant_minimal(look, texts, options):
    return small_slant(texts, options, texts.skip)


BUILDERS = {
    "Tape": (tape_full, tape_compact, tape_minimal),
    "Slate": (slate_full, slate_compact, slate_minimal),
    "Marquee": (marquee_full, marquee_compact, marquee_minimal),
    "Comic": (comic_full, comic_compact, comic_minimal),
    "Photo": (photo_full, photo_compact, photo_minimal),
    "Ribbon": (ribbon_full, ribbon_compact, ribbon_minimal),
    "Cam": (cam_full, cam_compact, cam_minimal),
    "Brush": (brush_full, brush_compact, brush_minimal),
    "Slant": (slant_full, slant_compact, slant_minimal),
}
BARE = r7.BARE
SCREEN = {"bare": True, "flush": True, "shadow": False, "overlay": "None", "place": "BottomLeft", "zoom": 100, "fixed": True}
RULES = {
    "Tape": BARE, "Slate": BARE, "Marquee": BARE, "Comic": BARE, "Photo": BARE,
    # from the upper edge, a little further in than a card
    "Ribbon": dict(BARE, hang=76.0, appear="Unroll"), ("Ribbon", "Compact"): dict(BARE, hang=46.0, appear="Unroll"),
    ("Ribbon", "Minimal"): dict(BARE, hang=26.0, appear="Unroll"),
    "Cam": SCREEN, ("Cam", "Compact"): BARE, ("Cam", "Minimal"): BARE,
    "Brush": dict(BARE, appear="Pull"),
    "Slant": dict(BARE, side=True), ("Slant", "Compact"): BARE, ("Slant", "Minimal"): BARE,
}


def register() -> None:
    for name, three in BUILDERS.items():
        for size, builder in zip(cv.SIZES, three):
            cv._BUILDERS[(name, size)] = builder
    cv.RULES.update(RULES)
    have = tuple(code for code, _name in cv.DESIGNS)
    cv.DESIGNS = cv.DESIGNS + tuple(pair for pair in NAMES if pair[0] not in have)
