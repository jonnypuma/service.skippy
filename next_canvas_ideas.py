# -*- coding: utf-8 -*-
"""The Up Next side of the round 4 designs (mockups of 2026-11-29), registered into ``next_canvas``.

Landing (where you'll start), Filmstrip, Letterbox, Caption, Map (the season map), Logo (the show's logo) and
Count (a very large time left). Values are screen pixels of a 1920 x 1080 screen. Imported at the end of
``next_canvas``; no Kodi needed.
"""

from __future__ import annotations

import next_canvas as nc
import skip_canvas as cv
import skip_canvas_ideas as si

WHITE = (255, 255, 255, 255)
WHITE_2 = (255, 255, 255, 190)
SAMPLE_SEASON = ((1, "watched"), (2, "current"), (3, "next"), (4, "todo"), (5, "todo"), (6, "todo"), (7, "todo"), (8, "todo"))


def _caps(template, look) -> str:
    """``cv._caps`` for a template: the places for the time stay as they are."""
    return cv._caps(template, look).replace("{CD}", "{cd}").replace("{SECS}", "{secs}")


def _acc(look, options):
    return options.accent or look["acc"]


def _text(ops, rect, value, size, color, bold=False, align="l", key=None, **more):
    si.text(ops, rect, value, size, color, bold=bold, align=align, key=key, **more)


def _kicker(ops, x, y, width, look, options, value, template=None, texts=None, key="up_in", color=None):
    """The dot and the capitals line over a design. With ``template`` it has the time left in it."""
    ops.append({"t": "img", "tex": "cv_dot.png", "rect": (x, y + 6, 10, 10), "color": _acc(look, options)})
    if template:
        nc._fmt(ops, (x + 19, y, width - 19, 22), template, texts, 16, look, key, bold=True, color=color or look["ink2"])
    else:
        _text(ops, (x + 19, y, width - 19, 22), value, 16, color or look["ink2"], bold=True)


def _line(ops, x, y, w, h, look, texts, options):
    if nc._line_on(options):
        cv._line(ops, (x, y, w, h), look, _acc(look, options), texts.percent)


def _buttons(ops, x, y, width, look, texts, options, label=None, time=True, on_plate=True):
    """Play and Cancel in a row: Play takes what Cancel leaves."""
    close_w = nc._cancel_width(look, texts, options) if options.close else 0.0
    nc._play(ops, x, y, width - (close_w + look["gap"] if options.close else 0), 60.0, look, texts, options,
             label=label, time=time, on_plate=on_plate)
    if options.close:
        nc._cancel(ops, x + width - close_w, y, 60.0, look, texts, options, on_plate=on_plate)


def _play_and_x(ops, x, y, look, texts, options, time=True, on_plate=True, label=None):
    """A short Play and a square Cancel; returns where they end."""
    word = label or texts.play_word
    width = nc._play_width(look, texts, options, word, time=time and options.time)
    nc._play(ops, x, y, width, 60.0, look, texts, options, label=word, time=time, on_plate=on_plate)
    x += width
    if options.close:
        nc._square_close(ops, x + 8, y, 60.0, 60.0, look, options, on_plate=on_plate, ghost=False)
        x += 68
    return x


def _thumb(ops, texts, options, rect, shape="r"):
    """The frame where the episode starts, else the episode's picture. False when pictures are off."""
    if options.picture == "Off":
        return False
    if texts.start_thumb:
        si.frame(ops, rect, texts.start_thumb)
    else:
        nc._picture(ops, texts, cv.dataclasses.replace(options, picture="On"), rect, shape=shape)
    return True


def _thumb_button(ops, look, texts, options, label):
    """One button with the picture in it."""
    pad, h = 8.0, 84.0
    shown = options.picture != "Off"
    thumb = 121.0 if shown else 0.0
    words = cv.estimate(cv._caps(label.format(cd="0:00", secs=texts.seconds), look), 24, True) + 56
    width = pad + (thumb + 6 if shown else 0) + words + pad
    ops.append({"t": "button", "which": "skip", "rect": (0, 0, width, h)})
    x = pad
    if shown:
        _thumb(ops, texts, options, (x, pad, thumb, 68.0), shape="s")
        x += thumb + 6
    nc._fmt(ops, (x, 0, width - x - pad, h), _caps(label, look), texts, 24, look, "lk", bold=True, align="c", ink="skip")
    return cv.Drawing(width, h, ops=ops)


