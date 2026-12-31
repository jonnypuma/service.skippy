# -*- coding: utf-8 -*-
"""Seven more drawn skip dialog designs (the mockups of round 4, 2026-11-29), registered into ``skip_canvas``.

Landing (where you'll land), Filmstrip, Letterbox, Caption, Map (the segment map), Logo (the show's logo) and
Count (a very large time left). Values are screen pixels of a 1920 x 1080 screen, as in ``skip_canvas``.
Imported at the end of ``skip_canvas``; no Kodi needed.
"""

from __future__ import annotations

import skip_canvas as cv

NAMES = (("Landing", "Where you'll land"), ("Filmstrip", "Filmstrip"), ("Letterbox", "Letterbox"), ("Caption", "Caption"),
         ("Map", "Segment map"), ("Logo", "Logo card"), ("Count", "Big count"), ("Edge", "Edge line"),
         ("Poster", "Poster card"))
NUMERAL_W = 0.62  # a digit picture's width for each pixel of its height
COLON_W = 0.30


# --- parts ---------------------------------------------------------------------------------------
def acc_of(look, options):
    return options.accent or look["acc"]


def text(ops, rect, value, size, color, bold=False, align="l", key=None, **more):
    op = {"t": "text", "rect": rect, "text": value, "size": size, "color": color, "align": align}
    if bold:
        op["bold"] = True
    if key:
        op["key"] = key
    op.update(more)
    ops.append(op)


def frame(ops, rect, src, dim=1.0, border=None):
    """A picture file (a frame of the video) placed as it is; ``dim`` darkens it, ``border`` frames it."""
    ops.append({"t": "frame", "rect": rect, "src": src, "dim": dim})
    if border:
        x, y, w, h = rect
        for side in ((x, y, w, 4.0), (x, y + h - 4.0, w, 4.0), (x, y, 4.0, h), (x + w - 4.0, y, 4.0, h)):
            ops.append({"t": "rect", "rect": side, "color": border})


def digits(ops, x_right, y, height, value, color, key="countdown", left=False):
    """The time left in large figures (pictures: a skin font this large would be blurred). ``x_right`` is the
    right edge, or the left edge with ``left``. Returns the width the figures take."""
    width = digits_width(value, height)
    ops.append({"t": "digits", "rect": (x_right if left else x_right - width, y, width, height), "text": value,
                "color": color, "key": key, "right": not left})
    return width


def digits_width(value, height) -> float:
    return sum((COLON_W if ch == ":" else NUMERAL_W) * height for ch in str(value or "0"))


def button(ops, which, x, y, w, h, look, label, icon, options, time="", on_plate=True):
    cv._button(ops, which, x, y, w, h, look, label, icon, which + "_label", options, time=time, on_plate=on_plate)


def skip_button(ops, x, y, w, h, look, texts, options, time=True, label=None, on_plate=True):
    button(ops, "skip", x, y, w, h, look, cv._caps(label or texts.skip, look), "cv_ic_skip.png", options,
           time=texts.duration if time else "", on_plate=on_plate)


def centred_skip(ops, x, y, w, h, look, texts, options, label=None):
    cv._centred_button(ops, "skip", x, y, w, h, look, cv._caps(label or texts.skip, look), "cv_ic_skip.png", "skip_label",
                       options)


def close_button(ops, x, y, w, h, look, texts, options, on_plate=True):
    button(ops, "close", x, y, w, h, look, cv._caps(texts.close, look), "cv_ic_close.png", options, on_plate=on_plate)


def close_width(look, texts, options) -> float:
    return 48 + cv.estimate(cv._caps(texts.close, look), 24, True) + (36 if options.icons else 0)


def square_close(ops, x, y, size, look, options):
    ops.append({"t": "button", "which": "close", "rect": (x, y, size, size)})
    ops.append({"t": "img", "tex": "cv_ic_close.png", "rect": (x + (size - 22) / 2.0, y + (size - 22) / 2.0, 22, 22),
                "ink": "close", "key": "close_icon"})


def skip_width(look, texts, options, time=True, label=None) -> float:
    width = 48 + cv.estimate(cv._caps(label or texts.skip, look), 24, True) + (36 if options.icons else 0)
    if time and texts.duration:
        width += cv.estimate(texts.duration, 24) + 34
    return width + 8


