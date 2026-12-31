# -*- coding: utf-8 -*-
"""The pictures on the preset wall: which file a preset shows, and the painting of the presets a user saved.

A built-in preset is a design in a look, and its picture comes with the add-on (``tools/gen_preset_thumbs.py``). A saved
preset has options of its own, so its picture is painted here with those (``preset_picture``), once, in the background,
and kept in the add-on's folder in ``addon_data``. Until it is there, and where Pillow is missing, the wall shows the
picture of its design in its look.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time

import next_layouts as nl
import skip_layouts as sl
from settings_utils import log

FOLDER = "preset_pictures"
KEEP = 60  # files; the oldest go when there are more
_LOCK = threading.Lock()


# --- a preset as it would be after OK ----------------------------------------------------------------
def skip_draft(draft, values) -> dict:
    """The draft of the skip Studio after this preset is chosen. A preset of the classic card gives the Stack card, as
    in the Studio (``skip_studio_ui.drop_card``)."""
    import skip_dialog_presets as sp

    out = dict(draft or {})
    sp.apply_preset(out, values)
    if sl.is_card(out.get(sl.KEY_LAYOUT)):
        out[sl.KEY_LAYOUT] = sl.DEFAULT_LAYOUT
    return out


def next_draft(draft, values) -> dict:
    """The draft of the Up Next Studio after this saved look is chosen."""
    import next_episode_saved_looks as saved

    out = dict(draft or {})
    saved.apply_look(out, values)
    return out


def plain_picture(kind, draft) -> str:
    """The picture that comes with the add-on: the design of the draft in its look. "" for the popup of earlier versions."""
    if kind == "skip":
        return sl.thumb(draft.get(sl.KEY_LAYOUT), draft.get(sl.KEY_LOOK))
    if not nl.is_drawn(draft.get(nl.KEY_LAYOUT)):
        return ""
    return nl.thumb(draft.get(nl.KEY_LAYOUT), draft.get(nl.KEY_LAYOUT_LOOK))


# --- where the painted ones are ------------------------------------------------------------------------
def _folder() -> str:
    from skippy_profile_store import profile_path

    return profile_path(FOLDER) or ""


def _name(kind, addon, draft) -> str:
    """The file of a draft: another option, language or version of Skippy gives another file."""
    language = ""
    try:
        import xbmc

        language = xbmc.getLanguage()
    except Exception:
        pass
    version = addon.getAddonInfo("version") if addon else ""
    told = json.dumps([kind, str(version), str(language), sorted((str(key), str(value)) for key, value in draft.items())])
    return "%s_%s.jpg" % (kind, hashlib.sha1(told.encode("utf-8")).hexdigest()[:20])


def kept(kind, addon, draft) -> str:
    """The painted picture of a draft when it is there already, else ""."""
    try:
        folder = _folder()
        path = os.path.join(folder, _name(kind, addon, draft)) if folder else ""
        return path if path and os.path.isfile(path) else ""
    except Exception:
        return ""


# --- the painting ----------------------------------------------------------------------------------------
def _skip_parts(addon, draft):
    """``(options, texts)`` of the skip dialog a draft gives, in the words of the user's own language."""
    import preset_picture as pp
    import skip_dialog_customize_ui as base

    layout = base.draft_layout(draft)
    # an intro with a recap in it, as on the pictures of the built-in presets
    options, texts, _heading, _kicker = base.preview_parts(addon, draft, layout, False, "intro")
    ours = pp.skip_texts()
    for name in ("land_thumb", "strip", "fanart", "poster", "title", "show", "playing"):
        setattr(texts, name, getattr(ours, name))
    if options.design == "Logo":
        texts.logo = ours.logo
    return options, texts


def _next_parts(addon, draft):
    """``(options, texts)`` of the Up Next popup a draft gives."""
    import next_canvas as nc
    import next_canvas_dialog as ncd
    import next_canvas_extras
    import next_episode_extras as extras_of
    import preset_picture as pp

    design = nc.design_for(nl.normalize_layout(draft.get(nl.KEY_LAYOUT)))
    ours = pp.next_texts()
    first = ours.queue[0]
    episode = {"season": 1, "episode": 3, "runtime": 2940, "plot": ours.plot, "showtitle": ours.show, "title": first[1],
               "thumb": ours.thumb, "poster": ours.poster, "fanart": ours.fanart, "logo": ours.logo}
    options = ncd.options_for(addon, draft, design)
    queue = ncd.sample_queue(addon, episode, design, options)
    for item, (_code, title, _mins, picture) in zip(queue or [], ours.queue):
        item.update(title=title, thumb=picture)
    texts = ncd.texts_for(addon, episode, "0:20", 20, ours.percent, queue=queue)
    if str(draft.get(nc.PREFIX + "logo", "true")).strip().lower() not in ("true", "1", "yes"):
        texts.logo = ""
    next_canvas_extras.sample(addon, texts, design, ours.thumb, episode, queue)
    for name in ("now_thumb", "before_thumb", "now_title", "before_title"):
        setattr(texts, name, getattr(ours, name))
    facts = extras_of.sample(extras_of.wanted_from(lambda name: draft.get(nc.PREFIX + name)))
    facts["size"] = options.size
    extras_of.apply(addon, texts, design, facts, episode)
    return options, texts


