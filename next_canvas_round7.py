# -*- coding: utf-8 -*-
"""Seven drawn Up Next designs (the mockups of round 7, 2026-12-22), registered into ``next_canvas``.

The four of ``skip_canvas_round7`` (Island, Film leader, Ticket, Frame) and three for Up Next only: Title card (the next
title, whose letters light up one by one), Departure board (the coming episodes on a station board) and Page corner (the
corner of the picture lifts and the next episode lies under it). Values are pixels of a 1920 x 1080 screen. No Kodi.
"""

from __future__ import annotations

import re

import canvas_extras
import canvas_type as ct
import skip_canvas as cv
import skip_canvas_ideas as si
import skip_canvas_looks as looks
import skip_canvas_round7 as r7

rgb, WHITE = r7.rgb, r7.WHITE

# rows for next_canvas.DESIGNS: stored layout, name in the engine, name shown, letter of the mockup
DESIGNS = (
    ("Island", "NIsland", "Island", "P"),
    ("Leader", "NLeader", "Film leader", "Q"),
    ("Ticket", "NTicket", "Ticket", "R"),
    ("Frame", "NFrame", "Frame", "S"),
    ("TitleCard", "NTitle", "Title card", "T"),
    ("Board", "NBoard", "Departure board", "U"),
    ("Page", "NPage", "Page corner", "V"),
)


# --- parts ---------------------------------------------------------------------------------------
def join(*parts) -> str:
    return " · ".join(str(part) for part in parts if part)


def meta(texts, options, long=False) -> str:
    return join((texts.long_episode if long else texts.episode) if options.kicker else "", texts.mins)


def picture(ops, texts, options, rect, shape) -> bool:
    """The next episode's picture (or what the Picture option says). False when there is none."""
    import next_canvas as nc

    if options.picture == "Off":
        return False
    if options.art_edges in ("Square", "Straight") and shape in ("r", "s", "i"):
        shape = "h"
    before = len(ops)
    nc._picture(ops, texts, cv.dataclasses.replace(options, picture="On") if options.picture == "Both" else options, rect, shape)
    if not any(op.get("src") for op in ops[before:]):
        del ops[before:]
        return False
    return True


def source_of(texts, options) -> str:
    """The one picture a design shows, by the same choices."""
    found = []
    return found[0]["src"] if picture(found, texts, options, (0, 0, 100, 60), "h") else ""


def nc_fmt(ops, rect, template, texts, size, key, color, **more):
    import next_canvas as nc

    return nc._fmt(ops, rect, template, texts, size, {}, key, color=color, **more)


def up_next_line(ops, x, y, w, h, look, texts, size, color, **more):
    import next_canvas as nc

    return nc._fmt(ops, (x, y, w, h), cv._caps(texts.up_in, look) + " {cd}", texts, size, look, "countdown_line", color=color, **more)


def buttons(ops, x, y, h, look, texts, options, size, icon, pad, close="square", label=None, time=False, gap=12.0, pill=False,
            right=None, ground=False) -> float:
    """Play now, then Watch credits and Close where they are switched on. ``close``: ``square`` (a cross), ``word`` or "".
    ``right``: the row ends there instead of starting at ``x``. Returns the width of the row."""
    label = cv._caps(label or texts.play, look)
    clock = texts.countdown if time and options.time else ""
    widths = [("skip", r7.button_width(label, size, options, icon, pad, clock))]
    if options.credits:
        widths.append(("more", cv.estimate(cv._caps(texts.credits, look), size, True) + 6 + 2 * pad))
    if options.close and close:
        widths.append(("close", h if close == "square" else cv.estimate(cv._caps(texts.close, look), size, True) + 6 + 2 * pad))
    total = sum(wide for _name, wide in widths) + gap * (len(widths) - 1)
    at = right - total if right is not None else x
    if ground:
        r7.ground(ops, look, at, y, total, h)
    for name, wide in widths:
        if name == "skip":
            r7.button(ops, "skip", at, y, wide, h, look, label, "cv_ic_play.png", options, size, icon, pill=pill, time=clock,
                      time_key="skip_time")
        elif name == "close" and close == "square":
            r7.close_square(ops, at, y, h, look, pill=pill)
        else:
            r7.button(ops, name, at, y, wide, h, look, cv._caps(texts.credits if name == "more" else texts.close, look), "", options, size,
                      0, pill=pill)
        at += wide + gap
    return total


def buttons_width(h, look, texts, options, size, icon, pad, close="square", label=None, time=False, gap=12.0) -> float:
    return buttons([], 0, 0, h, look, texts, options, size, icon, pad, close, label, time, gap)


def two_lines(value, font, size, room, track=0.0) -> tuple:
    """``(lines, size)``: one line when it can stay large, else two of about the same length."""
    one = r7.fit(value, font, size, room, 0.2, track)
    words = str(value).split()
    if one >= size * 0.62 or len(words) < 2:
        return [value], max(one, size * 0.3)
    best = min(range(1, len(words)), key=lambda i: max(ct.width(" ".join(words[:i]), font, size, track),
                                                       ct.width(" ".join(words[i:]), font, size, track)))
    lines = [" ".join(words[:best]), " ".join(words[best:])]
    two = min(r7.fit(line, font, size * 0.72, room, 0.2, track) for line in lines)
    return (lines, two) if two > one * 1.15 else ([value], max(one, size * 0.3))


def cut_of(look, round_one) -> str:
    """The shape of a picture in the Island: round where the Island is a capsule, else as the look's card."""
    return round_one if look["rb"] > 100 else "r" if look["r"] > 6 else "h"


