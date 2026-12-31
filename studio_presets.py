# -*- coding: utf-8 -*-
"""What the two Studios share: the Preset and Look rows, the Save button and the list of the user's own presets.

* **Preset** is the design (Stack card, Videotape, Marquee, Ticket...) and **Look** its variation (Fused Glass Dark,
  Neon, Paper...). Left and Right step through them, OK opens a wall with a picture of each, and the strip under the
  preview shows the neighbours of the one in use.
* A design starts as it was drawn. Where the dialog sits, how large it is and how it moves stay as they were set, and a
  design left with choices of one's own has them back when it is chosen again before the Studio closes.
* **Save** puts the dialog on screen into use. When it holds choices of one's own it asks for a name, and keeps it as a preset.
* **Load** lists the saved presets where the rows were; the live preview beside it plays the one in focus.
"""

from __future__ import annotations

import skip_studio as st
from settings_utils import get_localized, notify_skippy
from skip_preset_wall import PARTS, show_preset_wall

LIST_FOOT = (st.ID_LIST_DELETE, st.ID_LIST_EXPORT, st.ID_LIST_IMPORT, st.ID_LIST_CANCEL)
EMPTY_VIEW = {"name": "", "kind": "", "value": "", "seg": [], "on": -1, "toggle": "", "dots": [], "dot": -1, "share": None,
              "place": ""}
HINT = (49133, "[B]Up / Down[/B]  choose a row      [B]Left / Right[/B]  pick      [B]OK[/B]  next choice      "
               "[B]Back[/B]  close without saving")
LIST_HINT = (49501, "[B]Up / Down[/B]  choose a preset      [B]OK[/B]  load it      [B]Right[/B]  delete, export, import      "
                    "[B]Back[/B]  keep what you had")


def drop_old_pictures() -> None:
    """8.51.0 painted a picture of every saved preset and kept it in the profile. The list plays the preset itself."""
    import shutil

    from skippy_profile_store import profile_path

    folder = profile_path("preset_pictures")
    if folder:
        shutil.rmtree(folder, ignore_errors=True)


def stepped(codes, now, delta):
    """The code ``delta`` places after ``now`` (round and round); an unknown one starts at the first or the last."""
    codes = list(codes)
    index = codes.index(now) if now in codes else (-1 if delta > 0 else 0)
    return codes[(index + delta) % len(codes)]


