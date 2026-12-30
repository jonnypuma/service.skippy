# -*- coding: utf-8 -*-
"""The extras a user can switch on, put into any drawn design after it is built (mockups of round 5).

A design knows nothing of them: ``apply`` makes room in its drawing and sets the parts there: lines over the
buttons (when an episode ends, the season, rating stars, time saved), a Stop after next button, a premiere or
finale mark, and in the small forms a few words after the time. Values are the design's own (1920 x 1080 screen),
before it is placed. No Kodi needed.
"""

from __future__ import annotations

from dataclasses import dataclass

# designs whose parts stand side by side: a line goes over them, not between a text and the buttons
ABOVE = ("NFilm", "Filmstrip", "NLetter", "Letterbox", "NCaption", "Caption", "NSeason", "Map", "Split", "NQueue_c",
         "NIsland", "NTicket", "NFrame", "NBoard", "NPage", "Island", "Ticket", "Frame",
         "NTape", "NSlate", "NMarquee", "NComic", "NPhoto", "NBrush", "Tape", "Slate", "Marquee", "Comic", "Photo", "Brush", "Slant")
# designs that write in letters of their own: their small forms have the extras in a line over them (or under them)
LINED = ("Tape", "Slate", "Marquee", "Comic", "Photo", "Ribbon", "Cam", "Brush", "Slant",
         "NTape", "NSlate", "NMarquee", "NComic", "NPhoto", "NRibbon", "NCam", "NBrush", "NSlant", "NFront")
# those that say "Next" there, or "Finale" for the last of a season; the others have the mark in that line
SAY_NEXT = (("NTape", "Minimal"), ("NSlate", "Minimal"), ("NComic", "Compact"), ("NRibbon", "Compact"), ("NBrush", "Minimal"),
            ("NSlant", "Minimal"))
BAND = ("NBand", "Band")
STACKED = ("NRail", "Rail")  # narrow and high: everything one under the other
RIGHT = ("NFloat", "Float", "Count", "NCount")
WIDE = 1500.0  # a drawing this wide spans the screen: it cannot grow to the right
WHOLE = 1000.0  # a drawing this high fills the screen: it grows upwards, its buttons stay
STAR_ON, STAR_OFF = (232, 176, 75, 255), (255, 255, 255, 62)
BACKGROUNDS = ("slot", "rect", "pic", "img", "fillslot")


@dataclass
class Extras:
    """What is switched on, already worded. Empty parts are left out."""

    rows: tuple = ()  # Full: ``("text", words)`` | ``("season", states, words)`` | ``("stars", question, hint)``
    head: tuple = ()  # Full: lines like those, over everything else in the design
    mark: str = ""  # premiere or finale
    stop: str = ""  # the label of the Stop after next button
    suffix: str = ""  # Compact and Minimal: the words after the time
    short: str = ""  # a square button with one word on it: that word instead
    stars: int = -1  # the rating shown, 0 to 5; -1 none
    small_stars: bool = False  # Compact: stars before the button
    before: str = ""  # Compact: a few words before the button

    def any(self) -> bool:
        return bool(self.rows or self.head or self.mark or self.stop or self.suffix or self.short or self.small_stars or self.before)


def _first(ops, kind, which=None):
    return next((op for op in ops if op["t"] == kind and (which is None or op.get("which") == which)), None)


def _spans(op) -> bool:
    """A part that may grow with the room made in it (a plate, a shade, a bar's track); a text or a dot moves."""
    if op.get("live"):
        return False  # a letter of the Title card, the leader: it has the size it has
    if op["t"] == "slot" or op["t"] == "fillslot":
        return True
    if op["t"] == "pic":
        return op.get("shape") in ("card", "back")
    return op["t"] in ("rect", "img") and min(op["rect"][2], op["rect"][3]) > 40