# --- A · Island ----------------------------------------------------------------------------------
def island_full(look, texts, options):
    ops, h, x = [], 196.0, 60.0
    if picture(ops, texts, options, (20, 20, 277, 156), cut_of(look, "i")):
        x = 20 + 277 + 28
    row = buttons_width(84, look, texts, options, 28, 28, 34, gap=24)
    title = cv._caps(texts.title, look)
    line = meta(texts, options)
    words = max(cv.estimate(title, 44, True), cv.estimate("%s %s" % (texts.up_in, texts.countdown), 21), cv.estimate(line, 22)) + 14
    width = min(1500.0, max(1100.0, x + words + 28 + row + 32))
    room = width - 32 - row - 28 - x
    y = (h - 27 - 54 - (28 if line else 0)) / 2.0
    up_next_line(ops, x, y, room, 27, look, texts, 21, si.acc_of(look, options))
    si.text(ops, (x, y + 27, room, 54), title, 44 if cv.estimate(title, 44, True) < room else 34, look["ink"], bold=True, key="title")
    if line:
        si.text(ops, (x, y + 81, room, 28), line, 22, look["ink2"], key="meta")
    buttons(ops, 0, 56, 84, look, texts, options, 28, 28, 34, gap=24, pill=True, right=width - 32)
    r7.capsule(ops, look, width, h)
    return cv.Drawing(width, h, ops=ops)


def island_compact(look, texts, options):
    ops, h, x = [], 100.0, 34.0
    if picture(ops, texts, options, (14, 14, 128, 72), cut_of(look, "s")):
        x = 14 + 128 + 18
    row = buttons_width(72, look, texts, options, 26, 26, 30, close="", label=texts.play_word, time=True)
    title = cv._caps(texts.title, look)
    code = texts.episode if options.kicker else ""
    width = min(900.0, max(620.0, x + cv.estimate(title, 27, True) + 14 + 18 + row + 14))
    room = width - 14 - row - 18 - x
    y = (h - 32 - (26 if code else 0)) / 2.0
    si.text(ops, (x, y, room, 32), title, 27, look["ink"], bold=True, key="title")
    if code:
        si.text(ops, (x, y + 32, room, 26), code, 20, look["ink2"], key="meta")
    buttons(ops, 0, 14, 72, look, texts, options, 26, 26, 30, close="", label=texts.play_word, time=True, pill=True, right=width - 14)
    r7.capsule(ops, look, width, h)
    return cv.Drawing(width, h, ops=ops)


def next_title(look, texts) -> str:
    title = texts.title if len(texts.title) < 34 else texts.title[:32].rstrip() + "…"
    return cv._caps("%s: %s" % (texts.next_word, title), look)


def island_minimal(look, texts, options):
    return r7.small_island(look, options, next_title(look, texts), texts.countdown, texts.percent)


# --- B · Film leader -----------------------------------------------------------------------------
REEL_FRAMES = tuple((52, y, 400, 300) for y in (-120, 202, 524, 846))
REEL_X = 1920.0 - 72 - 504


def leader_full(look, texts, options):
    """A strip of film through the whole height at the right: the last episode, the leader, the next episode."""
    ops, h = [], 1080.0
    square = look["r"] == 0
    ops.append({"t": "slot", "slot": "art", "tex": "cv_ov_side_r.png", "rect": (480, 0, 1440, h), "color": (0, 0, 0, 165)})
    next_one = source_of(texts, options)
    after = texts.queue[1][3] if len(texts.queue) > 1 else ""
    for source, frame, dim in ((texts.now_thumb or texts.fanart, REEL_FRAMES[0], 0.55), (next_one, REEL_FRAMES[2], 1.0),
                               (after or texts.fanart, REEL_FRAMES[3], 0.6)):
        x, y, wide, high = frame
        if source:
            ops.append({"t": "frame", "src": source, "rect": (REEL_X + x, y, wide, high), "dim": dim, "crop": True})
        else:
            ops.append({"t": "rect", "rect": (REEL_X + x, y, wide, high), "color": (30, 32, 38, 255)})
    x, y, wide, high = REEL_FRAMES[1]
    r7.leader(ops, REEL_X + x, y, wide, high, r7.tone_of(options), texts.countdown, "edge" if square else "gate")
    ops.append({"t": "img", "tex": "cv_ld_reel%s.png" % ("_h" if square else ""), "rect": (REEL_X, 0, 504, h), "color": WHITE})
    # the words at its left, beside the next episode's frame
    right, room = 1920.0 - 624, 1080.0
    title = cv._caps(texts.title, look)
    size = 84.0
    while size > 44 and cv.estimate(title, size, True) > room:
        size -= 4
    line = meta(texts, options, long=True)
    y = 556.0
    heading = cv._caps(texts.up_next, look).replace("{CD}", "{cd}")
    si.text(ops, (right - room, y, room, 34), heading.replace("{cd}", texts.countdown), 26, looks.white(.85), align="r", key="up_next", shadow=True)
    if "{cd}" in heading:
        ops[-1]["fmt"] = heading  # the end of a show: it says what the leader counts
    si.text(ops, (right - room, y + 34, room, 92), title, size, WHITE, bold=True, align="r", key="title", shadow=True)
    y += 126
    if line:
        si.text(ops, (right - room, y, room, 34), line, 26, looks.white(.85), align="r", key="meta", shadow=True)
        y += 34
    stop = getattr(texts.extras, "stop", "") if texts.extras else ""
    buttons(ops, 0, y + 26, 78, look, texts, options, 29, 29, 38, close="word", right=right, ground=True)
    return cv.Drawing(1920.0, h, ops=ops, column=(right - room, room, "r", True), stop="before" if stop else "")


