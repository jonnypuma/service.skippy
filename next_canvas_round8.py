# -*- coding: utf-8 -*-
"""Ten drawn Up Next designs (the mockups of round 8, 2026-12-30), registered into ``next_canvas``.

The nine of ``skip_canvas_round8`` (Videotape, Clapperboard, Marquee, Comic, Instant photo, Ribbon, Camcorder, Brush
stroke, Slant) and Front page: the next episode on the front page of a newspaper. Values are pixels of a 1920 x 1080
screen. No Kodi.
"""

from __future__ import annotations

import re

import canvas_extras
import canvas_paint as paint
import canvas_type as ct
import next_canvas_round7 as n7
import skip_canvas as cv
import skip_canvas_ideas as si
import skip_canvas_looks as looks
import skip_canvas_round7 as r7
import skip_canvas_round8 as r8

rgb, white, WHITE, GOLD = r8.rgb, r8.white, r8.WHITE, r8.GOLD
PLAY_I, CLOSE_I = r8.PLAY_I, r8.CLOSE_I

# rows for next_canvas.DESIGNS: stored layout, name in the engine, name shown, letter of the mockup
DESIGNS = (
    ("Tape", "NTape", "Videotape", "W"),
    ("Slate", "NSlate", "Clapperboard", "X"),
    ("Marquee", "NMarquee", "Marquee", "Y"),
    ("Comic", "NComic", "Comic", "Z"),
    ("Photo", "NPhoto", "Instant photo", "AA"),
    ("Ribbon", "NRibbon", "Ribbon", "AB"),
    ("Cam", "NCam", "Camcorder", "AC"),
    ("Brush", "NBrush", "Brush stroke", "AD"),
    ("Slant", "NSlant", "Slant", "AE"),
    ("Front", "NFront", "Front page", "AF"),
)


# --- parts ---------------------------------------------------------------------------------------
def source_of(texts, options) -> str:
    return n7.source_of(texts, options)


def next_title(texts) -> str:
    """Next: Fate"""
    if texts.question:
        return texts.question
    title = texts.title if len(texts.title) < 34 else texts.title[:32].rstrip() + "…"
    return "%s: %s" % (texts.next_word, title)


def title_lines(ops, x, foot, w, value, size, color, align="l") -> float:
    """The title in the font of the skin, on two lines when it is long. ``foot``: where it ends. Returns its top."""
    lines, fitted = r8.lines_of(value, "", size, w, shares=(1.0, 0.6))
    high = fitted * (1.1 if len(lines) == 1 else 1.16)
    top = foot - high * len(lines)
    for index, words in enumerate(lines):
        si.text(ops, (x, top + index * high, w, high), words, fitted, color, bold=True, align=align, key="title%d" % index if index else "title")
    return top


def about(texts, options) -> str:
    """Season 1, episode 3 · 49 min"""
    return n7.meta(texts, options, long=True)


def code_of(texts, options) -> str:
    return texts.episode if options.kicker else ""


def keys(options, texts, credits=True, close=True) -> list:
    """The buttons of a row, in their order."""
    return ["skip"] + (["more"] if options.credits and credits else []) + (["close"] if options.close and close else [])


def key_row(ops, right, y, h, k, options, texts, size=28.0, r=8.0, lip=0, pad=30.0, gap=12.0, fill=0.0, line=True, close_w=0.0, **more) -> float:
    """Play now, Watch credits and Close, up to ``right``. ``fill``: the row is that wide, and Play takes what is left.
    Returns where it begins."""
    names = keys(options, texts)
    wide = {"close": close_w or h, "more": r8.key_width(texts.credits, size - 1, options, False, pad - 2), "skip": r8.key_width(texts.play, size, options, pad=pad)}
    others = sum(wide[name] + gap for name in names[1:])
    if fill:
        wide["skip"] = fill - others
    at = right - wide["skip"] - others
    start = at
    for name in names:
        if name == "skip":
            r8.key(ops, "skip", at, y, wide[name], h, k, options, texts.play, PLAY_I, size, r, lip, **more)
        elif name == "more":
            r8.key(ops, "more", at, y, wide[name], h, k, options, texts.credits, "", size - 1, r, lip, line=line, **more)
        else:
            r8.cross(ops, at, y, wide[name], h, k, options, size, r, lip, line=line, **more)
        at += wide[name] + gap
    return start