def _move(op, dx=0.0, dy=0.0, dw=0.0, dh=0.0):
    x, y, w, h = op["rect"]
    op["rect"] = (x + dx, y + dy, w + dw, h + dh)
    if "pivot" in op:
        op["pivot"] = (op["pivot"][0] + dx, op["pivot"][1] + dy)
    if "track" in op:
        tx, ty, tw, th = op["track"]
        op["track"] = (tx + dx, ty + dy, tw + dw, th + dh)
    if "follow" in op and dx:
        follow = dict(op["follow"])
        follow["x0"] += dx
        if "end" in follow:
            follow["end"] += dx
        op["follow"] = follow


def room_below(found, y0, height) -> None:
    """Everything from ``y0`` down moves down; what spans that line grows."""
    for op in found.ops:
        if op.get("abs") or op["t"] == "video":
            continue
        _x, y, _w, h = op["rect"]
        if y >= y0 - 0.5:
            _move(op, dy=height)
        elif y + h > y0 + 0.5 and _spans(op):
            _move(op, dh=height)
    found.height += height


def room_on_top(found, plate, height) -> None:
    """A card whose picture lies against its upper edge: the card grows, everything in it moves down."""
    for op in found.ops:
        if op.get("abs") or op["t"] == "video":
            continue
        _x, y, _w, h = op["rect"]
        if op is plate or (y < 0.5 and h > found.height - 1.0 and _spans(op)):
            _move(op, dh=height)
        else:
            _move(op, dy=height)
    found.height += height


def room_above(found, y0, height) -> None:
    """Whole-screen designs: what stands over ``y0`` moves up, the buttons stay where they are."""
    for op in found.ops:
        if op.get("abs") or op["t"] == "video":
            continue
        _x, y, _w, h = op["rect"]
        if y < y0 - 0.5 and h < WHOLE * 0.8 and not (op["t"] == "slot" and op.get("slot") == "back_shade"):
            _move(op, dy=-height)


def lift_words(found, y0, height, left, right, slack=1.0) -> None:
    """Whole-screen designs with their words in a column: those over ``y0`` move up, and nothing beside them."""
    for op in found.ops:
        x, y, w, h = op["rect"]
        if not op.get("abs") and y < y0 - 0.5 and x >= left - slack and x + w <= right + slack and h < WHOLE * 0.8:
            _move(op, dy=-height)


def room_beside(found, x0, width) -> None:
    """Everything from ``x0`` to the right moves right; what spans that line grows."""
    for op in found.ops:
        if op.get("abs") or op["t"] == "video":
            continue
        x, _y, w, _h = op["rect"]
        if x >= x0 - 0.5:
            _move(op, dx=width)
        elif x + w > x0 + 0.5 and (_spans(op) or op["t"] == "button"):
            _move(op, dw=width)
    found.width += width


def room_before(found, at, y, height, width) -> None:
    """A design as wide as the screen: what stands before ``at`` in the same row moves left instead."""
    for op in found.ops:
        if op.get("abs") or op["t"] == "video":
            continue
        x, oy, w, h = op["rect"]
        if oy + h <= y or oy >= y + height or w >= found.width * 0.8:
            continue
        holds = x < at - 0.5 and x + w >= at - 0.5 and op["t"] == "button"
        if holds:
            _move(op, dx=-width, dw=width)
        elif x + w <= at + 0.5 and x > found.width * 0.5:
            _move(op, dx=-width)


def _text(rect, value, size, color, shadow, align="l", bold=False, key=None):
    op = {"t": "text", "rect": rect, "text": value, "size": size, "color": color, "align": align}
    if bold:
        op["bold"] = True
    if shadow:
        op["shadow"] = True
    if key:
        op["key"] = key
    return op


def star_ops(x, y, side, gap, value, key="star", ink=(255, 255, 255)) -> list:
    """Five stars. ``ink``: the colour of the words round them; an empty star is a shade of it."""
    off = tuple(ink[:3]) + (STAR_OFF[3],)
    return [{"t": "img", "tex": "cv_ic_star.png", "rect": (x + i * (side + gap), y, side, side), "off": off,
             "color": STAR_ON if i < value else off, "key": "%s%d" % (key, i)} for i in range(5)]


