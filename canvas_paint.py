# -*- coding: utf-8 -*-
"""Pictures that Skippy paints while it runs, for the drawn designs of round 8 (needs Pillow, like ``canvas_type``).

Three kinds: shapes at the exact size of a text (the caption of a comic), pictures that change with the time (the bulbs
round a cinema sign, a brush stroke that dries) and pictures of the library made over (printed in a newspaper or a comic,
torn, cut on a slant). They go to the folder of ``canvas_type`` and are kept by name, so each is painted once.

Everything gives ``None`` when it cannot be painted; the design then shows its plain form. Nothing here raises. Sizes are
pixels of a 1920 x 1080 screen.
"""

from __future__ import annotations

import io
import math
import os
import random

import canvas_type as ct

MARGIN = 3  # clear pixels round a shape: a picture that leans has smooth edges then
SOURCE_LIMIT = 24 * 1024 * 1024
_MEDIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "skins", "default", "media")


def _path(found):
    return found["path"] if found else None


# --- pictures of the library ----------------------------------------------------------------------
def _bytes_of(source) -> bytes:
    """A picture of the library as Kodi has it: a file of this machine, else through Kodi's own store of pictures."""
    source = str(source or "")
    if not source:
        return b""
    if "://" not in source and os.path.isfile(source):
        with open(source, "rb") as handle:
            return handle.read(SOURCE_LIMIT)
    import xbmcvfs

    if not source.startswith("image://"):
        from urllib.parse import quote

        source = "image://%s/" % quote(source, safe="")
    handle = xbmcvfs.File(source)
    try:
        return bytes(handle.readBytes())
    finally:
        handle.close()


def _open(source, width, height, across=0.5, down=0.5):
    """The picture cut to a size: filled, with the part at ``across`` and ``down`` (0 to 1) kept."""
    from PIL import Image

    picture = Image.open(io.BytesIO(_bytes_of(source)))
    picture.draft("RGB", (int(width * 1.5), int(height * 1.5)))  # a photo is read at about the size it is needed
    picture = picture.convert("RGB")
    scale = max(width / float(picture.width), height / float(picture.height))
    wide, high = width / scale, height / scale
    left, top = max(0.0, picture.width - wide) * across, max(0.0, picture.height - high) * down
    return picture.resize((int(width), int(height)), Image.BILINEAR,
                          box=(left, top, min(left + wide, picture.width), min(top + high, picture.height)))


def _graded(picture, contrast=1.0, brightness=1.0, colour=1.0):
    """Contrast, colour and brightness as a stylesheet's filters do them, in this order."""
    from PIL import ImageEnhance

    if contrast != 1.0:
        picture = picture.point([max(0, min(255, int(round((v - 127.5) * contrast + 127.5)))) for v in range(256)] * 3)
    if colour != 1.0:
        picture = ImageEnhance.Color(picture).enhance(colour)
    if brightness != 1.0:
        picture = picture.point([max(0, min(255, int(round(v * brightness)))) for v in range(256)] * 3)
    return picture


def _grain(size, step, radius, strength):
    """Print dots all over: a greyscale picture to multiply by."""
    from PIL import Image, ImageDraw

    big = 4
    one = Image.new("L", (step * big, step * big), 255)
    middle, r = step * big / 2.0, radius * big
    ImageDraw.Draw(one).ellipse((middle - r, middle - r, middle + r, middle + r), fill=int(255 * (1 - strength)))
    one = one.resize((step, step), Image.LANCZOS)
    out = Image.new("L", size, 255)
    out.paste(one, (0, 0))
    wide = step
    while wide < size[0]:
        out.paste(out.crop((0, 0, wide, step)), (wide, 0))
        wide *= 2
    high = step
    while high < size[1]:
        out.paste(out.crop((0, 0, size[0], high)), (0, high))
        high *= 2
    return out


def _cut(mask_size, points, big=4):
    """A shape as a mask with smooth edges."""
    from PIL import Image, ImageDraw

    mask = Image.new("L", (mask_size[0] * big, mask_size[1] * big), 0)
    ImageDraw.Draw(mask).polygon([(x * big, y * big) for x, y in points], fill=255)
    return mask.resize(mask_size, Image.LANCZOS)


