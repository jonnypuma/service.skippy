# -*- coding: utf-8 -*-
"""8.36.2: an option of how a dialog looks has no row on the settings page; it must be a row of its Studio
(and be saved by it), so nothing can be lost by taking it off the page."""

import importlib.util
import os
import unittest
import xml.etree.ElementTree as ET

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import next_episode_appearance as app  # noqa: E402
import next_studio as ns  # noqa: E402
import skip_dialog_customize_ui as base  # noqa: E402
import skip_studio_ui as ssu  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _generator():
    spec = importlib.util.spec_from_file_location("gen_settings_v1", os.path.join(ROOT, "tools", "gen_settings_v1.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StudioCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen = _generator()
        root = ET.parse(os.path.join(ROOT, "resources", "settings.xml")).getroot()
        cls.settings = {s.get("id"): s for s in root.iter("setting")}

    def test_every_skip_option_off_the_page_is_a_row_of_the_skip_studio(self):
        rows = set(ssu.ROW_KEYS.values()) | {v[0] for v in ssu.SEG_ROWS.values()} | {v[0] for v in ssu.SLIDER_ROWS.values()}
        rows |= {"skip_card_enabled"}  # the Card row's Off (base.card_choice)
        rows |= {"skip_canvas_place"}  # the Position row's nine places (ssu.place_of)
        placed = {cid for ids in ssu.TAB_ROWS for cid in ids}
        keyed = {ssu.ROW_KEYS[cid] for cid in placed if cid in ssu.ROW_KEYS}
        keyed |= {"skip_card_enabled", "skip_canvas_place"}
        saved = set(base.draft_setting_payload(base.load_skip_dialog_draft(None)))
        # the classic card's options have no row since 8.36.7 (the card is gone from the Studio); they keep their value
        card = {ssu.ROW_KEYS[cid] for cid in ssu.CARD_ROWS if cid in ssu.ROW_KEYS} - keyed
        card |= {key for cid, (key, _least, _most) in ssu.SLIDER_ROWS.items() if cid in ssu.CARD_ROWS}
        for sid in self.gen.STUDIO_ONLY_SKIP:
            if sid in card:
                self.assertIn(sid, saved, "%s is not saved by the Studio" % sid)
                continue
            self.assertIn(sid, rows, sid)
            self.assertIn(sid, keyed, "%s has no row on a tab" % sid)
            self.assertIn(sid, saved, "%s is not saved by the Studio" % sid)

    def test_every_up_next_option_off_the_page_is_in_the_up_next_studio(self):
        rows = {item.key for tab in ns.TAB_ROWS for item in tab}
        legacy = set(app.DEFAULT_DRAFT)  # the Card (legacy) options: the Studio's own row opens their screen
        saved = set(ns.payload(ns.default_draft()))
        for sid in self.gen.STUDIO_ONLY_NEXT:
            self.assertTrue(sid in rows or sid in legacy, sid)
            self.assertIn(sid, saved, "%s is not saved by the Studio" % sid)

    def test_they_have_no_row_on_the_page_but_keep_their_value(self):
        for sid in self.gen.STUDIO_ONLY_SKIP + self.gen.STUDIO_ONLY_NEXT:
            setting = self.settings[sid]
            self.assertEqual(setting.findtext("visible"), "false", sid)
            self.assertIsNone(setting.find("dependencies"), sid)
            self.assertIsNotNone(setting.find("default"), sid)

    def test_native_rows_apply_only_with_the_native_style(self):
        draft = dict(base.load_skip_dialog_draft(None), skip_dialog_type="Native")
        rows = dict(item for tab in ssu.tab_rows_all(draft) for item in tab)
        self.assertEqual(rows[base.ID_STYLE], "")
        self.assertEqual(rows[base.ID_NATIVE_TOAST], "")
        self.assertEqual(rows[base.ID_MODE], "other")  # the custom dialog's rows are dimmed
        custom = dict(item for tab in ssu.tab_rows_all(dict(draft, skip_dialog_type="Custom")) for item in tab)
        self.assertEqual(custom[base.ID_NATIVE_TOAST], "native")  # it says to choose Style Native (8.36.7)


if __name__ == "__main__":
    unittest.main()
