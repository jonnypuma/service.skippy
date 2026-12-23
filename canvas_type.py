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


def can_write(text, name) -> bool:
    """True when the typeface has every letter of ``text``."""
    try:
        font = _font(name, 40)
        blank = bytes(font.getmask(chr(0xFFFF)))
        return all(ch.isspace() or bytes(font.getmask(ch)) != blank for ch in set(str(text)))
    except Exception:
        return False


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


def word(text, name, size, line=1.2):
    """A text as one picture: ``{"path", "width", "height", "margin"}``."""
    text, size = str(text or ""), max(6, int(round(size)))
    if not text or not can_write(text, name):
        return None
    file_name = _key("word", text, name, size, line)

    def make():
        from PIL import Image, ImageDraw

        font = _font(name, size)
        wide = int(round(font.getlength(text))) + 1
        high = int(round(size * line))
        mask = Image.new("L", (wide + 2 * MARGIN, high), 0)
        ImageDraw.Draw(mask).text((MARGIN, _baseline(font, size, line)), text, font=font, fill=255, anchor="ls")
        return {"path": _save(_white(mask), file_name), "width": wide, "height": high, "margin": MARGIN}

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


def figures(name, size, line=1.2):
    """The figures and the colon, for a time that changes: ``{"height", "margin", "0": (path, width), ..., ":": ...}``.
    Every figure has the width of the widest, so a time does not shake as it runs."""
    out = {"margin": MARGIN}
    wide = 0
    for ch in "0123456789:":
        one = word(ch, name, size, line)
        if one is None:
            return None
        out["height"] = one["height"]
        out[ch] = (one["path"], one["width"])
        if ch != ":":
            wide = max(wide, one["width"])
    out["figure"] = wide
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