# --- A · Videotape -------------------------------------------------------------------------------
def tape_full(look, texts, options):
    """The cassette comes out of its sleeve, which has the next episode's picture on it."""
    ops, k = [], r8.tape_of(options)
    r8.shade(ops, 0, 0, 1010, 384)
    r8.cassette(ops, 370, 14, "l", k, "", "", texts.countdown, r8.gone_of(texts, options), 58)
    r8.letter(ops, 956, 44, texts.next_word, "marker", 58, k["ink"], "r", room=360)
    img(ops, "cv8_side_shade.png", (560, 14, 40, 356), WHITE)
    radius = 0 if k["square"] else 6
    source = source_of(texts, options)
    if not r8.still(ops, source, (0, 0, 560, 384), "sleevehalf" if options.look == "oled" else "sleeve", radius):
        r8.box(ops, (0, 0, 560, 384), rgb("111317"))
    img(ops, "cv8_sleeve_edge.png", (550, 0, 10, 384), white(.35))
    if texts.logo:
        ops.append({"t": "frame", "src": texts.logo, "rect": (28, 22, 200, 96), "dim": 1.0, "keep": True})
    line = about(texts, options)
    title_lines(ops, 28, 384 - 22 - (33 if line else 0), 500, texts.title, 60, WHITE)
    r8.say(ops, 28, 384 - 22 - 26, 500, line, 23, white(.82), key="meta")
    key_row(ops, 1010, 398, 74, k, options, texts, 28, 8, 6, gap=10, close_w=76)
    return cv.Drawing(1010.0, 472.0, ops=ops, stop=("under", 14.0))


def tape_compact(look, texts, options):
    ops, k, x = [], r8.tape_of(options), 0.0
    if n7.picture(ops, texts, options, (0, 0, 270, 184), "h" if k["square"] else "r"):
        x = 282.0
    r8.shade(ops, 0, 0, x + 330, 184)
    r8.cassette(ops, x, 0, "s", k, texts.title, "", texts.countdown, r8.gone_of(texts, options), 38)
    wide = r8.stack_width(texts.play_word)
    r8.key(ops, "skip", x + 342, 0, wide, 184, k, options, texts.play_word, PLAY_I, 28, 10, stack=True)
    return cv.Drawing(x + 342.0 + wide, 184.0, ops=ops)


def tape_minimal(look, texts, options):
    return r8.tape_strip(texts, options, next_title(texts), texts.countdown)


# --- B · Clapperboard ------------------------------------------------------------------------------
def numbers(texts, options) -> list:
    """What the board says of the episode: its season and number, or how long a film is."""
    if options.kicker and texts.season_number and texts.episode_number:
        return [(texts.season_word, texts.season_number, 150), (texts.episode_word, texts.episode_number, 160)]
    return [(texts.length_word, texts.mins, 310)] if texts.mins else []


def slate_full(look, texts, options):
    ops, k, w, h = [], r8.slate_of(options), 1000.0, 64.0
    y = r8.slate(ops, w, h, 382.0, k, r8.OPEN)
    x = 480.0 if n7.picture(ops, texts, options, (0, y, 480, 270), "h") else 0.0
    if x and k["square"]:  # its board is made by the dialog itself, which lies over the pictures of the skin file
        ops[-1] = {"t": "frame", "rect": ops[-1]["rect"], "src": ops[-1]["src"], "crop": True}
    r8.cell(ops, x, y, w - x, 134, texts.scene_next, texts.title, 76, k, options, last=True, most=2)
    r8.box(ops, (x, y + 134, w - x, 2), k["line"])
    at = x
    for name, value, wide in numbers(texts, options):
        r8.cell(ops, at, y + 136, wide, 134, name, value, 56, k, options)
        at += wide
    r8.cell(ops, at, y + 136, w - at, 134, texts.roll_word, texts.countdown, 56, k, options, "slate_time", True, yields=False)
    r8.box(ops, (0, y + 270, w, 2), k["line"])
    key_row(ops, w - 18, y + 288, 78, k, options, texts, 30, fill=w - 36, pad=30, close_w=76)
    return cv.Drawing(w, y + 382, ops=ops, stop=("under", 14.0))


def slate_compact(look, texts, options):
    ops, k, h = [], r8.slate_of(options), 34.0
    scene = max(170.0, min(320.0, r8.width_of(texts.title, k["font"], 46) + 40))
    source = source_of(texts, options)
    x = 180.0 if source else 0.0
    wide = max(148.0, min(240.0, r8.key_width(texts.play_word, 28, options, pad=14)))
    w = x + scene + 150 + wide + 32
    y = r8.slate(ops, w, h, 112.0, k, r8.OPEN * 0.8, 680 if w > 590 else 500)
    if source:
        r8.still(ops, source, (0, y, 180, 112), "half" if options.look == "oled" else "plain", 0 if k["square"] else 12, (False, False, False, True))
    r8.cell(ops, x, y, scene, 112, texts.scene_next, texts.title, 46, k, options, most=2)
    r8.cell(ops, x + scene, y, 150, 112, texts.roll_word, texts.countdown, 46, k, options, "slate_time", yields=False)
    r8.key(ops, "skip", w - wide - 16, y + 17, wide, 78, k, options, texts.play_word, PLAY_I, 28)
    return cv.Drawing(w, y + 112, ops=ops)


def slate_minimal(look, texts, options):
    return r8.small_slate(texts, options, next_title(texts))


# --- C · Marquee -----------------------------------------------------------------------------------
def on_the_board(texts, options) -> str:
    """Season 1 · Episode 3 · 49 min"""
    parts = []
    if options.kicker:
        parts = ["%s %s" % pair for pair in ((texts.season_word, texts.season_number), (texts.episode_word, texts.episode_number)) if pair[1]] \
            or [texts.episode]
    return n7.join(*(parts + [texts.mins]))