def _frame_ops(x, y, w, h, ink=(255, 255, 255)) -> list:
    """The focus around the stars: four thin sides, unseen until the stars have it."""
    sides = ((x, y, w, 3.0), (x, y + h - 3.0, w, 3.0), (x, y, 3.0, h), (x + w - 3.0, y, 3.0, h))
    return [{"t": "rect", "rect": side, "color": tuple(ink[:3]) + (255,), "key": "rate_frame%d" % i, "hidden": True}
            for i, side in enumerate(sides)]


def _season_ops(x, y, width, states, look) -> list:
    count = max(1, len(states))
    gap = 4.0 if count <= 16 else 2.0
    cell = (width - (count - 1) * gap) / float(count)
    ink = tuple(look["ink"][:3])  # (a light card: dark blocks)
    colors = {"watched": ink + (150,), "current": look["acc"], "next": ink + (235,), "todo": ink + (56,)}
    return [{"t": "rect", "rect": (x + i * (cell + gap), y, max(2.0, cell), 8.0), "color": colors.get(state, colors["todo"])}
            for i, state in enumerate(states)]


def _row_ops(row, x, y, width, look, shadow, align, value, estimate) -> tuple:
    """``(ops, height)`` of one line."""
    ink = look["ink2"]
    narrow = width < 520
    kind = row[0]
    if kind == "season":
        _kind, states, words = row
        blocks = 200.0
        if narrow or estimate(words, 19) + blocks + 14 > width:
            return (_season_ops(x, y + 8, width, states, look)
                    + [_text((x, y + 22, width, 26), words, 19, ink, shadow, align, key="season_line")]), 54.0
        left = x + {"r": 1.0, "c": 0.5}.get(align, 0.0) * (width - blocks - 14 - estimate(words, 19))
        return (_season_ops(left, y + 13, blocks, states, look)
                + [_text((left + blocks + 14, y + 3, width - (left - x) - blocks - 14, 28), words, 19, ink, shadow, key="season_line")]), 36.0
    if kind == "stars":
        _kind, question, hint = row
        side, gap = 28.0, 6.0
        stars_w = 5 * side + 4 * gap
        q_w = estimate(question, 19) + 14
        two = narrow or q_w + stars_w + estimate(hint, 17) + 24 > width
        sx = x if two else x + q_w
        if align != "l" and not two:
            sx += {"r": 1.0, "c": 0.5}[align] * (width - q_w - stars_w - estimate(hint, 17) - 24)
        sy = y + (32.0 if two else 4.0)
        ops = [_text((x if two else sx - q_w, y + 3, width if two else q_w, 30), question, 19, ink, shadow,
                     key="rate_question")]
        ops += star_ops(sx, sy, side, gap, value, ink=look["ink"])
        ops += _frame_ops(sx - 8, sy - 6, stars_w + 16, side + 12, look["ink"])
        ops.append({"t": "hot", "name": "rate", "rect": (sx - 8, sy - 6, stars_w + 16, side + 12)})
        if x + width - (sx + stars_w + 16) > estimate(hint, 17):
            ops.append(_text((sx + stars_w + 20, sy, x + width - sx - stars_w - 20, side), hint, 17, look["ink3"], shadow))
        return ops, 68.0 if two else 40.0
    if narrow and estimate(row[1], 19) > width:
        return [{"t": "para", "rect": (x, y + 2, width, 52), "lines": 2, "text": row[1], "size": 19, "color": ink}], 56.0
    return [_text((x, y + 3, width, 28), row[1], 19, ink, shadow, align, key="extra_line")], 34.0