def leader_compact(look, texts, options):
    ops, h, x = [], 138.0, 14.0
    square = look["r"] == 0
    r7.leader(ops, x, 12, 152, 114, r7.tone_of(options), texts.countdown, "edge" if square else "gate")
    x += 152 + 12
    if picture(ops, texts, options, (x, 12, 203, 114), "r" if not square else "h"):
        x += 203 + 12
    title = cv._caps(texts.title, look)
    code = texts.episode if options.kicker else ""
    wide = min(420.0, max(cv.estimate(title, 28, True), cv.estimate(code, 20)) + 14)
    top = (h - 34 - (26 if code else 0)) / 2.0
    si.text(ops, (x + 6, top, wide, 34), title, 28, WHITE, bold=True, key="title")
    if code:
        si.text(ops, (x + 6, top + 34, wide, 26), code, 20, looks.white(.72), key="meta")
    x += 6 + wide + 6 + 12
    x += buttons(ops, x, 32, 74, look, texts, options, 26, 26, 28, close="", label=texts.play_word) + 14
    ops.insert(0, {"t": "slot", "slot": "cut", "tex": "cv_bd_panel%d" % (0 if square else 6), "rect": (0, 0, x, h), "color": r7.BLACK,
                   "casts": True})
    return cv.Drawing(x, h, ops=ops)


def leader_minimal(look, texts, options):
    return r7.leader_small(texts, options, cv._caps(texts.title, look), cv._caps(texts.ok_plays, look))


# --- C · Ticket ----------------------------------------------------------------------------------
def ticket_full(look, texts, options):
    ops, h, stub_w, kind = [], 280.0, 220.0, r7.ticket_of(options)
    source = source_of(texts, options)
    picture_w = 440.0 if source else 0.0
    x = picture_w + 34
    rows = ((texts.season_word, texts.season_number), (texts.episode_word, texts.episode_number), (texts.starts_word, texts.starts_at),
            (texts.length_word, texts.mins))
    fields_w = r7.fields_width(kind, rows, 36)
    title = texts.title.upper()
    width = max(960.0 if source else 560.0, x + fields_w + 40)
    width = min(1240.0, max(width, x + ct.width(title, kind["font"], 92) + 40))
    r7.ticket_body(ops, width, h, kind, source, "t2", picture_w)
    room = width - x - 40
    lines, size = two_lines(title, kind["font"], 92, room)
    show = texts.show if options.kicker else ""
    high = size * 1.12 * len(lines)
    y = (h - (27 if show else 0) - high - 8 - 59) / 2.0
    if show:
        si.text(ops, (x, y, room + 20, 27), show, 22, kind["soft"], key="show")
        y += 27
    for line in lines:
        r7.lettering(ops, x, y, line, kind["font"], size, kind["ink"], line=1.12, room=room)
        y += size * 1.12
    r7.fields(ops, x, y + 8, kind, rows, 36)
    r7.holes(ops, width, 0, h, kind)
    r7.stub(ops, width, 0, stub_w, h, kind, texts.play_word, "cv_ic_play.png", texts.countdown, options)
    r7.whole(ops, width + stub_w, h)
    return cv.Drawing(width + stub_w, h, ops=ops, stop=("under", 24.0))


def ticket_compact(look, texts, options):
    ops, h, stub_w, kind = [], 128.0, 176.0, r7.ticket_of(options)
    source = source_of(texts, options)
    picture_w = 190.0 if source else 0.0
    x = picture_w + 24
    title, line = texts.title.upper(), texts.long_episode if options.kicker else ""
    width = min(760.0, max(440.0 if source else 280.0, x + max(ct.width(title, kind["font"], 46), cv.estimate(line, 21)) + 34))
    r7.ticket_body(ops, width, h, kind, source, "t3", picture_w)
    y = (h - 51 - (27 if line else 0)) / 2.0
    r7.lettering(ops, x, y, title, kind["font"], 46, kind["ink"], line=1.1, room=width - x - 30)
    if line:
        si.text(ops, (x, y + 51, width - x - 14, 27), line, 21, kind["soft"], key="meta")
    r7.holes(ops, width, 0, h, kind)
    r7.stub(ops, width, 0, stub_w, h, kind, texts.play_word, "cv_ic_play.png", texts.countdown, options)
    r7.whole(ops, width + stub_w, h)
    return cv.Drawing(width + stub_w, h, ops=ops)


def ticket_minimal(look, texts, options):
    return r7.small_ticket(options, texts.play_word, "cv_ic_play.png", texts.countdown)


# --- D · Frame -----------------------------------------------------------------------------------
def frame_full(look, texts, options):
    ops, h, x = [], 164.0, 34.0
    r7.frame_line(ops, look, texts, options)
    if picture(ops, texts, options, (14, 14, 242, 136), "r" if look["r"] else "h"):
        x = 14 + 242 + 22
    row = buttons_width(76, look, texts, options, 28, 28, 32)
    title, line = cv._caps(texts.title, look), meta(texts, options)
    words = max(cv.estimate(title, 40, True), cv.estimate("%s %s" % (texts.up_in, texts.countdown), 22), cv.estimate(line, 21)) + 14
    width = min(1300.0, max(860.0, x + words + 12 + row + 14))
    room = width - 14 - row - 12 - x
    y = (h - 28 - 46 - (27 if line else 0)) / 2.0
    up_next_line(ops, x, y, room, 28, look, texts, 22, si.acc_of(look, options))
    si.text(ops, (x, y + 28, room, 46), title, 40 if cv.estimate(title, 40, True) < room else 30, look["ink"], bold=True, key="title")
    if line:
        si.text(ops, (x, y + 74, room, 27), line, 21, look["ink2"], key="meta")
    buttons(ops, 0, 44, 76, look, texts, options, 28, 28, 32, right=width - 14)
    ops.insert(0, {"t": "slot", "slot": "plate", "rect": (0, 0, width, h)})
    return cv.Drawing(width, h, ops=ops)


