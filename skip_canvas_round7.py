# -*- coding: utf-8 -*-
"""Four drawn designs for the skip dialog (the mockups of round 7, 2026-12-22), registered into ``skip_canvas``.

Island (a capsule at the top of the picture), Leader (the countdown at the head of a film reel), Ticket (a cinema ticket
with a stub that tears off) and Frame (a line round the whole picture that empties as the time runs). Their Up Next
versions, and three designs for Up Next only, are in ``next_canvas_round7.py`` and use the parts here. Values are pixels
of a 1920 x 1080 screen. No Kodi needed.

Parts that follow the time carry ``live`` (see ``skip_canvas_draw.Canvas._live``); parts that lean, grow or fly off have
a ``pivot`` with ``tilt``, ``grow`` or ``fly``.
"""

from __future__ import annotations

import math

import canvas_type as ct
import skip_canvas as cv
import skip_canvas_ideas as si
import skip_canvas_looks as looks

NAMES = (("Island", "Island"), ("Leader", "Film leader"), ("Ticket", "Ticket"), ("Frame", "Frame"))
WHITE = (255, 255, 255, 255)
BLACK = (11, 11, 12, 255)  # the film around the frames
LAST_COLOUR = (255, 92, 108, 255)  # Frame: the line in the last seconds
OPEN_SECONDS = 8  # Island: how long it stays open before it goes small
SWEEP_FRAMES = 60


def rgb(text, alpha=1.0):
    return looks.rgb(text, alpha)


# --- parts ---------------------------------------------------------------------------------------
def seconds_of(countdown) -> int:
    """``m:ss`` (or ``h:mm:ss``) as seconds."""
    total = 0
    for part in str(countdown or "").split(":"):
        total = total * 60 + (int(part) if part.strip().isdigit() else 0)
    return total