def room_of(extras) -> float:
    """How high the lines of ``extras`` are at most, one under the other."""
    if extras is None:
        return 0.0
    kinds = [row[0] for row in tuple(extras.head) + tuple(extras.rows)] + (["text"] if extras.mark else [])
    return sum({"season": 54.0, "stars": 68.0}.get(kind, 34.0) for kind in kinds) + (6.0 if kinds else 0.0)


def _rows_within(found, look, extras, rows, estimate) -> None:
    """The lines inside a design that has made room for them: its buttons stand under them."""
    x, top, width, colours = found.within
    look, made, total = dict(look, **colours), [], 0.0
    for row in rows:
        ops, height = _row_ops(row, x, top + total, width, look, False, "l", extras.stars, estimate)
        made += ops
        total += height
    total += 6.0
    for op in found.ops:
        if op["t"] == "button" or op.get("key", "").startswith("skip") or (
                op.get("key", "").startswith("close") and op["rect"][1] >= top - 0.5):
            _move(op, dy=total)
    if isinstance(found.stop, tuple) and found.stop[0] != "under":
        found.stop = (found.stop[0], found.stop[1] + total, found.stop[2])
    found.ops.extend(made)


def _on_video(op) -> dict:
    return dict(op, color=(255, 255, 255, 220), shadow=True) if op["t"] == "text" else op


def _rows_over(found, look, extras, rows, estimate) -> None:
    """The lines on the video beside a design, from its foot upwards; nothing in it moves."""
    left, foot, width, align = found.over
    made, total = [], 0.0
    for row in rows:
        ops, height = _row_ops(row, left, total, width, look, True, align, extras.stars, estimate)
        made += ops
        total += height
    for op in made:
        _move(op, dy=foot - total)
    found.ops.extend(_on_video(op) for op in made)


def _line(found, look, options, extras, estimate) -> None:
    """What the small forms say more, in one line over the design: the mark, the words, the stars. Under one that hangs
    from the edge of the screen. The design keeps its side: a longer line reaches out on the other."""
    import skip_canvas as cv

    compact = options.size == "Compact"
    mark = "" if (options.design, options.size) in SAY_NEXT else extras.mark
    words = " \u00b7 ".join(part for part in (mark, extras.before if compact else "", extras.suffix) if part)
    side, gap, size, high = 22.0, 3.0, 20.0, 36.0
    stars = 5 * side + 4 * gap if extras.small_stars and compact else 0.0
    wide = estimate(words, size, True) + 6 if words else 0.0
    total = stars + wide + (18.0 if stars and wide else 0.0)
    if not total:
        return
    place = cv.place_name(options.place)
    share = 0.0 if "Left" in place else 1.0 if "Right" in place else 0.5
    more = max(0.0, total + (16.0 if stars else 0.0) - found.width)
    hangs = bool(cv.rule_of(options.design, options.size).get("hang"))
    for op in found.ops:
        if not op.get("abs"):
            _move(op, dx=more * share, dy=0.0 if hangs else high)
    x, y = share * (found.width + more - total), found.height + 4 if hangs else 0.0
    x = min(max(x, 8.0 if stars else 0.0), found.width + more - total)
    found.width, found.height = found.width + more, found.height + high
    if words:
        found.ops.append(_text((x, y, wide, 28), words, size, (255, 255, 255, 235), True, bold=True, key="extra_line"))
        x += wide + 18
    if stars:
        found.ops.extend(star_ops(x, y + 3, side, gap, extras.stars))
        found.ops.extend(_frame_ops(x - 7, y - 2, stars + 14, side + 10))
        found.ops.append({"t": "hot", "name": "rate", "rect": (x - 7, y - 2, stars + 14, side + 10)})