def frame_compact(look, texts, options):
    ops, h = [], 72.0
    r7.frame_line(ops, look, texts, options)
    title, code = cv._caps(texts.title, look), texts.episode if options.kicker else ""
    wide = min(1300.0, max(cv.estimate(title, 32, True), cv.estimate(code, 21)) + 14)
    y = (h - 36 - (27 if code else 0)) / 2.0
    si.text(ops, (0, y, wide, 36), title, 32, WHITE, bold=True, align="r", key="title", shadow=True)
    if code:
        si.text(ops, (0, y + 36, wide, 27), code, 21, looks.white(.9), align="r", key="meta", shadow=True)
    row = buttons(ops, wide + 22, 0, h, look, texts, options, 27, 27, 30, close="", label=texts.play_word, time=True, ground=True)
    return cv.Drawing(wide + 22 + row, h, ops=ops)


def frame_minimal(look, texts, options):
    return r7.frame_words(look, texts, options, next_title(look, texts))


# --- E · Title card ------------------------------------------------------------------------------
# font, colour of a lit letter, capitals, space after a letter (large form; small forms)
_OSWALD = dict(font="oswald", ink=WHITE, upper=True, track=(0.16, 0.12), size=1.0)
TITLES = {
    "aeo": dict(font="figtree", ink=WHITE, upper=False, track=(0.0, -0.02), size=0.94),
    "agl": dict(font="figtree", ink=WHITE, upper=False, track=(0.0, -0.02), size=0.94),
    "mono": dict(font="figtree", ink=WHITE, upper=True, track=(0.04, 0.02), size=0.84),
    "hc": dict(font="figtree", ink=rgb("FFD500"), upper=False, track=(0.0, 0.0), size=0.94),
    "luxe": dict(font="serif", ink=rgb("F3DFAE"), upper=False, track=(0.02, 0.02), size=0.98),
    "brutal": dict(font="anton", ink=rgb("FFE600"), upper=True, track=(0.04, 0.02), size=1.0),
    "term": dict(font="mono", ink=rgb("6DFF8F"), upper=True, track=(0.02, 0.0), size=0.86),
    "vhs": dict(font="mono", ink=rgb("3BFF6F"), upper=True, track=(0.02, 0.0), size=0.86),
    "neon": dict(_OSWALD, ink=rgb("19E3FF")),
    "sunset": dict(_OSWALD, ink=rgb("FFB347")),
    "ocean": dict(_OSWALD, ink=rgb("7DEBFF")),
    "pastel": dict(font="figtree", ink=rgb("E3DCFF"), upper=False, track=(0.0, 0.0), size=0.94),
    "paper": dict(font="serif", ink=rgb("F4EFE6"), upper=False, track=(0.01, 0.0), size=0.98),
    "oled": dict(_OSWALD, ink=looks.white(.66)),
    "gloss": dict(_OSWALD, ink=rgb("CFE6FF")),
}
UNLIT = (0.26, 0.34)  # how much of a letter is seen before it is lit (large form; small forms)


def title_lines(shown, style, sizes, room, track, most) -> tuple:
    """``(lines, size, track)``: a short title at the first of ``sizes``, a long one smaller, on two lines when it would
    get too small on one."""
    short, long = sizes[0] * style["size"], sizes[1] * style["size"]
    size = short if ct.width(shown, style["font"], short, track) <= room else long
    if size == long:
        track = min(track, 0.08 if most > 1 else 0.03)
    if ct.width(shown, style["font"], size, track) <= room:
        return [shown], size, track
    one = r7.fit(shown, style["font"], size, room, 0.1, track)
    words = shown.split()
    if most > 1 and len(words) > 1 and one < size * 0.8:
        half = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        lines = [" ".join(words[:half]), " ".join(words[half:])]
        two = min(r7.fit(line, style["font"], size, room, 0.1, track) for line in lines)
        if two > one * 1.1:
            return lines, two, track
    return [shown], one, track


def lit_title(ops, lines, style, size, track, line, y, low, align, x, room) -> bool:
    """The title, letter by letter: each is lit while its part of the time runs. ``align``: ``c`` round ``x`` or ``r``
    up to it. False when it had to be a plain label."""
    found = [ct.letters(value, style["font"], size, track, line) for value in lines]
    count = sum(1 for value in lines for ch in value if not ch.isspace())
    if any(one is None for one in found) or not count:
        # a label of the skin: its letters are lit by their colour in the text
        value = " ".join(lines)
        size = min(size, 96.0 if align == "c" else 72.0)
        while size > 26 and cv.estimate(value, size, True) > room:
            size -= 2
        left = x - room / 2.0 if align == "c" else x - room
        ops.append({"t": "text", "rect": (left, y, room, size * line), "text": value, "size": size, "bold": True, "color": style["ink"],
                    "align": align, "shadow": True, "live": {"kind": "words", "text": value, "low": low, "ink": style["ink"]}, "key": "lit"})
        return False
    index = 0
    for value, one in zip(lines, found):
        left = x - one["width"] / 2.0 if align == "c" else x - one["width"]
        for ch, (path, at, wide) in zip(value, one["letters"]):
            if not path:
                continue
            ops.append({"t": "img", "tex": path, "rect": (left + at - one["margin"], y, int(round(wide)) + 1 + 2 * one["margin"], one["height"]),
                        "color": style["ink"], "live": {"kind": "lit", "index": index, "count": count, "low": low}, "key": "letter%d" % index})
            index += 1
        y += one["height"]
    ops[-1]["reads"] = " ".join(lines)  # what the painted letters say together
    return True


