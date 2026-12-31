# -*- coding: utf-8 -*-
"""The Preset and Look rows, the one Save button and the list behind Load, pressed through in both Studios."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import next_canvas as nc  # noqa: E402
import next_episode_appearance as app  # noqa: E402
import next_layouts as nl  # noqa: E402
import next_studio as ns  # noqa: E402
import next_studio_ui  # noqa: E402
import skip_dialog_customize_ui as base  # noqa: E402
import skip_layouts as sl  # noqa: E402
import skip_studio as st  # noqa: E402
import skip_studio_ui  # noqa: E402
import skippy_profile_store  # noqa: E402
import studio_presets  # noqa: E402

UP, DOWN, LEFT, RIGHT, BACK = 3, 4, 1, 2, 10


class Action:
    def __init__(self, aid):
        self.aid = aid

    def getId(self):
        return self.aid


class Addon:
    def __init__(self):
        self.stored = {}

    def getAddonInfo(self, _key):
        return ""

    def getSetting(self, key):
        return self.stored.get(key, "")

    def getLocalizedString(self, _sid):
        return ""

    def setSetting(self, key, value):
        self.stored[key] = value


class Screen:
    """What Kodi does for a window, as far as the presets need it. The previews are left out."""

    def _prepare(self):
        self.properties, self.focus, self.closed, self.previews = {}, 0, False, 0
        self._playing = False

    def setProperty(self, name, value):
        self.properties[name] = value

    def getControl(self, _cid):
        return mock.Mock()

    def setFocusId(self, cid):
        if self.focus != cid:
            self.focus = cid
            self.onFocus(cid)

    def getFocusId(self):
        return self.focus

    def close(self):
        self.closed = True

    def _draw_title(self, text):
        self.title = text

    def _place_slider(self, _slot, _share):
        pass

    # what the tests do
    def press(self, *keys):
        for key in keys:
            if key == "ok":
                self.onClick(self.focus)
            else:
                self.onAction(Action(key))

    def row(self, name):
        """The slot of a row by its name."""
        return next(slot for slot in range(st.ROWS) if self.properties.get("st_r%d_name" % slot) == name)

    def value(self, name):
        return self.properties["st_r%d_val" % self.row(name)].strip("‹ ›")

    def go(self, name):
        self.setFocusId(st.row_id(self.row(name)))


class Skip(Screen, skip_studio_ui.SkipStudio):
    def __init__(self, addon, draft):
        self.addon, self._original, self._draft = addon, dict(draft), dict(draft)
        self._tab, self._cells, self._rows, self._all, self._scroll = 0, {}, [], [], 0
        self._tab_rows, self._props, self._about_for, self._batch = [[] for _ in st.TABS], {}, None, None
        self._saved, self._closing = False, False
        self._prepare()
        self._came_from = self._p_saved_name()
        self.refresh_mockup()

    def refresh_mockup(self):
        self.previews += 1
        self._refresh_row_labels()


class Next(Screen, next_studio_ui.NextStudio):
    def __init__(self, addon, draft):
        self.addon, self._original, self._draft = addon, dict(draft), dict(draft)
        self._tab, self._rows, self._all, self._scroll = 0, [], [], 0
        self._props, self._about_for, self._batch, self._skin_resolution = {}, None, None, "1080i"
        self._saved = False
        self._prepare()
        self._came_from = self._p_saved_name()
        self._draw()

    def _refresh_preview(self):
        self.previews += 1


class Both:
    """The same for the two Studios."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        for patch in (mock.patch.object(skippy_profile_store, "profile_dir", lambda: self.folder.name),
                      mock.patch.object(studio_presets, "notify_skippy", lambda *_a, **_k: None)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addon = Addon()
        self.studio = self.open()

    def ask(self, *names, yes=True):
        """What the user types when a name is asked, and the answer to every question."""
        self.dialog = mock.Mock()
        self.dialog.input.side_effect = list(names)
        self.dialog.yesno.return_value = yes
        import xbmcgui

        patch = mock.patch.object(xbmcgui, "Dialog", lambda: self.dialog, create=True)
        patch.start()
        self.addCleanup(patch.stop)

    def keep(self, name, **changes):
        """Save a dialog of your own under a name, as the Studio does."""
        self.studio._draft.update(changes)
        self.assertEqual(self.studio._p_store(name)[0], True)

    def test_preset_steps_the_designs_and_look_their_looks(self):
        s = self.studio
        s.go("Preset")
        look, seen = s.value("Look"), []
        for _ in s._p_designs():
            seen.append(s.value("Preset"))
            s.press(RIGHT)
            self.assertIn(s.value("Look"), (look, ""))  # (the popup of earlier versions has looks of its own: dimmed)
        self.assertEqual(len(set(seen)), len(s._p_designs()))
        self.assertIn("Marquee", seen)
        self.assertIn("Videotape", seen)
        while s.value("Preset") != "Ticket":
            s.press(RIGHT)
        s.go("Look")
        seen = []
        for _ in sl.LOOKS:
            seen.append(s.value("Look"))
            s.press(RIGHT)
            self.assertEqual(s.value("Preset"), "Ticket")
        self.assertEqual(seen[0], look)
        self.assertEqual(sorted(seen), sorted(name for _code, name in sl.LOOK_NAMES))

    def test_the_strip_shows_what_the_row_in_focus_steps_through(self):
        s = self.studio
        s.go("Preset")
        self.assertEqual(s.properties["st_mode"], "presets")
        self.assertEqual(s.properties["st_t2_name"], s.value("Preset"))
        designs = [s.properties.get("st_t%d_thumb" % index, "") for index in range(st.TILES)]
        self.assertEqual(len(set(designs)), st.TILES)
        s.go("Look")
        self.assertEqual(s.properties["st_t2_name"], s.value("Look"))
        self.assertEqual(s.properties["st_t2_thumb"], designs[2])  # the same dialog: this design in this look
        self.assertNotEqual(s.properties["st_t1_thumb"], designs[1])
        s.go("Size")
        self.assertEqual(s.properties["st_mode"], "about")

    def test_ok_opens_the_wall_of_the_row(self):
        s = self.studio
        for name, kind, count in (("Preset", "preset", len(s._p_designs())), ("Look", "look", len(sl.LOOKS))):
            s.go(name)
            now = s.value(name)
            with mock.patch.object(studio_presets, "show_preset_wall") as wall:
                wall.side_effect = lambda _addon, entries, current, _title: entries[3][0]
                s.press("ok")
            entries, current = wall.call_args[0][1:3]
            self.assertEqual(len(entries), count)
            self.assertEqual(dict((code, shown) for code, shown, _tile in entries)[current], now)
            self.assertEqual(s.value(name), entries[3][1])
            self.assertEqual(s.focus, st.row_id(s.row(name)))

    def test_a_design_comes_as_drawn_and_takes_your_choices_back(self):
        s = self.studio
        own, place = self.OWN, self.PLACE
        s._draft.update(own)
        s._draft.update(place)
        s.go("Preset")
        first = s.value("Preset")
        s.press(RIGHT)
        self.assertNotEqual(s.value("Preset"), first)
        for key, value in s._p_drawn().items():
            self.assertEqual(s._draft[key], value, key)
        for key, value in place.items():
            self.assertEqual(s._draft[key], value, key)  # where it sits and how large it is
        s.press(LEFT)
        for key, value in own.items():
            self.assertEqual(s._draft[key], value, key)

    def test_a_design_as_drawn_is_saved_without_a_name(self):
        s = self.studio
        self.ask()
        s.go("Preset")
        s.press(RIGHT)
        s._draft.update(self.PLACE)
        s.setFocusId(st.ID_SAVE)
        s.press("ok")
        self.assertTrue(s.closed and s._saved)
        self.dialog.input.assert_not_called()
        self.assertEqual(self.addon.stored[s.KEY_DESIGN], s._p_design())

    def test_a_size_you_always_use_asks_no_name_for_another_design(self):
        s = self.open(dict(self.studio._draft, **self.SMALL))
        s.go("Preset")
        s.press(RIGHT)
        for key, value in self.SMALL.items():
            self.assertEqual(s._draft[key], value, key)
        self.assertFalse(s._asks_name())
        s.press(LEFT)
        self.assertTrue(s._asks_name())  # nothing changed: Save is for the name
        s = self.studio
        s._draft.update(self.SMALL)
        self.assertTrue(s._asks_name())  # chosen now

    def test_choices_of_your_own_are_asked_a_name(self):
        s = self.studio
        self.ask("  Living   room ")
        s._draft.update(self.OWN)
        s.setFocusId(st.ID_SAVE)
        s.press("ok")
        self.assertTrue(s.closed and s._saved)
        self.assertEqual([name for name, _values in s._p_saved()], ["Living room"])
        self.assertEqual(self.dialog.input.call_args[1]["defaultt"], self.OFFERED)
        # it is a preset now: opened again its name is on the row, and Save asks nothing
        again = self.open(s._draft)
        self.assertEqual(again.value("Preset"), "Living room")
        again._save()
        self.assertEqual(self.dialog.input.call_count, 1)

    def test_without_a_name_the_dialog_is_only_put_into_use(self):
        s = self.studio
        self.ask("")
        s._draft.update(self.OWN)
        s._save()
        self.assertTrue(s.closed and s._saved)
        self.assertEqual(s._p_saved(), [])

    def test_the_buttons_say_what_they_do(self):
        s = self.studio
        s.setFocusId(st.ID_SAVE)
        self.assertIn("Puts this dialog into use", s.properties["st_about"])
        self.assertNotIn("asked for a name", s.properties["st_about"])
        s.setFocusId(st.ID_LOAD)
        self.assertIn("presets you saved", s.properties["st_about"])
        s.setFocusId(st.ID_RESET)
        self.assertIn("as it was", s.properties["st_about"])
        s._draft.update(self.OWN)
        s.setFocusId(st.ID_SAVE)
        self.assertIn("asked for a name", s.properties["st_about"])

    def test_a_name_in_use_is_asked_again(self):
        s = self.studio
        self.keep("Mine", **self.OWN)
        reserved = sorted(s._p_reserved())[0]
        s._draft.update(self.OTHER)
        self.ask(reserved, "mine", "Mine too", yes=False)
        self.assertTrue(s._keep_as_preset())
        self.assertEqual(self.dialog.input.call_count, 3)
        self.assertEqual([name for name, _values in s._p_saved()], ["Mine", "Mine too"])

    def test_what_a_preset_does_not_keep_asks_no_name(self):
        self.keep("x", **self.OWN)
        self.studio._p_forget("x")
        s = self.open(self.studio._draft)  # a dialog of your own that has no name
        self.assertTrue(s._asks_name())  # Save, though nothing changed: to give it one
        s._draft.update(self.BESIDE)
        self.assertFalse(s._asks_name())

    def test_load_lists_the_presets_and_shows_the_one_in_focus(self):
        self.keep("Alpha", **self.OWN)
        self.keep("Beta", **self.OTHER)
        s = self.open()
        before = dict(s._draft)
        s.setFocusId(st.ID_LOAD)
        s.press("ok")
        self.assertEqual(s.properties["st_load"], "true")
        self.assertEqual([s.properties["st_r%d_name" % slot] for slot in range(3)], ["Alpha", "Beta", ""])
        self.assertEqual(s.focus, st.row_id(0))
        self.assertEqual(s._p_saved_name(), "Alpha")  # the preview has it
        self.assertIn("Alpha", s.properties["st_about"])
        drawn = s.previews
        s.press(DOWN)
        self.assertEqual((s.focus, s._p_saved_name()), (st.row_id(1), "Beta"))
        self.assertGreater(s.previews, drawn)
        s.press(BACK)  # nothing taken over
        self.assertEqual((s._draft, s.properties["st_load"], s.focus), (before, "", st.ID_LOAD))
        self.assertFalse(s.closed)
        s.press("ok", DOWN, "ok")
        self.assertEqual((s.value("Preset"), s.focus, s.properties["st_load"]), ("Beta", st.ID_SAVE, ""))
        self.ask()
        s.press("ok")  # Save: it is a preset already
        self.assertTrue(s.closed and s._saved)

    def test_a_loaded_preset_is_complete(self):
        """An option the preset does not know (it did not exist then) is as drawn, not left over from the dialog before."""
        self.keep("Old", **self.OWN)
        self.forget_option()
        parts = []
        for before in ({}, self.OTHER, self.LEFTOVER):
            s = self.open()
            s._draft.update(before)
            s._open_list()
            s._close_list(True)
            parts.append(s._p_part(s._draft))
            self.assertEqual(s.value("Preset"), "Old")
            self.assertEqual(self.open(s._draft).value("Preset"), "Old")
        self.assertEqual(parts[0], parts[1])
        self.assertEqual(parts[0], parts[2])

    def test_the_list_opens_on_the_preset_in_use(self):
        self.keep("Alpha", **self.OWN)
        self.keep("Beta", **self.OTHER)
        s = self.open(self.studio._draft)
        s._open_list()
        self.assertEqual(s.focus, st.row_id(1))

    def test_a_long_list_scrolls(self):
        for index in range(14):
            self.keep("P%02d" % index, **self.OWN)
        s = self.open()
        s._open_list()
        s._list_pick(0)
        s._focus_item()
        s.press(*[DOWN] * 13)
        self.assertEqual(s.properties["st_r9_name"], "P13")
        self.assertEqual(s.focus, st.row_id(9))
        s.press(DOWN)
        self.assertEqual(s.focus, st.ID_LIST_DELETE)
        s.press(UP)
        self.assertEqual(s.focus, st.row_id(9))
        s.press(*[UP] * 13)
        self.assertEqual((s.properties["st_r0_name"], s.focus), ("P00", st.row_id(0)))
        s.press(UP)
        self.assertEqual(s.focus, st.row_id(0))

    def test_delete_asks_first(self):
        self.keep("Alpha", **self.OWN)
        self.keep("Beta", **self.OTHER)
        s = self.open()
        s._open_list()
        s._list_pick(1)
        s._focus_item()
        self.ask(yes=False)
        s.press(RIGHT, "ok")
        self.assertEqual(len(s._p_saved()), 2)
        self.dialog.yesno.return_value = True
        s.press("ok")
        self.assertEqual([name for name, _values in s._p_saved()], ["Alpha"])
        self.assertEqual((s.properties["st_r0_name"], s.properties["st_r1_name"], s.focus), ("Alpha", "", st.row_id(0)))
        s.press(RIGHT, "ok")
        self.assertEqual(s._p_saved(), [])
        self.assertIn("no saved presets", s.properties["st_about"])
        self.assertEqual(s.focus, st.ID_LIST_IMPORT)
        s.press(RIGHT, "ok")  # Cancel
        self.assertEqual(s.properties["st_load"], "")

    def test_a_deleted_preset_is_gone_from_the_row_too(self):
        self.keep("Alpha", **self.OWN)
        s = self.open()
        s._open_list()
        s._close_list(True)
        self.assertEqual(s.value("Preset"), "Alpha")
        self.ask()
        s._open_list()
        s._delete_item()
        s.press(BACK)
        self.assertEqual(s.value("Preset"), s._p_design_name(s._p_design()))
        self.assertTrue(s._asks_name())

    def test_presets_travel_in_a_file(self):
        self.keep("Alpha", **self.OWN)
        s = self.open()
        blob = s._p_export()
        s._p_forget("Alpha")
        s._open_list()
        with mock.patch("skip_dialog_presets_ui.import_presets", lambda _addon, merge: merge(blob)):
            s.press("ok")
        self.assertEqual(s.properties["st_r0_name"], "Alpha")
        self.assertEqual(s.focus, st.row_id(0))

    def test_changing_a_loaded_preset_shows_the_design_and_offers_its_name(self):
        self.keep("Alpha", **self.OWN)
        s = self.open()
        s._open_list()
        s._close_list(True)
        self.assertEqual(s.value("Preset"), "Alpha")
        s._draft.update(self.OTHER)
        s._p_refresh()
        self.assertEqual(s.value("Preset"), s._p_design_name(s._p_design()))
        self.assertTrue(s._asks_name())
        self.assertEqual(s._offered_name(), "Alpha")
        s.go("Preset")
        s.press(RIGHT)
        self.assertNotEqual(s._offered_name(), "Alpha")  # another design: not that preset any more


