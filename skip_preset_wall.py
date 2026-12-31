# -*- coding: utf-8 -*-
"""The wall behind OK on the Preset and Look rows of both Studios (``SkipPresetWall.xml``): a picture of each.

Twelve tiles a page: every design in the look in use, or every look of the design in use. The pictures are the
``pt_*.jpg`` / ``pn_*.jpg`` of ``tools/gen_preset_thumbs.py``; the Up Next popup of earlier versions, which Skippy does
not draw, shows the parts of its look instead.
"""

from __future__ import annotations

import skip_studio as st

PARTS = ("thumb", "plate", "tint", "pill", "bar", "bartint")


def page_of(index) -> int:
    return int(index) // st.WALL_TILES


def show_preset_wall(addon, entries, current=None, title=""):
    """Open the wall on ``entries`` (``[(code, name, tile)]``), with ``current`` in focus. Returns the code chosen or None."""
    import xbmc
    import xbmcgui

    from addon_skin_resolution import init_window_xml_dialog
    from settings_utils import get_localized

    codes = [entry[0] for entry in entries]

    class Wall(xbmcgui.WindowXMLDialog):
        def __init__(self, *args):
            init_window_xml_dialog(super(Wall, self), args)
            self.result = None
            self.index = codes.index(current) if current in codes else 0

        def onInit(self):
            self.setProperty("pw_title", title or get_localized(addon, 49045, "Presets"))
            self.setProperty(
                "pw_hint",
                get_localized(addon, 49047, "Arrows: choose     OK: use this one     Back: keep the current one"),
            )
            self._draw()

        def _draw(self):
            page = page_of(self.index)
            first = page * st.WALL_TILES
            for slot in range(st.WALL_TILES):
                entry = entries[first + slot] if first + slot < len(entries) else None
                code, shown, tile = entry if entry else (None, "", {})
                self.setProperty("pw_t%d_name" % slot, shown if entry else "")
                self.setProperty("pw_t%d_on" % slot, "1" if entry and code == current else "")
                for part in PARTS:
                    self.setProperty("pw_t%d_%s" % (slot, part), (tile or {}).get(part, ""))
            self.setProperty("pw_page", "%d / %d" % (page + 1, st.wall_pages(len(entries))))
            # a tile that was empty a moment ago is hidden until Kodi draws the next frame, and a
            # hidden control does not take the focus: ask again until it has it
            target = st.wall_id(self.index - first)
            for _attempt in range(8):
                try:
                    self.setFocusId(target)
                    if self.getFocusId() == target:
                        break
                except Exception:
                    pass
                xbmc.sleep(40)

        def _go(self, direction):
            target = st.wall_move(self.index, len(entries), direction)
            if target != self.index:
                self.index = target
                self._draw()

        def onAction(self, action):
            aid = action.getId()
            if aid in (10, 92, 216):
                self.close()
            elif aid in (1, 2, 3, 4):
                self._go({1: "left", 2: "right", 3: "up", 4: "down"}[aid])
            elif aid in (5, 6):  # page up / page down
                target = self.index + (st.WALL_TILES if aid == 6 else -st.WALL_TILES)
                self.index = max(0, min(len(entries) - 1, target))
                self._draw()

        def onClick(self, control_id):
            slot = int(control_id) - st.ID_WALL_FIRST
            index = page_of(self.index) * st.WALL_TILES + slot
            if 0 <= slot < st.WALL_TILES and index < len(entries):
                self.result = entries[index][0]
                self.close()

    wall = Wall(st.WALL_XML, addon.getAddonInfo("path"), "default")
    wall.doModal()
    result = wall.result
    del wall
    return result