def _rows(found, look, options, extras, rows, estimate, bare, on_top=False) -> None:
    design = options.design
    skip = _first(found.ops, "button", "skip")
    width = found.width
    plate = next((op for op in found.ops if str(op.get("slot", "")).startswith("plate")), None)
    pad = 24.0 if plate else 0.0
    round_ends = design in ("NIsland", "Island") and look["rb"] > 100  # a capsule: its corners take of the first line
    if round_ends:
        pad = 44.0
    align = "r" if design in RIGHT else "l"
    x = pad
    if skip is not None and design not in ABOVE + RIGHT and design not in BAND:
        x = max(pad, skip["rect"][0] if skip["rect"][0] < width / 2.0 else pad)
        if not plate:
            x = min(x, skip["rect"][0])
    if width >= WIDE and not plate:
        x = max(x, 64.0)
    row_w = width - 2 * x
    column = None
    if design in BAND:
        words = [op for op in found.ops if op["t"] in ("text", "para") and not op.get("key", "").endswith(("_label", "_time", "_icon"))
                 and (skip is None or op["rect"][0] < skip["rect"][0] - 40)]
        if words:
            x = min(op["rect"][0] for op in words)
            column = (words, max(op["rect"][1] + op["rect"][3] for op in words))
            row_w = (skip["rect"][0] - x - 24) if skip else width - x
    if found.column:
        x, row_w, align = found.column[:3]
    made, total = [], 0.0
    for row in rows:
        ops, height = _row_ops(row, x, total, row_w, look, bare, align, extras.stars, estimate)
        made += ops
        total += height
    total += 6.0
    if column is not None:
        words, bottom = column
        # the dot, the arrow, a chip's pill: small parts beside the words move with them
        dots = [op for op in found.ops if op["rect"][1] < bottom and (skip is None or op["rect"][0] < skip["rect"][0] - 40) and
                ((op["t"] == "img" and op["rect"][2] <= 24) or (op["t"] in ("rect", "slot", "fillslot") and op["rect"][3] <= 34))]
        room_below(found, -1.0, total)
        for op in words + dots:
            _move(op, dy=-total)
        top = bottom + 4
    elif design in ABOVE or skip is None or on_top:
        inset = 20.0 if round_ends else 10.0
        top = plate["rect"][1] + inset if plate else 0.0
        if plate and any(op["t"] == "pic" and op["rect"][1] < top - 0.5 for op in found.ops):
            room_on_top(found, plate, total + 4 + inset)
        else:
            # (the designs of round 8 have parts that reach over their own upper edge: all of it moves)
            room_below(found, top - 0.5 if plate else -9999.0 if design in LINED else -1.0, total)
        made = [_on_video(op) if not plate else op for op in made]
    elif found.height >= WHOLE and len(found.column) > 3:
        lift_words(found, skip["rect"][1] - 6, total, x, x + row_w, *found.column[4:5])
        top = skip["rect"][1] - total - 6
    elif found.height >= WHOLE:
        room_above(found, skip["rect"][1] - 6, total)
        top = skip["rect"][1] - total - 6
    else:
        top = skip["rect"][1] - 4.0
        room_below(found, top, total)
    for op in made:
        _move(op, dy=top)
    found.ops.extend(made)


def _inside(op, button) -> bool:
    """What is written on a button."""
    x, y, w, h = op["rect"]
    bx, by, bw, bh = button["rect"]
    return op["t"] in ("text", "img", "fillslot", "rect") and bx - 1 <= x and x + w <= bx + bw + 1 and by - 1 <= y and y + h <= by + bh + 1