class SkipStudioTests(Both, unittest.TestCase):
    OWN = {"skip_canvas_corners": "Hard", "skip_canvas_accent": "Gold"}
    OTHER = {"skip_canvas_corners": "Rounded", "skip_canvas_accent": "Blue"}
    PLACE = {"skip_canvas_place": "TopCenter", "skip_dialog_position": "TopRight", "skip_canvas_distance": 80}
    SMALL = {"skip_dialog_mode": "Minimal", "skip_canvas_zoom": "85", "skip_canvas_text_size": "125"}
    BESIDE = {"skip_overlapping_segments": False}
    LEFTOVER = {"skip_canvas_text_shadow": "Strong", "skip_canvas_zoom": "85"}

    def forget_option(self):
        import skip_dialog_presets as sp

        presets = sp.load_user_presets()
        for key in self.LEFTOVER:
            presets["Old"].pop(key)
        sp._write_user_presets(presets)
    OFFERED = "Stack card Fused Glass Dark"

    def open(self, draft=None):
        if draft is None:
            draft = base.load_skip_dialog_draft(self.addon)
            draft.update({sl.KEY_LAYOUT: "Stack", sl.KEY_LOOK: "fgd", "skip_dialog_mode": "Full"})
        return Skip(self.addon, draft)

    def test_the_bar_goes_with_the_look_unless_you_chose_its_colour(self):
        s = self.studio
        s._draft[sl.KEY_BAR_COLOR] = sl.BAR_TYPE
        s._p_set_look("neon")
        self.assertEqual(s._draft[sl.KEY_BAR_COLOR], sl.BAR_LOOK)
        s._p_set_look("fgd")
        self.assertEqual(s._draft[sl.KEY_BAR_COLOR], sl.BAR_TYPE)
        s._draft[sl.KEY_BAR_COLOR] = sl.BAR_GOLD
        s._p_set_look("neon")
        self.assertEqual(s._draft[sl.KEY_BAR_COLOR], sl.BAR_GOLD)

    def test_a_preset_of_the_classic_card_keeps_its_name_while_it_is_not_changed(self):
        """8.51.0: "Matte blue test", saved before the drawn designs: it gives the Stack card."""
        import skip_dialog_presets as sp

        sp._write_user_presets({"Matte blue": dict(dict(sp.builtin_presets())["Fused Glass Dark"], skip_card_style="Matte blue")})
        s = self.open()
        s._open_list()
        s._close_list(True)
        self.assertEqual((s.value("Preset"), s._p_design()), ("Matte blue", "Stack"))
        self.assertFalse(s._asks_name())
        self.assertEqual(self.open(s._draft).value("Preset"), "Matte blue")  # and when the Studio is opened again
        s._draft[sl.KEY_LOOK] = "neon"
        self.assertEqual(self.open(s._draft).value("Preset"), "Stack card")

    def test_kodis_own_dialog_has_no_preset(self):
        s = self.studio
        s._draft.update(self.OWN, skip_dialog_type="Native")
        self.assertFalse(s._asks_name())
        s.refresh_mockup()
        s.go("Preset")
        self.assertEqual(s.properties["st_mode"], "about")  # dimmed: why, not the pictures
        self.keep("Alpha")
        s._open_list()
        self.assertEqual(s._draft["skip_dialog_type"], "Custom")  # loading one is choosing Skippy's dialog