class StudioPresets:
    """Mixin of ``SkipStudio`` and ``NextStudio``. What differs between the two are the ``_p_*`` methods."""

    _listing = None  # the open list of saved presets: {"items", "at", "scroll", "draft" (what was there before)}
    _came_from = ""  # the saved preset the dialog on screen was loaded from
    _loaded_part = None  # what that preset gave: while nothing was changed since, the Preset row says its name

    # ------------------------------------------------------------ what a Studio answers
    KEY_DESIGN = ""
    EXPORT_PREFIX = ""

    def _p_designs(self) -> list:
        raise NotImplementedError

    def _p_design(self) -> str:
        """The design of the draft."""
        raise NotImplementedError

    def _p_design_name(self, design) -> str:
        raise NotImplementedError

    def _p_look(self) -> str:
        """The look the dialog is drawn in."""
        raise NotImplementedError

    def _p_set_look(self, look) -> None:
        raise NotImplementedError

    def _p_tile(self, design, look) -> dict:
        """The picture of a design in a look (``skip_preset_wall.PARTS``)."""
        raise NotImplementedError

    def _p_drawn(self) -> dict:
        """``{setting: value}`` of the options a design has back when it is chosen: as it was drawn."""
        raise NotImplementedError

    def _p_plain(self) -> dict:
        """``{setting: value}`` of everything a preset keeps, as it is without any choice of one's own (without the
        design, its look and its place)."""
        raise NotImplementedError

    def _p_part(self, draft) -> dict:
        """What a saved preset keeps of a draft."""
        raise NotImplementedError

    def _p_changed(self) -> bool:
        """Save has something to write."""
        raise NotImplementedError

    def _p_native(self) -> bool:
        """The draft shows Kodi's own dialog: no design, so no preset."""
        raise NotImplementedError

    def _p_facts(self) -> list:
        """The words about the draft under the preview while the list is open."""
        raise NotImplementedError

    def _p_saved(self) -> list:
        """``[(name, values)]`` of the saved presets, A to Z."""
        raise NotImplementedError

    def _p_saved_name(self) -> str:
        """The saved preset the draft is exactly, else ""."""
        raise NotImplementedError

    def _p_apply(self, values) -> None:
        raise NotImplementedError

    def _p_store(self, name) -> tuple:
        """Keep the draft under a name: ``(ok, why not)``."""
        raise NotImplementedError

    def _p_forget(self, name) -> bool:
        raise NotImplementedError

    def _p_reserved(self) -> set:
        """Names (lower case) a saved preset cannot have."""
        raise NotImplementedError

    def _p_most(self) -> int:
        raise NotImplementedError

    def _p_export(self) -> dict:
        raise NotImplementedError

    def _p_import(self, blob) -> int:
        raise NotImplementedError

    def _p_refresh(self) -> None:
        """Draw the rows and the preview again."""
        raise NotImplementedError

    # ----------------------------------------------------------------- the two rows
    def _own_name(self) -> str:
        """The saved preset on screen: the one it is, or the one it was loaded from and not changed since."""
        found = self._p_saved_name()
        if not found and self._came_from and self._loaded_part == self._p_part(self._draft):
            found = self._came_from
        return found

    def _preset_text(self) -> str:
        """The value of the Preset row: the name of your own preset, else the design."""
        return self._own_name() or self._p_design_name(self._p_design())

    def _take_design(self, design) -> None:
        now = self._p_design()
        if design == now:
            return
        drawn = self._p_drawn()
        kept = self.__dict__.setdefault("_left_designs", {})
        kept[now] = {key: self._draft.get(key, value) for key, value in drawn.items()}
        self._draft.update(kept.get(design) or drawn)
        self._draft[self.KEY_DESIGN] = design
        self._came_from, self._loaded_part = "", None

    def _choices(self, kind) -> tuple:
        """``(codes, the one in use, name of a code, picture of a code)`` of the Preset or the Look row."""
        import skip_layouts as sl

        design, look = self._p_design(), self._p_look()
        if kind == "look":
            names = dict(sl.LOOK_NAMES)
            return list(sl.LOOKS), look, names.get, lambda code: self._p_tile(design, code)
        return self._p_designs(), design, self._p_design_name, lambda code: self._p_tile(code, look)

    def _step_choice(self, kind, delta) -> None:
        codes, now, _name, _picture = self._choices(kind)
        self._take(kind, stepped(codes, now, delta))

    def _take(self, kind, code) -> None:
        if kind == "look":
            self._p_set_look(code)
        else:
            self._take_design(code)

    def _open_wall(self, kind) -> None:
        """OK on Preset or Look: every one of them as a picture."""
        codes, now, name, picture = self._choices(kind)
        title = (get_localized(self.addon, 49045, "Presets") if kind == "preset"
                 else "%s   ·   %s" % (self._p_design_name(self._p_design()), get_localized(self.addon, 49020, "Look")))
        chosen = show_preset_wall(self.addon, [(code, name(code), picture(code)) for code in codes], now, title)
        if chosen is not None:
            self._take(kind, chosen)

    def _show_strip(self, kind) -> None:
        """The panel under the preview while Preset or Look has the focus: the pictures around the one in use."""
        codes, now, name, picture = self._choices(kind)
        for index, code in enumerate(st.window_of(codes, codes.index(now) if now in codes else 0)):
            self._prop("st_t%d_name" % index, name(code) if code else "")
            tile = picture(code) if code else {}
            for part in PARTS:
                self._prop("st_t%d_%s" % (index, part), tile.get(part, ""))
        words = get_localized(self.addon, 49029, "LOOKS") if kind == "look" else get_localized(self.addon, 49028, "PRESETS")
        self._prop("st_strip", get_localized(self.addon, 49505, "%s   ·   OK shows all of them", words))
        self._prop("st_mode", "presets")
        self._prop("st_about", "")

    def _show_about(self, text, heading=None) -> None:
        self._prop("st_mode", "about")
        self._prop("st_strip", heading or get_localized(self.addon, 49128, "ABOUT THIS SETTING"))
        self._prop("st_about", text)

    # ------------------------------------------------------------------- a row slot
    def _draw_slot(self, slot, view, shown, dimmed=False) -> None:
        """Write one row slot: its name, and its control (what ``view`` has of it)."""
        if dimmed:
            view = dict(EMPTY_VIEW, name=view["name"])  # a row that does not apply: its name only
        prefix = "st_r%d_" % slot
        self._prop(prefix + "dim", "true" if dimmed else "")
        self._prop(prefix + "name", view["name"])
        written = view["kind"] in ("pick", "slider", "pos")
        self._prop(prefix + "kind", view["kind"] if written else "")
        self._prop(prefix + "val", view["value"] if written else "")
        choices = view["seg"]
        offset = st.SEG_OPTIONS - len(choices)
        for option in range(st.SEG_OPTIONS):
            self._prop(prefix + "s%d" % option, choices[option - offset] if choices and option >= offset else "")
        self._prop(prefix + "n", str(len(choices)) if choices else "")
        self._prop(prefix + "on", str(view["on"] + offset) if choices and view["on"] >= 0 else "")
        self._prop(prefix + "tog", view["toggle"])
        dots = view["dots"]
        shift = st.SWATCHES - len(dots)
        for index in range(st.SWATCHES):
            texture, colour = dots[index - shift] if dots and index >= shift else ("", "")
            self._prop(prefix + "t%d" % index, texture)
            self._prop(prefix + "c%d" % index, colour)
        self._prop(prefix + "con", str(view["dot"] + shift) if dots and view["dot"] >= 0 else "")
        self._prop(prefix + "pos", view["place"])
        if view["share"] is not None:
            self._place_slider(slot, view["share"])
        ctrl = self._ctrl(st.row_id(slot))
        if ctrl:
            try:
                ctrl.setVisible(bool(shown))
            except Exception:
                pass

    def _label_foot(self) -> None:
        """The words on the buttons at the bottom: those of the rows and those of the list."""
        addon = self.addon
        for cid, sid, text in ((st.ID_SAVE, 44103, "Save"), (st.ID_LOAD, 49502, "Load"), (st.ID_RESET, 49026, "Reset"),
                               (st.ID_LIST_DELETE, 45007, "Delete"), (st.ID_LIST_EXPORT, 49503, "Export"),
                               (st.ID_LIST_IMPORT, 41004, "Import"), (st.ID_LIST_CANCEL, 44104, "Cancel")):
            self._set_button(cid, get_localized(addon, sid, text))

    def _foot_text(self, cid) -> str:
        """What the button in focus at the bottom does, for the panel under the preview ("" elsewhere)."""
        addon = self.addon
        if cid == st.ID_SAVE:
            name = get_localized(addon, 44103, "Save")
            text = get_localized(addon, 49506, "Puts this dialog into use and closes the Studio.")
            if self._asks_name():
                text += "[CR]" + get_localized(addon, 49507, "It has options of your own, so you are asked for a name and it is kept as a "
                                                             "preset. Cancel the name to use it without keeping a preset.")
        elif cid == st.ID_LOAD:
            name = get_localized(addon, 49502, "Load")
            text = get_localized(addon, 49508, "Shows the presets you saved, with a live preview of each.")
        elif cid == st.ID_RESET:
            name = get_localized(addon, 49026, "Reset")
            text = get_localized(addon, 49509, "Goes back to the dialog as it was when you opened the Studio.")
        else:
            return ""
        return "[B]%s[/B]   %s" % (name, text)

    def _focus_sure(self, cid) -> None:
        """Focus a control that was hidden a moment ago: Kodi refuses it until it has drawn the next frame."""
        import xbmc

        for _attempt in range(10):
            self._focus(cid)
            if self._focus_id() == cid:
                return
            xbmc.sleep(40)

    # ------------------------------------------------------------------------- Save
    def _asks_name(self) -> bool:
        """A dialog with choices of one's own that is not a saved preset yet. A change of something a preset does not
        keep (a setting of the Autoplay tab) asks nothing, nor does another design while what stays with it (a smaller
        size, how it moves) was there before. Save without any change asks: it can only be meant for the name."""
        if self._p_native() or self._own_name():
            return False
        if not self._p_changed():
            return not self._as_drawn()
        return self._p_part(self._draft) != self._p_part(self._original) and not self._as_drawn(before=True)

    def _as_drawn(self, before=False) -> bool:
        """The draft is a design in a look and nothing else. ``before``: what does not belong to the design may also be
        as it was when the Studio opened."""
        drawn = self._p_drawn()

        def same(value, other):
            return str(value).lower() == str(other).lower()

        for key, plain in self._p_plain().items():
            value = self._draft.get(key, plain)
            if not same(value, plain) and not (before and key not in drawn and same(value, self._original.get(key, plain))):
                return False
        return True

    def _offered_name(self) -> str:
        taken = {name.lower() for name, _values in self._p_saved()}
        if self._came_from.lower() in taken:
            return self._came_from
        import skip_layouts as sl

        plain = "%s %s" % (self._p_design_name(self._p_design()), dict(sl.LOOK_NAMES).get(self._p_look(), ""))
        name, number = plain.strip(), 2
        while name.lower() in taken | self._p_reserved():
            name, number = "%s %d" % (plain.strip(), number), number + 1
        return name

    def _keep_as_preset(self) -> bool:
        """Ask for a name and keep the dialog under it. Without a name it is only put into use."""
        import xbmcgui

        addon, dialog = self.addon, xbmcgui.Dialog()
        offered = self._offered_name()
        while True:
            name = dialog.input(get_localized(addon, 46019, "Preset name"), defaultt=offered,
                                type=getattr(xbmcgui, "INPUT_ALPHANUM", 0))
            name = " ".join(str(name or "").split())[:40].strip()
            if not name:
                return False
            offered = name
            if name.lower() in self._p_reserved():
                dialog.ok("Skippy", get_localized(addon, 46028, "That name is used by a built-in preset."))
                continue
            if any(known.lower() == name.lower() for known, _values in self._p_saved()) and not dialog.yesno(
                    "Skippy", get_localized(addon, 46021, "A saved preset named %s already exists. Overwrite it?", name)):
                continue
            ok, why = self._p_store(name)
            if ok:
                self._say(get_localized(addon, 46020, "Preset saved: %s", name))
            elif why == "limit":
                dialog.ok("Skippy", get_localized(addon, 49504, "You can save up to %s presets. Delete one first.", self._p_most()))
            else:
                dialog.ok("Skippy", get_localized(addon, 46026, "Could not save the preset."))
            return bool(ok)

    def _save(self) -> None:
        if self._asks_name():
            self._keep_as_preset()
        self._save_and_close()

    def _say(self, text) -> None:
        notify_skippy(self.addon, text, title="Skippy", prefer_builtin=True)

    # ------------------------------------------------------------------------- Load
    def _open_list(self) -> None:
        name = self._own_name() or self._came_from
        items = self._p_saved()
        names = [known for known, _values in items]
        self._listing = {"items": items, "at": names.index(name) if name in names else 0, "scroll": 0, "draft": self._draft}
        self._prop("st_load", "true")
        self._prop("st_hint", get_localized(self.addon, *LIST_HINT))
        self._show_item()
        self._focus_item()

    def _focus_item(self) -> None:
        listing = self._listing
        self._focus_sure(st.row_id(listing["at"] - listing["scroll"]) if listing["items"] else st.ID_LIST_IMPORT)

    def _show_item(self) -> None:
        """The preset in focus: the preview plays the dialog it gives."""
        listing = self._listing
        self._draft = dict(listing["draft"])
        text = get_localized(self.addon, 49500, "You have no saved presets yet. Change a dialog the way you like it and press "
                                                "Save: it asks for a name, and then the dialog is in this list.")
        if listing["items"]:
            name, values = listing["items"][listing["at"]]
            self._p_apply(values)
            text = "[B]%s[/B]   %s" % (name, " · ".join(fact for fact in self._p_facts() if fact))
        listing["scroll"] = st.scroll_for(listing["at"], listing["scroll"], len(listing["items"]), st.ROWS)
        self._p_refresh()
        self._show_about(text, get_localized(self.addon, 49499, "ABOUT THIS PRESET"))

    def _draw_list(self) -> None:
        """The rows while the list is open: a saved preset each, with its design at the right."""
        listing = self._listing
        items, scroll = listing["items"], listing["scroll"]
        shown = items[scroll: scroll + st.ROWS]
        self._draw_title(get_localized(self.addon, 49498, "Load a preset"))
        self._prop("st_more", "%d – %d / %d" % (scroll + 1, scroll + len(shown), len(items)) if len(items) > st.ROWS else "")
        self._prop("st_pick", str(listing["at"] - scroll) if items else "")
        for slot in range(st.ROWS):
            if slot < len(shown):
                name, values = shown[slot]
                self._draw_slot(slot, dict(EMPTY_VIEW, name=name, kind="pick", value=self._p_design_name(self._p_design_of(values))), True)
            else:
                self._draw_slot(slot, EMPTY_VIEW, False)
        for cid in (st.ID_LIST_DELETE, st.ID_LIST_EXPORT):
            ctrl = self._ctrl(cid)
            if ctrl:
                try:
                    ctrl.setEnabled(bool(items))
                except Exception:
                    pass

    def _p_design_of(self, values) -> str:
        """The design a saved preset gives."""
        kept = self._draft
        try:
            self._draft = dict(self._listing["draft"])
            self._p_apply(values)
            return self._p_design()
        finally:
            self._draft = kept

    def _close_list(self, load) -> None:
        listing, self._listing = self._listing, None
        if load and listing["items"]:
            name, _values = listing["items"][listing["at"]]
            self._came_from, self._loaded_part = name, self._p_part(self._draft)
            self.__dict__["_left_designs"] = {}
            self._tab, self._scroll = 0, 0  # the Look tab: its Preset row says the name
        else:
            self._draft = listing["draft"]
        self._prop("st_load", "")
        self._prop("st_pick", "")
        self._prop("st_hint", get_localized(self.addon, *HINT))
        self._p_refresh()
        self._focus_sure(st.ID_SAVE if load else st.ID_LOAD)
        self._about_for = None
        self._update_about()

    def _refill_list(self, wanted="") -> None:
        listing = self._listing
        listing["items"] = self._p_saved()
        names = [name for name, _values in listing["items"]]
        listing["at"] = names.index(wanted) if wanted in names else max(0, min(listing["at"], len(names) - 1))
        self._show_item()
        self._focus_item()

    def _delete_item(self) -> None:
        import xbmcgui

        listing = self._listing
        name = listing["items"][listing["at"]][0]
        if not xbmcgui.Dialog().yesno("Skippy", get_localized(self.addon, 46022, "Delete preset %s?", name)):
            return
        if self._p_forget(name):
            if self._came_from == name:  # what is on screen is no saved preset any more
                self._came_from, self._loaded_part = "", None
            self._say(get_localized(self.addon, 46023, "Preset deleted: %s", name))
        self._refill_list()

    def _list_click(self, cid) -> None:
        listing = self._listing
        slot = cid - st.ID_ROW_FIRST
        if 0 <= slot < st.ROWS:
            if slot + listing["scroll"] < len(listing["items"]):
                self._list_pick(slot + listing["scroll"])
                self._close_list(True)
        elif cid == st.ID_LIST_CANCEL:
            self._close_list(False)
        elif cid == st.ID_LIST_DELETE and listing["items"]:
            self._delete_item()
        elif cid == st.ID_LIST_EXPORT and listing["items"]:
            from skip_dialog_presets_ui import export_presets

            export_presets(self.addon, self._p_export(), self.EXPORT_PREFIX)
        elif cid == st.ID_LIST_IMPORT:
            from skip_dialog_presets_ui import import_presets

            if import_presets(self.addon, self._p_import):
                self._refill_list(listing["items"][listing["at"]][0] if listing["items"] else "")

    def _list_pick(self, at) -> None:
        """Another preset of the list: shown in the preview."""
        if at != self._listing["at"]:
            self._listing["at"] = at
            self._show_item()

    def _list_focus(self, cid) -> None:
        """The focus came to a row by itself (a mouse, a touch screen)."""
        slot = int(cid) - st.ID_ROW_FIRST
        if 0 <= slot < st.ROWS and slot + self._listing["scroll"] < len(self._listing["items"]):
            self._list_pick(slot + self._listing["scroll"])

    def _list_move(self, delta) -> None:
        listing, cid = self._listing, self._focus_id()
        if cid in LIST_FOOT:
            if delta < 0 and listing["items"]:
                self._focus_item()
            return
        at = listing["at"] + delta
        if 0 <= at < len(listing["items"]):
            self._list_pick(at)
            self._focus_item()
        elif delta > 0:
            self._focus(st.ID_LIST_DELETE)

    def _list_side(self, delta) -> None:
        listing, cid = self._listing, self._focus_id()
        foot = LIST_FOOT if listing["items"] else LIST_FOOT[2:]
        if cid in foot:
            index = foot.index(cid) + delta
            if index < 0 and listing["items"]:
                self._focus_item()
            else:
                self._focus(foot[index % len(foot)])
        elif delta > 0:
            self._focus(foot[0])