# --- Where you'll start --------------------------------------------------------------------------
def landing_full(look, texts, options):
    ops = []
    width, pad = 760.0, 20.0
    y = pad
    _kicker(ops, pad, y, width - 2 * pad, look, options, "", template=("%s · %s" % (texts.up_next, texts.starts_short)).upper()
            .replace("{CD}", "{cd}") + " {cd}", texts=texts)
    y += 22 + 14
    if _thumb(ops, texts, options, (pad, y, 720.0, 405.0)):
        if texts.start_note:
            wide = min(692.0, cv.estimate(texts.start_note, 19, True) + 44)
            ops.append({"t": "rect", "rect": (pad + 14, y + 405 - 14 - 44, wide, 44.0), "color": (0, 0, 0, 184)})
            _text(ops, (pad + 14, y + 405 - 14 - 44, wide, 44), texts.start_note, 19, WHITE, bold=True, align="c")
        y += 405 + 14
    _text(ops, (pad, y, width - 2 * pad, 38), cv._caps(nc._join(texts.episode, texts.title), look), 30, look["ink"],
          bold=True, key="title")
    y += 40
    note = texts.skip_note or nc._join(texts.mins, texts.ends)
    if note:
        _text(ops, (pad, y, width - 2 * pad, 28), note, 21, look["ink2"])
        y += 30
    _line(ops, pad, y + 10, width - 2 * pad, 6.0, look, texts, options)
    y += 30
    _buttons(ops, pad, y, width - 2 * pad, look, texts, options, label=texts.play_from or texts.play)
    y += 60 + pad
    si.plate(ops, width, y)
    return cv.Drawing(width, y, ops=ops)