def title_full(look, texts, options):
    ops, w, h = [], 1920.0, 1080.0
    style = TITLES.get(options.look, _OSWALD)
    source = texts.fanart or texts.thumb if options.picture == "Fanart" else source_of(texts, options)
    if source:
        ops.append({"t": "pic", "shape": "back", "src": source, "rect": (0, 0, w, h), "own_shade": True})
    ops.append({"t": "slot", "slot": "back_shade", "tex": "sl_white.png", "rect": (0, 0, w, h), "color": (4, 5, 7, 170 if source else 222)})
    shown = texts.title.upper() if style["upper"] else texts.title
    lines, size, track = title_lines(shown, style, (330.0, 170.0), 1500.0, style["track"][0], 2)
    brow = texts.long_episode if options.kicker else ""
    block = size * 1.24 * len(lines)
    row_w = buttons_width(78, look, texts, options, 29, 29, 38, close="word", time=True, gap=14)
    y = (h - (36 + 6 if brow else 0) - block - 34 - 78) / 2.0
    if brow:
        si.text(ops, (0, y, w, 36), brow, 30, looks.white(.86), align="c", key="meta")
        y += 42
    lit_title(ops, lines, style, size, track, 1.24, y, UNLIT[0], "c", w / 2.0, 1500.0)
    y += block + 34
    more = getattr(texts.extras, "stop", "") if texts.extras else ""
    left = (w - row_w - (40 + cv.estimate(more, 24, True) + look["gap"] if more else 0)) / 2.0
    buttons(ops, left, y, 78, look, texts, options, 29, 29, 38, close="word", time=True, gap=14)
    return cv.Drawing(w, h, ops=ops, column=(w / 2.0 - 420, 840.0, "c"))


