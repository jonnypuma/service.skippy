# -*- coding: utf-8 -*-
"""A source stands in one place only, and the choice from before 8.45 is carried over."""

import unittest

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import online_source_order as places  # noqa: E402

THE, APP, HATER, ANI, NONE = "TheIntroDB", "IntroDB.app", "IntroHater", "AniSkip", "None"
ALL = [THE, APP, HATER, ANI]


class UntangleTests(unittest.TestCase):
    def test_two_sources_change_places(self):
        self.assertEqual(places.untangled([APP, APP, HATER, ANI], ALL), [APP, THE, HATER, ANI])
        self.assertEqual(places.untangled([THE, ANI, HATER, ANI], ALL), [THE, ANI, HATER, APP])

    def test_a_source_left_out_stays_out(self):
        self.assertEqual(places.untangled([APP, ANI, ANI, NONE], [APP, HATER, ANI, NONE]), [APP, ANI, HATER, NONE])
        self.assertEqual(places.untangled([THE, APP, NONE, THE], [THE, APP, NONE, NONE]), [NONE, APP, NONE, THE])

    def test_nothing_to_do(self):
        for order in (ALL, ALL[::-1], [NONE] * 4, [ANI, NONE, NONE, THE]):
            self.assertEqual(places.untangled(order, ALL), order)

    def test_no_source_is_ever_in_two_places(self):
        from itertools import product

        for after in product([*ALL, NONE], repeat=4):
            for before in (None, ALL, [APP, HATER, NONE, NONE]):
                named = [name for name in places.untangled(list(after), before) if name != NONE]
                self.assertEqual(len(named), len(set(named)), (after, before))
                self.assertLessEqual({name for name in after if name != NONE}, set(named))


class _Addon:
    def __init__(self, **values):
        self.values = values

    def getSetting(self, key):
        return self.values.get(key, "")

    getSettingString = getSetting

    def setSetting(self, key, value):
        self.values[key] = value

    def order(self):
        return [self.getSetting("tv_online_source_%d" % n) for n in range(1, 5)]


def _addon(order, old="TheIntroDBFirst"):
    return _Addon(tv_online_merge_priority=old, **{"tv_online_source_%d" % n: name for n, name in enumerate(order, 1)})


class SettleTests(unittest.TestCase):
    def setUp(self):
        places._before = None

    def test_a_change_in_the_settings(self):
        addon = _addon(ALL)
        places.settle(addon)
        self.assertEqual(addon.order(), ALL)
        addon.setSetting("tv_online_source_1", HATER)
        places.settle(addon)
        self.assertEqual(addon.order(), [HATER, APP, THE, ANI])
        places.settle(addon)
        self.assertEqual(addon.order(), [HATER, APP, THE, ANI])

    def test_the_old_choice_is_carried_over_once(self):
        addon = _addon(ALL, "IntroDBFirst")
        places.settle(addon)
        self.assertEqual(addon.order(), [APP, THE, HATER, ANI])
        addon.setSetting("tv_online_source_1", THE)
        places.settle(addon)
        self.assertEqual(addon.order(), ALL)

    def test_an_own_order_goes_before_the_old_choice(self):
        addon = _addon([ANI, THE, APP, NONE], "IntroDBFirst")
        places.settle(addon)
        self.assertEqual(addon.order(), [ANI, THE, APP, NONE])
        self.assertEqual(addon.getSetting("tv_online_merge_priority"), "TheIntroDBFirst")

    def test_the_old_upload_target_becomes_switches_once(self):
        for target, keys, on in (("Both", ("theintrodb", "introdb"), ["theintrodb", "introdb"]), ("Both", ("introdb",), ["introdb"]),
                                 ("TheIntroDB", ("theintrodb", "introdb"), ["theintrodb"]), ("Both", (), []), ("Moved", ("introdb",), [])):
            addon = _addon(ALL)
            addon.values.update({"online_upload_%s_api_key" % name: "k" for name in keys}, online_upload_default_target=target)
            places.settle(addon)
            self.assertEqual([k[17:] for k, v in addon.values.items() if k.startswith("online_upload_to_") and v == "true"], on)
            self.assertEqual(addon.getSetting("online_upload_default_target"), "Moved")


if __name__ == "__main__":
    unittest.main()