# how a picture is printed: contrast, brightness, colour, and the size, radius and strength of the dots
PRINTS = {
    "comic": (1.75, 1.5, 2.1, (7, 1.6, 0.36)),
    "noir": (1.9, 1.5, 0.0, (7, 1.6, 0.36)),
    "dim": (1.3, 0.45, 1.0, (7, 1.6, 0.3)),
    "news": (1.35, 1.35, 0.0, (5, 1.2, 0.35)),
    "newsdark": (1.2, 1.1, 0.0, (5, 1.2, 0.2)),
    "tabloid": (1.15, 1.25, 1.2, None),
    "newsdim": (1.0, 0.55, 0.0, None),
    "plain": (1.0, 1.0, 1.0, None),
    "half": (1.0, 0.45, 1.0, None),
    "green": (1.0, 0.95, 0.0, None),
    "photo": (1.02, 1.18, 1.1, None),
    "tube": (1.0, 1.0, 1.0, None),
    "tubegreen": (1.0, 0.95, 0.0, None),
    "tubehalf": (1.0, 0.45, 1.0, None),
    "sleeve": (1.0, 1.0, 1.0, None),
    "sleevehalf": (1.0, 0.45, 1.0, None),
}


def _printed(source, width, height, way, across=0.5, down=0.4):
    from PIL import Image, ImageChops

    contrast, brightness, colour, dots = PRINTS[way]
    picture = _graded(_open(source, width, height, across, down), contrast, brightness, colour)
    if dots:
        grey = _grain(picture.size, *dots)
        picture = ImageChops.multiply(picture, Image.merge("RGB", (grey, grey, grey)))
    if way in ("green", "tubegreen"):
        picture = ImageChops.multiply(picture, Image.new("RGB", picture.size, (110, 255, 140)))
    if way.startswith("tube"):  # the lines of its screen
        lines = Image.new("L", (1, picture.height))
        lines.putdata([189 if y % 5 < 2 else 255 for y in range(picture.height)])
        lines = lines.resize(picture.size)
        picture = ImageChops.multiply(picture, Image.merge("RGB", (lines, lines, lines)))
    if way.startswith("sleeve"):  # darker towards its foot, where the words are
        shade, high = Image.new("L", (1, picture.height)), float(picture.height)
        shade.putdata([int(255 * (1 - .03 - .83 * max(0.0, (y / high - .3) / .7))) for y in range(picture.height)])
        shade = shade.resize(picture.size)
        picture = ImageChops.multiply(picture, Image.merge("RGB", (shade, shade, shade)))
    return picture