def title_small(look, texts, options, compact):
    ops = []
    style = TITLES.get(options.look, _OSWALD)
    shown = texts.title.upper() if style["upper"] else texts.title
    sizes, room = ((150.0, 118.0), 1300.0) if compact else ((76.0, 64.0), 900.0)
    lines, size, track = title_lines(shown, style, sizes, room, style["track"][1], 1)
    wide = min(room, ct.width(shown, style["font"], size, track) - track * size) + 8
    note = "%s {cd} · %s" % (texts.next_in, texts.ok_plays) if compact else ""
    note_w = cv.estimate(note.replace("{cd}", texts.countdown), 26) + 14 if note else 0.0
    width = max(wide, note_w)
    lit_title(ops, lines, style, size, track, 1.1, 0.0, UNLIT[1], "r", width, room)
    height = size * 1.1 * len(lines)
    if note:
        ops.append({"t": "text", "rect": (0, height, width, 34), "text": note.format(cd=texts.countdown), "fmt": note, "size": 26,
                    "color": looks.white(.95), "align": "r", "shadow": True, "key": "countdown_line", "at_end": texts.starting_now})
        height += 34
    r7.whole(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


def title_compact(look, texts, options):
    return title_small(look, texts, options, True)


def title_minimal(look, texts, options):
    return title_small(look, texts, options, False)


# --- F · Departure board -------------------------------------------------------------------------
def _board(panel, top, foot, ink, hot, soft, r=6, hinge=(0, 0, 0, 190), head=None) -> dict:
    """``head``: the colour of what stands on the panel itself (the show, the frame), when a letter's would not show there."""
    pick = [value if isinstance(value, tuple) else rgb(value) for value in (panel, top, foot, ink, hot, soft)]
    return dict(zip(("panel", "top", "foot", "ink", "hot", "soft"), pick), r=r, hinge=hinge, head=rgb(head) if head else pick[3], frame=rgb(head) if head else pick[4])


_CLASSIC = _board("0C0D0F", "2B2D31", "1D1F22", "F4F1E8", "FFD04A", "9AA0A8")
_BOARD_AEON = _board((10, 11, 13, 240), "22262D", "171A1F", "FFFFFF", "FFFFFF", "A3A9B2", 0)
_BOARD_PAPER = _board("D9D4C7", "FFFDF6", "F1ECE0", "201C17", "B3261E", "5F574B", hinge=(60, 50, 35, 72))
BOARDS = {
    "classic": _CLASSIC, "aeo": _BOARD_AEON, "agl": _BOARD_AEON, "fgs": _BOARD_AEON, "paper": _BOARD_PAPER,
    "pastel": _board("CFC8F2", "FFFFFF", "F1EEFF", "2A2550", "7C6CF2", "5B5490", hinge=(42, 37, 80, 60)),
    "term": _board("050805", "0A120B", "0A120B", "4FD86E", "B9FF5A", "4C8F5A", 2),
    "vhs": _board("00002C", "0B0B58", "07073F", "FFFFFF", "3BFF6F", "9FB0FF", 0),
    "oled": _board("000000", "0C0C0C", "070707", looks.white(.5), "B79A57", looks.white(.36)),
    "neon": _board("07031A", "1C1140", "130A2E", "EAFCFF", "FF3DF0", "8FDCEA", 2),
    "hc": _board("000000", "242424", "161616", "FFFFFF", "FFD500", "FFFFFF"),
    "brutal": _board("FFDE21", "141414", "000000", "FFFFFF", "FFDE21", "000000", 0, head="000000"),
    "luxe": _board("0B0A08", "231E15", "18140D", "F5EAD2", "C9A45C", "A08A5C", 2),
    "mono": _board("000000", "1C1C1C", "121212", "FFFFFF", "FFFFFF", "BDBDBD", 0),
    "line": _board((0, 0, 0, 120), (255, 255, 255, 26), (255, 255, 255, 12), "FFFFFF", "FFFFFF", "D8D8D8"),
    "sunset": _board("4A1440", "7E2A5E", "641F4E", "FFF3E6", "FFB347", "F3B7C8"),
    "ocean": _board("08244A", "134A7E", "0E3A66", "F0FBFF", "7DEBFF", "9CC8E8"),
    "gloss": _board("1A1E26", "3A414F", "272D38", "FFFFFF", "6DBCFF", "AAB3C2"),
}
FLAP = (42, 62, 4)  # width, height, space between
BOARD_ROWS = 4


def board_of(options) -> dict:
    found = BOARDS.get(options.look, _CLASSIC)
    return dict(found, r=0) if options.corners == "Hard" else found


def across(count) -> float:
    return count * (FLAP[0] + FLAP[2]) - FLAP[2]


def flap_text(value, count, right=False) -> str:
    """A text on so many flaps: capitals, cut at the end of a word where that leaves enough of it."""
    value = str(value or "").upper().strip()
    if len(value) > count:
        cut = value[:count + 1].rsplit(" ", 1)[0].strip()
        value = cut if len(cut) >= count * 0.55 else value[:count]
    return value.rjust(count) if right else value.ljust(count)


def short_code(code) -> str:
    """``S1 E3`` as the board has it: 1x03 (four flaps)."""
    numbers = re.findall(r"\d+", str(code or ""))
    if len(numbers) < 2:
        return ""
    text = "%sx%02d" % (numbers[0], int(numbers[1]))
    return text if len(text) <= 4 else ("E%s" % numbers[1])[:4]


def board_time(countdown) -> str:
    """The time left on four flaps."""
    return countdown if len(countdown) <= 4 else "%dm" % max(1, round(r7.seconds_of(countdown) / 60.0))


def flap_row(ops, x, y, value, count, kind, color, key="", right=False, chosen=None):
    """A word on flaps. The plates are drawn by :func:`plates`; without its lettering a label stands there."""
    shown = flap_text(value, count, right)
    found = ct.flaps(shown, count, *FLAP[:2], space=FLAP[2])
    if found:
        ops.append({"t": "img", "tex": found["path"], "rect": (x, y, across(count), FLAP[1]), "color": color, "key": key, "row": chosen})
    else:
        ops.append({"t": "text", "rect": (x + 6, y, across(count) - 8, FLAP[1]), "text": str(value or "").upper(), "size": 34, "bold": True,
                    "color": color, "key": key, "align": "r" if right else "l", "row": chosen})


def plates(ops, x, y, kind, groups, rows=1, step=0.0):
    """The empty flaps of so many rows, as one picture. ``groups``: ``(left, count)`` of each word."""
    width, height = max(left + across(count) for left, count in groups), (rows - 1) * step + FLAP[1]
    path = ct.flap_plates(int(width), int(height), tuple((int(left), count) for left, count in groups), rows, step, FLAP, kind["r"],
                          kind["top"], kind["foot"], kind["hinge"])
    if path:
        ops.append({"t": "img", "tex": path, "rect": (x, y, int(width), int(height)), "color": WHITE})


def countdown_flaps(ops, x, y, texts, kind, color, chosen=None):
    """The time left, one picture per flap: only the flaps that change fall."""
    shown = flap_text(board_time(texts.countdown), 4, right=True)
    if ct.flap(shown[-1]) is None:
        ops.append({"t": "text", "rect": (x, y, across(4), FLAP[1]), "text": texts.countdown, "size": 34, "bold": True, "color": color,
                    "align": "r", "key": "countdown", "row": chosen})
        return
    for index, ch in enumerate(shown):
        found = ct.flap(ch)
        ops.append({"t": "img", "tex": found["path"], "rect": (x + index * (FLAP[0] + FLAP[2]), y, FLAP[0], FLAP[1]), "color": color,
                    "key": "flap%d" % index, "flap": index, "ch": ch, "row": chosen, "at_end": texts.now_word})


def panel(ops, w, h, kind):
    ops.insert(0, {"t": "slot", "slot": "cut", "tex": "cv_bd_panel%d" % kind["r"], "rect": (0, 0, w, h), "color": kind["panel"], "casts": True})


def board_full(look, texts, options):
    kind, w, x, y = board_of(options), 1410.0, 26.0 + 4 + 16, 22.0
    ops, rows = [], list(texts.queue)[:BOARD_ROWS]
    si.text(ops, (x, y, 960, 40), cv._caps(texts.show or texts.up_next, look), 32, kind["head"], bold=True, key="show")
    si.text(ops, (w - x - 340, y, 340, 40), "%s %s" % (texts.now_word, texts.now_time), 26, kind["soft"], align="r", key="now_time")
    y += 40 + 12
    lefts = ((0, 5), (254, 4), (462, 14), (1130, 4))  # where each word starts, and its flaps
    for (left, _count), name in zip(lefts, (texts.starts_word, texts.episode_word, texts.title_word)):
        si.text(ops, (x + left, y, 240, 27), name, 21, kind["soft"])
    y += 27 + 4
    step = FLAP[1] + 18.0
    plates(ops, x, y + 9, kind, lefts, len(rows), step)
    for index, (code, title, _mins, _picture) in enumerate(rows):
        top, color = y + index * step + 9, kind["hot"] if index == 0 else kind["ink"]
        start = texts.board_times[index] if index < len(texts.board_times) else ""
        for part, (left, count), value in zip(("time", "code", "name"), lefts, (start, short_code(code), title)):
            flap_row(ops, x + left, top, value, count, kind, color, "row%d_%s" % (index, part), chosen=index)
        if index == 0:
            countdown_flaps(ops, x + lefts[3][0], top, texts, kind, color, 0)
        else:
            before = len(ops)
            flap_row(ops, x + lefts[3][0], top, texts.play_word, 4, kind, color, "row%d_play" % index, right=True, chosen=index)
            ops[before].update(hidden=True, only=index)
        rect = (x - 20, y + index * step, w - 2 * (x - 20), step)
        if index == 0:
            ops.append({"t": "button", "which": "skip", "rect": rect, "bare": True})
        else:
            ops.append({"t": "hot", "name": "q%d" % (index + 1), "rect": rect})
    ops.append({"t": "slot", "slot": "cut3", "tex": "cv_bd_frame%d" % kind["r"], "rect": (x - 20, y, w - 2 * (x - 20), step), "color": kind["frame"],
                "pick": step})
    h = y + step * len(rows) + 24
    panel(ops, w, h, kind)
    return cv.Drawing(w, h, ops=ops, colours=(kind["hot"], kind["ink"]), stop=("under", 12.0))


def board_compact(look, texts, options):
    ops, kind, count = [], board_of(options), 8
    shown = texts.title if len(texts.title) <= 14 else flap_text(texts.title, 14).strip()
    count = max(8, min(14, len(shown)))
    w, h = 16 + across(count) + 20 + across(4) + 16, 16 + FLAP[1] + 16.0
    plates(ops, 16, 16, kind, ((0, count), (across(count) + 20, 4)))
    flap_row(ops, 16, 16, texts.title, count, kind, kind["ink"], "title")
    countdown_flaps(ops, 16 + across(count) + 20, 16, texts, kind, kind["hot"])
    r7.whole(ops, w, h)
    panel(ops, w, h, kind)
    return cv.Drawing(w, h, ops=ops)


def board_minimal(look, texts, options):
    ops, kind = [], board_of(options)
    w, h = 12 + across(4) + 12, 12 + FLAP[1] + 12.0
    plates(ops, 12, 12, kind, ((0, 4),))
    countdown_flaps(ops, 12, 12, texts, kind, kind["hot"])
    r7.whole(ops, w, h)
    panel(ops, w, h, kind)
    return cv.Drawing(w, h, ops=ops)


# --- G · Page corner -----------------------------------------------------------------------------
PAGE_MARGIN = 0.12  # the shade at the left and over the fold, as a share of the fold
# the picture under it is this much wider and higher than the open corner: its middle, at the height of a face, is seen
PAGE_REACH = (1.35, 1.6)
GOLD = rgb("E8B04B")


def _page(light, ink, soft, accent=GOLD, shine="b", curl=True) -> dict:
    pick = [value if isinstance(value, tuple) else rgb(value) for value in (light, ink, soft, accent)]
    return dict(zip(("light", "ink", "soft", "accent"), pick), shine=shine, curl=curl)


# ``shine``: how the paper darkens towards the fold: ``a`` as a light one does, ``b`` as a dark one
_DARK_PAGE = _page("3A3F49", "FFFFFF", "B9C0CB")
PAGES = {
    "dark": _DARK_PAGE,
    "fgf": _page((96, 105, 123, 240), "FFFFFF", (255, 255, 255, 217), rgb("FFE3A8"), "a"),
    "fgc": _page((112, 121, 140, 196), "FFFFFF", (255, 255, 255, 230), rgb("FFE9BD"), "a"),
    "paper": _page("FBF8F1", "1F1B16", "6A6156", rgb("B3261E"), "a"),
    "fgs": _page("20242B", "FFFFFF", "A7ADB7", WHITE, curl=False), "aeo": _page("20242B", "FFFFFF", "A7ADB7", WHITE, curl=False),
    "agl": _page((74, 82, 98, 226), "FFFFFF", "D5DAE3", WHITE, "a", False),
    "oled": _page("0E0E0E", looks.white(.62), looks.white(.4), rgb("B79A57")),
    "hc": _page("000000", "FFFFFF", "FFFFFF", rgb("FFD500")),
    "neon": _page("241250", "EAFCFF", "8FDCEA", rgb("FF3DF0")),
    "term": _page("06240F", "C8FFDD", "37FF8B", rgb("B9FF5A"), curl=False),
    "vhs": _page("1414A0", "FFFFFF", "3BFF6F", rgb("3BFF6F"), curl=False),
    "luxe": _page("2A2317", "F5EAD2", "C9A45C", rgb("E9D5A7")),
    "brutal": _page("FFDE21", "000000", "000000", rgb("000000"), "a", False),
    "pastel": _page("F2EFFF", "2A2550", "6F6A99", rgb("7C6CF2"), "a"),
    "sunset": _page("FF8A5B", "3E0E2C", "6B2347", rgb("3E0E2C"), "a"),
    "ocean": _page("BFEFF5", "0D2A5C", "2E5A8F", rgb("1D4ED8"), "a"),
    "gloss": _page("4C5566", "FFFFFF", "C3CBD8", rgb("6DBCFF")),
    "mono": _page("2C2C2C", "FFFFFF", "C8C8C8", WHITE, curl=False),
    "line": _page((40, 44, 52, 190), "FFFFFF", "D8D8D8", WHITE),
}


def page_of(options) -> dict:
    found = PAGES.get(options.look, _DARK_PAGE)
    return dict(found, curl=False) if options.corners == "Hard" else found


def page(s, options, texts, grows) -> tuple:
    """The open corner of the picture, ``s`` along both edges, without its words. ``(ops, page, left and top of it)``."""
    paper, m, ops = page_of(options), s * PAGE_MARGIN, []
    # (``inside``: how large it may grow on the small screen of a preview, which cannot cut it off)
    corner = {"pivot": (m + s, m + s), "grow": grows, "fly": (0, 0, 0, 420), "inside": int(100 * cv.SCREEN_H / ((m + s) * looks.SCALE))}
    source = source_of(texts, options)
    rect = (m, m, s * PAGE_REACH[0], s * PAGE_REACH[1])
    if source:
        ops.append(dict({"t": "pic", "shape": "fold", "src": source, "rect": rect}, **corner))
    else:  # no picture: the colour of the look
        r, g, b, _a = paper["accent"]
        ops.append(dict({"t": "slot", "slot": "art", "tex": "cv_mask_f.png", "rect": rect, "color": (r * 4 // 10, g * 4 // 10, b * 4 // 10, 255)},
                        **corner))
    ops.append(dict({"t": "slot", "slot": "art2", "tex": "cv_pg_%s%s.png" % (paper["shine"], "" if paper["curl"] else "_h"),
                     "rect": (0, 0, m + s, m + s), "color": paper["light"]}, **corner))
    return ops, paper, m


def page_full(look, texts, options):
    s = 700.0 + min(190.0, canvas_extras.room_of(texts.extras))  # more to say: more of the page is open
    ops, paper, m = page(s, options, texts, 7)
    x, y = m + 48, m + 44
    up_next_line(ops, x, y, 460, 31, look, texts, 25, paper["accent"], quick=True)
    y += 31
    title = cv._caps(texts.title, look)
    room = s - 48 - (y - m) - 82 - 30  # what the fold leaves at the foot of the line
    size, lines = 82.0, [title]
    if cv.estimate(title, size, True) > room:
        words = title.split()
        size = max(30.0, size * room / cv.estimate(title, size, True))
        if size < 58 and len(words) > 1:
            half = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            lines = [" ".join(words[:half]), " ".join(words[half:])]
            size = min(58.0, 58.0 * (room - 20) / max(cv.estimate(line, 58, True) for line in lines))
    for index, line in enumerate(lines):
        si.text(ops, (x, y, room + 60, size * 1.12), line, size, paper["ink"], bold=True, key="title%s" % (index or ""), quick=True)
        y += size * 1.12
    line = texts.long_episode if options.kicker else ""
    if line:
        si.text(ops, (x, y, 420, 30), line, 24, paper["soft"], key="meta", quick=True)
        y += 30
    y += 26
    play_w = r7.button_width(cv._caps(texts.play, look), 27, options, 27, 32)
    r7.button(ops, "skip", x, y, play_w, 74, look, cv._caps(texts.play, look), "cv_ic_play.png", options, 27, 27)
    inks = {"ink": paper["ink"], "ink2": paper["soft"], "ink3": paper["soft"], "acc": paper["accent"]}
    return cv.Drawing(m + s, m + s, ops=ops, stop=(x, y + 74 + 12, 60.0), within=(x, y - 14, 430.0, inks))


def page_compact(look, texts, options):
    title = cv._caps(texts.title, look)
    more = bool(texts.extras and (texts.extras.suffix or texts.extras.small_stars))
    s = 296.0 if cv.estimate(title, 40, True) < 190 and not more else 380.0  # a long title, and the extras, need more of the page
    ops, paper, m = page(s, options, texts, 9)
    x, y = m + 28, m + 24
    size, room = 40.0, s - 28 - 24 - 44 - 14
    while size > 22 and cv.estimate(title, size, True) > room:
        size -= 1
    si.text(ops, (x, y, room + 24, 44), title, size, paper["ink"], bold=True, key="title", quick=True)
    template = "%s {cd}" % texts.in_word
    ops.append({"t": "text", "rect": (x, y + 44, 150, 28), "text": template.format(cd=texts.countdown), "fmt": template, "size": 23,
                "color": paper["soft"], "key": "countdown_line", "quick": True})
    r7.whole(ops, m + s, m + s)
    return cv.Drawing(m + s, m + s, ops=ops, within=(x, y + 84, 236.0, {"ink": paper["ink"]}))


def page_minimal(look, texts, options):
    s = 170.0
    ops, paper, m = page(s, options, texts, 12)
    si.text(ops, (m + 18, m + 16, 90, 34), texts.countdown, 27, paper["ink"], bold=True, key="countdown", quick=True)
    r7.whole(ops, m + s, m + s)
    return cv.Drawing(m + s, m + s, ops=ops, within=(m + 18, m + 50, 0.0, {}))  # (no room for more)


BUILDERS = {
    "NIsland": (island_full, island_compact, island_minimal),
    "NLeader": (leader_full, leader_compact, leader_minimal),
    "NTicket": (ticket_full, ticket_compact, ticket_minimal),
    "NFrame": (frame_full, frame_compact, frame_minimal),
    "NTitle": (title_full, title_compact, title_minimal),
    "NBoard": (board_full, board_compact, board_minimal),
    "NPage": (page_full, page_compact, page_minimal),
}
WHOLE_SCREEN = {"bare": True, "flush": True, "shadow": False, "overlay": "None", "place": "BottomLeft", "zoom": 100, "fixed": True}
_BARE = r7.BARE
_PAGE = {"bare": True, "plated": True, "overlay": "None", "flush": True, "shadow": False, "place": "BottomRight", "appear": "Lift", "fixed": True}
RULES = {
    "NIsland": r7.RULES["Island"],
    "NLeader": _BARE, ("NLeader", "Full"): WHOLE_SCREEN,
    "NTicket": _BARE,
    "NFrame": _BARE, ("NFrame", "Full"): {},
    "NTitle": {"bare": True, "overlay": "Glow"}, ("NTitle", "Full"): WHOLE_SCREEN, ("NTitle", "Compact"): {"bare": True, "overlay": "Band"},
    "NBoard": _BARE, ("NBoard", "Full"): {"bare": True, "overlay": "None", "centre": True},
    "NPage": _PAGE,
}


def register() -> None:
    import next_canvas as nc

    have = {row[0] for row in nc.DESIGNS}
    nc.DESIGNS = nc.DESIGNS + tuple(row for row in DESIGNS if row[0] not in have)
    nc.DRAWN.update({stored: design for stored, design, _name, _letter in DESIGNS})
    for design, three in BUILDERS.items():
        for size, builder in zip(cv.SIZES, three):
            cv._BUILDERS[(design, size)] = builder
    cv.RULES.update(RULES)