def progress(ops, x, y, w, h, look, texts, options, color=None):
    if options.progress != "Off":
        cv._line(ops, (x, y, w, h), look, color or acc_of(look, options), texts.percent)


def plate(ops, width, height):
    ops.insert(0, {"t": "slot", "slot": "plate", "rect": (0, 0, width, height)})


def heading(texts, look) -> str:
    return "%s %s" % (cv._caps(texts.ending, look), texts.countdown)


def ends_line(texts, look) -> str:
    return cv._caps("%s %s" % (texts.ends_in, texts.countdown), look)


# --- Where you'll land ---------------------------------------------------------------------------
def landing_full(look, texts, options):
    ops = []
    width, tp, pad, gap = 720.0, look["tp"], look["pad"], look["gap"]
    acc = acc_of(look, options)
    y = tp
    ops.append({"t": "img", "tex": "cv_dot.png", "rect": (tp, y + 5, 10, 10), "color": acc})
    text(ops, (tp + 19, y, width - 2 * tp - 19, 24), heading(texts, look), 18, look["ink2"], bold=True, key="heading")
    y += 24 + 14
    if texts.land_thumb:
        frame(ops, (tp, y, 360.0, 203.0), texts.land_thumb)
        x = tp + 360 + 24
    else:
        x = tp
    land_h = 203.0 if texts.land_thumb else 120.0
    text(ops, (x, y + 8, width - x - tp, 28), cv._caps(texts.land_word, look), 22, look["ink3"])
    text(ops, (x, y + 40, width - x - tp, 64), texts.nested_time or texts.range, 54, look["ink"], bold=True, key="land")
    if texts.duration:
        text(ops, (x, y + 108, width - x - tp, 28), cv._caps("%s %s" % (texts.skips_word, texts.duration), look), 20,
             look["ink2"])
    y += land_h + 14
    progress(ops, tp, y, width - 2 * tp, 6.0, look, texts, options)
    y += 6 + 16
    bh = 60.0
    close_w = close_width(look, texts, options) if options.close else 0.0
    skip_w = width - 2 * pad - (close_w + gap if options.close else 0)
    centred_skip(ops, pad, y, skip_w, bh, look, texts, options)
    if options.close:
        close_button(ops, width - pad - close_w, y, close_w, bh, look, texts, options)
    y += bh + pad
    plate(ops, width, y)
    return cv.Drawing(width, y, ops=ops)


