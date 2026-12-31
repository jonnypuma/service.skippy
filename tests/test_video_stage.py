# -*- coding: utf-8 -*-
"""The plain window that lets Kodi draw the video small: the segment editor and Takeover + video."""
import unittest
from unittest import mock

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import video_stage as vs  # noqa: E402

FRAME = "PlayerControl(FrameAdvance(1))"


class Kodi:
    """As much of Kodi as the stage touches: a video, dialogs over it, and the rule that no window opens under one."""

    def __init__(self, paused=False, dialogs=(), playing=True):
        self.paused, self.dialogs, self.playing = paused, list(dialogs), playing
        self.window, self.ran, self.slept = vs.FULLSCREEN_VIDEO, [], 0

    def condition(self, text):
        if text == "Player.Paused":
            return self.paused
        if text == "System.HasActiveModalDialog":
            return bool(self.dialogs)
        return any(text == "Window.IsActive(%s)" % name for name in self.dialogs)

    def builtin(self, text, wait=False):
        self.ran.append(text)
        if text.startswith("Dialog.Close("):
            name = text[len("Dialog.Close("):].split(",")[0]
            self.dialogs = [one for one in self.dialogs if one != name]
        elif text == "ActivateWindow(fullscreenvideo)":
            self.window = vs.FULLSCREEN_VIDEO

    def sleep(self, ms):
        self.slept += ms

    def stage(self, *_args):
        kodi = self

        class Stage:
            closed = False

            def show(self):
                if not kodi.dialogs:
                    kodi.window = 13001

            def close(self):
                self.closed = True

        self.last = Stage()
        return self.last

    def __enter__(self):
        player = mock.Mock()
        player.isPlayingVideo.side_effect = lambda: self.playing
        self.patches = [
            mock.patch.object(vs, "xbmc", mock.Mock(Player=lambda: player, getCondVisibility=self.condition,
                                                    executebuiltin=self.builtin, sleep=self.sleep)),
            mock.patch.object(vs, "xbmcgui", mock.Mock(getCurrentWindowId=lambda: self.window, WindowXML=self.stage)),
        ]
        for patch in self.patches:
            patch.start()
        return self

    def __exit__(self, *_exc):
        for patch in self.patches:
            patch.stop()


class OpenTests(unittest.TestCase):
    def test_a_playing_video_becomes_small_at_once(self):
        with Kodi() as kodi:
            self.assertIs(vs.open_stage(mock.Mock(), "x.xml"), kodi.last)
            self.assertEqual((kodi.window, kodi.ran, kodi.slept), (13001, [], 0))

    def test_the_video_controls_are_closed_first(self):
        """8.50.0: with the controls up Kodi refused the window, and the video filled the screen under the editor."""
        for names in (["videoosd"], ["videoosd", "osdaudiosettings"], ["videobookmarks"]):
            with Kodi(dialogs=names) as kodi:
                self.assertIsNotNone(vs.open_stage(mock.Mock(), "x.xml"))
                self.assertEqual(kodi.window, 13001)
                self.assertEqual(sorted(kodi.ran), sorted("Dialog.Close(%s,true)" % name for name in names))

    def test_a_paused_video_goes_on_one_frame_to_be_fitted(self):
        """8.50.0: a paused video kept its full size, so the small window showed a piece of it."""
        with Kodi(paused=True) as kodi:
            self.assertIsNotNone(vs.open_stage(mock.Mock(), "x.xml"))
            self.assertEqual(kodi.ran, [FRAME])

    def test_another_dialog_stays_and_the_editor_is_told_so(self):
        with Kodi(paused=True, dialogs=["addon"]) as kodi:
            self.assertIsNone(vs.open_stage(mock.Mock(), "x.xml"))
            self.assertTrue(kodi.last.closed)
            self.assertEqual((kodi.dialogs, kodi.ran, kodi.window), (["addon"], [], vs.FULLSCREEN_VIDEO))
            self.assertLess(kodi.slept, 1000)

    def test_nothing_opens_without_a_video(self):
        with Kodi(playing=False) as kodi:
            self.assertIsNone(vs.open_stage(mock.Mock(), "x.xml"))
            self.assertEqual(kodi.ran, [])


class CloseTests(unittest.TestCase):
    def closed(self, **how):
        with Kodi(**how) as kodi:
            kodi.window = 13001
            stage = kodi.stage()
            vs.close_stage(stage)
            self.assertTrue(stage.closed)
            return kodi

    def test_the_video_gets_the_screen_back(self):
        self.assertEqual(self.closed().ran, ["ActivateWindow(fullscreenvideo)"])

    def test_a_paused_video_too(self):
        """8.50.0: it stayed small until it played on."""
        self.assertEqual(self.closed(paused=True).ran, ["ActivateWindow(fullscreenvideo)", FRAME])

    def test_a_paused_video_is_fitted_when_kodi_went_back_by_itself(self):
        with Kodi(paused=True) as kodi:
            vs.close_stage(kodi.stage())
            self.assertEqual(kodi.ran, [FRAME])

    def test_an_ended_video_is_left_alone(self):
        self.assertEqual(self.closed(playing=False).ran, [])


if __name__ == "__main__":
    unittest.main()