def marquee_full(look, texts, options):
    ops, k, w = [], dict(r8.marquee_of(options), count=texts.countdown), 1010.0
    r8.shade(ops, 0, 60, w, 340)
    y = r8.head(ops, 0, 0, w, texts.coming_up, 38, k, 60, texts.countdown) - 6
    r8.sign(ops, 0, y, w, 340, k, r8.gone_of(texts, options))
    room = 950.0
    if n7.picture(ops, texts, options, (w - 44 - 342, y + 44, 342, 164), "h" if k["square"] else "r"):
        room = 950.0 - 342
    line = on_the_board(texts, options)
    lines, size = r8.lines_of(texts.title.upper(), "anton", 138.0, room - 52, track=0.04, least=0.3)
    r8.rows(ops, 30, y + 30, 950, 280, tuple((words, size if len(lines) > 1 else 138.0, k["ink"], room) for words in lines) + (((line, 50.0, k["red"]),) if line else ()), k, "l",
            16.0 if len(lines) < 2 else max(16.0, (232.0 - 2 * size - 50) / 3.0))  # (the last line stands under the picture)
    wide = r8.arrow_width(texts.play, 112, 44, options, 330, 460)
    r8.arrow(ops, "skip", w - wide, y + 356, wide, 112, k, options, texts.play, PLAY_I, 44)
    return cv.Drawing(w, y + 468, ops=ops, stop=("under", 14.0))


def marquee_compact(look, texts, options):
    ops, k = [], dict(r8.marquee_of(options), count=texts.countdown)
    title = str(texts.title).upper()
    w = max(470.0, min(620.0, ct.width(title, "anton", 72) + 0.04 * 72 * len(title) + 56 + 56))
    r8.shade(ops, 0, 0, w, 178)
    r8.sign(ops, 0, 0, w, 178, k, r8.gone_of(texts, options), 28.0)
    line = code_of(texts, options) or texts.mins
    r8.rows(ops, 28, 28, w - 56, 122, ((texts.title, 72.0, k["ink"]),) + (((line, 38.0, k["red"]),) if line else ()), k, space=10.0, inset=24.0)
    wide = r8.arrow_width(texts.play_word, 112, 38, options, 210, 310)
    r8.arrow(ops, "skip", w + 12, 33, wide, 112, k, options, texts.play_word, PLAY_I, 38, texts.countdown)
    return cv.Drawing(w + 12 + wide, 178.0, ops=ops)


def marquee_minimal(look, texts, options):
    return r8.small_sign(texts, options, texts.title)


# --- D · Comic ---------------------------------------------------------------------------------------
SKEW = 0.0875  # the slope of a panel's sides (5 degrees)


def comic_panel(ops, x, y, w, h, source, k):
    """A printed panel with leaning sides. Its lower left corner is at ``x``."""
    lean = int(round(h * SKEW))
    found = paint.comic_panel(source, w, h, lean, k["way"], k["line"], k["paper"], k["sky"])
    if found:
        m = found["margin"]
        img(ops, found["path"], (x - m, y - m, w + lean + 2 * m, h + 2 * m), WHITE)
        return
    r8.panel(ops, x, y, w, h, k)
    r8.still(ops, source, (x + 7, y + 7, w - 14, h - 14))


def shouted(ops, x, y, value, size, room, k, turn=-4.0):
    """The title in large letters with a thick line round them, on two lines when it is long."""
    lines, fitted = r8.lines_of(value, "comic", size, room, 3, 0.03, shares=(1.0, 0.72, 0.5), least=0.25)
    high = fitted * 1.02
    top = y - high * len(lines)
    for index, words in enumerate(lines):
        more = {"pivot": (x + room / 2.0, y - high * len(lines) / 2.0), "turn": turn}
        line = max(3, int(round(fitted * 0.055)))
        r8.letter(ops, x, top, words, "comic", fitted, _DARK if k["title"][:3] != _DARK[:3] else WHITE, line=1.0, track=0.03, stroke=line, room=room, **more)
        r8.letter(ops, x, top, words, "comic", fitted, k["title"], line=1.0, track=0.03, room=room, **more)
        top += high


_DARK = rgb("0d0d0f")


def comic_full(look, texts, options):
    ops, k, x, y = [], r8.comic_of(options), 22.0, 44.0
    r8.shade(ops, x, y, 1000, 400)
    now, source = texts.now_thumb, source_of(texts, options)
    comic_panel(ops, x, y, 300, 400, now or texts.fanart or source, k)
    comic_panel(ops, x + 322, y, 660, 400, source, k)
    r8.burst(ops, "play_l", x + 982 + 26 - 330, y + 400 + 40 - 220, k, texts, options, texts.play_shout, 88)
    shouted(ops, x + 360, y + 400 - 26, texts.title if texts.title[-1:] in "!?" else texts.title + "!", 128, 330, k)
    r8.caption(ops, x - 10, y - 24, texts.next_issue, texts.countdown, 36, k, room=700)
    return cv.Drawing(x + 982 + 32, y + 400 + 44, ops=ops, stop=("under", 10.0))


