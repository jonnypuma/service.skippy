# -*- coding: utf-8 -*-
"""8.36.7: the Skip Studio dims what a drawn design does not use (skip_design_caps). The table it reads is drawn
again here: when a design or a row changes, run  python tools/gen_design_caps.py."""

import unittest

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import skip_canvas as cv  # noqa: E402
import skip_design_caps as caps  # noqa: E402
import skip_dialog_customize_ui as base  # noqa: E402
import skip_layouts as sl  # noqa: E402
from skip_design_caps_table import TABLE  # noqa: E402
from tests.design_caps_addon import defaults_addon  # noqa: E402


class DesignCapsTests(unittest.TestCase):
    def test_the_table_is_what_the_designs_draw(self):
        self.assertEqual(caps.probe(defaults_addon()), TABLE, "run python tools/gen_design_caps.py")

    def test_poster_card_has_circle_and_fill(self):
        draft = {sl.KEY_LAYOUT: "Poster", "skip_dialog_mode": "Full"}
        self.assertIn("Poster", cv.LINE_DESIGNS)
        self.assertEqual(caps.dead_choices(draft, base.ID_CV_PROGRESS), ())
        self.assertEqual(caps.reason(draft, base.ID_CV_SKIP_LABEL), "")

    def test_rows_that_wait_on_another(self):
        draft = {sl.KEY_LAYOUT: "Stack", "skip_dialog_mode": "Full", "skip_canvas_accent": "Gold"}
        self.assertEqual(caps.reason(draft, base.ID_BAR_COLOR), "accent")
        self.assertEqual(caps.reason(dict(draft, skip_canvas_accent="Auto"), base.ID_BAR_COLOR), "")
        self.assertEqual(caps.reason(dict(draft, **{sl.KEY_OVERLAY: "Band"}), base.ID_CV_GRADIENT), "overlay")
        self.assertEqual(caps.reason(dict(draft, **{sl.KEY_OVERLAY: "Round"}), base.ID_CV_GRADIENT), "")

    def test_a_design_without_a_bar_has_no_countdown_or_smooth(self):
        for key, rows in TABLE.items():
            if rows.get(base.ID_COUNTDOWN) == "all":
                self.assertEqual(rows.get(base.ID_SMOOTH), "all", key)

    def test_skip_button_wording(self):
        texts = cv.Texts(skip="Skip Intro", skip_word="Skip", kicker="INTRO")
        for label, want in (("Skip", "Skip"), ("SkipType", "Skip Intro")):
            options = cv.Options(design="Stack", size="Full", skip_label=label)
            said = [op.get("text") for op in cv.draw(options, texts).ops if op.get("key") == "skip_label"]
            self.assertEqual(said, [want], label)


if __name__ == "__main__":
    unittest.main()