def clock_text(kind, seconds) -> str:
    """The time left as a design writes it: ``big`` is the seconds alone, within the last minute; ``small`` minutes and
    seconds, before that; ``time`` always minutes and seconds."""
    left = max(0, int(round(float(seconds))))
    if kind == "big":
        return str(left) if left < 60 else ""
    return "%d:%02d" % (left // 60, left % 60) if kind == "time" or left >= 60 else ""


def fit(value, font, size, room, least=0.5, track=0.0) -> float:
    """The size at which a lettered text is no wider than ``room``."""
    wide = ct.width(value, font, size, track)
    return size if wide <= room else max(size * least, size * room / wide)


def lettering(ops, x, y, value, font, size, color, align="l", line=1.2, room=None, **more) -> float:
    """A text in one of Skippy's own typefaces, from ``x`` (its left edge, right edge or middle). Returns its width.
    Without the picture (another script, no Pillow) a label of the skin takes its place."""
    if room:
        size = fit(value, font, size, room)
    found = ct.word(value, font, size, line, whole=True)
    if found is None:
        wide = min(room or 9999.0, cv.estimate(value, size * 0.8, True) + 8)
        left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
        op = {"t": "text", "rect": (left, y, wide, size * line), "text": value, "size": size * 0.8, "bold": True, "color": color,
              "align": align}
        op.update(more)
        ops.append(op)
        return wide
    wide, margin = float(found["width"]), float(found["margin"])
    if room and wide > room:  # a very long word at its smallest size: narrower letters rather than half a word
        wide = room
    left = x if align == "l" else x - wide if align == "r" else x - wide / 2.0
    op = {"t": "img", "tex": found["path"], "rect": (left - margin, y - found["rise"], wide + 2 * margin, found["height"]), "color": color}
    op.update(more)
    ops.append(op)
    return wide


def clock(ops, rect, kind, countdown, font, size, color, key, **more) -> None:
    """The time left as lettering that changes by itself, in the middle of ``rect``."""
    figures = ct.figures(font, max(6, int(round(size))), 1.2)
    x, y, w, h = rect
    high = float(figures["height"]) if figures else size * 0.9
    op = {"t": "digits", "rect": (x, y + (h - high) / 2.0, w, high), "text": clock_text(kind, seconds_of(countdown)), "color": color,
          "key": key, "clock": kind, "centre": True}
    if figures:
        op["figures"] = figures
    op.update(more)
    ops.append(op)


def button_width(label, size, options, icon=28.0, pad=34.0, time="") -> float:
    wide = cv.estimate(label, size, True) + 6 + 2 * pad + (icon + 12 if options.icons and icon else 0)
    return wide + (cv.estimate(time, size) + 14 if time else 0)


def button(ops, which, x, y, w, h, look, label, picture, options, size=28.0, icon=28.0, pill=False, time="", time_key="countdown"):
    """A button of any height: its icon, its label and a time in the middle of it."""
    ops.append({"t": "button", "which": which, "rect": (x, y, w, h), "pill": pill})
    icon = icon if options.icons and picture else 0.0
    text_w = cv.estimate(label, size, True) + 6
    time_w = cv.estimate(time, size) + 14 if time else 0.0
    at = x + max(8.0, (w - text_w - time_w - (icon + 12 if icon else 0)) / 2.0)
    if icon:
        ops.append({"t": "img", "tex": picture, "rect": (at, y + (h - icon) / 2.0, icon, icon), "ink": which, "key": which + "_icon"})
        at += icon + 12
    ops.append({"t": "text", "rect": (at, y, min(text_w + 10, x + w - at), h), "text": label, "size": size, "bold": True, "ink": which,
                "key": which + "_label"})
    if time:
        ops.append({"t": "text", "rect": (at + text_w + 8, y, time_w + 8, h), "text": time, "size": size, "ink": which, "share": 0.62,
                    "key": time_key})


def ground(ops, look, x, y, w, h):
    """In a look whose button in focus is see-through (Aeon Glass, Fused Glass style, OLED night) a row of buttons on the
    bare picture needs something dark under it."""
    if tuple(look.get("foc") or (0, 0, 0, 255))[3] < 128:
        ops.append({"t": "slot", "slot": "cut", "tex": "cv_bd_panel%d" % (6 if look["r"] > 6 else 0), "color": (0, 0, 0, 215),
                    "rect": (x - 8, y - 8, w + 16, h + 16)})


def close_square(ops, x, y, size, look, pill=False, icon=None):
    """Close as a cross on a square (or round) button."""
    icon = icon or round(size * 0.36)
    ops.append({"t": "button", "which": "close", "rect": (x, y, size, size), "pill": pill})
    ops.append({"t": "img", "tex": "cv_ic_close.png", "rect": (x + (size - icon) / 2.0, y + (size - icon) / 2.0, icon, icon),
                "ink": "close", "key": "close_icon"})


def whole(ops, w, h):
    """The whole design is the button: OK anywhere answers, and nothing of a button is drawn."""
    ops.append({"t": "button", "which": "skip", "rect": (0, 0, w, h), "bare": True})


def capsule(ops, look, w, h):
    """The plate of the Island: a capsule in the round looks, the card of the look in the others."""
    slot = "plate"
    if look["rb"] > 100:
        slot = next(name for name in ("plate_i", "plate_j", "plate_c", "plate_m", "plate_k") if h >= cv.PILL_HEIGHTS[name] or name == "plate_k")
    ops.insert(0, {"t": "slot", "slot": slot, "rect": (0, 0, w, h)})


def land_line(look, texts, options) -> str:
    """"You land at 2:14", or what the dialog says of a scene after the credits."""
    if getattr(texts, "scene", False) and texts.nested_line:
        return cv._caps(texts.nested_line, look)
    if not options.nested or not texts.nested_time:
        return ""
    return cv._caps("%s %s" % (texts.land_word, texts.nested_time), look)


# --- A · Island ----------------------------------------------------------------------------------
def island_full(look, texts, options):
    ops, h, acc = [], 132.0, si.acc_of(look, options)
    if options.progress != "Off":
        cv._ring(ops, look, 24, 24, 84, texts.percent, acc)
    si.text(ops, (24, 24, 84, 84), texts.countdown, 24 if len(texts.countdown) < 5 else 20, look["ink"], bold=True, align="c",
            key="countdown")
    name = cv._caps(texts.kicker, look) if options.kicker else ""
    note = land_line(look, texts, options)
    label = cv._caps(texts.skip, look)
    skip_w = button_width(label, 28, options, pad=36)
    words = max(cv.estimate(name, 34, True), cv.estimate(note, 22)) + 12 if name or note else 0.0
    ends = 24 + skip_w + (24 + 84 if options.close else 0) + 24
    width = min(1760.0, max(836.0 if words else 0.0, 24 + 84 + 24 + words + ends))
    room = width - ends - 132
    y = (h - (40 if name else 0) - (28 if note else 0)) / 2.0
    if name:
        si.text(ops, (132, y, room, 40), name, 34, look["ink"], bold=True, key="title")
        y += 40
    if note:
        si.text(ops, (132, y, room, 28), note, 22, look["ink2"], key="nested")
    x = width - ends + 24
    button(ops, "skip", x, 24, skip_w, 84, look, label, "cv_ic_skip.png", options, pill=True)
    if options.close:
        close_square(ops, x + skip_w + 24, 24, 84, look, pill=True, icon=30)
    capsule(ops, look, width, h)
    return cv.Drawing(width, h, ops=ops)


def island_compact(look, texts, options):
    ops, h, acc = [], 84.0, si.acc_of(look, options)
    if options.progress != "Off":
        cv._ring(ops, look, 12, 12, 60, texts.percent, acc)
    si.text(ops, (12, 12, 60, 60), texts.countdown, 18 if len(texts.countdown) < 5 else 15, look["ink"], bold=True, align="c", key="countdown")
    name = cv._caps(texts.kicker, look) if options.kicker else ""
    label = cv._caps(texts.skip, look)
    skip_w = button_width(label, 25, options, 26, 28)
    width = max(470.0 if name else 0.0, 90 + (cv.estimate(name, 26, True) + 28 if name else 0) + skip_w + 12)
    if name:
        si.text(ops, (90, 0, width - 102 - skip_w, h), name, 26, look["ink"], bold=True, key="title")
    button(ops, "skip", width - 12 - skip_w, 12, skip_w, 60, look, label, "cv_ic_skip.png", options, 25, 26, pill=True)
    capsule(ops, look, width, h)
    return cv.Drawing(width, h, ops=ops)


def small_island(look, options, label, countdown, percent):
    """The Island once it has gone small: a ring, a few words and the time. OK answers it."""
    ops, h, acc = [], 60.0, si.acc_of(look, options)
    x = 24.0
    if options.progress != "Off":  # (the ring of a button: its line is thick enough at this size)
        ops.append({"t": "img", "tex": cv.BUTTON_RING + "50.png", "rect": (12, 12, 36, 36), "color": look["track"]})
        ops.append({"t": "img", "tex": cv.ring_frame(percent, cv.BUTTON_RING), "rect": (12, 12, 36, 36), "color": acc, "key": "ring",
                    "prefix": cv.BUTTON_RING})
        x = 62.0
    label_w = cv.estimate(label, 24, True) + 8
    time_w = cv.estimate(countdown, 22) + 8
    whole(ops, x + label_w + 14 + time_w + 22, h)
    si.text(ops, (x, 0, label_w + 10, h), label, 24, look["ink"], bold=True, key="title")
    si.text(ops, (x + label_w + 14, 0, time_w, h), countdown, 22, look["ink2"], align="r", key="countdown")
    width = x + label_w + 14 + time_w + 22
    capsule(ops, look, width, h)
    return cv.Drawing(width, h, ops=ops)


def island_minimal(look, texts, options):
    return small_island(look, options, cv._caps(texts.skip, look), texts.countdown, texts.percent)


def island_after(look, texts, options):
    """After a skip: what was skipped, and Undo (skip_undo)."""
    ops, h = [], 80.0
    name, label = cv._caps(texts.kicker, look), cv._caps(texts.skip, look)
    skip_w = button_width(label, 23, options, 24, 24)
    width = min(1400.0, max(470.0, 28 + cv.estimate(name, 24, True) + 24 + skip_w + 10))
    si.text(ops, (28, 0, width - 28 - skip_w - 26, h), name, 24, look["ink"], bold=True, key="title")
    button(ops, "skip", width - 10 - skip_w, 10, skip_w, 60, look, label, "cv_ic_back.png", options, 23, 24, pill=True)
    capsule(ops, look, width, h)
    return cv.Drawing(width, h, ops=ops)


# --- B · Film leader -----------------------------------------------------------------------------
# card: the middle of the leader; soft: a printed card darkens less towards its edge than a dark one; hand: what sweeps
TONES = {
    "film": dict(card=rgb("D8D0BF"), soft=True, ink=rgb("1D1A16"), hand=rgb("1D1A16")),
    "dark": dict(card=rgb("2A2E36"), soft=False, ink=rgb("F2EFE8"), hand=rgb("F2EFE8")),
    "hc": dict(card=rgb("000000"), soft=False, ink=WHITE, hand=rgb("FFD500")),
    "oled": dict(card=rgb("080808"), soft=False, ink=looks.white(.5), hand=rgb("8A6F32")),
    "neon": dict(card=rgb("160C36"), soft=False, ink=rgb("19E3FF"), hand=rgb("FF3DF0")),
    "term": dict(card=rgb("00180A"), soft=False, ink=rgb("37FF8B"), hand=rgb("37FF8B")),
    "luxe": dict(card=rgb("1D1810"), soft=False, ink=rgb("E9D5A7"), hand=rgb("C9A45C")),
    "brutal": dict(card=rgb("FFDE21"), soft=True, ink=rgb("000000"), hand=rgb("000000")),
    "paper": dict(card=rgb("FBF8F1"), soft=True, ink=rgb("1F1B16"), hand=rgb("B3261E")),
    "sunset": dict(card=rgb("FF9A5E"), soft=True, ink=rgb("3E0E2C"), hand=rgb("8C1D4F")),
    "ocean": dict(card=rgb("BFEFF5"), soft=True, ink=rgb("0D2A5C"), hand=rgb("2563EB")),
    "pastel": dict(card=rgb("ECE8FF"), soft=True, ink=rgb("2A2550"), hand=rgb("7C6CF2")),
    "vhs": dict(card=rgb("1414A0"), soft=False, ink=WHITE, hand=rgb("3BFF6F")),
    "gloss": dict(card=rgb("4C5566"), soft=False, ink=WHITE, hand=rgb("6DBCFF")),
    "line": dict(card=(24, 26, 30, 225), soft=True, ink=WHITE, hand=WHITE),
}
_TONE_OF = {"mono": "dark", "aeo": "dark", "agl": "dark", "fgs": "dark"}


def tone_of(options) -> dict:
    return TONES.get(options.look) or TONES[_TONE_OF.get(options.look, "film")]


def leader(ops, x, y, w, h, tone, countdown, shape="gate", cross=True, **more):
    """A frame of countdown film: its card, the part the hand has swept, the circles, and the number. ``shape`` is
    ``gate`` (4:3, round corners), ``edge`` (4:3, straight ones) or ``disc``."""
    rect = (x, y, w, h)
    ops.append(dict({"t": "img", "tex": "cv_ld_%s_%s.png" % (shape, "a" if tone["soft"] else "b"), "rect": rect, "color": tone["card"]}, **more))
    kind = "disc" if shape == "disc" else "gate"
    ops.append(dict({"t": "img", "tex": "cv_ld_%s_s00.png" % kind, "rect": rect, "color": tone["hand"], "key": "sweep",
                     "live": {"kind": "frames", "name": "cv_ld_%s_s%%02d.png" % kind, "count": SWEEP_FRAMES, "spin": True}}, **more))
    ops.append(dict({"t": "img", "tex": "cv_ld_%s_%s%s.png" % (kind, "l" if cross else "c", "s" if min(w, h) < 200 else ""), "rect": rect,
                     "color": tone["ink"]}, **more))
    least = min(w, h)
    clock(ops, rect, "big", countdown, "oswald", least * 0.56, tone["ink"], "leader_big", **more)
    if seconds_of(countdown) >= 60:
        clock(ops, rect, "small", countdown, "oswald", least * 0.36, tone["ink"], "leader_small", **more)


def leader_full(look, texts, options):
    ops, width, height = [], 600.0, 506.0
    square = "_h" if look["r"] == 0 else ""
    ops.append({"t": "slot", "slot": "art", "tex": "cv_ld_strip%s.png" % square, "rect": (0, 0, width, height), "color": WHITE, "casts": True})
    leader(ops, 52, 16, 496, 372, tone_of(options), texts.countdown, "edge" if square else "gate")
    y, bh = height - 18 - 82, 82.0
    skip_w = 496.0 - (12 + 82 if options.close else 0)
    button(ops, "skip", 52, y, skip_w, bh, look, cv._caps(texts.skip, look), "cv_ic_skip.png", options, 30, 30)
    if options.close:
        close_square(ops, 52 + skip_w + 12, y, bh, look)
    return cv.Drawing(width, height, ops=ops)


def disc(ops, x, y, size, rim, tone, countdown, cross=True):
    """The leader as a disc with a dark rim round it."""
    ops.append({"t": "img", "tex": "cv_ld_rim.png", "rect": (x - rim, y - rim, size + 2 * rim, size + 2 * rim), "color": BLACK})
    leader(ops, x, y, size, size, tone, countdown, "disc", cross)


def leader_compact(look, texts, options):
    ops, size, rim, ph = [], 148.0, 6.0, 92.0
    label = cv._caps(texts.skip, look)
    skip_w = button_width(label, 27, options, 27, 28)
    width = rim + size - 34 + 50 + skip_w + 10
    top = rim + (size - ph) / 2.0
    left = rim + size / 2.0  # the panel comes out from under the disc
    ops.append({"t": "slot", "slot": "plate", "rect": (left, top, width - left, ph)})
    disc(ops, rim, rim, size, rim, tone_of(options), texts.countdown)
    button(ops, "skip", width - 10 - skip_w, top + 10, skip_w, 72, look, label, "cv_ic_skip.png", options, 27, 27, pill=look["rb"] > 100)
    return cv.Drawing(width, size + 2 * rim, ops=ops)


def leader_small(texts, options, title, note=""):
    """Words on the video and a small leader after them."""
    ops, size, rim = [], 88.0, 4.0
    wide = max(cv.estimate(title, 30, True), cv.estimate(note, 21)) + 12
    height = size + 2 * rim
    if note:
        si.text(ops, (0, height / 2.0 - 36, wide, 40), title, 30, WHITE, bold=True, align="r", key="title", shadow=True)
        si.text(ops, (0, height / 2.0 + 6, wide, 28), note, 21, looks.white(.86), align="r", key="note", shadow=True)
    else:
        si.text(ops, (0, 0, wide, height), title, 30, WHITE, bold=True, align="r", key="skip_label", shadow=True)
    disc(ops, wide + 20 + rim, rim, size, rim, tone_of(options), texts.countdown, cross=False)
    width = wide + 20 + size + 2 * rim
    whole(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


def leader_minimal(look, texts, options):
    return leader_small(texts, options, cv._caps(texts.skip, look))


# --- C · Ticket ----------------------------------------------------------------------------------
_PAPER = dict(paper=rgb("F1E6CD"), ink=rgb("2B1D12"), soft=rgb("7C6A52"), stub=rgb("B3261E"), stub_ink=rgb("FFF6E6"), font="oswald",
              bite=True, line=None, thick=0)


def _paper(paper, ink, soft, stub, stub_ink, **more) -> dict:
    pick = {key: value if isinstance(value, tuple) else rgb(value) for key, value in
            (("paper", paper), ("ink", ink), ("soft", soft), ("stub", stub), ("stub_ink", stub_ink))}
    return dict(_PAPER, **dict(pick, **more))


_AEON = _paper("14171C", "FFFFFF", "A7ADB7", "FFFFFF", "111111", bite=False)
TICKETS = {
    "aeo": _AEON, "agl": _AEON, "fgs": _AEON,
    "hc": _paper("000000", "FFFFFF", "FFFFFF", "FFD500", "000000", font="figtree", line=WHITE, thick=4),
    "neon": _paper("0C0626", "EAFCFF", "8FDCEA", "FF3DF0", "14001A", line=rgb("19E3FF"), thick=2),
    "oled": _paper("080808", looks.white(.62), looks.white(.4), "1A150A", "B79A57", line=looks.white(.28), thick=2),
    "paper": _paper("F4EFE6", "1C1A16", "6A6156", "C8452E", "F4EFE6"),
    "sunset": _paper("FFE9D6", "5A1638", "A35A6F", "E8457A", "FFFFFF"),
    "ocean": _paper("E6F7FF", "0D2A5C", "4F719F", "2563EB", "FFFFFF"),
    "pastel": _paper("ECE8FF", "2A2550", "6F6A99", "7C6CF2", "FFFFFF"),
    "gloss": _paper("2A2F39", "FFFFFF", "AAB3C2", "1B6FE0", "FFFFFF"),
    "brutal": _paper("FFDE21", "000000", "000000", "000000", "FFDE21", font="anton", bite=False, line=rgb("000000"), thick=4),
    "term": _paper("001208", "C8FFDD", "37FF8B", "37FF8B", "001A0A", font="mono", line=rgb("37FF8B"), thick=2),
    "vhs": _paper("0A0A3A", "FFFFFF", "3BFF6F", "3BFF6F", "0A0A3A", font="mono", bite=False),
    "luxe": _paper("14110B", "F5EAD2", "C9A45C", "C9A45C", "14110B", font="serif", line=rgb("C9A45C"), thick=2),
    "mono": _paper("000000", "FFFFFF", "C8C8C8", "FFFFFF", "000000", bite=False, line=WHITE, thick=2),
    "line": _paper((0, 0, 0, 120), "FFFFFF", "D8D8D8", "FFFFFF", "000000", line=WHITE, thick=2),
}
BITE = 18.0  # the half round out of the ticket at both ends of its perforation
LEAN = 7.0  # degrees the stub has leant out when every hole has torn


def ticket_of(options) -> dict:
    found = TICKETS.get(options.look, _PAPER)
    if options.corners == "Hard" and found["bite"]:
        found = dict(found, bite=False)
    return found


def _cut(ops, slot, part, kind, rect, color, **more):
    """One part of a ticket: its paper and, in the looks that have one, a line round it."""
    name = "cv_tk_%s%s" % (part, "" if kind["bite"] else "_h")
    ops.append(dict({"t": "slot", "slot": slot, "tex": name, "rect": rect, "color": color, "casts": part == "body" or not more}, **more))
    if kind["line"]:
        ops.append(dict({"t": "slot", "slot": "cut2" if slot == "cut" else "cut4", "tex": "%s_l%d" % (name, kind["thick"]), "rect": rect,
                         "color": kind["line"]}, **more))


def stub(ops, x, y, w, h, kind, word, picture, countdown, options, moving=True):
    """The stub: the button of the ticket. It leans over its lower left corner as the holes tear, and flies off."""
    flags = {"pivot": (x, y + h), "fly": (38, -46, 16, 100)}
    if moving:
        flags["tilt"] = LEAN
    _cut(ops, "cut3", "stub", kind, (x, y, w, h), kind["stub"], **flags)
    big = h > 200
    size, icon, time_size, gap = (46.0, 38.0, 34.0, 12.0) if big else (32.0, 26.0, 24.0, 8.0)
    middle = x + w / 2.0 + 4
    room = w - 44
    icon = icon if options.icons else 0.0
    size = fit(word, kind["font"], size, room - (icon + 10 if icon else 0))
    wide = ct.width(word, kind["font"], size)
    if not options.time:
        time_size = gap = 0.0  # the word alone (and the bars)
    high = size + gap + time_size + ((gap or 12.0) + 38 if big else 0)
    top = y + (h - high) / 2.0
    left = middle - (wide + (icon + 10 if icon else 0)) / 2.0
    if icon:
        ops.append(dict({"t": "img", "tex": picture, "rect": (left, top + (size - icon) / 2.0, icon, icon), "color": kind["stub_ink"]}, **flags))
        left += icon + 10
    lettering(ops, left, top - size * 0.1, word, kind["font"], size, kind["stub_ink"], **flags)
    top += size + gap
    if options.time:
        clock(ops, (x + 8, top, w - 8, time_size), "time", countdown, kind["font"], time_size, looks.with_alpha(kind["stub_ink"], 0.9), "stub_time",
          **flags)
    if big:
        ops.append(dict({"t": "img", "tex": "cv_tk_bars.png", "rect": (middle - 65, top + time_size + (gap or 12.0), 130, 38),
                         "color": looks.with_alpha(kind["stub_ink"], 0.85)}, **flags))


def holes(ops, x, y, h, kind):
    """The perforation: a row of holes that is gone from the top as the time runs."""
    inset = BITE if kind["bite"] else 0.0
    count = int((h - 2 * inset) / 16)
    for index in range(count):
        ops.append({"t": "rect", "rect": (x - 6, y + inset + 8 + index * 16, 4, 8), "color": looks.with_alpha(kind["soft"], 0.9),
                    "live": {"kind": "until", "at": (index + 1) / float(count)}})


def fields(ops, x, y, kind, rows, gap):
    """Small words with a printed value under each. Returns the width of the row."""
    at = x
    for name, value in rows:
        if not value:
            continue
        wide = max(cv.estimate(name, 18) + 6, ct.width(value, kind["font"], 30))
        si.text(ops, (at, y, wide + 14, 23), name, 18, kind["soft"])
        lettering(ops, at, y + 23, value, kind["font"], 30, kind["ink"])
        at += wide + gap
    return at - x - gap


def fields_width(kind, rows, gap) -> float:
    rows = [row for row in rows if row[1]]
    return sum(max(cv.estimate(name, 18) + 6, ct.width(value, kind["font"], 30)) + gap for name, value in rows) - gap if rows else 0.0


def ticket_body(ops, w, h, kind, source, shape, picture_w):
    """The paper with the picture at its left end."""
    _cut(ops, "cut", "body", kind, (0, 0, w, h), kind["paper"])
    if source:
        inset = float(kind["thick"]) if kind["line"] else 0.0  # the line stays free
        ops.append({"t": "pic", "shape": shape if kind["bite"] else "h", "src": source, "rect": (inset, inset, picture_w - inset, h - 2 * inset)})


def ticket_full(look, texts, options):
    ops, h, stub_w, kind = [], 260.0, 220.0, ticket_of(options)
    start, _dash, end = texts.range.replace(" - ", " – ").partition("–")
    rows = ((texts.from_word, start.strip()), (texts.to_word, end.strip()), (texts.length_word, texts.duration))
    picture_w = 173.0 if texts.poster else 0.0
    x = picture_w + 30
    show = texts.title
    name = (texts.kicker or texts.skip).upper()
    width = max(570.0 - (0 if texts.poster else 143), x + fields_width(kind, rows, 34) + 40)
    width = max(width, min(760.0, x + max(cv.estimate(show, 22), ct.width(name, kind["font"], 82)) + 40))
    ticket_body(ops, width, h, kind, texts.poster, "t1", picture_w)
    room = width - x - 40
    # 27 the show, 92 the name, 8, 59 the fields
    y = (h - (27 if show else 0) - 92 - 8 - 59) / 2.0
    if show:
        si.text(ops, (x, y, room + 20, 27), show, 22, kind["soft"], key="show")
        y += 27
    size = fit(name, kind["font"], 82, room)
    lettering(ops, x, y + (82 - size) * 0.56, name, kind["font"], size, kind["ink"], line=1.12, room=room)
    fields(ops, x, y + 100, kind, rows, 34)
    holes(ops, width, 0, h, kind)
    stub(ops, width, 0, stub_w, h, kind, texts.skip_word, "cv_ic_skip.png", texts.countdown, options)
    whole(ops, width + stub_w, h)
    return cv.Drawing(width + stub_w, h, ops=ops)


def ticket_compact(look, texts, options):
    ops, h, stub_w, kind = [], 128.0, 176.0, ticket_of(options)
    name = (texts.kicker or texts.skip).upper()
    note = land_line({"caps": False}, texts, options)
    width = max(250.0, min(460.0, 30 + max(ct.width(name, kind["font"], 48), cv.estimate(note, 21)) + 36))
    ticket_body(ops, width, h, kind, "", "h", 0.0)
    room = width - 60
    y = (h - 53 - (27 if note else 0)) / 2.0
    lettering(ops, 30, y, name, kind["font"], 48, kind["ink"], line=1.1, room=room)
    if note:
        si.text(ops, (30, y + 53, width - 40, 27), note, 21, kind["soft"], key="nested")
    holes(ops, width, 0, h, kind)
    stub(ops, width, 0, stub_w, h, kind, texts.skip_word, "cv_ic_skip.png", texts.countdown, options)
    whole(ops, width + stub_w, h)
    return cv.Drawing(width + stub_w, h, ops=ops)


def small_ticket(options, word, picture, countdown):
    """The stub alone."""
    ops, w, h = [], 190.0, 96.0
    stub(ops, 0, 0, w, h, ticket_of(options), word, picture, countdown, options, moving=False)
    whole(ops, w, h)
    return cv.Drawing(w, h, ops=ops)


def ticket_minimal(look, texts, options):
    return small_ticket(options, texts.skip_word, "cv_ic_skip.png", texts.countdown)


# --- D · Frame -----------------------------------------------------------------------------------
INSET = 26.5  # the middle of the line, from the edges of the screen
BEND = 33.5  # the radius of its corners
THICK, THIN, LAST = 9, 5, 17  # how wide it is: usually, in the Minimal form, in the last seconds


def line_piece(piece, gone, last) -> tuple:
    """``(rect, thickness, seen)`` of one piece of the line round the picture, when the share ``gone`` of the whole line
    is gone. The pieces follow each other clockwise from the middle of the top; ``a`` and ``b`` are where a piece starts
    and ends, as shares of the whole."""
    thick = LAST if last else piece["thick"]
    half = thick / 2.0
    if piece.get("corner"):
        cx, cy = piece["centre"]
        reach = BEND + half
        right, down = piece["side"]
        rect = (cx if right else cx - reach, cy if down else cy - reach, reach, reach)
        return rect, thick, gone < (piece["a"] + piece["b"]) / 2.0
    part = min(1.0, max(0.0, (gone - piece["a"]) / (piece["b"] - piece["a"])))
    (x0, y0), (x1, y1) = piece["from"], piece["to"]
    x0, y0 = x0 + (x1 - x0) * part, y0 + (y1 - y0) * part
    left, right, top, bottom = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    if y0 == y1:
        top, bottom = y0 - half, y0 + half
    else:
        left, right = x0 - half, x0 + half
    if piece.get("square") and part < 1.0:
        # hard corners: the end of a side covers the corner
        if y1 != y0:
            top, bottom = (top, bottom + half) if y1 > y0 else (top - half, bottom)
        elif x1 != x0 and not piece.get("ends"):
            left, right = (left, right + half) if x1 > x0 else (left - half, right)
    return (round(left, 1), round(top, 1), round(right - left, 1), round(bottom - top, 1)), thick, part < 1.0


def line_pieces(square, thick) -> list:
    w, h, i, r = cv.SCREEN_W, cv.SCREEN_H, INSET, 0.0 if square else BEND
    x0, y0, x1, y1, mid = i, i, w - i, h - i, w / 2.0
    arc = math.pi * r / 2.0
    run = [("side", (mid, y0), (x1 - r, y0)), ("tr", (x1 - r, y0 + r), (True, False)),
           ("side", (x1, y0 + r), (x1, y1 - r)), ("br", (x1 - r, y1 - r), (True, True)),
           ("side", (x1 - r, y1), (x0 + r, y1)), ("bl", (x0 + r, y1 - r), (False, True)),
           ("side", (x0, y1 - r), (x0, y0 + r)), ("tl", (x0 + r, y0 + r), (False, False)),
           ("side", (x0 + r, y0), (mid, y0))]
    lengths = [abs(b[0] - a[0]) + abs(b[1] - a[1]) if name == "side" else arc for name, a, b in run]
    total, at, out = float(sum(lengths)), 0.0, []
    for index, ((name, a, b), length) in enumerate(zip(run, lengths)):
        piece = {"kind": "line", "a": at / total, "b": (at + length) / total, "thick": thick}
        at += length
        if name == "side":
            piece.update({"from": a, "to": b, "square": square, "ends": index == len(run) - 1})
        elif square:
            continue
        else:
            piece.update({"corner": "cv_fr_%%02d_%s.png" % name, "centre": a, "side": b})
        out.append(piece)
    return out


def frame_line(ops, look, texts, options, thick=THICK):
    """The line round the whole picture: its pale track, and what is left of the time in the accent colour."""
    if options.progress == "Off":
        return
    square = look["r"] == 0
    ops.append({"t": "img", "tex": "cv_fr_track%s.png" % ("_h" if square else ""), "rect": (0.0, 0.0, cv.SCREEN_W, cv.SCREEN_H), "abs": True,
                "color": WHITE})
    gone = texts.percent / 100.0
    gone = 1.0 - gone if options.falling else gone
    for index, piece in enumerate(line_pieces(square, thick)):
        rect, wide, seen = line_piece(piece, gone, False)
        ops.append({"t": "img", "tex": piece["corner"] % wide if piece.get("corner") else "sl_white.png", "rect": rect if seen else (0, 0, 1, 1),
                    "abs": True, "color": si.acc_of(look, options), "live": piece, "key": "frame%d" % index, "hidden": not seen})


def frame_full(look, texts, options):
    ops, h, bh = [], 104.0, 76.0
    frame_line(ops, look, texts, options)
    name = cv._caps(texts.kicker or texts.skip, look)
    label = cv._caps(texts.skip, look)
    skip_w = button_width(label, 28, options, pad=32)
    line = "[B]%s[/B]  {cd}" % name
    wide = cv.estimate(name, 30, True) + cv.estimate("  %s" % texts.countdown, 30) + 24
    ends = 12 + skip_w + (12 + bh if options.close else 0) + 14
    width = min(1760.0, max(560.0, 30 + wide + ends))
    si.text(ops, (30, 14, width - 30 - ends, bh), line.format(cd=texts.countdown), 30, look["ink"], key="frame_text", fmt=line)
    x = width - ends + 12
    button(ops, "skip", x, 14, skip_w, bh, look, label, "cv_ic_skip.png", options)
    if options.close:
        close_square(ops, x + skip_w + 12, 14, bh, look)
    ops.insert(0, {"t": "slot", "slot": "plate", "rect": (0, 0, width, h)})
    return cv.Drawing(width, h, ops=ops)


def frame_compact(look, texts, options):
    ops = []
    frame_line(ops, look, texts, options)
    label = cv._caps(texts.skip, look)
    width = button_width(label, 27, options, 27, 30, texts.countdown)
    ground(ops, look, 0, 0, width, 72)
    button(ops, "skip", 0, 0, width, 72, look, label, "cv_ic_skip.png", options, 27, 27, time=texts.countdown)
    return cv.Drawing(width, 72.0, ops=ops)


def frame_words(look, texts, options, words):
    """The line alone, and a few words in the corner of it."""
    ops = []
    frame_line(ops, look, texts, options, THIN)
    width = cv.estimate(words, 28, True) + 12
    si.text(ops, (0, 0, width, 40), words, 28, WHITE, bold=True, align="r", key="title", shadow=True)
    whole(ops, width, 40.0)
    return cv.Drawing(width, 40.0, ops=ops)


def frame_minimal(look, texts, options):
    return frame_words(look, texts, options, cv._caps(texts.skip, look))


BUILDERS = {
    "Island": (island_full, island_compact, island_minimal),
    "Leader": (leader_full, leader_compact, leader_minimal),
    "Ticket": (ticket_full, ticket_compact, ticket_minimal),
    "Frame": (frame_full, frame_compact, frame_minimal),
}
BARE = {"bare": True, "overlay": "None"}
RULES = {
    # at the top of the picture, in the middle, whatever Position says: it is made for that place
    "Island": {"corners": "Soft", "place": "Top", "distance": 36.0, "appear": "Grow"},
    "Leader": BARE, ("Leader", "Compact"): {},
    "Ticket": BARE,
    "Frame": BARE, ("Frame", "Full"): {},
}


def register() -> None:
    for name, (full, compact, minimal) in BUILDERS.items():
        cv._BUILDERS[(name, "Full")] = full
        cv._BUILDERS[(name, "Compact")] = compact
        cv._BUILDERS[(name, "Minimal")] = minimal
    cv._BUILDERS[("Island", "After")] = island_after
    cv.RULES.update(RULES)
    have = tuple(code for code, _name in cv.DESIGNS)
    cv.DESIGNS = cv.DESIGNS + tuple(pair for pair in NAMES if pair[0] not in have)