def comic_compact(look, texts, options):
    ops, k, x, y = [], r8.comic_of(options), 20.0, 24.0
    r8.shade(ops, x, y, 312, 170)
    comic_panel(ops, x, y, 300, 170, source_of(texts, options), k)
    lines = []
    wide, _high = r8.caption(lines, x - 16, y - 20, next_title(texts) + ("" if texts.question or texts.title[34:] else "!"), "", 32, k, pad=(18.0, 7.0, 18.0, 9.0), room=420)
    left = max(x + 266, x - 16 + wide - 130)
    r8.burst(ops, "play_m", left, y + 27, k, texts, options, texts.play_shout, 58, texts.countdown)
    ops.extend(lines)
    return cv.Drawing(left + 238 + 8, y + 27 + 156 + 6, ops=ops)


def comic_minimal(look, texts, options):
    return r8.small_burst(texts, options, texts.play_shout)


# --- E · Instant photo -------------------------------------------------------------------------------
def photo_note(texts, options) -> str:
    code = "" if texts.question else code_of(texts, options)
    word = texts.in_word[:1].lower() + texts.in_word[1:]  # ("ends in" where nothing starts)
    return "%s, %s %%s" % (code, word) if code else "%s %%s" % texts.up_in


def photo_full(look, texts, options):
    """A pile: the episodes before it lie under the next one, which comes up."""
    ops, k, x, y = [], r8.photo_of(options), 36.0, 26.0
    if texts.before_thumb:
        r8.photo(ops, x, y + 80, 330, texts.before_thumb, k, texts.before_title, -9.0, 46, clear=True)
    if texts.now_thumb:
        r8.photo(ops, x + 196, y + 22, 350, texts.now_thumb, k, texts.now_title, -2.0, 49, clear=True)
    r8.photo(ops, x + 420, y, 440, source_of(texts, options), k, texts.title, 5.0, 61.6, photo_note(texts, options), texts.countdown)
    key_row(ops, x + 830, y + 582, 76, k, options, texts, 29, 40, pad=34, line=False)
    left = 0.0 if texts.before_thumb else 150.0 if texts.now_thumb else 380.0
    for op in ops:
        r8.moved(op, -left)
    return cv.Drawing(x + 892 - left, y + 658, ops=ops, stop=("under", 14.0))


def photo_compact(look, texts, options):
    return r8.photo_and_key(texts, options, 210.0, source_of(texts, options), "%s %%s" % texts.title.replace("%", ""), texts.play_word, PLAY_I, 36)


def photo_minimal(look, texts, options):
    return r8.small_photo(texts, options, source_of(texts, options), "%s %%s" % texts.title.replace("%", ""))


# --- F · Ribbon ----------------------------------------------------------------------------------------
def ribbon_full(look, texts, options):
    import canvas_extras

    ops, k, w = [], r8.ribbon_of(options), 420.0
    room = canvas_extras.room_of(texts.extras)
    h = 830.0 + max(0.0, room - 70.0)  # (its top has some room to spare)
    foot = r8.cloth(ops, "nl", w, h, k)
    line = about(texts, options)
    key_y = foot - 24 - 84 - room
    y = key_y - 24 - (30 if line else 0) - 82
    title_lines(ops, 40, y + 81.4, w - 80, texts.title, 74, k["ink"], "c")
    r8.say(ops, 20, key_y - 24 - 28, w - 40, line, 25, k["soft"], "c", key="meta")
    source = source_of(texts, options)
    if source:
        y -= 24 + 206
        r8.still(ops, source, (34, y, 352, 206), "half" if options.look == "oled" else "plain")
        img(ops, "cv8_stitch_box.png", (26, y - 8, 368, 222), k["stitch"])
    y -= 18 + 30
    n7.nc_fmt(ops, (20, y, w - 40, 30), texts.up_in + " {cd}", texts, 27, "countdown_line", k["soft"], align="c", bold=True)
    names = keys(options, texts, credits=False)
    close = 84.0 if "close" in names else 0.0
    r8.key(ops, "skip", 34, key_y, 352 - (close + 10 if close else 0), 84, k, options, texts.play, PLAY_I, 31, 42)
    if close:
        r8.key(ops, "close", 386 - close, key_y, close, 84, k, options, "", CLOSE_I, 28, 42, off=r8.dim(k["ink"], .16), ink_off=k["ink"])
    return cv.Drawing(w, h, ops=ops, climb=(0.0, -330.0), ending={"move": (0.0, -h)}, stop=("under", 14.0),
                      within=(34.0, key_y, w - 68, {"ink": k["ink"], "ink2": k["soft"], "ink3": k["soft"]}))


def ribbon_compact(look, texts, options):
    k = r8.ribbon_of(options)
    lines, size = r8.lines_of(texts.title, "", 46, 164.0, 3, shares=(1.0, 0.6, 0.48), least=0.42)
    names = tuple((words, size, k["ink"], True, "title%d" % index if index else "title") for index, words in enumerate(lines))
    high = 312.0 + max(0.0, sum(line[1] for line in names) - 46) * 1.1
    return r8.ribbon_middle("nm", 196.0, high, k, ((texts.next_word, 24, k["soft"], True, "up_next"),) + names
                            + ((texts.countdown, 27, k["soft"], True, "countdown"),), PLAY_I, 90.0)


