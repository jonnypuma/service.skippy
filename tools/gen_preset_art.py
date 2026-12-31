# -*- coding: utf-8 -*-
"""Draw the pictures the preset miniatures are made with: what is playing, the next episodes, a poster and a logo of a
show that does not exist ("Northern Light").

    python tools/gen_preset_art.py        (write resources/preset_art/)

They are drawn here and belong to Skippy: a still of a real show could not be given away with the add-on.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "resources", "preset_art")
FONTS = os.path.join(ROOT, "resources", "fonts")
W, H = 1280, 720


def rgb(text):
    return np.array([int(text[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def sky(stops, w=W, h=H):
    """A sky of colours from the top (0) to the bottom (1)."""
    at, colours = [s for s, _c in stops], np.array([rgb(c) for _s, c in stops])
    y = np.linspace(0, 1, h)
    column = np.stack([np.interp(y, at, colours[:, i]) for i in range(3)], axis=1)
    return np.repeat(column[:, None, :], w, axis=1)


def glow(pic, x, y, radius, colour, strength):
    h, w = pic.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - x * w) ** 2 + (yy - y * h) ** 2) / (radius * w)
    pic += (np.exp(-(d ** 2) * 2.2) * strength)[..., None] * rgb(colour)
    return pic


def ridge(rng, w, base, rough, detail=7):
    """The line of a hill: a sum of waves, each half as high and twice as fast as the one before."""
    x = np.linspace(0, 1, w)
    line = np.zeros(w)
    for step in range(detail):
        line += np.sin(x * 2 * np.pi * (0.7 * 1.9 ** step) * rng.uniform(.8, 1.2) + rng.uniform(0, 7)) * rough / 1.95 ** step
    return base + line


def land(pic, line, top, bottom=None, soft=1.2):
    """Everything under ``line`` (shares of the height) in one colour, or running from one to another."""
    h, w = pic.shape[:2]
    yy = np.arange(h)[:, None] / h
    cover = np.clip((yy - line[None, :]) * h / soft + 0.5, 0, 1)[..., None]
    fade = np.clip((yy - line[None, :]) / 0.30, 0, 1)[..., None]
    colour = rgb(top) + (rgb(bottom or top) - rgb(top)) * fade
    return pic * (1 - cover) + colour * cover


def stars(pic, rng, count, low):
    h, w = pic.shape[:2]
    for _ in range(count):
        x, y, b = rng.integers(0, w), int(rng.uniform(0, low) * h), rng.uniform(40, 190)
        pic[y, x] += b
        if b > 150 and x + 1 < w:
            pic[y, x + 1] += b * .5
    return pic


def finish(pic, rng, vignette=.42, grain=1.2) -> Image.Image:
    h, w = pic.shape[:2]
    yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
    pic = pic * (1 - vignette * np.clip((xx ** 2 * .75 + yy ** 2 * .8) - .25, 0, 1))[..., None]
    pic = pic + rng.normal(0, grain, (h, w, 1))
    return Image.fromarray(np.clip(pic, 0, 255).astype("uint8"), "RGB")


def water(pic, at, colour, sun_x, sun_colour, rng, strength=.8):
    """The sea under ``at``: the sky in it, darker, with the light on its waves."""
    h, w = pic.shape[:2]
    y0 = int(at * h)
    deep = np.linspace(0, 1, h - y0)[:, None, None]
    pic[y0:] = rgb(colour) * (1 - deep * .72) + (pic[max(0, 2 * y0 - h):y0][::-1][:h - y0] * .16 if 2 * y0 >= h else 0)
    light = Image.new("L", (w, h))
    draw = ImageDraw.Draw(light)
    for _ in range(900):
        d = rng.random() ** 1.6
        y = y0 + 2 + d * (h - y0 - 4)
        x = sun_x * w + rng.normal(0, 12 + d * 120)
        long = 4 + d * 34 * rng.random()
        draw.line((x - long, y, x + long, y), fill=int(rng.uniform(40, 220) * (1 - d * .72)), width=1 + int(d * 1.8))
    light = np.asarray(light.filter(ImageFilter.GaussianBlur(.8)), dtype=float)[..., None] / 255.0
    return pic + light * rgb(sun_colour) * strength


def dusk() -> Image.Image:
    """What is playing: a coast after sunset. The foot at the right, where most dialogs stand, is open water: light
    enough for a dark card, dark enough for white words."""
    rng = np.random.default_rng(5)
    pic = sky(((0, "14224a"), (.22, "34437a"), (.38, "7a5788"), (.49, "cc7364"), (.55, "f3a765"), (.60, "f8c98a"), (1, "f8c98a")))
    glow(pic, .60, .55, .20, "ffb066", .55)
    glow(pic, .60, .555, .035, "fff0c8", .95)
    pic = water(pic, .60, "6a5f8c", .60, "ffcf9a", rng, .62)
    y0 = int(.6 * H)
    for base, rough, colour in ((.585, .012, "8a5f74"), (.60, .02, "574a68")):
        line = np.minimum(ridge(rng, W, base, rough) - np.linspace(-.035, .06, W) * .8, 1)
        layer = land(pic.copy(), line, colour)
        pic[:y0] = layer[:y0]
    # the near headland at the left
    x = np.linspace(0, 1, W)
    line = 1.05 - .60 * np.clip((.34 - x) / .34, 0, 1) ** .62 + ridge(rng, W, 0, .008)
    pic = land(pic, line, "231f33", "0e0d18")
    return finish(pic, rng, .34, 1.2)


def lighthouse(w=W, h=H, at=.64, foot=.74, size=.46, seed=11) -> Image.Image:
    """The next episode: a lighthouse at night."""
    rng = np.random.default_rng(seed)
    pic = sky(((0, "071225"), (.35, "0f2a45"), (.62, "2b5a6c"), (.78, "5b8a88"), (1, "5b8a88")), w, h)
    pic = stars(pic, rng, 260, .55)
    k = size * h
    lamp = (at * w, foot * h - k * .93)
    beam = Image.new("L", (w, h))
    draw = ImageDraw.Draw(beam)
    draw.polygon((lamp, (-.1 * w, lamp[1] - .20 * h), (-.1 * w, lamp[1] + .05 * h)), fill=150)
    draw.polygon((lamp, (1.1 * w, lamp[1] + .02 * h), (1.1 * w, lamp[1] + .16 * h)), fill=110)
    beam = np.asarray(beam.filter(ImageFilter.GaussianBlur(9)), dtype=float) / 255.0
    far = np.clip(1 - np.abs(np.arange(w) - lamp[0]) / (.75 * w), 0, 1) ** 1.3
    pic += (beam * far[None, :])[..., None] * rgb("ffe9b0") * .8
    pic = water(pic, .80, "1e4350", at, "ffe3a4", rng, .35)
    x = np.linspace(0, 1, w)
    line = foot + .30 * np.abs(np.clip(x - at, -.5, 1)) ** 1.25 + ridge(rng, w, 0, .008) - .004
    pic = land(pic, line, "0d1b26", "050a10")
    image = Image.fromarray(np.clip(pic, 0, 255).astype("uint8"), "RGB")
    big = image.resize((w * 2, h * 2), Image.BICUBIC)
    draw = ImageDraw.Draw(big)
    cx, y1, k2 = at * w * 2, foot * h * 2 + 10, k * 2

    def part(top, bottom, wide_top, wide_bottom, colour):
        draw.polygon(((cx - wide_top * k2, y1 - top * k2), (cx + wide_top * k2, y1 - top * k2), (cx + wide_bottom * k2, y1 - bottom * k2),
                      (cx - wide_bottom * k2, y1 - bottom * k2)), fill=colour)

    part(.82, 0, .066, .105, "#cfd5d2")
    for top, bottom in ((.70, .56), (.40, .24)):
        part(top, bottom, .066 + (.82 - top) * .0476, .066 + (.82 - bottom) * .0476, "#a8392f")
    draw.polygon(((cx + .018 * k2, y1 - .82 * k2), (cx + .066 * k2, y1 - .82 * k2), (cx + .105 * k2, y1), (cx + .03 * k2, y1)), fill="#8d9a9c")
    for top, bottom in ((.70, .56), (.40, .24)):
        draw.polygon(((cx + .02 * k2, y1 - top * k2), (cx + (.066 + (.82 - top) * .0476) * k2, y1 - top * k2),
                      (cx + (.066 + (.82 - bottom) * .0476) * k2, y1 - bottom * k2), (cx + .026 * k2, y1 - bottom * k2)), fill="#6d2522")
    part(.855, .82, .088, .088, "#1c262e")
    part(.965, .855, .045, .045, "#ffeec0")
    part(1.0, .965, .062, .062, "#1c262e")
    part(1.06, 1.0, .004, .058, "#1c262e")
    draw.rectangle((cx - .012 * k2, y1 - .50 * k2, cx + .012 * k2, y1 - .45 * k2), fill="#f6d998")
    house = (cx - .44 * k2, y1 - .16 * k2, cx - .13 * k2, y1 + .03 * k2)
    draw.rectangle(house, fill="#24343d")
    draw.polygon(((house[0] - 8, house[1]), (cx - .285 * k2, house[1] - .11 * k2), (house[2] + 8, house[1])), fill="#111c24")
    for left in (.38, .24):
        draw.rectangle((cx - left * k2, y1 - .11 * k2, cx - (left - .05) * k2, y1 - .05 * k2), fill="#f4c774")
    pic = np.asarray(big.resize((w, h), Image.LANCZOS), dtype=float).copy()
    glow(pic, lamp[0] / w, lamp[1] / h, .055 * W / w * (h / H), "fff0c0", .9)
    return finish(pic, rng, .45)


def pines(draw, rng, w, base, count, high, colour):
    for _ in range(count):
        x, k = rng.uniform(-.02, 1.02) * w, high * rng.uniform(.55, 1.1)
        y = base + rng.uniform(-.02, .03) * high
        for step in range(7):
            top, wide = y - k * (1 - step * .13), k * (.05 + step * .032)
            draw.polygon(((x, top), (x - wide, top + k * .24), (x + wide, top + k * .24)), fill=colour)
        draw.rectangle((x - k * .012, y - k * .1, x + k * .012, y + k * .1), fill=colour)


def snow() -> Image.Image:
    rng = np.random.default_rng(21)
    pic = sky(((0, "20304e"), (.4, "5d7898"), (.7, "a9bccb"), (1, "c9d5de")))
    glow(pic, .70, .24, .05, "ffffff", .75)
    glow(pic, .70, .24, .22, "b9cfe4", .30)
    pic = land(pic, ridge(rng, W, .56, .05), "7f97ad", "9fb3c4")
    image = Image.fromarray(np.clip(pic, 0, 255).astype("uint8"), "RGB")
    draw = ImageDraw.Draw(image)
    pines(draw, rng, W, .70 * H, 60, 150, "#5b7288")
    image = image.filter(ImageFilter.GaussianBlur(1.6))
    draw = ImageDraw.Draw(image)
    pines(draw, rng, W, .80 * H, 34, 270, "#2c3f52")
    pic = land(np.asarray(image, dtype=float).copy(), ridge(rng, W, .80, .018), "dfe8ee", "8fa5b8")
    image = Image.fromarray(np.clip(pic, 0, 255).astype("uint8"), "RGB")
    draw = ImageDraw.Draw(image)
    for x, high in ((.07, 560), (.17, 430), (.93, 600), (.83, 400)):
        side = np.random.default_rng(int(x * 100))
        pines(draw, side, 1, .97 * H, 0, high, "#121d29")
        k = high
        for step in range(9):
            top, wide = .97 * H - k * (1 - step * .10), k * (.04 + step * .024)
            draw.polygon(((x * W, top), (x * W - wide, top + k * .2), (x * W + wide, top + k * .2)), fill="#121d29")
    for _ in range(420):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(.6, 2.4)
        draw.ellipse((x - r, y - r, x + r, y + r), fill="#e8eff4")
    return finish(np.asarray(image, dtype=float).copy(), rng, .38)


def city() -> Image.Image:
    rng = np.random.default_rng(33)
    pic = sky(((0, "0b0d22"), (.45, "2a1f4a"), (.72, "7a3a63"), (.86, "d0675c"), (1, "d0675c")))
    pic = stars(pic, rng, 90, .4)
    glow(pic, .5, .86, .45, "ff8a5c", .30)
    image = Image.fromarray(np.clip(pic, 0, 255).astype("uint8"), "RGB")
    draw = ImageDraw.Draw(image)
    for base, low, high, colour, lit in ((.90, 90, 300, "#3a2350", 0), (.96, 120, 380, "#1f1636", .16), (1.02, 90, 300, "#0d0b1c", .26)):
        x = -20
        while x < W:
            wide, tall = int(rng.uniform(38, 110)), int(rng.uniform(low, high))
            top = int(base * H - tall)
            draw.rectangle((x, top, x + wide, H), fill=colour)
            if rng.random() < .25:
                draw.line((x + wide // 2, top - int(rng.uniform(20, 60)), x + wide // 2, top), fill=colour, width=3)
            for wy in range(top + 10, H - 6, 13):
                for wx in range(x + 7, x + wide - 8, 12):
                    if rng.random() < lit:
                        draw.rectangle((wx, wy, wx + 5, wy + 6), fill=("#ffd58a", "#ffb765", "#c9d8ff")[int(rng.integers(0, 3))])
            x += wide + int(rng.uniform(0, 8))
    return finish(np.asarray(image, dtype=float).copy(), rng, .45)


def dunes() -> Image.Image:
    rng = np.random.default_rng(44)
    pic = sky(((0, "3a5a86"), (.3, "8c9fae"), (.52, "f0c48a"), (.6, "f7d9a0"), (1, "f7d9a0")))
    glow(pic, .74, .42, .04, "ffffff", .9)
    glow(pic, .74, .42, .26, "ffcf87", .40)
    for base, rough, top, bottom in ((.58, .03, "d9a066", "c48750"), (.68, .045, "c07f45", "9c5f30"), (.80, .06, "8f5229", "5c3118"), (.95, .07, "4d2814", "2a150b")):
        pic = land(pic, ridge(rng, W, base, rough, 4), top, bottom)
    image = Image.fromarray(np.clip(pic, 0, 255).astype("uint8"), "RGB")
    draw = ImageDraw.Draw(image)
    for index in range(4):  # a small caravan on the ridge
        x, y = .22 * W + index * 34, .665 * H - index * 3
        draw.ellipse((x - 9, y - 16, x + 9, y - 5), fill="#3b1f10")
        for leg in (-6, 5):
            draw.line((x + leg, y - 8, x + leg, y + 5), fill="#3b1f10", width=2)
        draw.line((x + 8, y - 11, x + 14, y - 21), fill="#3b1f10", width=3)
    return finish(np.asarray(image, dtype=float).copy(), rng, .35)


def aurora() -> Image.Image:
    rng = np.random.default_rng(55)
    pic = sky(((0, "050a1c"), (.5, "0d2438"), (.8, "1c4552"), (1, "1c4552")))
    pic = stars(pic, rng, 340, .7)
    xx = np.linspace(0, 1, W)
    for shift, colour, strong in ((0, "3cf0a0", .75), (.12, "46c8e8", .45), (-.10, "9a6cf0", .35)):
        mid = .34 + shift * .6 + .09 * np.sin(xx * 7 + shift * 20) + .04 * np.sin(xx * 17 + 1)
        yy = np.arange(H)[:, None] / H
        band = np.where(yy < mid, np.exp(-((mid - yy) / .20) ** 2), np.exp(-((yy - mid) / .035) ** 2))
        streak = .65 + .35 * np.sin(xx * 160 + 6 * np.sin(xx * 9 + shift * 9))
        pic += (band * streak[None, :] * strong * (.35 + .65 * np.sin(xx * 3.0 + shift * 8) ** 2)[None, :])[..., None] * rgb(colour)
    x = np.linspace(0, 1, W)
    peaks = .74 - .20 * np.abs(((x * 3.1 + .2) % 1) - .5) - .10 * np.abs(((x * 6.7 + .5) % 1) - .5) + ridge(rng, W, 0, .01)
    pic = land(pic, peaks + .04, "3d6270", "173039")
    pic = land(pic, ridge(rng, W, .84, .03), "0c1a24", "050b11")
    return finish(pic, rng, .42)


def _spaced(draw, x, y, text, font, track, fill):
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="ls")
        x += draw.textlength(ch, font=font) + track
    return x


def _title(size, gap):
    """The show's name in two lines of the same width, on nothing."""
    face = ImageFont.truetype(os.path.join(FONTS, "Oswald-SemiBold.ttf"), size)
    small = ImageFont.truetype(os.path.join(FONTS, "Oswald-SemiBold.ttf"), int(size * .62))
    probe = ImageDraw.Draw(Image.new("L", (4, 4)))
    one, two = "NORTHERN", "LIGHT"
    wide = probe.textlength(one, font=face) + (len(one) - 1) * size * .04
    track = (wide - probe.textlength(two, font=small)) / (len(two) - 1)
    out = Image.new("RGBA", (int(wide) + 12, int(size * (1.0 + gap) + size * .62 + 12)))
    draw = ImageDraw.Draw(out)
    _spaced(draw, 6, 6 + size * .92, one, face, size * .04, (255, 255, 255, 255))
    _spaced(draw, 6, 6 + size * (.92 + gap) + size * .60, two, small, track, (246, 208, 128, 255))
    return out.crop(out.getbbox())