def _rounded(size, radius, corners=(True, True, True, True), big=4):
    from PIL import Image, ImageDraw

    mask = Image.new("L", (size[0] * big, size[1] * big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius * big, fill=255, corners=tuple(corners))
    return mask.resize(size, Image.LANCZOS)


def printed(source, width, height, way, radius=0, corners=(True, True, True, True)):
    """A picture of the library as it is printed (or shown on a small screen): ``way`` is one of ``PRINTS``. ``corners``:
    which are round (left top, right top, right bottom, left bottom)."""
    if not source:
        return None
    width, height = int(round(width)), int(round(height))
    name = ct._key("printed", source, width, height, way, radius, corners)

    def make():
        picture = _printed(source, width, height, way)
        if radius:
            picture = picture.convert("RGBA")
            picture.putalpha(_rounded(picture.size, int(radius), corners))
        return {"path": ct._save(picture, name)}

    return _path(ct._keep(name, make))


def comic_panel(source, width, height, lean, way, line, edge, ground):
    """A panel of a comic: the picture printed, a line round it and the white of the paper round that. It leans to the
    right by ``lean`` pixels over its height. The picture given back is ``lean`` + 14 + 2 margins wider and higher."""
    width, height, lean = int(width), int(height), int(lean)
    name = ct._key("panel", source, width, height, lean, way, line, edge, ground)
    thick, out = 7, 7

    def make():
        from PIL import Image

        pad = out + MARGIN
        size = (width + lean + 2 * pad, height + 2 * pad)

        def shape(grow):
            slip = lean * grow / float(height)  # the edges stay on their slant as the shape grows
            left, right, top, foot = pad - grow, pad + width + grow, pad - grow, pad + height + grow
            return _cut(size, ((left + lean + slip, top), (right + lean + slip, top), (right - slip, foot), (left - slip, foot)))

        picture = Image.new("RGBA", size, tuple(edge[:3]) + (0,))
        for grow, colour in ((out, edge), (0, line)):
            picture.paste(Image.new("RGBA", size, tuple(colour[:3]) + (255,)), (0, 0), shape(grow))
        inside = shape(-thick)
        try:
            still = _printed(source, width + lean, height, way) if source else None
        except Exception:
            still = None
        if still is None:
            still = Image.new("RGB", (width + lean, height), tuple(ground[:3]))
        layer = Image.new("RGB", size, tuple(ground[:3]))
        layer.paste(still, (pad, pad))
        picture.paste(layer, (0, 0), inside)
        alpha = shape(out)
        picture.putalpha(alpha)
        return {"path": ct._save(picture, name), "margin": pad}

    return ct._keep(name, make)


def torn(source, width, height, strength=1.0):
    """A picture with torn edges, as pulled over with a dry brush. (The mask is made with the skin's pictures.)"""
    if not source:
        return None
    width, height = int(width), int(height)
    name = ct._key("torn", source, width, height, strength)

    def make():
        from PIL import Image

        with Image.open(os.path.join(_MEDIA, "cv8_torn.png")) as found:
            mask = found.convert("RGBA").getchannel("A").resize((width, height), Image.LANCZOS)
        picture = _graded(_open(source, width, height, 0.5, 0.4), 1.0, strength)
        picture.putalpha(mask)
        return {"path": ct._save(picture, name)}

    return _path(ct._keep(name, make))


def slanted(source, width, height, lean, strength=1.0):
    """A picture whose right side leans: its foot is ``lean`` shorter; its left side leans the other way."""
    if not source:
        return None
    width, height, lean = int(width), int(height), int(lean)
    name = ct._key("slanted", source, width, height, lean, strength)

    def make():
        picture = _graded(_open(source, width, height, 0.45, 0.38), 1.0, strength)
        picture.putalpha(_cut((width, height), ((lean, 0), (width, 0), (width - lean, height), (0, height))))
        return {"path": ct._save(picture, name)}

    return _path(ct._keep(name, make))


# --- shapes ---------------------------------------------------------------------------------------
def plate(width, height, fill, line, thick, radius=0):
    """A box with a line round it, ``MARGIN`` clear pixels round that: ``{"path", "margin"}``."""
    width, height = int(round(width)), int(round(height))
    name = ct._key("plate", width, height, fill, line, thick, radius)

    def make():
        from PIL import Image, ImageDraw

        big = 4 if radius else 1
        size = (width + 2 * MARGIN, height + 2 * MARGIN)
        picture = Image.new("RGBA", (size[0] * big, size[1] * big), tuple((line if thick else fill)[:3]) + (0,))
        draw = ImageDraw.Draw(picture)
        box = [MARGIN * big, MARGIN * big, (MARGIN + width) * big - 1, (MARGIN + height) * big - 1]
        if radius:
            draw.rounded_rectangle(box, radius * big, fill=tuple(fill), outline=tuple(line), width=int(thick * big))
            picture = picture.resize(size, Image.LANCZOS)
        else:
            draw.rectangle(box, fill=tuple(line if thick else fill))
            if thick:
                draw.rectangle([box[0] + thick, box[1] + thick, box[2] - thick, box[3] - thick], fill=tuple(fill))
        return {"path": ct._save(picture, name), "margin": MARGIN}

    return ct._keep(name, make)


def key(width, height, radius, lip=0, ring=0):
    """A button in white: a box with round corners, ``lip`` pixels at its foot a little darker (a key that can be pressed),
    or only its edge, ``ring`` pixels thick. The colour comes when it is drawn. The path, or None."""
    width, height = int(round(width)), int(round(height))
    radius = min(radius, height / 2.0, width / 2.0)
    name = ct._key("key", width, height, radius, lip, ring)

    def make():
        from PIL import Image, ImageDraw

        big = 4
        size, box = (width * big, height * big), [0, 0, width * big - 1, height * big - 1]
        alpha = Image.new("L", size, 0)
        draw = ImageDraw.Draw(alpha)
        if ring:
            draw.rounded_rectangle(box, radius * big, fill=0, outline=255, width=int(ring * big))
        else:
            draw.rounded_rectangle(box, radius * big, fill=255)
        alpha = alpha.resize((width, height), Image.LANCZOS)
        picture = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        if lip:
            picture.paste((209, 209, 209, 0), (0, height - int(lip), width, height))
        picture.putalpha(alpha)
        return {"path": ct._save(picture, name)}

    return _path(ct._keep(name, make))


def loose(text, font, size, line=1.0, seed=1):
    """Loose letters on a rail: each a little off its place and not quite upright. As ``canvas_type.word``."""
    text, size = str(text or ""), max(6, int(round(size)))
    if not text or not ct.can_write(text, font):
        return None
    name = ct._key("loose", text, font, size, line, seed)

    def make():
        from PIL import Image, ImageChops, ImageDraw

        face, rnd = ct._font(font, size), random.Random(seed * 100 + len(text))
        at, places = 0.0, []
        for ch in text:
            places.append((ch, at, rnd.uniform(-size * .02, size * .025), rnd.uniform(-1.6, 1.6)))
            at += face.getlength(ch) + rnd.uniform(.02, .06) * size
        over, under = ct.reach(face, text, size, line)
        margin, high = ct.MARGIN + int(size * .06), int(round(size * line)) + over + under
        wide = int(round(at)) + 1
        mask, base = Image.new("L", (wide + 2 * margin, high), 0), ct._baseline(face, size, line) + over
        for ch, left, down, turn in places:
            if ch.isspace():
                continue
            box_w = int(face.getlength(ch)) + 2 * margin
            one = Image.new("L", (box_w, high), 0)
            ImageDraw.Draw(one).text((margin, base), ch, font=face, fill=255, anchor="ls")
            one = one.rotate(-turn, Image.BICUBIC, center=(box_w / 2.0, base - size * .36), translate=(0, int(round(down))))
            spot = (int(round(left)), 0)
            under = mask.crop((spot[0], 0, spot[0] + box_w, high))
            mask.paste(ImageChops.lighter(under, one), spot)
        return {"path": ct._save(ct._white(mask), name), "width": wide, "height": high, "margin": margin, "rise": over}

    return ct._keep(name, make)


def _on_screen(mask, ink, way):
    """Letters as a video camera writes them: ``tape`` with its colours a little apart, ``glow`` for a one-colour screen,
    ``plain`` with a dark edge only. In their own colours."""
    from PIL import Image, ImageChops, ImageFilter

    size = mask.size
    out = Image.new("RGBA", size, (0, 0, 0, 0))

    def lay(shape, colour, strength):
        layer = Image.new("RGBA", size, tuple(colour) + (0,))
        layer.putalpha(shape.point([int(v * strength) for v in range(256)]))
        out.alpha_composite(layer)

    soft = mask.filter(ImageFilter.GaussianBlur(3))
    if way == "tape":
        lay(ImageChops.offset(soft, -3, 0), (255, 60, 60), .5)
        lay(ImageChops.offset(soft, 3, 0), (60, 120, 255), .5)
        lay(ImageChops.offset(mask, 2, 2), (0, 0, 0), .75)
    else:
        lay(soft, tuple(ink[:3]) if way == "glow" else (0, 0, 0), .8)
        lay(ImageChops.offset(mask, 1, 1), (0, 0, 0), .8)
    lay(mask, tuple(ink[:3]), ink[3] / 255.0)
    return out


def on_screen(text, size, ink, way, line=1.0):
    """A text of the camcorder, as ``canvas_type.word`` but in its own colours."""
    text, size = str(text or ""), max(6, int(round(size)))
    if not text or not ct.can_write(text, "screen"):
        return None
    name = ct._key("screen", text, size, ink, way, line)

    def make():
        from PIL import Image

        over, under = ct.reach(ct._font("screen", size), text, size, line)
        mask, wide, margin = ct.mask_of(text, "screen", size, line, 0.02, 0, over, under)
        roomy = Image.new("L", (mask.width + 12, mask.height), 0)
        roomy.paste(mask, (6, 0))
        return {"path": ct._save(_on_screen(roomy, ink, way), name), "width": wide, "height": mask.height, "margin": margin + 6, "rise": over}

    return ct._keep(name, make)


def figures_on_screen(size, ink, way, line=1.0):
    """The figures of the camcorder's clock (see ``canvas_type.figures``)."""
    out, wide = {}, 0
    for ch in "0123456789:":
        one = on_screen(ch, size, ink, way, line)
        if one is None:
            return None
        out.update({"margin": one["margin"], "height": one["height"], ch: (one["path"], one["width"])})
        if ch != ":":
            wide = max(wide, one["width"])
    out["figure"] = wide
    return out


# --- pictures that change with the time -------------------------------------------------------------
def bulb_places(width, height, gap=40.0, inset=15.0) -> list:
    """Where the bulbs round a sign are, clockwise from the upper left."""
    n1, n2 = max(2, int(round((width - 2 * inset) / gap))), max(1, int(round((height - 2 * inset) / gap)))
    a, b = (width - 2 * inset) / n1, (height - 2 * inset) / n2
    return ([(inset + i * a, inset) for i in range(n1)] + [(width - inset, inset + i * b) for i in range(n2)]
            + [(width - inset - i * a, height - inset) for i in range(n1)] + [(inset, height - inset - i * b) for i in range(n2)])


def bulbs(width, height, out, on, glow, off, radius=8.0):
    """The bulbs round a sign, ``out`` of them dark. A picture of the sign's size and 12 pixels more on every side."""
    width, height = int(width), int(height)
    name = ct._key("bulbs", width, height, out, on, glow, off, radius)
    pad = 12

    def make():
        from PIL import Image, ImageDraw

        big, reach = 4, int(math.ceil(radius * 2.7))
        side = 2 * reach

        def one(lit):
            tile = Image.new("RGBA", (side * big, side * big), tuple(glow[:3]) + (0,))
            m = side * big / 2.0
            if lit:
                shine = Image.radial_gradient("L").resize(tile.size)  # black in the middle, white at the edge
                shine = shine.point([int(max(0, 255 * .95 * (1 - v / 180.0)) * glow[3] / 255.0) for v in range(256)])
                tile.putalpha(shine)
            draw_on = Image.new("RGBA", tile.size, (0, 0, 0, 0))
            draw, r = ImageDraw.Draw(draw_on), radius * big
            draw.ellipse((m - r, m - r, m + r, m + r), fill=tuple(on if lit else off))
            tile.alpha_composite(draw_on)
            spot = Image.new("RGBA", tile.size, (0, 0, 0, 0))
            c, s = m - r * .3, r * .3
            ImageDraw.Draw(spot).ellipse((c - s, c - s, c + s, c + s), fill=(255, 255, 255, int((242 if lit else 41) * on[3] / 255.0)))
            tile.alpha_composite(spot)
            return tile.resize((side, side), Image.LANCZOS)

        lit_one, dark_one = one(True), one(False)
        picture = Image.new("RGBA", (width + 2 * pad, height + 2 * pad), tuple(glow[:3]) + (0,))
        for index, (x, y) in enumerate(bulb_places(width, height)):
            left, top = int(round(x + pad - reach)), int(round(y + pad - reach))
            tile = dark_one if index < out else lit_one
            crop = (max(0, -left), max(0, -top))
            picture.alpha_composite(tile, (max(0, left), max(0, top)), crop)
        return {"path": ct._save(picture, name)}

    return _path(ct._keep(name, make))


DRY_FROM, DRY_TO = -0.2, 0.62  # how much of a stroke has dried away, from its left end, at the start and at the end
DRY_EDGE = 0.24  # how wide the part is that is drying


def dried(picture, step, steps):
    """A brush stroke (one of the skin's pictures) of which ``step`` of ``steps`` has dried away, from left to right."""
    gone = DRY_FROM + (DRY_TO - DRY_FROM) * step / float(max(1, steps))
    if step <= 0:
        return os.path.join(_MEDIA, picture)
    name = ct._key("dried", picture, step, steps)

    def make():
        from PIL import Image, ImageChops

        with Image.open(os.path.join(_MEDIA, picture)) as found:
            alpha = found.convert("RGBA").getchannel("A")
        with Image.open(os.path.join(_MEDIA, "cv8_grain.png")) as found:
            grain = found.convert("L").resize(alpha.size, Image.BILINEAR)
        ramp = Image.new("L", (alpha.width, 1))
        ramp.putdata([int(max(0, min(255, 255 * (1.0 - (x / float(alpha.width) - gone) / DRY_EDGE)))) for x in range(alpha.width)])
        ramp = ramp.resize(alpha.size, Image.NEAREST)
        away = ImageChops.add(ramp, grain, 1, -255).point([min(255, v * 7) for v in range(256)])
        return {"path": ct._save(ct._white(ImageChops.multiply(alpha, ImageChops.invert(away))), name)}

    return _path(ct._keep(name, make))


def frame_of(live, step):
    """The picture of a part whose ``live`` is of the kind ``made`` after ``step`` steps."""
    try:
        if live["what"] == "bulbs":
            width, height, on, glow, off = live["args"]
            return bulbs(width, height, step, on, glow, off)
        if live["what"] == "dried":
            return dried(live["args"][0], step, live["steps"])
    except Exception:
        pass
    return None


# --- the front page ---------------------------------------------------------------------------------
def _lines(text, face, room, most) -> list:
    """A text broken into lines no wider than ``room``; what does not fit in ``most`` lines ends in three dots."""
    out, line = [], ""
    for word in str(text or "").split():
        longer = ("%s %s" % (line, word)).strip()
        if line and face.getlength(longer) > room:
            out.append(line)
            line = word
        else:
            line = longer
    if line:
        out.append(line)
    if len(out) > most:
        out = out[:most]
        last = out[-1]
        while last and face.getlength(last + "…") > room:
            last = last[:-1].rstrip()
        out[-1] = last + "…"
    return out


def _fitted(text, font, size, room, least=0.4):
    """The typeface at the size at which the text is no wider than ``room``."""
    wide = ct._font(font, size).getlength(text)
    return ct._font(font, size if wide <= room else max(int(size * least), int(size * room / wide)))


NEWS_FONTS = ("news", "newsbold")


def readable(*texts) -> bool:
    """Whether the newspaper has every letter of these texts."""
    return all(ct.can_write(str(text or ""), "news") for text in texts)


def _short(text, font, face, room) -> str:
    text = str(text or "")
    if face.getlength(text) <= room:
        return text
    while text and face.getlength(text + "…") > room:
        text = text[:-1].rstrip()
    return text + "…"


PAGE_W = 860
PAGE_H = 880  # no higher than this
SHADE = 60  # the shadow of a page reaches this far round it


def _with_shadow(sheet, blur, drop, dark, pad):
    """A sheet of paper with its shadow, on a clear ground ``pad`` larger on every side."""
    from PIL import Image, ImageFilter

    size = (sheet.width + 2 * pad, sheet.height + 2 * pad)
    small = 4  # the shadow is soft: it is painted at a quarter of the size
    shade = Image.new("L", (size[0] // small + 1, size[1] // small + 1), 0)
    alpha = sheet.getchannel("A").resize((max(1, sheet.width // small), max(1, sheet.height // small)))
    shade.paste(alpha, (pad // small, (pad + drop) // small))
    shade = shade.filter(ImageFilter.GaussianBlur(blur / float(small))).resize(size, Image.BILINEAR)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.putalpha(shade.point([int(v * dark) for v in range(256)]))
    out.alpha_composite(sheet, (pad, pad))
    return out


def front_page(name_line, facts, headline, source, columns, side_title, side, look):
    """The whole front page but its foot (the time and the buttons): ``{"path", "width", "height", "margin", "foot"}``.
    ``facts`` are the words of the line under the name, ``columns`` the plot, ``side`` the further episodes. ``look`` has
    the colours ``bg``, ``ink``, ``soft`` and ``red``, the ``way`` the picture is printed and ``tabloid``."""
    if not readable(name_line, headline, columns, side_title, *(tuple(facts) + tuple(side))):
        return None
    name = ct._key("page", name_line, facts, headline, source, columns, side_title, side, sorted(look.items()))

    def make(still_h=290):
        from PIL import Image, ImageDraw

        ink, soft, red = tuple(look["ink"]), tuple(look["soft"]), tuple(look["red"])
        tabloid, pad, wide = look["tabloid"], 34, PAGE_W
        inner = wide - 2 * pad
        sheet = Image.new("RGBA", (wide, 1400), tuple(look["bg"][:3]) + (255,))
        ink_on = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(ink_on)
        middle, y = wide / 2.0, 26

        def written(text, font, size, line, top, colour, anchor="ms", x=None, room=inner):
            face = _fitted(text, font, size, room)
            base = top + ct._baseline(face, face.size, line) + int((size - face.size) * line / 2.0)
            draw.text((middle if x is None else x, base), text, font=face, fill=colour, anchor=anchor)
            return top + int(round(size * line))

        def rule(top, double):
            draw.rectangle((pad, top, wide - pad - 1, top + 2), fill=ink)
            draw.rectangle((pad, top + 5, wide - pad - 1, top + 5), fill=ink)
            return top + 6 + (8 if double else 0)

        if tabloid:
            draw.rectangle((0, y, wide, y + 109), fill=red)
            y = written(name_line, "headline", 76, 1.1, y + 10, (255, 255, 255, 255)) + 16
        else:
            y = written(name_line, "blackletter", 76, 1.1, y, ink) + 8
            y = rule(y, False)
        y += 8
        face = ct._font("news", 21)
        third = inner / 3.0
        three = tuple(facts) + ("", "", "")
        for index, (anchor, x) in enumerate((("ls", pad), ("ms", middle), ("rs", wide - pad))):
            draw.text((x, y + ct._baseline(face, 21, 1.2)), _short(three[index], "news", face, third * (1.25 if index < 2 else .8)),
                      font=face, fill=soft, anchor=anchor)
        y = rule(y + 25 + 8, False)
        y += 10 if tabloid else -10
        type_, size = "anton" if tabloid and ct.can_write(headline, "anton") else "headline", 176 if tabloid else 196
        lines, fitted = ct.broken(headline, size, inner, lambda words, at: ct.width(words, type_, at), 3, (1.0, 0.5, 0.36), 0.25)
        y += 14 if len(lines) > 1 and not tabloid else 0
        for words in lines:
            y = written(words, type_, size if len(lines) == 1 else fitted, 1.1, y, red if tabloid else ink)
        y += 4 if tabloid or len(lines) > 1 else -2
        y += 14
        top, body_w = y, inner - (250 + 24 if side else 0)
        text_x, text_w, text_y, most = pad, body_w, y, 7
        if source:
            try:
                still = _printed(source, body_w, still_h, look["way"], .45, .35)
                sheet.paste(still, (pad, y))
                text_y, most = y + still_h + 14, 5
            except Exception:
                pass
        face, high = ct._font("news", 24), 31
        column = (text_w - 22) / 2.0
        lines = _lines(columns, face, column, 2 * most)
        half = (len(lines) + 1) // 2
        for index, value in enumerate(lines):
            x = text_x + (column + 22 if index >= half else 0)
            draw.text((x, text_y + (index % half if half else 0) * high + ct._baseline(face, 24, 1.28)), value, font=face, fill=ink, anchor="ls")
        y = text_y + max(1, half) * high
        if side:
            y = max(y, top + 47 + 30 * min(3, len(side)))  # (a page without a picture is low)
            x = wide - pad - 250
            face = _fitted(side_title, "newsbold", 25, 228)
            draw.text((x + 22, top + ct._baseline(face, 25, 1.1)), side_title, font=face, fill=ink, anchor="ls")
            draw.rectangle((x + 22, top + 36, wide - pad - 1, top + 36), fill=soft)
            face, at = ct._font("news", 22), top + 47
            for value in side:
                for part in _lines(value, face, 228, 2):
                    if at + 30 > y:
                        break
                    draw.text((x + 22, at + ct._baseline(face, 22, 1.35)), part, font=face, fill=ink, anchor="ls")
                    at += 30
            draw.rectangle((x, top, x, y - 1), fill=soft)
        y += 20
        draw.rectangle((pad, y, wide - pad - 1, y + 2), fill=ink)
        foot = y + 3 + 18
        sheet.alpha_composite(ink_on)
        sheet = sheet.crop((0, 0, wide, foot + 72 + 30))
        height = sheet.height
        if source and height > PAGE_H and still_h > 180:  # a long plot: a lower picture, and the page stays on the screen
            return make(max(180, still_h - (height - PAGE_H)))
        sheet = _with_shadow(sheet, 22, 26, .65, SHADE)
        return {"path": ct._save(sheet, name), "width": wide, "height": height, "margin": SHADE, "foot": foot}

    return ct._keep(name, make)


TORN = ((0, 2), (6, 0), (14, 2.5), (23, .5), (33, 2.6), (45, 0), (58, 2.2), (70, .4), (82, 2.4), (92, .2), (100, 2), (99.4, 22), (100, 44),
        (99.2, 66), (100, 98), (90, 100), (78, 97.6), (66, 100), (52, 97.8), (40, 100), (27, 97.6), (15, 100), (6, 98), (0, 100), (.6, 74),
        (0, 50), (.7, 26))


def clipping(width, height, source, spot, headline, size, at, kicker, look):
    """A piece torn out of a newspaper: the picture at ``spot`` (left, top, width, height), a small line and the headline
    from ``at`` (left, top, room). ``{"path", "margin"}``."""
    if not readable(headline, kicker):
        return None
    width, height = int(width), int(height)
    name = ct._key("clipping", width, height, source, spot, headline, size, at, kicker, sorted(look.items()))

    def make():
        from PIL import Image, ImageDraw

        sheet = Image.new("RGBA", (width, height), tuple(look["bg"][:3]) + (255,))
        if source and spot:
            try:
                sheet.paste(_printed(source, spot[2], spot[3], look["way"], .45, .35), (int(spot[0]), int(spot[1])))
            except Exception:
                pass
        ink_on = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(ink_on)
        left, top, room = at
        if kicker:
            face = ct._font("news", 23)
            base = top + ct._baseline(face, 23, 1.1)
            draw.text((left, base), _short(kicker, "news", face, room), font=face, fill=tuple(look["soft"]), anchor="ls")
            # leaning letters: the typeface has none of its own here
            ink_on = ink_on.transform(ink_on.size, Image.AFFINE, (1, .2, -.2 * base, 0, 1, 0), Image.BICUBIC)
            draw = ImageDraw.Draw(ink_on)
            top += 19
        two = kicker or spot  # (the strip has the height of one line)
        lines, fitted = ct.broken(headline, size, room, lambda words, at: ct.width(words, "headline", at), 2 if two else 1, (1.0, 0.5), 0.36 if two else 0.6)
        face = ct._font("headline", max(6, int(fitted)))
        top += (size - fitted * len(lines)) * .55
        for words in lines:
            draw.text((left, int(top) + ct._baseline(face, face.size, 1.1)), words, font=face, fill=tuple(look["ink"]), anchor="ls")
            top += fitted * 1.1
        sheet.alpha_composite(ink_on)
        sheet.putalpha(_cut((width, height), [(x * width / 100.0, y * height / 100.0) for x, y in TORN]))
        sheet = _with_shadow(sheet, 13, 14, .55, 40)
        return {"path": ct._save(sheet, name), "margin": 40}

    return ct._keep(name, make)