def ribbon_minimal(look, texts, options):
    return r8.small_ribbon(texts, options, PLAY_I)


# --- G · Camcorder ---------------------------------------------------------------------------------------
def cam_full(look, texts, options):
    ops, k = [], r8.cam_of(options)
    x, w = 1920.0 - 96 - 720, 720.0
    bottom = 1080.0 - 84
    y = bottom - 136 - 16 - 405 - 16 - 58
    r8.lines_over(ops, k)
    r8.rec(ops, x, y + 15, 28, k)
    battery = x + w - 130
    clock = r8.time_width(texts.countdown, "screen", 58)
    r8.on_screen(ops, x + 42, y, texts.up_next, 58, k, room=w - 42 - 130 - 20 - clock - 24)
    r8.battery(ops, battery, y + 4, 130, k, r8.gone_of(texts, options))
    r8.screen_time(ops, battery - 20, y, texts.countdown, 58, k, align="r")
    y += 58 + 16
    if not r8.still(ops, source_of(texts, options), (x + 14, y + 14, 692, 377), k["still"]):
        r8.box(ops, (x + 14, y + 14, 692, 377), rgb("000000", .5))
    r8.corners(ops, x, y, w, 405, "m", k)
    y += 405 + 16
    key_w = r8.cam_key_width(texts.play_word, 66, options, 28, PLAY_I)
    lines, size = r8.lines_of(texts.title.upper(), "screen", 92, w - key_w - 30, track=0.02, shares=(1.0, 0.5))
    for index, words in enumerate(lines):
        r8.on_screen(ops, x, y + index * size, words, size if len(lines) > 1 else 92, k, room=w - key_w - 30)
    line = "  ".join(part for part in (code_of(texts, options), texts.mins) if part)
    r8.on_screen(ops, x, y + 92, line, 44, k, room=w - key_w - 30)
    r8.cam_key(ops, "skip", x + w - key_w, y + 27, 66, k, options, texts.play_word, PLAY_I, 28)
    return cv.Drawing(1920.0, 1080.0, ops=ops, over=(x - 60 - 700, bottom, 700.0, "r"), stop=(x + w, bottom + 10, 56.0, "r"))


def cam_compact(look, texts, options):
    return r8.cam_small(texts, options, texts.title, source_of(texts, options), texts.play_word, PLAY_I)


def cam_minimal(look, texts, options):
    return r8.cam_tiny(texts, options, texts.title, PLAY_I)


# --- H · Brush stroke --------------------------------------------------------------------------------------
def brush_full(look, texts, options):
    ops, k, w, h, x, y = [], r8.brush_of(options), 1390.0, 310.0, 26.0, 12.0
    gone = r8.gone_of(texts, options)
    source = source_of(texts, options)
    r8.stroke(ops, "nl", w, h, k, gone, x, y)
    if source:
        found = paint.torn(source, 520, 330, 0.45 if options.look == "oled" else 1.0)
        if found:
            img(ops, found, (0, 0, 520, 330), WHITE)
        else:
            r8.still(ops, source, (18, 22, 480, 280))
    left = r8.pull_key(ops, w, 92, h, 84, k, options, texts.play, PLAY_I, 31, 34, x=x, y=y)
    at = x + (540 if source else 100)
    until = {"kind": "until", "at": r8.dries_at(at - x + 120, w)}
    line = about(texts, options)
    top, room = y + (h - 30 - 134 - (28 if line else 0)) / 2.0, left - at - 30
    n7.nc_fmt(ops, (at, top, room, 30), texts.next_in + " {cd}", texts, 27, "countdown_line", k["soft"], bold=True, live=dict(until), rim=k["paint"])
    lines, size = r8.lines_of(texts.title, "brush", 122, room, track=-0.09, shares=(1.0, 0.5), least=0.34)
    for index, words in enumerate(lines):
        r8.painted(ops, at, top + 30 + index * size * 1.1, words, size if len(lines) > 1 else 122, k, room, live=dict(until))
    if line:
        r8.say(ops, at, top + 164, room, line, 25, k["soft"], key="meta", live=dict(until), rim=k["paint"])
    return cv.Drawing(w + x, h + y, ops=ops, stop=("under", 0.0))


def brush_compact(look, texts, options):
    return r8.brush_line(texts, options, "nm", 600.0, 156.0, texts.title, 62, texts.play_word, PLAY_I)


def brush_minimal(look, texts, options):
    return r8.small_brush(texts, options, next_title(texts))


# --- J · Slant -----------------------------------------------------------------------------------------------
EDGE_AT, EDGE_TO, EDGE_SMALL = 1160.0, 420.0, 1010.0  # the foot of the edge: at the start, at the end, in a preview


