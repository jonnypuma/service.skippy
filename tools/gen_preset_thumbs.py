# -*- coding: utf-8 -*-
"""Paint the pictures of the built-in presets: the tiles of the preset walls of the two Studios.

    python tools/gen_preset_thumbs.py                 (write what is missing or changed)
    python tools/gen_preset_thumbs.py --check         (exit 1 when a file is missing or differs)
    python tools/gen_preset_thumbs.py --only Stack,NQueue   (these designs only)

A picture shows the dialog as Kodi draws it (``tools/preset_picture.py``: the same drawing list, the same pictures of the
look, real words), over a scene of a show that does not exist (``tools/gen_preset_art.py``). It is cut out around the
dialog and as large as a tile of the wall is on a 1920 x 1080 screen, 426 x 240. A third of the segment has run (Up
Next: twenty seconds are left) and Skip, or Play, has the focus.

Output: ``resources/skins/default/media/pt_<Layout>_<look>.jpg`` (skip dialog, ``skip_layouts.thumb``) and
``pn_<Layout>_<look>.jpg`` (Up Next, ``next_layouts.thumb``).
"""
from __future__ import annotations

import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageChops, ImageStat

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _path in (ROOT, TOOLS):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import next_canvas as nc  # noqa: E402
import next_layouts as nl  # noqa: E402
import preset_picture as pp  # noqa: E402
import skip_canvas as cv  # noqa: E402
import skip_layouts as sl  # noqa: E402

MEDIA = os.path.join(ROOT, "resources", "skins", "default", "media")
QUALITY = 76
INTRO = "E8B04B"  # the colour of an intro (segment_editor_layout.CHIP_COLORS)


def skip_options(layout, code) -> cv.Options:
    """The options of the built-in preset of a design in a look (``skip_dialog_presets.layout_presets``)."""
    argb = sl.accent(code, sl.BAR_LOOK if code in sl.OWN_LOOKS else sl.BAR_TYPE, INTRO)
    accent = tuple(int(argb[index:index + 2], 16) for index in (2, 4, 6, 0))
    return cv.Options(design=layout, look=code, accent=accent)


def next_options(layout, code) -> cv.Options:
    """The same of an Up Next popup (``next_canvas_dialog.options_for`` with nothing changed)."""
    return cv.Options(design=nc.design_for(layout), look=code, falling=True, picture="Poster" if layout == "Poster" else "On",
                      video=layout == nl.LAYOUT_TAKE_VIDEO)


def names() -> list:
    """``(file, kind, layout, look)`` of every picture."""
    out = [(sl.thumb(layout, code), "skip", layout, code) for layout in sl.NEW_LAYOUTS for code in sl.LOOKS]
    return out + [(nl.thumb(layout, code), "next", layout, code) for layout in nl.DRAWN_LAYOUTS for code in sl.LOOKS]


def picture(kind, layout, code) -> Image.Image:
    return pp.skip_picture(skip_options(layout, code)) if kind == "skip" else pp.next_picture(next_options(layout, code))


def _jpeg(made) -> bytes:
    buffer = io.BytesIO()
    made.save(buffer, "JPEG", quality=QUALITY, optimize=True)
    return buffer.getvalue()


def _alike(one, other) -> bool:
    """The same picture: letters come out a shade different with another version of Pillow."""
    return one.size == other.size and max(ImageStat.Stat(ImageChops.difference(one, other)).mean) < 2.0


def _stale(item):
    """The bytes of a picture that is missing or no longer right, else None."""
    name, kind, layout, code = item
    data = _jpeg(picture(kind, layout, code))
    try:
        with Image.open(os.path.join(MEDIA, name)) as found, Image.open(io.BytesIO(data)) as made:
            if _alike(found.convert("RGB"), made.convert("RGB")):
                return name, None
    except OSError:
        pass
    return name, data


def stale(items=None, workers=None) -> dict:
    """``{file: bytes}`` of the pictures that have to be written."""
    items = names() if items is None else list(items)
    if (workers or 0) == 1 or len(items) < 20:
        found = map(_stale, items)
        return {name: data for name, data in found if data}
    with ProcessPoolExecutor(workers or max(1, (os.cpu_count() or 2) - 1)) as pool:
        return {name: data for name, data in pool.map(_stale, items, chunksize=8) if data}


def left_over() -> list:
    """Pictures of designs or looks that are no more (and the ones of versions before 8.51.0)."""
    known = {item[0] for item in names()} | {"pt_back.png"}
    return sorted(name for name in os.listdir(MEDIA) if name.startswith(("pt_", "pn_")) and name not in known)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    items = names()
    if "--only" in argv:
        wanted = argv[argv.index("--only") + 1].split(",")
        items = [item for item in items if (item[2] if item[1] == "skip" else "N" + item[2]) in wanted]
    todo = stale(items)
    if "--check" in argv:
        for name in list(todo) + left_over():
            print("stale, missing or left over:", name)
        return 1 if todo or left_over() else 0
    for name, data in todo.items():
        with open(os.path.join(MEDIA, name), "wb") as handle:
            handle.write(data)
    for name in left_over():
        os.remove(os.path.join(MEDIA, name))
    print("%d pictures, %d written" % (len(items), len(todo)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
