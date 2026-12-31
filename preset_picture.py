# -*- coding: utf-8 -*-
"""Paint a drawn dialog into a picture, the way ``skip_canvas_draw`` puts it on a Kodi window (needs Pillow, no Kodi).

The pictures on the walls of the two Studios come from here: the ones of the built-in presets are made ahead of time
(``tools/gen_preset_thumbs.py``), those of a saved preset on the machine it was saved on (``preset_pictures.py``), with
the options it was saved with. What is painted is a moment of the real dialog: its own pictures (``resources/skins/
default/media``), its own words, over a scene of a show that does not exist (``resources/preset_art``).
"""

from __future__ import annotations

import math
import os
import re
import time

import canvas_paint
import canvas_type
import skip_canvas as cv
import skip_canvas_draw as draw
import skip_canvas_ideas as ideas
import skip_canvas_looks as looks
import skip_canvas_round7 as cv7

HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA = os.path.join(HERE, "resources", "skins", "default", "media")
FONTS = os.path.join(HERE, "resources", "fonts")
ART = os.path.join(HERE, "resources", "preset_art")
SCREEN = (int(cv.SCREEN_W), int(cv.SCREEN_H))
TILE = (426, 240)  # a tile of the wall on a 1920 x 1080 screen
FOLDER = "1080"

# The order in which the skin file draws its places: the first lies under everything. What a design makes itself (texts,
# icons, bars) comes after all of them. ``tests/test_preset_picture.py`` holds it to the skin file.
UNDER = ("back", "back_shade", "overlay9", "overlay")  # behind the dialog: these are not zoomed with it
ORDER = UNDER + (
    "shadow", "shadow_2", "shadow_3", "shadow_s", "shadow_s2", "shadow_s3", "hard", "hard_c", "hard_m", "hard_h",
    "hard_i", "hard_j", "hard_k", "art", "plate", "plate2", "plate_c", "plate_m", "plate_h", "plate_i", "plate_j",
    "plate_k", "cut", "cut2", "cut3", "cut4", "fill_c", "pic_card", "pic_card_h", "box", "chip", "box2", "box3",
    "outline", "pic", "pic_s", "pic_h", "pic2", "pic3", "pic2_h", "pic3_h", "pic_po", "pic_po_h", "pic_t1", "pic_t2",
    "pic_t3", "pic_i", "pic_fold", "pic_slant", "art2", "art3", "logo", "button", "fill_v", "fill_h", "fill_b", "fill_p")
_RANK = {name: index for index, name in enumerate(ORDER)}
TINTED = ("overlay", "back_shade", "hard", "art", "cut", "fill_c", "outline")  # places that take a colour
PARTS = {"plate": "plate", "plate2": "plate", "plate_c": "platec", "plate_m": "platem", "plate_h": "plate", "plate_i": "platei",
         "plate_j": "platej", "plate_k": "platek", "box": "box", "box2": "box", "box3": "box", "chip": "chip", "outline": "outl"}
SHAPES = {"back": "back", "logo": "logo", "s": "pic_s", "h": "pic_h", "r2": "pic2", "r3": "pic3", "p": "pic_po", "ph": "pic_po_h",
          "card": "pic_card", "t1": "pic_t1", "t2": "pic_t2", "t3": "pic_t3", "fold": "pic_fold", "i": "pic_i", "slant": "pic_slant"}
HARD_SHAPES = {"pic": "pic_h", "pic_s": "pic_h", "pic2": "pic2_h", "pic3": "pic3_h", "pic_po": "pic_po_h", "pic_card": "pic_card_h",
               "pic_i": "pic_h", "pic_t1": "pic_h", "pic_t2": "pic_h", "pic_t3": "pic_h"}
MASKS = {"pic": "cv_mask_r", "pic2": "cv_mask_r", "pic3": "cv_mask_r", "pic_s": "cv_mask_s", "pic_po": "cv_mask_p", "pic_t1": "cv_mask_t1",
         "pic_t2": "cv_mask_t2", "pic_t3": "cv_mask_t3", "pic_i": "cv_mask_i", "pic_fold": "cv_mask_f", "pic_card": "cv_mask_c",
         "pic_card_h": "cv_mask_ch", "pic_slant": "cv8_mask_slant"}
_WHITE = (255, 255, 255, 255)
_TAG = re.compile(r"\[(/?)(B|I|COLOR|UPPERCASE|LOWERCASE|LIGHT)(?: ([0-9A-Fa-f]{8}|\w+))?\]")


