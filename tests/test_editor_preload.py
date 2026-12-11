# -*- coding: utf-8 -*-
"""8.36.8: the key press asks the service, which has the editor loaded, to open it; it opens it itself only
when no answer comes, and then the service leaves it alone."""

import json
import sys
import unittest
from unittest.mock import MagicMock, patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import editor_preload as ep  # noqa: E402


class Home:
    def __init__(self):
        self.props = {}

    def getProperty(self, key):
        return self.props.get(key, "")

    def setProperty(self, key, value):
        self.props[key] = value


class PreloadTests(unittest.TestCase):
    def setUp(self):
        self.home = Home()
        self.window = patch("xbmcgui.Window", lambda _id: self.home)
        self.window.start()
        self.addCleanup(self.window.stop)

    def test_the_request_is_known_by_its_method(self):
        self.assertTrue(ep.is_request("Other.open_segment_editor"))
        self.assertFalse(ep.is_request("Player.OnPlay"))

    def test_the_service_answers_and_opens_the_editor_on_a_thread(self):
        session = MagicMock(name="segment_editor_session")
        with patch.dict(sys.modules, {"segment_editor_session": session}):
            self.assertTrue(ep.take_request(json.dumps({"token": "42.0"})))
            for thread in list(__import__("threading").enumerate()):
                if thread.name == "skippy-editor":
                    thread.join(2)
        self.assertEqual(self.home.props[ep.ACK_PROPERTY], "42.0")
        session.open_segment_editor.assert_called_once_with()

    def test_the_service_leaves_an_editor_the_key_press_opened_itself(self):
        self.home.props[ep.CLAIM_PROPERTY] = "42.0"
        session = MagicMock(name="segment_editor_session")
        with patch.dict(sys.modules, {"segment_editor_session": session}):
            self.assertFalse(ep.take_request({"token": "42.0"}))
        session.open_segment_editor.assert_not_called()
        self.assertNotIn(ep.ACK_PROPERTY, self.home.props)

    def test_the_key_press_is_done_when_the_service_answers(self):
        sent = []

        def notify(payload):
            request = json.loads(payload)
            sent.append(request)
            self.home.setProperty(ep.ACK_PROPERTY, request["params"]["data"]["token"])
            return "{}"

        with patch("xbmc.executeJSONRPC", notify):
            self.assertTrue(ep.ask_service())
        self.assertEqual(sent[0]["method"], "JSONRPC.NotifyAll")
        self.assertEqual(sent[0]["params"]["message"], ep.MESSAGE)
        self.assertNotIn(ep.CLAIM_PROPERTY, self.home.props)

    def test_without_an_answer_the_key_press_claims_the_editor(self):
        with patch("xbmc.executeJSONRPC", lambda _payload: "{}"), patch.object(ep, "ANSWER_SECONDS", 0.05):
            self.assertFalse(ep.ask_service())
        self.assertTrue(self.home.props[ep.CLAIM_PROPERTY])

    def test_preload_runs_once(self):
        started = []
        with patch.object(ep, "_preloaded", False), patch.object(ep.threading, "Thread") as thread:
            thread.return_value.start.side_effect = lambda: started.append(1)
            ep.preload()
            ep.preload()
        self.assertEqual(started, [1])


if __name__ == "__main__":
    unittest.main()