def landing_compact(look, texts, options):
    ops = []
    pad, gap = 12.0, 16.0
    x = pad
    if texts.land_thumb:
        frame(ops, (x, pad, 176.0, 99.0), texts.land_thumb)
        x += 176 + gap
    label = "%s %s" % (cv._caps(texts.lands_word, look), texts.nested_time)
    wide = cv.estimate(label, 21) + 16
    text(ops, (x, pad, wide, 99.0), label, 21, look["ink2"], key="land")
    x += wide + 8
    sw = skip_width(look, texts, options, label=texts.skip_word)
    skip_button(ops, x, pad + 19, sw, 60.0, look, texts, options, label=texts.skip_word)
    x += sw
    if options.close:
        x += 8
        square_close(ops, x, pad + 19, 60.0, look, options)
        x += 60
    width, height = x + pad, 99.0 + 2 * pad
    plate(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


def landing_minimal(look, texts, options):
    ops = []
    pad = 8.0
    h = 84.0
    thumb = 121.0 if texts.land_thumb else 0.0
    sw = skip_width(look, texts, options, time=False)
    width = pad + (thumb + 6 if thumb else 0) + sw + pad
    ops.append({"t": "button", "which": "skip", "rect": (0, 0, width, h)})
    x = pad
    if thumb:
        frame(ops, (x, pad, thumb, 68.0), texts.land_thumb)
        x += thumb + 6
    text(ops, (x, 0, width - x - pad, h), cv._caps(texts.skip, look), 24, None, bold=True, align="c",
         key="skip_label", ink="skip")
    ops[-1].pop("color", None)
    return cv.Drawing(width, h, ops=ops)


# --- Filmstrip -----------------------------------------------------------------------------------
def _strip(ops, x, y, w, h, gap, look, texts, options, count):
    """``count`` frames across the segment, the last one (framed) where Skip lands, and the playhead over
    them. Without frames a thick line stands in. Returns the width."""
    total = count * w + (count - 1) * gap
    shots = list(texts.strip or ())
    if shots:
        if len(shots) > count:
            shots = [shots[int(round(i * (len(shots) - 1) / float(count - 1)))] for i in range(count)]
        for i, src in enumerate(shots[:count]):
            passed = (i + 1) / float(count) * 100.0 <= texts.percent and i < count - 1
            frame(ops, (x + i * (w + gap), y, w, h), src, dim=0.45 if passed else 1.0,
                  border=look["ink"] if i == count - 1 else None)
    else:
        ops.append({"t": "rect", "rect": (x, y + h / 2.0 - 6, total, 12.0), "color": look["track"]})
        ops.append({"t": "rect", "rect": (x + total - w, y + h / 2.0 - 6, w, 12.0), "color": look["ink2"]})
    if options.progress != "Off":
        head = x + total * texts.percent / 100.0
        ops.append({"t": "rect", "rect": (head - 2.5, y - 10, 5.0, h + 20), "color": acc_of(look, options),
                    "key": "playhead", "follow": {"x0": x, "span": total, "mode": "centre"}})
    return total


def filmstrip_full(look, texts, options):
    ops = []
    tp = look["tp"]
    width = 1792.0
    acc = acc_of(look, options)
    y = tp
    ops.append({"t": "img", "tex": "cv_dot.png", "rect": (tp, y + 5, 10, 10), "color": acc})
    text(ops, (tp + 19, y, 700, 22), ("%s · %s" % (texts.kicker, texts.range)).upper(), 16, look["ink2"], bold=True)
    text(ops, (width - tp - 700, y, 700, 22), heading(texts, look), 18, look["ink2"], align="r", key="heading")
    y += 22 + 18
    tall = 128.0 if options.close else 101.0
    total = _strip(ops, tp, y + (tall - 101) / 2.0, 180.0, 101.0, 6.0, look, texts, options, 8)
    x = tp + total + 20
    bw = width - x - tp
    skip_button(ops, x, y, bw, 60.0 if options.close else 101.0, look, texts, options)
    if options.close:
        cv._centred_button(ops, "close", x, y + 68, bw, 60.0, look, cv._caps(texts.close, look), "cv_ic_close.png",
                           "close_label", options)
    y += tall + tp
    plate(ops, width, y)
    return cv.Drawing(width, y, ops=ops)


def filmstrip_compact(look, texts, options):
    ops = []
    pad = 12.0
    total = _strip(ops, pad, pad, 128.0, 72.0, 6.0, look, texts, options, 4)
    x = pad + total + 16
    sw = skip_width(look, texts, options, label=texts.skip_word)
    skip_button(ops, x, pad + 6, sw, 60.0, look, texts, options, label=texts.skip_word)
    x += sw
    if options.close:
        square_close(ops, x + 8, pad + 6, 60.0, look, options)
        x += 68
    width, height = x + pad, 72.0 + 2 * pad
    plate(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


def filmstrip_minimal(look, texts, options):
    ops = []
    pad = 8.0
    total = _strip(ops, pad, pad + 7.5, 80.0, 45.0, 6.0, look, texts, options, 3)
    x = pad + total + 10
    sw = skip_width(look, texts, options, time=False, label=texts.skip_word)
    skip_button(ops, x, pad, sw, 60.0, look, texts, options, time=False, label=texts.skip_word)
    width, height = x + sw + pad, 60.0 + 2 * pad
    plate(ops, width, height)
    return cv.Drawing(width, height, ops=ops)


# --- Letterbox -----------------------------------------------------------------------------------
def bar_height(aspect, full=True) -> float:
    """The height of the black bar under a picture wider than the screen; a slim bar of its own otherwise."""
    try:
        aspect = float(aspect)
    except (TypeError, ValueError):
        aspect = 0.0
    if aspect > 1.79:
        found = (1080.0 - 1920.0 / aspect) / 2.0
        if found >= 80.0:
            return round(found)
    return 120.0 if full else 100.0


def _letter_base(ops, height):
    # a slot of the skin file: what is made in Python would lie over the buttons' plates and hide them
    ops.append({"t": "pic", "shape": "back", "rect": (0.0, 0.0, 1920.0, height), "src": "cv_black.png", "own_shade": True})


def letterbox_full(look, texts, options):
    ops = []
    height = bar_height(texts.aspect)
    _letter_base(ops, height)
    look = cv.bare_look(look)
    acc = acc_of(look, options)
    mid = height / 2.0
    ops.append({"t": "img", "tex": "cv_dot.png", "rect": (64, mid - 24, 10, 10), "color": acc})
    text(ops, (83, mid - 30, 300, 22), texts.kicker.upper(), 16, (255, 255, 255, 160), bold=True)
    text(ops, (64, mid - 4, 330, 36), ends_line(texts, look), 28, (255, 255, 255, 255), bold=True, key="ends_line")
    bh = 60.0
    close_w = close_width(look, texts, options) if options.close else 0.0
    sw = skip_width(look, texts, options)
    x = 1920 - 64 - close_w - (look["gap"] if options.close else 0) - sw
    progress(ops, 420.0, mid - 3, max(200.0, x - 420.0 - 60.0), 6.0, look, texts, options)
    skip_button(ops, x, mid - bh / 2.0, sw, bh, look, texts, options)
    if options.close:
        close_button(ops, 1920 - 64 - close_w, mid - bh / 2.0, close_w, bh, look, texts, options)
    return cv.Drawing(1920.0, height, ops=ops)


def letterbox_compact(look, texts, options):
    ops = []
    height = bar_height(texts.aspect, full=False)
    _letter_base(ops, height)
    look = cv.bare_look(look)
    mid = height / 2.0
    bh = 60.0
    right = 1920.0 - 64
    if options.close:
        square_close(ops, right - bh, mid - bh / 2.0, bh, look, options)
        right -= bh + 8
    sw = skip_width(look, texts, options, time=False, label=texts.skip_word)
    skip_button(ops, right - sw, mid - bh / 2.0, sw, bh, look, texts, options, time=False, label=texts.skip_word)
    text(ops, (right - sw - 20 - 500, mid - 14, 500, 28), ends_line(texts, look), 21, (255, 255, 255, 180), align="r",
         key="ends_line")
    return cv.Drawing(1920.0, height, ops=ops)


def letterbox_minimal(look, texts, options):
    ops = []
    height = bar_height(texts.aspect, full=False)
    _letter_base(ops, height)
    mid = height / 2.0
    label = "%s · OK" % texts.skip
    wide = cv.estimate(label, 24, True) + 40
    ops.append({"t": "button", "which": "skip", "rect": (1920 - 64 - wide, mid - 26, wide, 52.0), "bare": True})
    text(ops, (1920 - 64 - wide, mid - 26, wide, 52), label, 24, (255, 255, 255, 255), bold=True, align="r")
    return cv.Drawing(1920.0, height, ops=ops)


# --- Caption -------------------------------------------------------------------------------------
def caption_mark(ops, picture, width, height, text_w, size, options):
    """The skip or play mark just before a centred line."""
    if not options.icons:
        return
    side = round(size * 0.6)
    ops.append({"t": "img", "tex": picture, "rect": (max(0.0, (width - text_w * 0.87) / 2.0 - side - 8), (height - side) / 2.0,
                                                    side, side), "color": (255, 255, 255, 255), "shadow": True})


def _caption(look, texts, options, label, size, line_w, hint):
    look = cv.bare_look(look)
    ops = []
    width = max(cv.estimate(label, size, True) + 60, 640.0)
    height = size * 1.35
    ops.append({"t": "button", "which": "skip", "rect": (0, 0, width, height), "bare": True})
    text(ops, (0, 0, width, height), label, size, (255, 255, 255, 255), bold=True, align="c", shadow=True)
    caption_mark(ops, "cv_ic_skip.png", width, height, cv.estimate(label, size, True), size, options)
    y = height + 10
    if line_w and options.progress != "Off":
        progress(ops, (width - line_w) / 2.0, y, line_w, 5.0, look, texts, options)
        y += 5 + 12
    if hint:
        text(ops, (0, y, width, 28), "%s · %s" % (texts.back_closes, texts.countdown), 20, (255, 255, 255, 190),
             align="c", key="back_line", shadow=True)
        y += 30
    return cv.Drawing(width, y, ops=ops)


def caption_full(look, texts, options):
    return _caption(look, texts, options, "%s · OK" % texts.skip, 44, 420.0, True)


def caption_compact(look, texts, options):
    return _caption(look, texts, options, "%s · OK" % texts.skip, 34, 260.0, False)


def caption_minimal(look, texts, options):
    return _caption(look, texts, options, "%s · OK" % texts.skip_word, 28, 0.0, False)


# --- Segment map ---------------------------------------------------------------------------------
SAMPLE_SEGMENTS = ((0.0, 0.016, (127, 180, 255, 255), "Recap", False), (0.016, 0.044, (232, 176, 75, 255), "Intro", True),
                   (0.30, 0.33, (255, 92, 108, 255), "Commercial", False), (0.91, 1.0, (180, 148, 255, 255), "Credits", False))


def _map(ops, x, y, w, h, look, texts, options, labels):
    segments = texts.segments or SAMPLE_SEGMENTS
    ops.append({"t": "rect", "rect": (x, y, w, h), "color": (255, 255, 255, 46)})
    current = None
    placed_right = {False: -1e9, True: -1e9}  # where the last word below / above ends
    for start, end, color, name, now in segments:
        sx, sw = x + w * start, max(4.0, w * (end - start))
        ops.append({"t": "rect", "rect": (sx, y, sw, h), "color": color[:3] + (255 if now else 108,)})
        if now:
            current = (sx, sw)
        if labels and name:
            wide = cv.estimate(name, 17) + 30
            above = sx < placed_right[False]  # too close to the word before it: it goes above the line
            if above and sx < placed_right[True]:
                continue
            placed_right[above] = sx + wide
            text(ops, (sx, y - 28 if above else y + h + 6, max(wide, 70), 22), name, 17, color[:3] + (255,))
    if current and options.progress != "Off":
        sx, sw = current
        head = sx + sw * texts.percent / 100.0
        ops.append({"t": "rect", "rect": (head - 2.5, y - 9, 5.0, h + 18), "color": (255, 255, 255, 255),
                    "key": "playhead", "follow": {"x0": sx, "span": sw, "mode": "centre"}})


def _map_row(ops, look, texts, options, y, h):
    sw = skip_width(look, texts, options)
    skip_button(ops, 0, y, sw, h, look, texts, options)
    x = sw + 12
    if options.close:
        square_close(ops, x, y, h, look, options)
        x += h + 12
    return x


def map_full(look, texts, options):
    ops = []
    width = 1792.0
    look = cv.bare_look(look)
    x = _map_row(ops, look, texts, options, 0.0, 60.0)
    text(ops, (x + 8, 0, 900, 60), heading(texts, look), 21, (255, 255, 255, 210), key="heading", shadow=True)
    _map(ops, 0.0, 92.0, width, 14.0, look, texts, options, True)
    return cv.Drawing(width, 134.0, ops=ops)


def map_compact(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    _map_row(ops, look, texts, options, 0.0, 60.0)
    _map(ops, 0.0, 74.0, 900.0, 10.0, look, texts, options, False)
    return cv.Drawing(900.0, 86.0, ops=ops)


def map_minimal(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    sw = skip_width(look, texts, options, time=False, label=texts.skip_word)
    skip_button(ops, 0, 0, sw, 60.0, look, texts, options, time=False, label=texts.skip_word)
    _map(ops, 0.0, 72.0, 360.0, 6.0, look, texts, options, False)
    return cv.Drawing(360.0, 80.0, ops=ops)


# --- Logo card -----------------------------------------------------------------------------------
def _logo(ops, rect, texts, look, size):
    x, y, w, h = rect
    if texts.logo:
        ops.append({"t": "pic", "shape": "logo", "rect": rect, "src": texts.logo})
    else:
        text(ops, rect, texts.title.upper() or texts.kicker.upper(), size, (255, 255, 255, 255), bold=True, shadow=True)


def logo_full(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    width = 520.0
    _logo(ops, (0, 0, width, 182.0), texts, look, 44)
    y = 182.0 + 26
    progress(ops, 0, y, width, 6.0, look, texts, options)
    y += 6 + 18
    bh = 60.0
    close_w = close_width(look, texts, options) if options.close else 0.0
    skip_button(ops, 0, y, width - (close_w + look["gap"] if options.close else 0), bh, look, texts, options, on_plate=False)
    if options.close:
        close_button(ops, width - close_w, y, close_w, bh, look, texts, options, on_plate=False)
    return cv.Drawing(width, y + bh, ops=ops)


def logo_compact(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    sw = skip_width(look, texts, options)
    _logo(ops, (0, 0, 240.0, 84.0), texts, look, 24)
    skip_button(ops, 264.0, 12.0, sw, 60.0, look, texts, options, on_plate=False)
    return cv.Drawing(264.0 + sw, 84.0, ops=ops)


def logo_minimal(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    sw = skip_width(look, texts, options, time=False)
    _logo(ops, (0, 6.0, 130.0, 48.0), texts, look, 16)
    skip_button(ops, 142.0, 0, sw, 60.0, look, texts, options, time=False, on_plate=False)
    return cv.Drawing(142.0 + sw, 60.0, ops=ops)


# --- Big count -----------------------------------------------------------------------------------
def count_full(look, texts, options):
    ops = []
    look = cv.bare_look(look)
    value = texts.countdown or "0:00"
    bh, h = 60.0, 230.0
    close_w = close_width(look, texts, options) if options.close else 0.0
    sw = max(200.0, skip_width(look, texts, options, time=False, label=texts.skip_word))
    row = sw + (close_w + look["gap"] if options.close else 0)
    width = max(digits_width("0:00", h), row, 520.0)
    text(ops, (0, 0, width, 40), cv._caps(texts.ending, look), 30, (255, 255, 255, 215), bold=True, align="r", shadow=True)
    digits(ops, width, 48.0, h, value, (255, 255, 255, 255))
    y = 48 + h + 22
    centred_skip(ops, width - sw, y, sw, bh, look, texts, options, label=texts.skip_word)
    if options.close:
        close_button(ops, width - sw - look["gap"] - close_w, y, close_w, bh, look, texts, options)
    return cv.Drawing(width, y + bh, ops=ops)


def _count_row(look, texts, options, h):
    ops = []
    look = cv.bare_look(look)
    value = texts.countdown or "0:00"
    sw = skip_width(look, texts, options, time=False, label=texts.skip_word)
    wide = digits_width("0:00", h)
    digits(ops, wide, 0, h, value, (255, 255, 255, 255))
    bh = min(60.0, max(48.0, h))
    sw = max(200.0, sw)
    centred_skip(ops, wide + 20, (h - bh) / 2.0, sw, bh, look, texts, options, label=texts.skip_word)
    return cv.Drawing(wide + 20 + sw, max(h, bh), ops=ops)


def count_compact(look, texts, options):
    return _count_row(look, texts, options, 100.0)


def count_minimal(look, texts, options):
    return _count_row(look, texts, options, 60.0)


# --- Edge line -----------------------------------------------------------------------------------
def _edge(look, texts, options, bar, size, tail):
    """No panel: a line along the whole foot of the screen that drains, with a word at its end."""
    look = cv.bare_look(look)
    ops = []
    row = size * 1.5
    height = row + 8 + bar
    after = "%s · OK" % texts.countdown if tail == "time" else tail
    after_w = cv.estimate(after, size * 0.8) + 16 if after else 0.0
    word = cv._caps(texts.skip, look)
    word_w = cv.estimate(word, size, True) + 16
    right = 1920.0 - 42
    left = right - after_w - word_w
    ops.append({"t": "button", "which": "skip", "rect": (left - 12, 0.0, word_w + after_w + 24, row), "bare": True})
    text(ops, (left, 0.0, word_w, row), word, size, (255, 255, 255, 255), bold=True, shadow=True, key="skip_label")
    if after:
        if tail == "time":
            ops.append({"t": "text", "rect": (right - after_w, 0.0, after_w, row), "text": after, "size": size * 0.8,
                        "color": (255, 255, 255, 235), "align": "r", "shadow": True, "key": "countdown_edge",
                        "fmt": "{cd} · OK"})
        else:
            text(ops, (right - after_w, 0.0, after_w, row), after, size * 0.8, (255, 255, 255, 235), align="r", shadow=True)
    if options.progress != "Off":
        cv._line(ops, (0.0, row + 8, 1920.0, bar), {"track": (0, 0, 0, 115)}, acc_of(look, options), texts.percent)
    return cv.Drawing(1920.0, height, ops=ops)


def edge_full(look, texts, options):
    return _edge(look, texts, options, 10.0, 30, "time")


def edge_compact(look, texts, options):
    return _edge(look, texts, options, 6.0, 23, "OK")


def edge_minimal(look, texts, options):
    return _edge(look, texts, options, 3.0, 18, "")


# --- Poster card ---------------------------------------------------------------------------------
def _with_poster(found, texts, pad, indent=0.0):
    """The Stack card with the poster of the show (or film) down its left side, as tall as the card allows.
    8.36.3: the Poster card of earlier versions was a skin file of its own; drawn, it takes every option.
    ``indent``: how much further in it stands on a card with round ends, so that its corners stay on the card."""
    import canvas_extras

    height = float(found.height)
    # a look whose buttons run from edge to edge: over the foot of the card (the poster stands above them), or, in the
    # small forms, down its whole height (the poster stands beside them). Never under the Skip button.
    edge = [op for op in found.ops if op["t"] == "button" and op["rect"][0] < 1.0]
    foot = min([op["rect"][1] for op in edge if op["rect"][1] > 0.0] or [height])
    tall = max(24.0, foot - 2 * pad)
    wide = round(tall * 2.0 / 3.0)
    room = wide + pad + indent
    beside = []
    if any(op["rect"][1] <= 0.0 for op in edge):
        room += pad
        beside = [op for op in found.ops if op["t"] in ("button", "fillslot") and op["rect"][0] < 1.0]
    ops = found.ops
    found.ops = [op for op in ops if not any(op is other for other in beside)]
    canvas_extras.room_beside(found, 1.0, room)  # the panel (at 0) grows, everything on it moves over
    for op in beside:
        canvas_extras._move(op, dx=room)
    found.ops = ops
    found.ops.append({"t": "pic", "shape": "p", "rect": (pad + indent, pad, wide, tall), "src": getattr(texts, "poster", "") or ""})
    return found


def poster_full(look, texts, options):
    return _with_poster(cv.stack_full(look, texts, options), texts, 16.0)


def _round_ends(look, options) -> float:
    return 7.0 if look["r"] > 0 and options.look != "hc" else 0.0


def poster_compact(look, texts, options):
    return _with_poster(cv.stack_compact(look, texts, options), texts, 10.0, _round_ends(look, options))


def poster_minimal(look, texts, options):
    return _with_poster(cv.stack_minimal(look, texts, options), texts, 7.0, _round_ends(look, options))


BUILDERS = {
    "Poster": (poster_full, poster_compact, poster_minimal),
    "Edge": (edge_full, edge_compact, edge_minimal),
    "Landing": (landing_full, landing_compact, landing_minimal),
    "Filmstrip": (filmstrip_full, filmstrip_compact, filmstrip_minimal),
    "Letterbox": (letterbox_full, letterbox_compact, letterbox_minimal),
    "Caption": (caption_full, caption_compact, caption_minimal),
    "Map": (map_full, map_compact, map_minimal),
    "Logo": (logo_full, logo_compact, logo_minimal),
    "Count": (count_full, count_compact, count_minimal),
}
RULES = {
    "Filmstrip": {},
    ("Filmstrip", "Full"): {"band": True},
    # the black bar: across the whole screen, at its foot, never zoomed
    "Letterbox": {"flush": True, "shadow": False, "overlay": "None", "place": "Bottom", "zoom": 100},
    "Caption": {"bare": True, "overlay": "None", "centre": True},
    "Map": {"bare": True, "overlay": "None"},
    ("Map", "Full"): {"bare": True, "overlay": "Band", "band": True},
    "Logo": {"bare": True, "overlay": "Glow"},
    "Count": {"bare": True, "overlay": "Glow"},
    # along the very foot of the screen, never zoomed
    "Edge": {"bare": True, "flush": True, "shadow": False, "overlay": "None", "place": "Bottom", "zoom": 100},
}


def register() -> None:
    for name, (full, compact, minimal) in BUILDERS.items():
        cv._BUILDERS[(name, "Full")] = full
        cv._BUILDERS[(name, "Compact")] = compact
        cv._BUILDERS[(name, "Minimal")] = minimal
    cv.RULES.update(RULES)
    have = tuple(code for code, _name in cv.DESIGNS)
    cv.DESIGNS = cv.DESIGNS + tuple(pair for pair in NAMES if pair[0] not in have)