# --- pictures -------------------------------------------------------------------------------------
_OPEN = {}
_FACES = {}
OTHER_FONT = ""  # a typeface file for words Figtree has no letters for (``preset_pictures`` sets it: Kodi's Arial)


def _open(name):
    """A picture by its path, or by its name in the media folder; None when it is not there."""
    from PIL import Image

    name = str(name or "")
    if not name:
        return None
    if name not in _OPEN:
        if len(_OPEN) > 120:
            _OPEN.clear()
        path = name if os.path.isabs(name) else os.path.join(MEDIA, name)
        _OPEN[name] = None
        for _try in range(3):
            try:
                with Image.open(path) as found:
                    _OPEN[name] = found.convert("RGBA")
                break
            except FileNotFoundError:
                break
            except (OSError, ValueError):  # held by another program for a moment
                time.sleep(0.05)
    return _OPEN[name]


def _tinted(picture, colour):
    from PIL import Image

    colour = tuple(max(0, min(255, int(v))) for v in colour[:4])
    if colour == _WHITE:
        return picture
    bands = [band.point([v * share // 255 for v in range(256)]) for band, share in zip(picture.split(), colour)]
    return Image.merge("RGBA", bands)


def _sides(slot) -> tuple:
    """The nine-slice border of a place: left, top, right, bottom."""
    table = cv.BORDERS["1080"]
    name = next((key for key in ("shadow_s", "shadow", "cut") if slot.startswith(key)), slot)
    if name.startswith("hard"):
        name = "plate" + name[4:]
    if name == "overlay9":
        name = "overlay"
    value = table.get(name, table["plate" if name.startswith("plate") else "box"])
    if isinstance(value, str):
        return tuple(int(part) for part in value.split(","))
    return (int(value),) * 4


def _nine(source, width, height, sides):
    """The picture stretched as Kodi does it: its corners keep their size."""
    from PIL import Image

    left, top, right, foot = sides
    wide, high = source.size
    left, right = min(left, width // 2), min(right, width // 2)
    top, foot = min(top, height // 2), min(foot, height // 2)
    out = Image.new("RGBA", (width, height))
    for a0, a1, x0, x1 in ((0, sides[0], 0, left), (sides[0], wide - sides[2], left, width - right), (wide - sides[2], wide, width - right, width)):
        for b0, b1, y0, y1 in ((0, sides[1], 0, top), (sides[1], high - sides[3], top, height - foot), (high - sides[3], high, height - foot, height)):
            if a1 > a0 and b1 > b0 and x1 > x0 and y1 > y0:
                out.paste(source.resize((x1 - x0, y1 - y0), Image.BILINEAR, box=(a0, b0, a1, b1)), (x0, y0))
    return out


def _cover(source, width, height):
    """The picture filling the size; what does not fit is cut off."""
    from PIL import Image

    scale = max(width / float(source.width), height / float(source.height))
    wide, high = min(source.width, width / scale), min(source.height, height / scale)
    left, top = (source.width - wide) / 2.0, (source.height - high) / 2.0
    return source.resize((width, height), Image.LANCZOS, box=(left, top, left + wide, top + high))


def _inside(source, width, height):
    """The whole picture inside the size, in its middle."""
    from PIL import Image

    scale = min(width / float(source.width), height / float(source.height))
    small = source.resize((max(1, int(source.width * scale)), max(1, int(source.height * scale))), Image.LANCZOS)
    out = Image.new("RGBA", (width, height))
    out.paste(small, ((width - small.width) // 2, (height - small.height) // 2))
    return out


def _face(size, bold, words=""):
    """The typeface of a text: Skippy brings the cuts a skin has (plain, half bold for small texts, bold for large)."""
    from PIL import ImageFont

    other = bool(OTHER_FONT and words and not canvas_type.can_write(words, "figtree"))
    key = (max(6, int(round(size))), bool(bold), other)
    if key not in _FACES:
        name = "Figtree-Regular.ttf" if not bold else "Figtree-SemiBold.ttf" if key[0] < 34 else "Figtree-Bold.ttf"
        _FACES[key] = ImageFont.truetype(OTHER_FONT if other else os.path.join(FONTS, name), key[0])
    return _FACES[key]


def runs_of(text, bold, colour) -> list:
    """A label's text as ``(words, bold, colour)``: Kodi's own marks ([B], [COLOR ...]) read, others dropped."""
    out, at, heavy, inks = [], 0, 0, [tuple(colour)]
    text = str(text)
    for mark in _TAG.finditer(text):
        if mark.start() > at:
            out.append((text[at:mark.start()], bool(bold or heavy), inks[-1]))
        at = mark.end()
        closing, name, value = mark.groups()
        if name == "B":
            heavy = max(0, heavy + (-1 if closing else 1))
        elif name == "COLOR":
            if closing:
                inks = inks[:-1] or [tuple(colour)]
            elif value and re.fullmatch(r"[0-9A-Fa-f]{8}", value):
                alpha, red, green, blue = (int(value[i:i + 2], 16) for i in (0, 2, 4, 6))
                inks.append((red, green, blue, alpha))
            else:
                inks.append(inks[-1])
    if at < len(text):
        out.append((text[at:], bool(bold or heavy), inks[-1]))
    return out


# --- the painting ---------------------------------------------------------------------------------
class _Painter:
    def __init__(self, drawing, options, texts, scene, focus):
        self.drawing, self.options, self.texts = drawing, options, texts
        self.scene, self.focused = scene, focus
        look = cv.adjusted(looks.look(options.look, drawing.corners), options)
        rule = cv.rule_of(options.design, options.size)
        if rule.get("bare") and not rule.get("plated"):
            look = cv.bare_look(look, drawing.corners)
        self.look, self.code = look, options.look
        self.button_code = look.get("button_code", options.look)
        share = max(0.0, min(100.0, float(texts.percent or 0.0))) / 100.0
        self.gone = 1.0 - share if options.falling else share
        self.step = int(self.gone * cv.STEPS + 1e-6)
        done = self.step / float(cv.STEPS)
        self.climb = (drawing.climb[0] * done, drawing.climb[1] * done) if drawing.climb else (0.0, 0.0)
        self.canvas = None
        # the colours and the choice in use, exactly as on a window
        self._ink = lambda op: draw.Canvas._ink(self, op)
        self._wanted = lambda op: draw.Canvas._wanted(self, op)

    # ................................................................. putting a part on the picture
    def _over(self, layer, x, y):
        x, y = int(round(x + self.climb[0])), int(round(y + self.climb[1]))
        wide, high = self.canvas.size
        if x >= wide or y >= high or x + layer.width <= 0 or y + layer.height <= 0:
            return
        self.canvas.alpha_composite(layer, (max(0, x), max(0, y)), (max(0, -x), max(0, -y), min(layer.width, wide - x), min(layer.height, high - y)))

    def _put(self, layer, op, x, y):
        """A part at its place, leaning and grown as far as it is at this moment."""
        from PIL import Image

        turn = float(op.get("turn") or 0.0) + float(op.get("tilt") or 0.0) * self.step / cv.STEPS
        size = (1.0 + float(op.get("grow") or 0.0) / 100.0) ** (self.step / float(cv.STEPS))
        if not op.get("pivot") or (abs(turn) < 1e-3 and abs(size - 1.0) < 1e-3):
            return self._over(layer, x, y)
        px, py = op["pivot"]
        t = math.radians(turn)
        dx, dy = (x + layer.width / 2.0 - px) * size, (y + layer.height / 2.0 - py) * size
        cx, cy = px + dx * math.cos(t) - dy * math.sin(t), py + dx * math.sin(t) + dy * math.cos(t)
        if abs(size - 1.0) >= 1e-3:
            layer = layer.resize((max(1, int(layer.width * size)), max(1, int(layer.height * size))), Image.BICUBIC)
        if abs(turn) >= 1e-3:
            layer = layer.rotate(-turn, Image.BICUBIC, expand=True)
        self._over(layer, cx - layer.width / 2.0, cy - layer.height / 2.0)

    @staticmethod
    def _box(rect) -> tuple:
        x, y, w, h = rect
        left, top = int(round(x)), int(round(y))
        return left, top, max(1, int(round(x + w)) - left), max(1, int(round(y + h)) - top)

    # ................................................................. the kinds of parts
    def slot(self, op, rect):
        from PIL import Image

        slot, name = op["slot"], op.get("tex")
        sides = _sides(slot)
        plain = slot in ("art", "art2", "art3", "overlay", "back_shade", "logo")
        if name == "shadow":
            name = "cv_shadow%s%s_%s.png" % ("_s" if slot.startswith("shadow_s") else "", "_h" if self.look["r"] == 0 else "", FOLDER)
        elif name == "glow":
            name = "cv_glow_%s_%s.png" % (self.code, FOLDER)
        elif name == "frame":
            name = cv.picture(self.code, self.drawing.corners, "frame", FOLDER)
        elif name in ("rd", "rdg"):
            name = "cv_ov_%s_%s.png" % (name, FOLDER)
        elif slot == "overlay" and name:
            name = "cv_ov_%s.png" % name
        elif slot.startswith("cut") and name:
            name = "%s_%s.png" % (name, FOLDER)
        elif not name:
            part = PARTS.get("plate" + slot[4:] if slot.startswith("hard") else slot)
            name = cv.picture(self.code, self.drawing.corners, part, FOLDER) if part else ""
        picture = _open(name)
        if picture is None:
            return
        x, y, w, h = self._box(rect)
        made = picture.resize((w, h), Image.LANCZOS) if plain else _nine(picture, w, h, sides)
        if op.get("color") and slot.startswith(TINTED):
            made = _tinted(made, op["color"])
        if slot.startswith("plate"):
            share = min(1.0, max(0, getattr(self.options, "plate_opacity", 95)) / 95.0)
            made = _tinted(made, (255, 255, 255, int(round(255 * share))))
        self._put(made, op, x, y)

    def button(self, op, rect):
        if op.get("bare"):
            return
        pill, which = op.get("pill"), op["which"]
        focused = which == self.focused
        tall = "b" if pill and rect[3] > 66 and self.look["rb"] > 100 and which in ("skip", "close") else ""
        style = getattr(self.options, "focus_style", "Look")
        colour = _WHITE
        if focused:
            part = op.get("on") or ("pillfoc" + tall if pill else "foc")
            if style == "Outline" and not op.get("on"):
                part = "pillfocl" + tall if pill else "focl"
            colour = {"Accent": self.options.accent or self.look["acc"], "Outline": self.look["ink"]}.get(style, _WHITE)
            name = cv.picture(self.button_code, self.drawing.corners, part, FOLDER)
        elif op.get("off") == "ghost":
            name = "cv_ghost_%s.png" % FOLDER
        elif op.get("ghost"):
            return
        else:
            part = op.get("off") if op.get("off") in ("tile", "ptile") else ("pill" + tall if pill else "btn")
            name = cv.picture(self.button_code, self.drawing.corners, part, FOLDER)
        picture = _open(name)
        if picture is not None:
            x, y, w, h = self._box(rect)
            self._put(_tinted(_nine(picture, w, h, _sides("tall" if tall else "button")), colour), op, x, y)

    def rect(self, op, rect, colour):
        from PIL import Image

        x, y, w, h = self._box(rect)
        self._put(Image.new("RGBA", (w, h), tuple(max(0, min(255, int(v))) for v in colour[:4])), op, x, y)

    def img(self, op, rect, colour, name):
        from PIL import Image

        picture = _open(name)
        if picture is None:
            return
        x, y, w, h = self._box(rect)
        made = picture.resize((w, h), Image.LANCZOS)
        strength = draw.outline_level(getattr(self.options, "text_outline", "Medium"))
        if op.get("shadow") and strength != "Off" and not self.drawing.overlaid:
            dark = _tinted(made, (0, 0, 0, int(235 * draw.OUTLINE[strength][0])))
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                self._put(dark, op, x + dx, y + dy)
        self._put(_tinted(made, colour), op, x, y)

    def fillslot(self, op, rect):
        rounded = {"fill_h": self.look["rb"] > 100, "fill_p": self.look["rb"] > 100, "fill_b": self.look["ri"] > 0}.get(op["slot"], self.look["r"] > 0)
        picture = _open("cv_%s_%s.png" % (op["slot"], FOLDER)) if rounded else None
        if picture is None:
            return self.rect(op, rect, self._ink(op))
        x, y, w, h = self._box(rect)
        if w > 0 and h > 0 and rect[2] > 0 and rect[3] > 0:
            self._put(_tinted(_nine(picture, w, h, _sides(op["slot"])), self._ink(op)), op, x, y)

    def _shape(self, op) -> str:
        """The place a picture of the library takes: hard corners where the look, or Artwork edges, has them."""
        slot = SHAPES.get(op.get("shape", "r"), "pic")
        edges = getattr(self.options, "art_edges", "Look")
        hard = self.look["ri"] == 0 if edges not in ("Straight", "Rounded") else edges == "Straight"
        return HARD_SHAPES.get(slot, slot) if hard else slot

    def pic(self, op, rect):
        from PIL import Image, ImageChops

        source = _open(op.get("src"))
        if source is None:
            return
        slot = self._shape(op)
        x, y, w, h = self._box(rect)
        made = _inside(source, w, h) if slot == "logo" else _cover(source, w, h)
        mask = _open(MASKS[slot] + ".png") if slot in MASKS else None
        if mask is not None:
            made.putalpha(ImageChops.multiply(made.getchannel("A"), mask.getchannel("A").resize((w, h), Image.BILINEAR)))
        self._put(made, op, x, y)
        if slot == "back" and not op.get("own_shade"):
            shade = _open("cv_ov_take.png")
            if shade is not None:
                self._over(shade.resize((w, h), Image.BILINEAR), x, y)

    def frame(self, op, rect):
        from PIL import Image

        source = _open(op.get("src"))
        if source is None:
            return
        x, y, w, h = self._box(rect)
        made = _cover(source, w, h) if op.get("crop") else _inside(source, w, h) if op.get("keep") else source.resize((w, h), Image.LANCZOS)
        shade = int(round(255 * max(0.0, min(1.0, float(op.get("dim", 1.0))))))
        self._put(_tinted(made, (shade, shade, shade, 255)), op, x, y)

    def digits(self, op, rect, colour):
        from PIL import Image

        x, y, w, h = rect
        figures = op.get("figures")
        shown = [ch for ch in str(op.get("text") or "") if ch.isdigit() or ch == ":"][-6:]

        def width_of(ch):
            return (figures["figure"] if ch != ":" else figures[":"][1]) if figures else ideas.digits_width(ch, h)

        total = sum(width_of(ch) for ch in shown)
        at = x + (w - total) / 2.0 if op.get("centre") else x + w - total if op.get("right") else x
        for ch in shown:
            wide = width_of(ch)
            own = figures[ch][1] + 2 * figures["margin"] if figures else wide
            picture = _open(figures[ch][0] if figures else "cv_dc.png" if ch == ":" else "cv_d%s.png" % ch)
            if picture is not None:
                left, top, width, height = self._box((at + (wide - own) / 2.0, y, own, h))
                self._put(_tinted(picture.resize((width, height), Image.LANCZOS), colour), op, left, top)
            at += wide

    def text(self, op, rect, colour):
        from PIL import Image, ImageDraw

        x, y, w, h = rect
        size = op["size"]
        runs = runs_of(op["text"], op.get("bold"), colour)
        faces = [_face(size, bold, words) for words, bold, _colour in runs]
        wide = sum(face.getlength(words) for face, (words, _b, _c) in zip(faces, runs))
        while wide > w + 2 and len(runs) == 1 and len(runs[0][0]) > 1:  # no room: Kodi ends it in dots
            runs = [(runs[0][0].rstrip("…")[:-1].rstrip() + "…",) + runs[0][1:]]
            wide = faces[0].getlength(runs[0][0])
            if runs[0][0] == "…":
                break
        if not runs:
            return
        align = op.get("align", "l")
        start = w - wide if align == "r" else (w - wide) / 2.0 if align == "c" else 0.0
        edge = 14  # room for what reaches over the place: the outline, a letter's tail
        layer = Image.new("RGBA", (int(max(w, wide)) + 2 * edge + 2, int(max(h, size * 1.4)) + 2 * edge))
        pen = ImageDraw.Draw(layer)
        middle = layer.height / 2.0

        def write(dx, dy, ink=None):
            at = edge + max(0.0, start) + dx
            for face, (words, _bold, own) in zip(faces, runs):
                pen.text((at, middle + dy), words, font=face, fill=tuple(max(0, min(255, int(v))) for v in (ink or own)[:4]), anchor="lm")
                at += face.getlength(words)

        copies = []
        if op.get("shadow"):
            copies = self._shades(op, x, y, w, h, wide)
        elif op.get("rim"):
            copies = [(dx, dy, op["rim"]) for dx, dy in ((-2, -2), (2, -2), (-2, 2), (2, 2))]
        for dx, dy, ink in copies:
            if ink[3] >= 250:
                write(dx, dy, ink)
            else:
                under = layer
                layer = Image.new("RGBA", under.size)
                pen = ImageDraw.Draw(layer)
                write(dx, dy, ink)
                under.alpha_composite(layer)
                layer = under
                pen = ImageDraw.Draw(layer)
        if copies:
            under = layer
            layer = Image.new("RGBA", under.size)
            pen = ImageDraw.Draw(layer)
            write(0, 0)
            under.alpha_composite(layer)
            layer = under
        else:
            write(0, 0)
        self._put(layer, op, x + min(0.0, start) - edge, y + h / 2.0 - middle)

    def _shades(self, op, x, y, w, h, wide) -> list:
        """The dark copies under a text on the video; the soft patch behind it is painted at once (``Canvas._shade``)."""
        from PIL import Image

        level = getattr(self.options, "text_shadow", "Mild")
        if self.drawing.overlaid and level in ("Medium", "Strong", "Heavy"):
            level = "Mild"
        copies, patch = draw.SHADES.get(level, draw.SHADES["Mild"])
        copies = list(copies)
        strength = draw.outline_level(getattr(self.options, "text_outline", "Medium"))
        size = op["size"]
        if strength != "Off" and not self.drawing.overlaid:
            dark, straight = draw.OUTLINE[strength]
            reach = 2 if size >= 30 and strength != "Light" else 1
            around = [(dx * reach, dy * reach, dark) for dx in (-1, 1) for dy in (-1, 1)]
            if straight:
                around += [(dx * reach, dy * reach, dark) for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))]
            copies = around + copies
        if patch:
            align = op.get("align", "l")
            start = x + w - wide if align == "r" else x + (w - wide) / 2.0 if align == "c" else x
            left, top, width, height = self._box((start - size * 1.3, y + h / 2.0 - size * 1.4, wide + 2.6 * size, size * 2.8))
            glow = _open("cv_txglow.png")
            if glow is not None:
                self._over(_tinted(glow.resize((width, height), Image.BILINEAR), (0, 0, 0, int(255 * patch))), left, top)
        return [(dx, dy, (0, 0, 0, int(255 * dark))) for dx, dy, dark in copies]

    def para(self, op, rect, colour):
        from PIL import Image, ImageDraw

        x, y, w, h = rect
        size = op["size"]
        face = _face(size, False, str(op.get("text") or ""))
        most = int(op.get("lines") or max(1, h // (size * 1.22)))
        lines, line = [], ""
        for word in str(op.get("text") or "").split():
            longer = ("%s %s" % (line, word)).strip()
            if line and face.getlength(longer) > w:
                lines.append(line)
                line = word
            else:
                line = longer
        lines = (lines + [line])[:most]
        layer = Image.new("RGBA", (int(w) + 4, int(size * 1.22 * len(lines) + size)))
        pen = ImageDraw.Draw(layer)
        for index, words in enumerate(lines):
            pen.text((0, size * (0.61 + 1.22 * index)), words, font=face, fill=tuple(int(v) for v in colour[:4]), anchor="lm")
        self._put(layer, op, x, y)

    def video(self, rect):
        x, y, w, h = self._box(rect)
        self._over(_cover(self.scene, w, h), x, y)

    # ................................................................. the moment
    def _at_this_moment(self, op) -> tuple:
        """``(seen, rect, colour, picture)`` of a part whose looks follow the time (``Canvas._live_one``)."""
        live, gone = op["live"], self.gone
        kind, rect, name = live["kind"], op["rect"], op.get("tex")
        colour = None
        if kind == "until":
            return gone < live["at"], rect, colour, name
        if kind == "after":
            return gone >= live["at"], rect, colour, name
        if kind == "frames":
            name = live["name"] % (int(gone * live["count"]) % live["count"])
        elif kind == "lit":
            share = max(0.0, min(1.0, gone * live["count"] - live["index"]))
            colour = op["color"][:3] + (int(round(op["color"][3] * (live["low"] + (1.0 - live["low"]) * share))),)
        elif kind == "disc":
            share = gone if live["rise"] else 1.0 - gone
            reach = math.sqrt(live["least"] ** 2 + (live["most"] ** 2 - live["least"] ** 2) * share)
            x, y, w, h = rect
            rect = (x + w / 2.0 - reach, y + h / 2.0 - reach, 2 * reach, 2 * reach)
        elif kind == "fade":
            share = min(1.0, gone / live.get("until", 1.0)) ** live.get("power", 1.0)
            colour = op["color"][:3] + (int(round(live["from"] + (live["to"] - live["from"]) * share)),)
        elif kind == "cell":
            left = (1.0 - gone) * live["count"]
            share = 1.0 if live["index"] < int(left + 1e-6) else 0.55 if live["index"] < left - 1e-6 else 0.14
            colour = looks.with_alpha(live["warn"] if 1.0 - gone < 0.25 else op["color"], share)
        elif kind == "made":
            name = canvas_paint.frame_of(live, int(gone * live["steps"] + 1e-6)) or name
        elif kind == "line":
            rect, thick, seen = cv7.line_piece(live, gone, False)
            return seen, rect, op.get("color"), live["corner"] % thick if live.get("corner") else name
        return True, rect, colour, name

    def _words(self, op):
        """The letters of a title light up one after the other (``Canvas._live_one``, kind ``words``)."""
        live = op.get("live") or {}
        if live.get("kind") != "words":
            return op
        lit = int(self.gone * sum(1 for ch in live["text"] if not ch.isspace()) + 1e-6)
        at, seen = 0, 0
        while at < len(live["text"]) and seen < lit:
            seen += 0 if live["text"][at].isspace() else 1
            at += 1
        r, g, b, a = live["ink"]
        pale = looks.argb((r, g, b, int(a * live["low"]))).replace("0x", "")
        return dict(op, text="%s[COLOR %s]%s[/COLOR]" % (live["text"][:at], pale, live["text"][at:]))

    def _ops(self) -> list:
        """The parts in the order they lie over each other, and what the first of several choices looks like."""
        ops = [dict(op) for op in self.drawing.ops]
        cards = [op for op in ops if op["t"] == "hot"]
        rows = next((op for op in ops if op.get("pick")), None)
        if cards and rows is None:  # the Queue: the frame stands round the first card, which is not dimmed
            x, y, w, h = cards[0]["rect"]
            h = w * cards[0].get("ratio", h / w)
            for op in ops:
                if op.get("slot") == "outline":
                    op["rect"] = (x - 6, y - 6, w + 12, h + 12)
            ops = [op for op in ops if op.get("key") != "veil0"]
        if rows is not None:  # the Departure board: its first row is the chosen one
            hot, plain = self.drawing.colours
            for op in ops:
                if op.get("row") is not None:
                    op["color"] = hot if op["row"] == 0 else plain
            ops = [op for op in ops if op.get("only", 0) == 0]

        def rank(op):
            slot = {"slot": op.get("slot"), "fillslot": op.get("slot"), "button": "button"}.get(op["t"])
            if op["t"] == "pic":
                slot = self._shape(op)
            return _RANK.get(slot, len(ORDER))

        return sorted(ops, key=rank)

    def _part(self, op):
        kind = op["t"]
        if kind == "hot" or op.get("hidden") or op.get("answers") or not self._wanted(op):
            return
        rect, colour, name = op["rect"], None, None
        if op.get("live") and op["live"]["kind"] != "words":
            seen, rect, colour, name = self._at_this_moment(op)
            if not seen:
                return
        if kind == "slot":
            self.slot(op, rect)
        elif kind == "button":
            self.button(op, rect)
        elif kind == "rect":
            self.rect(op, rect, colour or self._ink(op))
        elif kind == "img":
            if op.get("key") == "ring":
                was = str(op.get("tex") or "")
                name = cv.ring_frame(self.texts.percent, cv.BUTTON_RING if was.startswith(cv.BUTTON_RING) else "sl_ring_")
            self.img(op, rect, colour or self._ink(op), name or draw.Canvas._picture_name(self, op))
        elif kind == "fillslot":
            self.fillslot(op, rect)
        elif kind == "pic":
            self.pic(op, rect)
        elif kind == "frame":
            self.frame(op, rect)
        elif kind == "digits":
            self.digits(op, rect, colour or self._ink(op))
        elif kind == "text":
            self.text(self._words(op), rect, colour or self._ink(op))
        elif kind == "para":
            self.para(op, rect, colour or self._ink(op))
        elif kind == "video":
            self.video(rect)

    def paint(self):
        from PIL import Image

        whole = Image.new("RGBA", SCREEN, (0, 0, 0, 255))
        whole.paste(_cover(self.scene, *SCREEN), (0, 0))
        ops = self._ops()
        seen = self.drawing.zoom / 100.0
        near = abs(seen - 1.0) < 1e-3

        def behind(op):
            return op.get("abs") or (op.get("slot") in UNDER) or (op["t"] == "pic" and op.get("shape") == "back")

        self.canvas = whole
        for op in ops:
            if near or behind(op):
                self._part(op)
        if near:
            return whole.convert("RGB")
        # Size on screen: the dialog is laid out at its full size and zoomed around its anchor
        self.canvas = Image.new("RGBA", SCREEN)
        for op in ops:
            if not behind(op):
                self._part(op)
        layer, (ax, ay) = self.canvas, self.drawing.anchor
        size = (int(round(SCREEN[0] * seen)), int(round(SCREEN[1] * seen)))
        layer = layer.resize(size, Image.LANCZOS)
        self.canvas, self.climb = whole, (0.0, 0.0)
        self._over(layer, ax * (1.0 - seen), ay * (1.0 - seen))
        return whole.convert("RGB")


def paint(drawing, options, texts, scene, focus="skip"):
    """The whole screen (1920 x 1080) with the drawing on it, over ``scene`` (the path of a picture)."""
    return _Painter(drawing, options, texts, _open(scene), focus).paint()


def window_on(drawing) -> tuple:
    """The part of the screen a tile shows: the dialog and what is round it, up to the edges of the screen."""
    wide, high = SCREEN
    across = int(min(wide, max(drawing.width + 150, (drawing.height + 150) * wide / float(high), 760)))
    down = int(round(across * high / float(wide)))
    left = int(max(0, min(wide - across, drawing.left + drawing.width / 2.0 - across / 2.0)))
    top = int(max(0, min(high - down, drawing.top + drawing.height / 2.0 - down / 2.0)))
    return left, top, left + across, top + down


def tile(picture, drawing):
    """The picture of a tile, cut from the whole screen."""
    from PIL import Image

    return picture.resize(TILE, Image.LANCZOS, box=window_on(drawing))


# --- what is playing in the pictures ----------------------------------------------------------------
def art(name) -> str:
    return os.path.join(ART, name)


SHOW = "Northern Light"
PLOT = ("The ferry is late and the lamp has gone out. Ida rows across alone, and finds that somebody has been living "
        "in the lighthouse all winter.")


def skip_texts(**more) -> cv.Texts:
    """The words of a skip dialog in the pictures: an intro a third of the way."""
    found = dict(kicker="Intro", range="0:46 – 2:14", ending="Intro ending in", countdown="0:54", nested_time="2:14", chip="Recap",
                 skip="Skip intro", duration="1:28", t0="0:46", now="1:20", t1="3:02", percent=38.0, seconds="54",
                 fanart=art("e5.jpg"), land_thumb=art("e1.jpg"), logo=art("logo.png"), poster=art("poster.jpg"), title=SHOW,
                 strip=tuple(art("%s.jpg" % name) for name in ("now", "e5", "e3", "e1", "e4", "e2", "now", "e1")),
                 episode="S1 E2", show=SHOW, playing="Low Tide")
    found.update(more)
    return cv.Texts(**found)


def next_texts(**more):
    """The words of an Up Next popup in the pictures: twenty seconds left."""
    import next_canvas as nc

    queue = (("S1 E3", "The Keeper", "49 min", art("e3.jpg")), ("S1 E4", "City of Glass", "48 min", art("e4.jpg")),
             ("S1 E5", "First Frost", "47 min", art("e1.jpg")), ("S1 E6", "The Long Road", "51 min", art("e2.jpg")),
             ("S1 E7", "Polar Night", "46 min", art("e5.jpg")))
    found = dict(up_next="Up next", episode="S1 E3", mins="49 min", title="The Keeper", plot=PLOT, countdown="0:20", seconds="20",
                 thumb=art("e3.jpg"), poster=art("poster.jpg"), fanart=art("e5.jpg"), logo=art("logo.png"), show=SHOW, queue=queue,
                 percent=55.0, now_thumb=art("now.jpg"), now_title="Low Tide", before_thumb=art("e2.jpg"), before_title="Landfall",
                 start_thumb=art("e3.jpg"), strip=(art("e3.jpg"),) * 8,
                 season=((1, "watched"), (2, "current"), (3, "next"), (4, "todo"), (5, "todo"), (6, "todo"), (7, "todo"), (8, "todo")))
    found.update(more)
    return nc.Texts(**found)


def skip_picture(options, texts=None):
    """The tile of a skip dialog with these options."""
    texts = texts or skip_texts()
    drawing = cv.draw(options, texts)
    return tile(paint(drawing, options, texts, art("now.jpg")), drawing)


def next_picture(options, texts=None):
    """The tile of an Up Next popup with these options."""
    import next_canvas as nc

    texts = texts or next_texts()
    drawing = nc.draw(options, texts)
    return tile(paint(drawing, options, texts, art("now.jpg")), drawing)