class NextStudioTests(Both, unittest.TestCase):
    P = nc.PREFIX
    OWN = {P + "corners": "Hard", P + "accent": "Gold", P + "plot": "false"}
    OTHER = {P + "corners": "Rounded", P + "accent": "Blue"}
    PLACE = {P + "place": "TopCenter", app.KEY_POSITION: "TopRight", P + "distance": "80", P + "subtitles": "true"}
    SMALL = {P + "form": "Compact", P + "zoom": "85"}
    BESIDE = {"next_episode_lead_seconds": "90", P + "extra_rate": "true"}
    LEFTOVER = {P + "appear": "Fade", P + "text_shadow": "Strong"}

    def forget_option(self):
        import next_episode_saved_looks as saved

        looks = saved.load_user_looks()
        for key in self.LEFTOVER:
            looks["Old"].pop(key)
        saved._write_user_looks(looks)
    OFFERED = "Card Fused Glass Dark"

    def open(self, draft=None):
        if draft is None:
            draft = dict(ns.default_draft(), **{app.KEY_LAYOUT: "CardA", app.KEY_LAYOUT_LOOK: "fgd"})
        return Next(self.addon, draft)

    def test_the_popup_of_earlier_versions_is_the_last_preset(self):
        s = self.studio
        s.go("Preset")
        s.press(LEFT)
        self.assertEqual(s.value("Preset"), dict(nl.LAYOUT_NAMES)["Card"])
        self.assertFalse(s._asks_name())
        s.press(RIGHT)
        self.assertEqual(s.value("Preset"), "Card")

    def test_the_look_of_the_skip_dialog_is_the_one_shown(self):
        s = self.studio
        self.addon.stored[sl.KEY_LOOK] = "neon"
        s._draft[self.P + "same_look"] = "true"
        s._draw()
        self.assertEqual(s._p_look(), "neon")
        s.go("Look")
        self.assertEqual(s.properties["st_mode"], "about")  # dimmed


class HelperTests(unittest.TestCase):
    def test_stepping_goes_round(self):
        self.assertEqual([studio_presets.stepped("abc", "c", 1), studio_presets.stepped("abc", "a", -1)], ["a", "c"])
        self.assertEqual([studio_presets.stepped("abc", "?", 1), studio_presets.stepped("abc", "?", -1)], ["a", "c"])

    def test_the_pictures_of_8_51_0_go(self):
        with tempfile.TemporaryDirectory() as folder:
            old = os.path.join(folder, "preset_pictures")
            os.makedirs(old)
            open(os.path.join(old, "skip_1.jpg"), "wb").close()
            with mock.patch.object(skippy_profile_store, "profile_dir", lambda: folder):
                studio_presets.drop_old_pictures()
                studio_presets.drop_old_pictures()
            self.assertEqual(os.listdir(folder), [])


if __name__ == "__main__":
    unittest.main()