def landing_compact(look, texts, options):
    ops = []
    pad = 12.0
    x = pad
    if _thumb(ops, texts, options, (x, pad, 176.0, 99.0), shape="s"):
        x += 176 + 16
    title = cv._caps(texts.title, look)
    template = ("%s · %s {cd}" % (texts.from_text, texts.starts_short)) if texts.from_text else texts.starts_short + " {cd}"
    wide = max(cv.estimate(title, 24, True), cv.estimate(template.format(cd="0:00"), 20)) + 12
    _text(ops, (x, pad + 18, wide, 32), title, 24, look["ink"], bold=True, key="title")
    nc._fmt(ops, (x, pad + 54, wide, 28), template, texts, 20, look, "starts_line", color=look["ink2"])
    x += wide + 16
    x = _play_and_x(ops, x, pad + 19, look, texts, options, time=False)
    width, height = x + pad, 99.0 + 2 * pad
    si.plate(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


def landing_minimal(look, texts, options):
    return _thumb_button([], look, texts, options, texts.play_word + " · {cd}")


# --- Filmstrip -----------------------------------------------------------------------------------
def _strip(ops, x, y, w, h, gap, look, texts, options, count):
    """Frames across the next episode with the countdown's line moving over them. Without frames the episode's
    picture stands alone. Returns the width taken."""
    shots = list(texts.strip or ())
    if not shots:
        if options.picture == "Off":
            return 0.0
        nc._picture(ops, texts, cv.dataclasses.replace(options, picture="On"), (x, y, w, h))
        _line(ops, x, y + h - 6, w, 6.0, look, texts, options)
        return w
    if len(shots) > count:
        shots = [shots[int(round(i * (len(shots) - 1) / float(count - 1)))] for i in range(count)]
    for i, src in enumerate(shots[:count]):
        si.frame(ops, (x + i * (w + gap), y, w, h), src)
    total = count * w + (count - 1) * gap
    if options.progress != "Off":
        head = x + total * texts.percent / 100.0
        ops.append({"t": "rect", "rect": (head - 2.5, y - 10, 5.0, h + 20), "color": _acc(look, options),
                    "key": "playhead", "follow": {"x0": x, "span": total, "mode": "centre"}})
    return total


def filmstrip_full(look, texts, options):
    ops = []
    tp, width = look["tp"], 1792.0
    y = tp
    _kicker(ops, tp, y, 1100.0, look, options, nc._join(texts.up_next, texts.episode, texts.title, texts.mins).upper())
    nc._fmt(ops, (width - tp - 600, y, 600, 22), texts.starts + " {cd}", texts, 18, look, "starts_line", align="r",
            color=look["ink2"])
    y += 22 + 18
    tall = 128.0 if options.close else 101.0
    total = _strip(ops, tp, y + (tall - 101) / 2.0, 180.0, 101.0, 6.0, look, texts, options, 8)
    bx = width - tp - 222
    if not texts.strip and texts.plot and options.plot:
        left = tp + total + (20 if total else 0)
        ops.append({"t": "para", "rect": (left, y + 20, bx - left - 24, 66), "lines": 2, "text": texts.plot, "size": 20,
                    "color": look["ink2"]})
    nc._play(ops, bx, y, 222.0, 60.0 if options.close else 101.0, look, texts, options, label=texts.play_word)
    if options.close:
        cv._centred_button(ops, "close", bx, y + 68, 222.0, 60.0, look, cv._caps(texts.close, look), "cv_ic_close.png",
                           "close_label", options)
    y += tall + tp
    si.plate(ops, width, y)
    return cv.Drawing(width, y, ops=ops)


def filmstrip_compact(look, texts, options):
    ops = []
    pad = 12.0
    total = _strip(ops, pad, pad, 128.0, 72.0, 6.0, look, texts, options, 4)
    x = _play_and_x(ops, pad + total + (16 if total else 0), pad + 6, look, texts, options)
    width, height = x + pad, 72.0 + 2 * pad
    si.plate(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


def filmstrip_minimal(look, texts, options):
    ops = []
    pad = 8.0
    total = _strip(ops, pad, pad + 7.5, 80.0, 45.0, 6.0, look, texts, options, 3)
    x = pad + total + (10 if total else 0)
    wide = nc._play_width(look, texts, options, texts.play_word)
    nc._play(ops, x, pad, wide, 60.0, look, texts, options, label=texts.play_word, time=False)
    width, height = x + wide + pad, 60.0 + 2 * pad
    si.plate(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


# --- Letterbox -----------------------------------------------------------------------------------
def letterbox_full(look, texts, options):
    ops = []
    height = si.bar_height(texts.aspect)
    si._letter_base(ops, height)
    look = cv.bare_look(look)
    mid = height / 2.0
    x = 64.0
    ph = min(108.0, height - 12)
    if options.picture != "Off":
        nc._picture(ops, texts, cv.dataclasses.replace(options, picture="On"), (x, mid - ph / 2.0, round(ph * 16 / 9.0), ph),
                    shape="r")
        x += round(ph * 16 / 9.0) + 22
    _kicker(ops, x, mid - 32, 460.0, look, options, "", template=("%s · %s" % (texts.up_next, texts.starts_short)).upper()
            + " {cd}", texts=texts, color=WHITE_2)
    _text(ops, (x, mid - 6, 460, 38), nc._join(texts.episode, texts.title), 30, WHITE, bold=True, key="title")
    close_w = nc._cancel_width(look, texts, options) if options.close else 0.0
    wide = nc._play_width(look, texts, options, time=options.time)
    bx = 1920 - 64 - close_w - (look["gap"] if options.close else 0) - wide
    start = x + 480
    if bx - start > 260:
        _line(ops, start, mid - 3, bx - start - 60, 6.0, look, texts, options)
    nc._play(ops, bx, mid - 30, wide, 60.0, look, texts, options)
    if options.close:
        nc._cancel(ops, 1920 - 64 - close_w, mid - 30, 60.0, look, texts, options)
    return cv.Drawing(1920.0, height, ops=ops)


def letterbox_compact(look, texts, options):
    ops = []
    height = si.bar_height(texts.aspect, full=False)
    si._letter_base(ops, height)
    look = cv.bare_look(look)
    mid = height / 2.0
    right = 1920.0 - 64
    if options.close:
        nc._square_close(ops, right - 60, mid - 30, 60.0, 60.0, look, options, ghost=False)
        right -= 68
    wide = nc._play_width(look, texts, options, texts.play_word)
    nc._play(ops, right - wide, mid - 30, wide, 60.0, look, texts, options, label=texts.play_word, time=False)
    nc._fmt(ops, (right - wide - 20 - 600, mid - 14, 600, 28), "%s · %s {cd}" % (texts.title, texts.starts_short), texts, 21,
            look, "starts_line", align="r", color=WHITE_2)
    return cv.Drawing(1920.0, height, ops=ops)


def letterbox_minimal(look, texts, options):
    ops = []
    height = si.bar_height(texts.aspect, full=False)
    si._letter_base(ops, height)
    mid = height / 2.0
    template = "%s %s {cd} · OK" % (texts.next_word, texts.starts_short.lower())
    wide = cv.estimate(template.format(cd="0:00"), 24, True) + 60
    ops.append({"t": "button", "which": "skip", "rect": (1920 - 64 - wide, mid - 26, wide, 52.0), "bare": True})
    nc._fmt(ops, (1920 - 64 - wide, mid - 26, wide, 52), template, texts, 24, look, "lk", bold=True, align="r", color=WHITE)
    return cv.Drawing(1920.0, height, ops=ops)


# --- Caption -------------------------------------------------------------------------------------
def _caption(look, texts, options, template, size, line_w, hint):
    look = cv.bare_look(look)
    ops = []
    shown = template.format(cd="0:00", secs=texts.seconds)
    width = max(cv.estimate(shown, size, True) + 60, 640.0)
    height = size * 1.35
    ops.append({"t": "button", "which": "skip", "rect": (0, 0, width, height), "bare": True})
    nc._fmt(ops, (0, 0, width, height), template, texts, size, look, "lk", bold=True, align="c", color=WHITE, shadow=True)
    si.caption_mark(ops, "cv_ic_play.png", width, height, cv.estimate(shown, size, True), size, options)
    y = height + 10
    if line_w and options.progress != "Off":
        _line(ops, (width - line_w) / 2.0, y, line_w, 5.0, look, texts, options)
        y += 17
    if hint:
        _text(ops, (0, y, width, 28), hint, 20, WHITE_2, align="c", shadow=True)
        y += 30
    return cv.Drawing(width, y, ops=ops)


def caption_full(look, texts, options):
    template = "%s: %s · %s {cd} · OK" % (texts.next_word, texts.title, texts.starts_short.lower())
    return _caption(look, texts, options, template, 44, 420.0, texts.back_hint)


def caption_compact(look, texts, options):
    return _caption(look, texts, options, "%s: %s · OK" % (texts.next_word, texts.title), 34, 260.0, "")


def caption_minimal(look, texts, options):
    return _caption(look, texts, options, "%s · OK" % texts.next_word, 28, 0.0, "")


# --- Season map ----------------------------------------------------------------------------------
def _season(ops, x, y, w, h, look, texts, options, labels):
    """A block for each episode of the season: watched, playing now, next (framed), still to come."""
    season = tuple(texts.season or SAMPLE_SEASON)
    count = len(season)
    gap = 8.0 if count <= 16 else 4.0
    cell = (w - (count - 1) * gap) / float(count)
    fills = {"watched": (255, 255, 255, 107), "current": _acc(look, options), "next": (255, 255, 255, 41),
             "todo": (255, 255, 255, 41)}
    every = max(1, int(round(44.0 / max(1.0, cell + gap) + 0.49))) if labels else 0
    for i, (number, state) in enumerate(season):
        cx = x + i * (cell + gap)
        ops.append({"t": "rect", "rect": (cx, y, cell, h), "color": fills.get(state, fills["todo"])})
        if state == "next":
            for side in ((cx - 3, y - 3, cell + 6, 3.0), (cx - 3, y + h, cell + 6, 3.0), (cx - 3, y, 3.0, h),
                         (cx + cell, y, 3.0, h)):
                ops.append({"t": "rect", "rect": side, "color": WHITE})
        if labels and (state in ("current", "next") or (i % every == 0 and every == 1)):
            color = WHITE if state in ("current", "next") else (255, 255, 255, 128)
            _text(ops, (cx, y + h + 8, max(cell, 52.0), 22), "E%d" % number, 17, color)


def map_full(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    width = 1792.0
    x = 0.0
    if options.picture != "Off":
        nc._picture(ops, texts, cv.dataclasses.replace(options, picture="On"), (0, 0, 240.0, 135.0))
        x = 262.0
    _kicker(ops, x, 18, 700.0, look, options, texts.season_text.upper(), color=WHITE_2)
    _text(ops, (x, 46, 800, 38), nc._join(texts.episode_short, texts.title), 30, WHITE, bold=True, shadow=True, key="title")
    left = texts.left_text + " · " if texts.left_text else ""
    nc._fmt(ops, (x, 88, 800, 28), left + texts.starts_short.lower() + " {cd}", texts, 21, look, "starts_line", color=WHITE_2,
            shadow=True)
    close_w = nc._cancel_width(look, texts, options) if options.close else 0.0
    wide = nc._play_width(look, texts, options, time=options.time)
    bx = width - wide - (close_w + look["gap"] if options.close else 0)
    nc._play(ops, bx, 40.0, wide, 60.0, look, texts, options)
    if options.close:
        nc._cancel(ops, width - close_w, 40.0, 60.0, look, texts, options)
    _season(ops, 0.0, 163.0, width, 14.0, look, texts, options, True)
    return cv.Drawing(width, 209.0, ops=ops)


def map_compact(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    x = _play_and_x(ops, 0, 0, look, texts, options)
    _text(ops, (x + 18, 0, 500, 60), nc._join(texts.episode_short, texts.title), 21, WHITE, shadow=True, key="title")
    _season(ops, 0.0, 76.0, 900.0, 10.0, look, texts, options, False)
    return cv.Drawing(900.0, 89.0, ops=ops)


def map_minimal(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    wide = nc._play_width(look, texts, options, texts.next_word)
    nc._play(ops, 0, 0, wide, 60.0, look, texts, options, label=texts.next_word, time=False)
    _season(ops, 0.0, 73.0, 360.0, 6.0, look, texts, options, False)
    return cv.Drawing(360.0, 82.0, ops=ops)


# --- Logo card -----------------------------------------------------------------------------------
def _logo(ops, rect, texts, size):
    if texts.logo:
        ops.append({"t": "pic", "shape": "logo", "rect": rect, "src": texts.logo})
    else:
        _text(ops, rect, (texts.show or texts.title).upper(), size, WHITE, bold=True, shadow=True)


def logo_full(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    width = 520.0
    _logo(ops, (0, 0, width, 182.0), texts, 44)
    y = 182.0 + 22
    _text(ops, (0, y, 900, 50), nc._join(texts.episode, texts.title), 40, WHITE, bold=True, shadow=True, key="title")
    y += 52
    mins = texts.mins + " · " if texts.mins else ""
    nc._fmt(ops, (0, y, width, 28), mins + texts.starts_short.lower() + " {cd}", texts, 21, look, "starts_line", color=WHITE_2,
            shadow=True)
    y += 28 + 18
    _line(ops, 0, y, width, 6.0, look, texts, options)
    y += 6 + 18
    _buttons(ops, 0, y, width, look, texts, options, on_plate=False)
    return cv.Drawing(width, y + 60.0, ops=ops)


def logo_compact(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    _logo(ops, (0, 0, 240.0, 84.0), texts, 24)
    line = nc._join(texts.episode_short, texts.title)
    wide = cv.estimate(line, 21) + 16
    _text(ops, (264, 0, wide, 84), line, 21, WHITE_2, shadow=True, key="title")
    x = 264 + wide + 16
    play = nc._play_width(look, texts, options, texts.play_word, time=options.time)
    nc._play(ops, x, 12.0, play, 60.0, look, texts, options, label=texts.play_word, on_plate=False)
    return cv.Drawing(x + play, 84.0, ops=ops)


def logo_minimal(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    _logo(ops, (0, 6.0, 130.0, 48.0), texts, 16)
    wide = nc._play_width(look, texts, options, texts.play_word)
    nc._play(ops, 142.0, 0, wide, 60.0, look, texts, options, label=texts.play_word, time=False, on_plate=False)
    return cv.Drawing(142.0 + wide, 60.0, ops=ops)


# --- Big count -----------------------------------------------------------------------------------
def _count_value(texts):
    return str(texts.seconds or "0")


def _count_room(texts, height) -> float:
    """The figures' place: two figures at least, so that nothing moves while the seconds run down."""
    return si.digits_width("0" * max(2, len(_count_value(texts))), height)


def count_full(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    h = 230.0
    close_w = nc._cancel_width(look, texts, options) if options.close else 0.0
    play_w = max(200.0, nc._play_width(look, texts, options))
    line = cv._caps("%s %s" % (texts.title, texts.starts_short.lower()), look)
    width = max(_count_room(texts, h), play_w + (close_w + look["gap"] if options.close else 0), 520.0,
                min(1100.0, cv.estimate(line, 30, True) + 12))
    _text(ops, (0, 0, width, 40), line, 30, (255, 255, 255, 215),
          bold=True, align="r", shadow=True, key="title")
    si.digits(ops, width, 48.0, h, _count_value(texts), WHITE, key="secs_digits")
    y = 48 + h + 22
    nc._play(ops, width - play_w, y, play_w, 60.0, look, texts, options, time=False)
    if options.close:
        nc._cancel(ops, width - play_w - look["gap"] - close_w, y, 60.0, look, texts, options)
    return cv.Drawing(width, y + 60.0, ops=ops)


def _count_row(look, texts, options, h):
    ops = []
    look = cv.bare_look(look)
    room = _count_room(texts, h)
    si.digits(ops, room, 0, h, _count_value(texts), WHITE, key="secs_digits")
    wide = max(200.0, nc._play_width(look, texts, options))
    bh = min(60.0, max(48.0, h))
    nc._play(ops, room + 20, (h - bh) / 2.0, wide, bh, look, texts, options, time=False)
    return cv.Drawing(room + 20 + wide, max(h, bh), ops=ops)


def count_compact(look, texts, options):
    return _count_row(look, texts, options, 100.0)


def count_minimal(look, texts, options):
    return _count_row(look, texts, options, 60.0)


BUILDERS = {
    "NLanding": (landing_full, landing_compact, landing_minimal),
    "NFilm": (filmstrip_full, filmstrip_compact, filmstrip_minimal),
    "NLetter": (letterbox_full, letterbox_compact, letterbox_minimal),
    "NCaption": (caption_full, caption_compact, caption_minimal),
    "NSeason": (map_full, map_compact, map_minimal),
    "NLogo": (logo_full, logo_compact, logo_minimal),
    "NCount": (count_full, count_compact, count_minimal),
}
RULES = {
    "NLanding": {},
    "NFilm": {},
    ("NFilm", "Full"): {"band": True},
    "NLetter": {"flush": True, "shadow": False, "overlay": "None", "place": "Bottom", "zoom": 100},
    "NCaption": {"bare": True, "overlay": "None", "centre": True},
    "NSeason": {"bare": True, "overlay": "None"},
    ("NSeason", "Full"): {"bare": True, "overlay": "Band", "band": True},
    "NLogo": {"bare": True, "overlay": "Glow"},
    "NCount": {"bare": True, "overlay": "Glow"},
}


def register() -> None:
    for design, three in BUILDERS.items():
        nc.BUILDERS[design] = three
        for size, builder in zip(nc.SIZES, three):
            cv._BUILDERS[(design, size)] = builder
    cv.RULES.update(RULES)
