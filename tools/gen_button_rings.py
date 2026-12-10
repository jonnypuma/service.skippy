# -*- coding: utf-8 -*-
"""Write cv_bring_00.png .. cv_bring_50.png: the ring that stands in the Skip button's icon place (Progress Circle).

The rings of the designs (sl_ring_*) have a stroke of 14/192 of their size: at the 34 px of a button that is a line
of 2 px, too thin to be seen from the sofa. These have a stroke of 13/96, about 5 px at 34 px (8.36.7).
Run:  python tools/gen_button_rings.py
"""

import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(HERE, "resources", "skins", "default", "media")
SIZE, STROKE, FRAMES = 96, 13, 50


def ring(share) -> Image.Image:
    """A white ring filled clockwise from the top for ``share`` (0-1), with round ends."""
    scale = 4
    big, stroke = SIZE * scale, STROKE * scale
    layer = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(layer)
    box = (0, 0, big - 1, big - 1)
    if share >= 1.0:
        draw.ellipse(box, outline=255, width=stroke)
    elif share > 0.0:
        draw.arc(box, -90, -90 + 360.0 * share, fill=255, width=stroke)
        radius = (big - stroke) / 2.0
        for angle in (-90.0, -90.0 + 360.0 * share):
            x = big / 2.0 + radius * math.cos(math.radians(angle))
            y = big / 2.0 + radius * math.sin(math.radians(angle))
            draw.ellipse((x - stroke / 2.0, y - stroke / 2.0, x + stroke / 2.0, y + stroke / 2.0), fill=255)
    out = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))
    out.putalpha(layer.resize((SIZE, SIZE), Image.LANCZOS))
    return out


def main():
    for step in range(FRAMES + 1):
        ring(step / float(FRAMES)).save(os.path.join(MEDIA, "cv_bring_%02d.png" % step), optimize=True)
    print("%d frames written" % (FRAMES + 1))


if __name__ == "__main__":
    main()
