# -*- coding: utf-8 -*-
"""Lettering in Skippy's own typefaces, as pictures (needs Pillow, which Kodi and CoreELEC come with).

A label is always in the font of the active skin, and a skin font zoomed far beyond its size is blurred. The designs
of round 7 set a title 330 pixels high, a number on a film leader, the print on a ticket and the letters of a station
board: those are painted here, once, white on clear, at the exact size they are shown, and tinted when drawn.

Everything gives ``None`` when it cannot be painted (no Pillow, a letter the typeface does not have, a folder that
cannot be written): the caller then writes a label. Nothing here raises. Sizes are pixels of a 1920 x 1080 screen, and
a size means what it means in a stylesheet: ``line`` times the size is the height of the picture, with the letters
where a browser would put them.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import threading
import time

FONTS = {
    "oswald": "Oswald-SemiBold.ttf",  # tall and narrow: titles, tickets, the film leader
    "board": "BarlowCondensed-Bold.ttf",  # the departure board
    "figtree": "Figtree-Bold.ttf",
    "anton": "Anton-Regular.ttf",
    "mono": "CommitMono-400-Regular.ttf",
    "serif": "DaylightSerif-Medium.ttf",
    # round 8 (the four named Skippy ... are cut-down copies of typefaces whose names are reserved: see the README)
    "marker": "PermanentMarker-Regular.ttf",  # a cassette's label, a white board
    "chalk": "SkippyChalk-Bold.ttf",  # the clapperboard
    "playhouse": "SkippyPlayhouse-Regular.ttf",  # over a cinema's sign
    "comic": "Bangers-Regular.ttf",
    "hand": "Caveat-Bold.ttf",  # under an instant photo
    "screen": "VT323-Regular.ttf",  # the camcorder
    "brush": "YujiBoku-Regular.ttf",
    "race": "BarlowCondensed-ExtraBoldItalic.ttf",  # Slant
    "headline": "SkippyHeadline-Black.ttf",  # the front page: its headline, its name, its columns
    "blackletter": "SkippyBlackletter-Bold.ttf",
    "news": "OldStandard-Regular.ttf",
    "newsbold": "OldStandard-Bold.ttf",
}
FOLDER = "special://temp/skippy_type/"
VERSION = "1"  # part of every name: raise it when the painting changes
MARGIN = 4  # clear pixels at both sides of a picture: a letter may reach past its own width
KEEP = 700  # files; the oldest go when there are more
_LOCK = threading.Lock()
_FONTS = {}
_MADE = {}  # name -> what was made (its file is there)
_FOLDER = [None]


def _here() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "fonts")


def folder() -> str:
    """The folder the pictures go to, made when it is not there; "" when it cannot be."""
    if _FOLDER[0] is not None:
        return _FOLDER[0]
    path = ""
    try:
        import xbmcvfs

        path = xbmcvfs.translatePath(FOLDER)
    except Exception:
        path = ""
    if not isinstance(path, str) or not path or path.startswith("special:"):
        import tempfile

        path = os.path.join(tempfile.gettempdir(), "skippy_type")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        path = ""
    _FOLDER[0] = path
    return path


def _font(name, size):
    key = (name, int(size))
    if key not in _FONTS:
        from PIL import ImageFont

        _FONTS[key] = ImageFont.truetype(os.path.join(_here(), FONTS[name]), int(size))
    return _FONTS[key]


_HAS = {}  # (typeface, letter): whether it has it. Drawing a letter to find out takes time on a small box


def can_write(text, name) -> bool:
    """True when the typeface has every letter of ``text``."""
    try:
        for ch in str(text):
            if ch.isspace():
                continue
            if (name, ch) not in _HAS:
                font = _font(name, 40)
                _HAS[(name, ch)] = bytes(font.getmask(ch)) != bytes(font.getmask(chr(0xFFFF)))
            if not _HAS[(name, ch)]:
                return False
        return True
    except Exception:
        return False


def cut_short(text, size, room, measure, dots="\u2026") -> str:
    """The text with ``dots`` in place of what has no room. ``measure(text, size)`` tells how wide a text is."""
    text = str(text or "")
    if measure(text, size) <= room:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if measure(text[:middle].rstrip() + dots, size) <= room:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip(" ,.:;-\u00b7") + dots


SHARES = (1.0, 0.62, 0.45)  # how large the letters may be, of the size asked for, on one line, two and three


def broken(text, size, room, measure, most=2, shares=SHARES, least=0.4) -> tuple:
    """``(lines, size)``: a title on one line where it can stay large, else on as many as let it be larger. One too long
    even for that keeps the smallest size (``least``) and ends in dots."""
    words = str(text or "").split()
    if len(words) < 2:
        fits = max(size * least, min(size, size * room / max(1.0, measure(str(text or ""), size))))
        return [cut_short(text, fits, room * 1.02, measure)], fits
    found, fits = [], 0.0
    for count in range(1, min(most, len(words)) + 1):
        def parts(cuts):
            edges = (0,) + cuts + (len(words),)
            return [" ".join(words[a:b]) for a, b in zip(edges, edges[1:])]

        lines = min((parts(cuts) for cuts in itertools.combinations(range(1, min(len(words), 24)), count - 1)),
                    key=lambda each: max(measure(line, size) for line in each))
        fit = min(size * shares[count - 1], size * room / max(1.0, max(measure(line, size) for line in lines)))
        if not found or fit > fits * 1.12:
            found, fits = lines, fit
        if fits >= size * 0.62:
            break
    if fits >= size * least:
        return found, fits
    fits, found = size * least, [""]
    for word in words:
        longer = (found[-1] + " " + word).strip()
        if len(found) < most and found[-1] and measure(longer, fits) > room:
            found.append(word)
        else:
            found[-1] = longer
    return [cut_short(line, fits, room, measure) for line in found], fits


def _save(picture, name) -> str:
    """Write a picture under another name first, so that a dialog never meets half of it."""
    path = os.path.join(folder(), name)
    part = "%s.%d.%d.part" % (path, os.getpid(), threading.get_ident())
    picture.save(part, "PNG", compress_level=1)
    try:
        os.replace(part, path)
    except OSError:  # Windows, while the Studio or Kodi reads the same picture: what is there is as good
        os.remove(part)
        if not os.path.exists(path):
            raise
    return path


def _key(*parts) -> str:
    return hashlib.md5("|".join(str(part) for part in (VERSION,) + parts).encode("utf-8", "replace")).hexdigest()[:20] + ".png"


def _white(mask):
    from PIL import Image

    out = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    out.putalpha(mask)
    return out


def _baseline(font, size, line) -> int:
    up, down = font.getmetrics()
    return int(round((size * line - (up + down)) / 2.0 + up))


def _keep(name, make):
    """What ``make`` gives, kept by name; the file is looked for once in a while (Kodi may empty its temp folder)."""
    with _LOCK:
        found = _MADE.get(name)
        if found is not None and os.path.exists(found["path"]):
            return found
        try:
            if not folder():
                return None
            found = make()
        except Exception:
            return None
        _MADE[name] = found
        return found


def width(text, name, size, track=0.0) -> float:
    """How wide a text is (pixels); ``track`` is the space after every letter, as a share of the size."""
    try:
        return _font(name, 200).getlength(str(text)) * size / 200.0 + track * size * len(str(text))
    except Exception:
        return 0.55 * size * len(str(text)) + track * size * len(str(text))


THIN = {"chalk": 0.6}  # letters full of fine lines, that would go grey at a small size


def reach(font, text, size, line, stroke=0) -> tuple:
    """How far a text goes over the upper and the lower edge of its line: the dots of a capital \u00dc, a cedilla."""
    _left, top, _right, bottom = font.getbbox(str(text), anchor="ls", stroke_width=int(stroke))
    base, high = _baseline(font, size, line), int(round(size * line))
    return max(0, int(round(-top - base)) + 1) if -top > base else 0, max(0, int(round(bottom + base - high)) + 1) if bottom + base > high else 0


def mask_of(text, name, size, line=1.2, track=0.0, stroke=0, over=0, under=0):
    """``(mask, width, margin)``: a text as a greyscale picture. ``track`` is the space after every letter as a share of
    the size, ``stroke`` the pixels it is thickened by all round (the line round the letters of a comic).
    ``over`` and ``under``: pixels added to the height of its line (see ``reach``)."""
    from PIL import Image, ImageDraw

    font = _font(name, size)
    margin = MARGIN + int(stroke)
    wide = int(round(font.getlength(text) + track * size * max(0, len(text) - 1))) + 1
    mask = Image.new("L", (wide + 2 * margin, int(round(size * line)) + over + under), 0)
    draw, base = ImageDraw.Draw(mask), _baseline(font, size, line) + over
    if not track:
        draw.text((margin, base), text, font=font, fill=255, anchor="ls", stroke_width=int(stroke))
    else:
        for index, ch in enumerate(text):
            at = margin + font.getlength(text[:index]) + index * track * size
            draw.text((at, base), ch, font=font, fill=255, anchor="ls", stroke_width=int(stroke))
    if name in THIN:
        mask = mask.point([int(round(255 * (v / 255.0) ** THIN[name])) for v in range(256)])
    return mask, wide, margin


def word(text, name, size, line=1.2, track=0.0, stroke=0, whole=False):
    """A text as one picture: ``{"path", "width", "height", "margin"}`` (see ``mask_of``). ``whole``: a letter that is
    higher than its line is not cut off; the picture then starts ``rise`` pixels over the line."""
    text, size = str(text or ""), max(6, int(round(size)))
    if not text or not can_write(text, name):
        return None
    file_name = _key("word", text, name, size, line, *((track, stroke) if track or stroke else ()), *(("whole",) if whole else ()))

    def make():
        over, under = reach(_font(name, size), text, size, line, stroke) if whole else (0, 0)
        mask, wide, margin = mask_of(text, name, size, line, track, stroke, over, under)
        return {"path": _save(_white(mask), file_name), "width": wide, "height": mask.size[1], "margin": margin, "rise": over}

    return _keep(file_name, make)


def letters(text, name, size, track=0.0, line=1.24):
    """Every letter as a picture of its own: ``{"letters": [(path, left, width)], "width", "height", "margin"}``.
    A space has no picture (path "")."""
    text, size = str(text or ""), max(6, int(round(size)))
    if not text.strip() or not can_write(text, name):
        return None
    out, at, high = [], 0.0, int(round(size * line))
    try:
        font = _font(name, size)
        for index, ch in enumerate(text):
            before = font.getlength(text[:index]) if index else 0.0  # with the kerning of the letters before it
            at = before + index * track * size
            wide = font.getlength(ch)
            one = {"path": ""} if ch.isspace() else word(ch, name, size, line)
            if one is None:
                return None
            out.append((one["path"], at, wide))
        total = font.getlength(text) + (len(text) - 1) * track * size
    except Exception:
        return None
    return {"letters": out, "width": total, "height": high, "margin": MARGIN}


TIGHT = {"chalk": 0.9}  # figures of very different widths: a cell a little narrower than the widest of them


def figures(name, size, line=1.2, stroke=0):
    """The figures and the colon, for a time that changes: ``{"height", "margin", "0": (path, width), ..., ":": ...}``.
    Every figure has the width of the widest, so a time does not shake as it runs."""
    out = {"margin": MARGIN}
    wide = 0
    for ch in "0123456789:":
        one = word(ch, name, size, line, 0.0, stroke)
        if one is None:
            return None
        out["height"], out["margin"] = one["height"], one["margin"]
        out[ch] = (one["path"], one["width"])
        if ch != ":":
            wide = max(wide, one["width"])
    out["figure"] = wide * TIGHT.get(name, 1.0)
    return out


def _flap_mask(old, new, font, w, h, size, gap):
    """A letter on a flap: ``new`` above the hinge, ``old`` below it (the same letter once the flap has fallen)."""
    from PIL import Image, ImageDraw

    out = Image.new("L", (w, h), 0)
    up, down = font.getmetrics()
    base = int(round((h - 2 - (up + down)) / 2.0 + up))
    half = h // 2
    for ch, box in ((new, (0, 0, w, half - gap)), (old, (0, half + gap, w, h))):
        if not ch.strip():
            continue
        one = Image.new("L", (w, h), 0)
        ImageDraw.Draw(one).text((w / 2.0, base), ch, font=font, fill=255, anchor="ms")
        out.paste(one.crop(box), box[:2])
    return out


def flap(new, old=None, w=42, h=62, size=46, name="board"):
    """One flap of a station board, without its plate: a picture ``w`` x ``h``. ``old`` is the letter still seen on the
    lower half while the flap falls."""
    old = new if old is None else old
    if not can_write(new + old, name):
        return None
    file_name = _key("flap", new, old, w, h, size, name)
    return _keep(file_name, lambda: {"path": _save(_white(_flap_mask(old, new, _font(name, size), w, h, size, 1)), file_name)})


def flaps(text, count, w=42, h=62, space=4, size=46, name="board"):
    """``count`` flaps side by side with the letters of ``text`` (cut to them): one picture."""
    text = str(text or "")[:count].ljust(count)
    if not can_write(text, name):
        return None
    file_name = _key("flaps", text, count, w, h, space, size, name)

    def make():
        from PIL import Image

        font = _font(name, size)
        mask = Image.new("L", (count * (w + space) - space, h), 0)
        for index, ch in enumerate(text):
            mask.paste(_flap_mask(ch, ch, font, w, h, size, 1), (index * (w + space), 0))
        return {"path": _save(_white(mask), file_name)}

    return _keep(file_name, make)


def flap_plates(width, height, groups, rows, step, shape, radius, top, foot, hinge):
    """The empty flaps of a board as one picture (in their own colours): ``groups`` are ``(left, count)`` of each word in
    a row, ``shape`` the width, height and space of a flap. Returns the path, or None."""
    file_name = _key("plates", width, height, groups, rows, step, shape, radius, top, foot, hinge)

    def make():
        from PIL import Image, ImageDraw

        w, h, space = shape
        big = 4
        mask = Image.new("L", (w * big, h * big), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * big - 1, h * big - 1), radius * big, fill=255)
        mask = mask.resize((w, h), Image.LANCZOS)
        one = Image.new("RGBA", (w, h), foot)
        one.paste(top, (0, 0, w, h // 2))
        line = Image.new("RGBA", (w, 2), hinge)
        one.alpha_composite(line, (0, h // 2 - 1))
        alpha = one.getchannel("A")
        from PIL import ImageChops

        one.putalpha(ImageChops.multiply(alpha, mask))
        out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        for row in range(rows):
            for left, count in groups:
                for index in range(count):
                    out.paste(one, (left + index * (w + space), int(round(row * step))))
        return {"path": _save(out, file_name)}

    found = _keep(file_name, make)
    return found["path"] if found else None


def tidy() -> int:
    """Remove the oldest pictures when there are many; returns how many went (called when playback starts)."""
    gone = 0
    try:
        home = folder()
        files = [os.path.join(home, name) for name in os.listdir(home)]
        if len(files) <= KEEP:
            return 0
        files.sort(key=os.path.getmtime)
        for path in files[:len(files) - KEEP // 2]:
            if time.time() - os.path.getmtime(path) > 3600:
                os.remove(path)
                gone += 1
    except Exception:
        pass
    if gone:
        with _LOCK:
            _MADE.clear()
    return gone