def slant_full(look, texts, options):
    """The next episode behind a slanted edge, which comes in further as the time runs."""
    ops, k, x, h = [], r8.slant_of(options), EDGE_AT, 1080.0
    source, dark = source_of(texts, options), options.look == "oled"
    rect, small = (x, 0, 1500.0, h), (x, 0, 910.0, h)
    if source:
        ops.append({"t": "pic", "shape": "slant", "src": source, "rect": rect, "small": {"rect": small}})
    else:
        img(ops, "cv8_mask_slant.png", rect, rgb("0c0e12"), small={"rect": small, "tex": "cv8_mask_slant_p.png"})
    img(ops, "cv8_slant_line.png", (x - 28, 0, 360, h), k["edge"])
    for _pass in range(2 if dark else 1):  # (OLED Night: darker, so that a dark room stays dark)
        img(ops, "cv8_slant_shade.png", rect, WHITE, small={"rect": small, "tex": "cv8_slant_shade_p.png"})
    left, room = x + 150, 1920.0 - 50 - x - 150 - 20
    ink = k["ink"] if dark else WHITE
    line = about(texts, options)
    stopping = bool(texts.extras and texts.extras.stop)  # Stop after next stands under the other buttons
    key_y = h - 70 - 96 - (72 if stopping else 0)
    y = key_y - 26 - (38 if line else 0)
    base, lean = left, 0.3 * canvas_extras.room_of(texts.extras)  # the extra lines lift these words: they follow the edge
    left, room = left + lean, room - lean
    if line:
        r8.timed(ops, left + 14, y, line, "", "race", 38, looks.with_alpha(ink, .85 * ink[3] / 255.0), "meta", line=1.0, room=room - 14)
    lines, size = r8.lines_of(texts.title.upper(), "race", 210, room - 22 - 52, 3, shares=(1.0, 0.72, 0.5), least=0.25)
    for index, words in enumerate(reversed(lines)):
        y -= size * (0.98 if index else 1.0)
        r8.letter(ops, left + 22 + 26 * index, y + (4 if not index else 0), words, "race", size, ink, line=1.0, room=room - 22)
    edge = k["edge"] if r8.bright(k["edge"]) > 0.3 or dark else WHITE
    r8.timed(ops, left + 44 + 26 * (len(lines) - 1), y - 40, (texts.next_in + " %s").upper().replace("%S", "%s"), texts.countdown, "race", 44, edge, "slant_time", line=1.0, room=room - 44)
    k = dict(k, btn=white(.18), bi=ink)
    left, room = base, room + lean
    at = at_first = left - 6
    for name, wide in [("skip", r8.slant_width(texts.play, 96, 46, options, 330.0, 440.0))] + [("close", 150.0)] * bool(options.close):
        r8.slant_key(ops, name, at, key_y, wide, 96, k, options, texts.play if name == "skip" else "", PLAY_I if name == "skip" else CLOSE_I, 46 if name == "skip" else 38)
        at += wide - 14
    return cv.Drawing(1920.0, h, ops=ops, climb=(EDGE_TO - EDGE_AT, 0.0), rest=(EDGE_SMALL - EDGE_AT, 0.0),
                      column=(left + 14, room - 14, "l", True, 30.0), stop=(at_first - 46.0, key_y + 112, 56.0))


def slant_compact(look, texts, options):
    source, code = source_of(texts, options), code_of(texts, options)
    return r8.slant_line(texts, options, 720.0 if source else 480.0, 150.0, 300.0 if source else 60.0, texts.title, "%s · %%s" % code if code else "%s",
                         texts.play_word, PLAY_I, 200.0, (70, 32, 42), source)


def slant_minimal(look, texts, options):
    return r8.small_slant(texts, options, next_title(texts))


# --- K · Front page --------------------------------------------------------------------------------------------
NEWS = {
    "paper": dict(bg=rgb("efe8d8"), ink=rgb("1a1714"), soft=rgb("5b5348"), red=rgb("a3201a"), hot=rgb("1a1714"), hi=rgb("f7f2e6"), way="news", tabloid=False),
    "pink": dict(bg=rgb("fbdcc4"), ink=rgb("241a14"), soft=rgb("6d5345"), red=rgb("8c1d3b"), hot=rgb("241a14"), hi=WHITE, way="news", tabloid=False),
    "dark": dict(bg=rgb("15171b"), ink=rgb("f1eee6"), soft=rgb("a7a59f"), red=GOLD, hot=WHITE, hi=rgb("15171b"), way="newsdark", tabloid=False),
    "tabloid": dict(bg=WHITE, ink=rgb("0d0d0f"), soft=rgb("4d4f55"), red=rgb("e0151b"), hot=rgb("e0151b"), hi=WHITE, way="tabloid", tabloid=True),
    "oled": dict(bg=rgb("040404"), ink=rgb("999999"), soft=rgb("666666"), red=rgb("8A6F32"), hot=rgb("1a160c"), hi=rgb("B79A57"), way="newsdim", tabloid=False),
}
_NEWS_OF = {"fgf": "paper", "fgc": "paper", "paper": "paper", "sunset": "pink", "pastel": "pink", "fgd": "dark", "aeo": "dark", "agl": "dark", "fgs": "dark",
            "mono": "dark", "line": "dark", "gloss": "dark", "brutal": "tabloid", "hc": "tabloid", "vhs": "tabloid", "oled": "oled"}