def poster() -> Image.Image:
    picture = lighthouse(600, 900, .56, .70, .40, 12).convert("RGBA")
    shade = Image.new("L", (1, 900))
    shade.putdata([int(210 * max(0, (y - 560) / 340.0) ** 1.1) for y in range(900)])
    picture.paste((4, 10, 16), (0, 0), shade.resize((600, 900)))
    title = _title(118, .10)
    title = title.resize((470, int(title.height * 470 / title.width)), Image.LANCZOS)
    picture.alpha_composite(title, (65, 812 - title.height))
    return picture.convert("RGB").resize((400, 600), Image.LANCZOS)


def pictures() -> dict:
    out = {"now.jpg": dusk(), "e1.jpg": snow(), "e2.jpg": dunes(), "e3.jpg": lighthouse(), "e4.jpg": city(), "e5.jpg": aurora(), "poster.jpg": poster()}
    title = _title(150, .12)
    out["logo.png"] = title.resize((640, int(title.height * 640 / title.width)), Image.LANCZOS)
    return out


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    for name, picture in pictures().items():
        path = os.path.join(OUT, name)
        if name.endswith(".png"):
            picture.save(path, optimize=True)
        else:
            size = picture.size if name in ("poster.jpg", "now.jpg") else (960, 540)
            picture.resize(size, Image.LANCZOS).save(path, quality=88, optimize=True)
        print("%-11s %s %d kB" % (name, picture.size, os.path.getsize(path) // 1024))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