def _other_font() -> str:
    """Kodi's own Arial, for the words the typeface of the pictures has no letters for (Greek)."""
    try:
        import xbmcvfs

        path = xbmcvfs.translatePath("special://xbmc/media/Fonts/arial.ttf")
        return path if isinstance(path, str) and os.path.isfile(path) else ""
    except Exception:
        return ""


def paint(kind, addon, draft) -> str:
    """Paint the picture of a draft and keep it. Returns its path, "" when it cannot be painted."""
    found = kept(kind, addon, draft)
    if found:
        return found
    started = time.time()
    try:
        with _LOCK:
            import preset_picture as pp

            pp.OTHER_FONT = pp.OTHER_FONT or _other_font()
            if kind == "skip":
                picture = pp.skip_picture(*_skip_parts(addon, draft))
            else:
                picture = pp.next_picture(*_next_parts(addon, draft))
            folder = _folder()
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, _name(kind, addon, draft))
            picture.save(path + ".part", "JPEG", quality=88)
            os.replace(path + ".part", path)
            _prune(folder)
    except Exception as exc:
        log("Preset wall: the picture of a saved preset could not be painted: %s" % exc)
        return ""
    log("Preset wall: painted the picture of a saved preset in %.1f s" % (time.time() - started))
    return path


def _prune(folder) -> None:
    files = [os.path.join(folder, name) for name in os.listdir(folder) if name.endswith((".jpg", ".part"))]
    for path in sorted(files, key=os.path.getmtime, reverse=True)[KEEP:]:
        try:
            os.remove(path)
        except OSError:
            pass


# --- the tiles --------------------------------------------------------------------------------------------
def tile(kind, addon, draft) -> dict:
    """The tile of a saved preset, from the draft it gives. ``paint`` is there while its own picture is not."""
    found = kept(kind, addon, draft)
    if found:
        return {"thumb": found}
    plain = plain_picture(kind, draft)
    return {"thumb": plain, "paint": (kind, draft)} if plain else {}


class Painter:
    """Paints the missing pictures of a list of tiles one after the other, off the window's thread. ``shown(index, path)``
    hears of each. ``first`` is where it starts: the page that is on screen."""

    def __init__(self, addon, tiles, shown, first=0, wait=0.0):
        self.addon, self.tiles, self.shown, self.wait = addon, tiles, shown, wait
        self.first = first
        self.stopped = threading.Event()
        self.thread = None

    def start(self):
        todo = [index for index, found in enumerate(self.tiles) if found and found.get("paint")]
        if not todo:
            return self
        todo.sort(key=lambda index: (index < self.first, index))
        self.thread = threading.Thread(target=self._work, args=(todo,), daemon=True, name="skippy-preset-pictures")
        self.thread.start()
        return self

    def _work(self, todo):
        if self.stopped.wait(self.wait):
            return
        for index in todo:
            if self.stopped.is_set():
                return
            found = self.tiles[index]
            path = paint(found["paint"][0], self.addon, found["paint"][1])
            found.pop("paint", None)
            if path and not self.stopped.is_set():
                found["thumb"] = path
                try:
                    self.shown(index, path)
                except Exception as exc:
                    log("Preset wall: a new picture could not be shown: %s" % exc)

    def stop(self):
        self.stopped.set()


class StripPictures:
    """What the two Studios share: the presets shown as a strip beside the preview. The missing pictures of those on
    screen are painted while the Preset row has the focus, a moment after the last change."""

    _strip_tiles: list = []
    _strip_painter = None
    STRIP_WAIT = 0.8  # seconds without a change before the painting starts

    def strip_tiles(self, tiles) -> None:
        self.stop_strip()
        self._strip_tiles = list(tiles)

    def paint_strip(self) -> None:
        self.stop_strip()
        if any(found and found.get("paint") for found in self._strip_tiles):
            tiles = self._strip_tiles

            def shown(index, path):
                if tiles is self._strip_tiles:
                    self._prop("st_t%d_thumb" % index, path)

            self._strip_painter = Painter(self.addon, tiles, shown, wait=self.STRIP_WAIT).start()

    def stop_strip(self) -> None:
        if self._strip_painter is not None:
            self._strip_painter.stop()
            self._strip_painter = None