def _news_made(o) -> dict:
    light = r8.bright(o["bg"]) > 0.5
    red = o["acc"] if abs(r8.bright(o["acc"]) - r8.bright(o["bg"])) > 0.22 else o["ink"]
    return dict(bg=o["bg"], ink=o["ink"], soft=o["soft"], red=red, hot=o["hot"], hi=o["hi"], way="news" if light else "newsdark", tabloid=False)


def news_of(options) -> dict:
    k = r8.palette(options, NEWS, _NEWS_OF, _news_made, ("red",))
    if options.accent:
        k["red"] = r8.legible(k["red"], k["bg"])
    k["square"] = True  # paper: no round corners on it
    k["ground"] = k["bg"]
    return k


def printed_look(k) -> dict:
    return {name: k[name] for name in ("bg", "ink", "soft", "red", "way", "tabloid")}


def also(texts) -> tuple:
    """``4. The Mastermind``: the episodes after the next one, for the column at the side."""
    out, rows = [], tuple(texts.queue)
    for row in rows[1:5]:
        if str(row[0]).split(" ")[0] != str(rows[0][0]).split(" ")[0]:
            break  # the next season
        number = re.search(r"E(\d+)$", str(row[0] or ""))
        out.append("%s. %s" % (number.group(1), row[1]) if number else str(row[1]))
    return tuple(value for value in out if value)


PAGE_W, PAGE_PAD, PAGE_TURN = 860.0, 30.0, -3.0


def plain_page(ops, texts, options, k, x, y, more) -> tuple:
    """The front page without lettering of its own: a language its typefaces have no letters for."""
    height = 760.0
    r8.box(ops, (x, y, PAGE_W, height), k["bg"], **more)
    r8.say(ops, x + 34, y + 24, PAGE_W - 68, texts.paper_name, 40, k["ink"], "c", True, **more)
    r8.box(ops, (x + 34, y + 78, PAGE_W - 68, 3), k["ink"], **more)
    r8.say(ops, x + 34, y + 88, PAGE_W - 68, n7.join(texts.show, about(texts, options)), 21, k["soft"], "c", key="meta", **more)
    r8.box(ops, (x + 34, y + 122, PAGE_W - 68, 3), k["ink"], **more)
    r8.say(ops, x + 34, y + 134, PAGE_W - 68, texts.title, 96, k["ink"], "c", True, "title", **more)
    r8.still(ops, source_of(texts, options), (x + 34, y + 252, 516, 290), k["way"], **more)
    side = also(texts)
    if side:
        r8.say(ops, x + 572, y + 250, 254, texts.also_word, 23, k["ink"], bold=True, **more)
        r8.box(ops, (x + 572, y + 284, PAGE_W - 572 - 34, 1), k["soft"], **more)
        for index, value in enumerate(side):
            r8.say(ops, x + 572, y + 294 + index * 32, 254, value, 21, k["ink"], **more)
    if options.plot and texts.plot:
        ops.append(dict(more, t="para", rect=(x + 34, y + 554, PAGE_W - 68, 84), lines=3, text=texts.plot, size=22, color=k["ink"]))
    return height, height - 102


def front_full(look, texts, options):
    k, pad = news_of(options), PAGE_PAD
    ops, x, y = [], pad, pad
    facts = tuple(part for part in (texts.show if texts.show != texts.title else "", texts.long_episode if options.kicker else "", texts.mins) if part)
    plot = texts.plot if options.plot else ""
    # (their own choice of the plot counts; a page without one is lower)
    found = paint.front_page(texts.paper_name, facts, texts.title.upper(), source_of(texts, options), plot, texts.also_word, also(texts), printed_look(k))
    height, foot = (float(found["height"]), float(found["foot"])) if found else (760.0, 658.0)
    more = {"pivot": (x + PAGE_W / 2.0, y + height / 2.0), "turn": PAGE_TURN}
    if found:
        m = found["margin"]
        img(ops, found["path"], (x - m, y - m, PAGE_W + 2 * m, height + 2 * m), WHITE, reads=" ".join((texts.title,) + facts), **more)
    else:
        plain_page(ops, texts, options, k, x, y, more)
    start = key_row(ops, x + PAGE_W - 34, y + foot, 72, dict(k, line=k["ink"]), options, texts, 28, 0, pad=30, gap=18, **more)
    template = texts.starts_short + " %s"
    r8.timed(ops, x + 34, y + foot + 19, template, texts.countdown, "newsbold", 31, k["red"], "news_time", room=start - x - 34 - 20, **more)
    # the extra lines stand beside the page, on the video
    place = cv.place_name(options.place)
    over = (PAGE_W + 2 * pad + 40, height - 20, 700.0, "l") if "Left" in place else (-740.0, height - 20, 700.0, "r") if "Right" in place \
        else (-460.0, height - 20, 430.0, "r")
    return cv.Drawing(PAGE_W + 2 * pad, height + 2 * pad, ops=ops, ending={"turn": -PAGE_TURN, "size": 230, "fade": True}, over=over,
                      stop=(x + PAGE_W - 10, height + pad - 6, 56.0, "r"))