def _stop_button(found, look, options, label, estimate) -> None:
    skip = _first(found.ops, "button", "skip")
    if skip is None:
        return
    close = _first(found.ops, "button", "close")
    x, y, w, h = skip["rect"]
    gap = float(look.get("gap", 8))
    wide = 40 + estimate(label, 24, True)
    need = wide + gap
    same_row = close is not None and abs(close["rect"][1] - y) < 2
    stacked = options.design in STACKED or (close is not None and not same_row) or bool(skip.get("bare"))
    timed = any(op.get("key") == "skip_time" for op in found.ops)
    least = (180 if not timed else 260)  # what Play needs for its word, and for the time on it
    play = [op for op in found.ops if op is not skip and _inside(op, skip)]
    cancel = [op for op in found.ops if close is not None and op is not close and _inside(op, close)]
    place = None
    if skip.get("bare"):
        h = min(h, 60.0)  # the whole design is the button: this one is of the usual height, under it
    if isinstance(found.stop, tuple) and found.stop[0] == "under":  # a design that is one piece: under it, at its right
        place = (found.width - wide, found.height + found.stop[1], wide, 56.0)
        found.height += found.stop[1] + 56.0
    elif found.stop == "before":
        place = (x - need, y, wide, h)
    elif found.stop:  # (a fourth value: the first is where its right edge stands)
        place = (found.stop[0] - (wide if len(found.stop) > 3 else 0.0), found.stop[1], wide, found.stop[2])
    elif not stacked and found.width >= WIDE:
        # a design across the screen: Cancel moves along, or Play does when Cancel stands at the screen's edge
        if close is not None and close["rect"][0] + close["rect"][2] + need <= found.width - 40:
            place = (close["rect"][0], y, wide, h)
            for op in [close] + cancel:
                _move(op, dx=need)
        elif x - need >= 0:
            for op in [skip] + play:
                _move(op, dx=-need)
            place = (x + w - need + gap, y, wide, h)
    elif not stacked and same_row and close["rect"][0] < x:  # Cancel stands before Play: one more before Cancel
        left = close["rect"][0] - need
        if left >= 0:
            place = (left, y, wide, h)
    elif not stacked:
        cx = close["rect"][0] if close is not None else x + w + gap
        spare = 0.0
        if w - need < least + 10 and close is not None and close["rect"][2] > h:
            # a narrow row: Cancel becomes a square with its cross
            spare = close["rect"][2] - h
        if w + spare - need >= least:
            if spare:
                found.ops[:] = [op for op in found.ops if not (op in cancel and op["t"] == "text")]
                cross = [op for op in cancel if op["t"] == "img"]
                close["rect"] = (cx + spare, y, h, h)
                for op in cross:
                    op["rect"] = (cx + spare + (h - 24) / 2.0, y + (h - 24) / 2.0, 24, 24)
                if not cross:
                    found.ops.append({"t": "img", "tex": "cv_ic_close.png", "ink": "close", "key": "close_icon",
                                      "rect": (cx + spare + (h - 24) / 2.0, y + (h - 24) / 2.0, 24, 24)})
            shrink = need - spare
            between = [op for op in found.ops if op["rect"][1] >= y - 1 and op["rect"][1] < y + h
                       and x + w - 0.5 <= op["rect"][0] < cx - 0.5]
            # what is written at the end of Play (the time) comes in with its edge
            for op in play:
                if op["rect"][0] > x + w / 2.0:
                    _move(op, dx=-shrink)
            for op in between:
                _move(op, dx=-shrink)
            _move(skip, dw=-shrink)
            place = ((close["rect"][0] if close is not None else x + w + gap) - need, y, wide, h)
    if place is None:  # one under the other
        under = close["rect"][1] if close is not None and not same_row else y + skip["rect"][3] + gap
        grow = h + gap
        plate = next((op for op in found.ops if str(op.get("slot", "")).startswith("plate")), None)
        if options.design in ("NIsland", "NFrame") and plate is not None:
            # a low card with its row in the middle: the second button takes of the room that is under the first
            grow -= max(0.0, plate["rect"][1] + plate["rect"][3] - (y + skip["rect"][3]) - 28.0)
        room_below(found, under - 0.5, grow)
        if skip.get("bare"):
            place = (x + (w - wide) / 2.0, under, wide, h)
        else:
            place = (x, under, w, h)
    found.ops.append({"t": "button", "which": "last", "rect": place, "pill": skip.get("pill")})
    found.ops.append({"t": "text", "rect": place, "text": label, "size": 24, "bold": True, "align": "c", "ink": "last",
                      "key": "last_label"})