def clip(ops, texts, options, k, w, h, source, spot, size, at, kicker) -> tuple:
    """A piece of the paper, turned a little. Returns the motion for what stands on it."""
    x = y = PAGE_PAD
    more = {"pivot": (x + w / 2.0, y + h / 2.0), "turn": -2.0}
    found = paint.clipping(w, h, source, spot, texts.title.upper(), size, at, kicker, printed_look(k))
    if found:
        m = found["margin"]
        img(ops, found["path"], (x - m, y - m, w + 2 * m, h + 2 * m), WHITE, reads=" ".join((kicker, texts.title)), **more)
    else:
        r8.box(ops, (x, y, w, h), k["bg"], **more)
        if spot:
            r8.still(ops, source, (x + spot[0], y + spot[1], spot[2], spot[3]), k["way"], **more)
        if kicker:
            r8.say(ops, x + at[0], y + at[1], at[2], kicker, 20, k["soft"], **more)
        r8.say(ops, x + at[0], y + at[1] + (24 if kicker else 0), at[2], texts.title, size * .7, k["ink"], bold=True, key="title", **more)
    return x, y, more


def front_compact(look, texts, options):
    ops, k = [], news_of(options)
    source = source_of(texts, options)
    left = 22.0 + (230 + 22 if source else 8)
    template = "%s %%s" % texts.in_word
    play = r8.key_width(texts.play_word, 25, options, pad=24)
    clock = r8.timed_width(template, texts.countdown, "newsbold", 28)
    title = r8.width_of(texts.title.upper(), "headline", 78)
    room = max(play + 16 + clock, min(440.0, title)) + 4
    w, h = left + room + 26, 200.0
    x, y, more = clip(ops, texts, options, k, w, h, source, (22, 18, 230, 164) if source else (), 78, (left, 18, room), texts.tonight)
    r8.key(ops, "skip", x + left, y + 124, play, 58, k, options, texts.play_word, PLAY_I, 25, 0, **more)
    r8.timed(ops, x + left + play + 16, y + 138, template, texts.countdown, "newsbold", 28, k["red"], "news_time", **more)
    return cv.Drawing(w + 2 * PAGE_PAD, h + 2 * PAGE_PAD, ops=ops)


def front_minimal(look, texts, options):
    ops, k = [], news_of(options)
    template = "%s %%s" % texts.in_word
    clock = r8.timed_width(template, texts.countdown, "newsbold", 28)
    title = min(420.0, r8.width_of(texts.title.upper(), "headline", 46)) + 4
    w, h = 26 + title + 18 + clock + 26, 80.0
    x, y, more = clip(ops, texts, options, k, w, h, "", (), 46, (26, 14, title), "")
    r8.timed(ops, x + 26 + title + 18, y + 25, template, texts.countdown, "newsbold", 28, k["red"], "news_time", **more)
    r7.whole(ops, w + 2 * PAGE_PAD, h + 2 * PAGE_PAD)
    return cv.Drawing(w + 2 * PAGE_PAD, h + 2 * PAGE_PAD, ops=ops)


img = r8.img
BUILDERS = {
    "NTape": (tape_full, tape_compact, tape_minimal),
    "NSlate": (slate_full, slate_compact, slate_minimal),
    "NMarquee": (marquee_full, marquee_compact, marquee_minimal),
    "NComic": (comic_full, comic_compact, comic_minimal),
    "NPhoto": (photo_full, photo_compact, photo_minimal),
    "NRibbon": (ribbon_full, ribbon_compact, ribbon_minimal),
    "NCam": (cam_full, cam_compact, cam_minimal),
    "NBrush": (brush_full, brush_compact, brush_minimal),
    "NSlant": (slant_full, slant_compact, slant_minimal),
    "NFront": (front_full, front_compact, front_minimal),
}
RULES = {
    "NTape": r7.BARE, "NSlate": r7.BARE, "NMarquee": r7.BARE, "NComic": r7.BARE, "NPhoto": r7.BARE,
    "NRibbon": dict(r7.BARE, hang=66.0, appear="Unroll"), ("NRibbon", "Compact"): dict(r7.BARE, hang=46.0, appear="Unroll"),
    ("NRibbon", "Minimal"): dict(r7.BARE, hang=26.0, appear="Unroll"),
    "NCam": r8.SCREEN, ("NCam", "Compact"): r7.BARE, ("NCam", "Minimal"): r7.BARE,
    "NBrush": dict(r7.BARE, appear="Pull"),
    "NSlant": dict(r8.SCREEN, appear="Slide"), ("NSlant", "Compact"): r7.BARE, ("NSlant", "Minimal"): r7.BARE,
    "NFront": dict(r7.BARE, appear="Spin"), ("NFront", "Compact"): r7.BARE, ("NFront", "Minimal"): r7.BARE,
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