def _target(ops):
    """Where the small forms write the time: a line with the time in it, else the time on Play, else the title."""
    texts = [op for op in ops if op["t"] == "text"]
    for pick in (lambda op: "{cd}" in str(op.get("fmt", "")), lambda op: op.get("key") in ("skip_time", "countdown", "seconds"),
                 lambda op: op.get("key") in ("countdown_line", "ends_line", "heading"), lambda op: op.get("key") == "title",
                 lambda op: op.get("key") == "skip_label", lambda op: True):
        found = next((op for op in texts if pick(op)), None)
        if found is not None:
            return found
    return None


def _suffix(found, options, extras, estimate) -> None:
    skip = _first(found.ops, "button", "skip")
    if options.design in STACKED and skip is not None and abs(skip["rect"][2] - skip["rect"][3]) < 8:
        label = next((op for op in found.ops if op.get("key") == "skip_label"), None)
        if label is not None and extras.short:
            label["text"] = extras.short
            return
    op = _target(found.ops)
    if op is None or (found.within and not found.within[2]):
        return
    added = " · %s" % extras.suffix
    op["text"] = op["text"] + added
    if op.get("fmt"):
        op["fmt"] = op["fmt"] + added
    else:
        op["suffix"] = added  # kept when the time is written again
    x, y, w, h = op["rect"]
    plain = op["text"].replace("[B]", "").replace("[/B]", "")
    need = estimate(plain, op["size"], op.get("bold", False)) + 8 - w
    after = any(o is not op and not _spans(o) and o["rect"][0] >= x + w - 0.5 and o["rect"][1] < y + h
                and o["rect"][1] + o["rect"][3] > y for o in found.ops)
    if found.within:
        op["rect"] = (x, y, max(w, found.within[2]), h)
    elif need > 0 and op.get("align") == "r" and x < 1.0:
        room_beside(found, -1.0, need)  # it stands at the right edge, and so does all else: the room comes in at the left
        for part in found.ops:
            if part is op or (part["t"] in ("button", "hot") and part["rect"][0] < need + 1.0):
                _move(part, dx=-need, dw=need)
    elif need > 0 and not after and x + w + need <= found.width + 0.5:
        op["rect"] = (x, y, w + need, h)
    elif need > 0:
        if found.width >= WIDE:
            line = op["rect"]
            found.ops.remove(op)
            room_before(found, x + w, y, h, need)
            found.ops.append(op)
            op["rect"] = (line[0] - need, y, w + need, h)
        else:
            room_beside(found, x + w, need)  # what stands after it moves; the line itself gets the room
            op["rect"] = (x, y, w + need, h)


def _small_stars(found, options, extras, estimate, ink=(255, 255, 255)) -> None:
    skip = _first(found.ops, "button", "skip")
    if skip is None:
        return
    side, gap = 22.0, 3.0
    width = 5 * side + 4 * gap + 20
    x, y, _w, h = skip["rect"]
    if found.within:
        left, top, ink = found.within[0] - 6, found.within[1], found.within[3].get("ink", ink)
    elif options.design in STACKED or (found.height > 200 and y > found.height * 0.6):
        room_below(found, y - 0.5, side + 14)
        left, top = x + 4, y
    elif found.width >= WIDE:
        room_before(found, x, y, h, width)  # what is written before the button moves over
        left, top = x - width, y + (h - side) / 2.0
    else:
        room_beside(found, x - 0.5, width)
        left, top = x, y + (h - side) / 2.0
        line = next((op for op in found.ops if op.get("key") == "countdown_line"), None)
        if options.design == "NTitle" and line is not None:
            top = line["rect"][1] + (line["rect"][3] - side) / 2.0  # on the line under the letters, not beside them
    found.ops.extend(star_ops(left + 6, top, side, gap, extras.stars, ink=ink))
    found.ops.extend(_frame_ops(left, top - 6, width - 8, side + 12, ink))
    found.ops.append({"t": "hot", "name": "rate", "rect": (left, top - 6, width - 8, side + 12)})


def _before(found, look, options, words, estimate, bare) -> None:
    skip = _first(found.ops, "button", "skip")
    if skip is None:
        return
    width = estimate(words, 17) + 26
    x, y, _w, h = skip["rect"]
    if options.design in STACKED or (found.height > 200 and y > found.height * 0.6):
        room_below(found, y - 0.5, 34.0)
        left, top, tall = x + 4, y, 26.0
    elif found.width >= WIDE:
        room_before(found, x, y, h, width)
        left, top, tall = x - width, y, h
    else:
        room_beside(found, x - 0.5, width)
        left, top, tall = x, y, h
    found.ops.append(_text((left + 8, top, width - 8, tall), words, 17, look["ink2"], bare))


def _mark(found, look, texts, word, estimate) -> bool:
    """The premiere or finale mark where the design says "Up next"."""
    said = str(getattr(texts, "up_next", "") or "").upper()
    line = next((op for op in found.ops if op["t"] == "text" and said and str(op.get("text", "")).upper().startswith(said)), None)
    if line is None:
        return False
    word = word.upper()
    x, y, w, h = line["rect"]
    wide = estimate(word, 16, True) + 20
    whole = str(line["text"]).upper() == said
    if line.get("align") == "r":
        left = x + w - wide
        if not whole:
            left -= estimate(str(line["text"]).replace("{cd}", ""), line["size"], True) + 18
    else:
        left = x
        if not whole:
            line["rect"] = (x + wide + 10, y, max(40.0, w - wide - 10), h)
            if "{cd}" in str(line.get("fmt", "")) and estimate(str(line["text"]), line["size"], line.get("bold", False)) > w - wide - 10:
                line.update(fmt="{cd}", text=getattr(texts, "countdown", ""))  # beside the mark there is room for the time only
    if whole:
        found.ops.remove(line)
    found.ops.append({"t": "rect", "rect": (left, y - 3, wide, h + 6), "color": look["acc"]})
    found.ops.append({"t": "text", "rect": (left, y - 1, wide, h + 2), "text": word, "size": 16, "bold": True, "align": "c",
                      "color": (20, 16, 10, 255)})
    return True


def apply(found, look, texts, options, estimate, bare=False) -> None:
    """Put the extras of ``texts`` into the drawing ``found``."""
    extras = getattr(texts, "extras", None)
    if extras is None or not extras.any():
        return
    if options.size == "Full":
        rows = list(extras.rows)
        if extras.mark and (options.design in LINED or not _mark(found, look, texts, extras.mark, estimate)):
            rows.insert(0, ("text", "[B]%s[/B]" % extras.mark.upper()))
        # a design with its words in one column, or one that fills the screen, has one place for all lines
        one_place = options.design in BAND or found.height >= WHOLE or bool(found.within) or bool(found.over)
        head = list(extras.head)
        if one_place:
            rows, head = head + rows, []
        if rows and found.within:
            _rows_within(found, look, extras, rows, estimate)
        elif rows and found.over:
            _rows_over(found, look, extras, rows, estimate)
        elif rows:
            _rows(found, look, options, extras, rows, estimate, bare)
        if head:
            _rows(found, look, options, extras, head, estimate, bare, on_top=True)
        if extras.stop:
            _stop_button(found, look, options, extras.stop, estimate)
        return
    if options.design in LINED:
        _line(found, look, options, extras, estimate)
        return
    if extras.suffix:
        _suffix(found, options, extras, estimate)
    if extras.before and options.size == "Compact":
        _before(found, look, options, extras.before, estimate, bare)
    if extras.small_stars and options.size == "Compact":
        _small_stars(found, options, extras, estimate, look["ink"])
