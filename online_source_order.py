# -*- coding: utf-8 -*-
"""Looks after the settings for the online sources: their order (read by ``remote_http.tv_source_order``) and, from
older versions, where uploads go.

Kodi's settings cannot say that a source may stand in one place only. So the service looks after every change: the
source that had to make room takes the place that became free, as if the two were swapped.

Up to 8.44 there was one setting for which of two sources came first. A choice made there is carried over once, also
when an old settings backup brings it back. The same goes for the one upload target of then: now every service has a
switch, which is turned on when the target included it and it has a key.
"""

from __future__ import annotations

from remote_http import INTRODB, NO_SOURCE, ONLINE_MERGE_INTRODB_FIRST, ONLINE_MERGE_THEINTRODB_FIRST, THEINTRODB
from remote_http import TV_SOURCE_SETTINGS, TV_SOURCES

OLD_SETTING = "tv_online_merge_priority"
OLD_TARGET = "online_upload_default_target"
MOVED = "Moved"  # its value once the switches have taken over
_OLD_TARGETS = {"Both": ("theintrodb", "introdb"), "TheIntroDB": ("theintrodb",), "IntroDBApp": ("introdb",)}

_before = None  # the places as they were after the last look


def untangled(places, before):
    """``places`` with every source in one place only. ``before``: the places before the change, or None.

    The place just changed keeps its new source; the other place with that source gets the one that was pushed out.
    """
    before = before or places
    out = list(places)
    for name in TV_SOURCES:
        double = [index for index, there in enumerate(out) if there == name]
        if len(double) < 2:
            continue
        stays = next((index for index in double if before[index] != name), double[0])
        for index in double:
            if index != stays:
                pushed_out = before[stays]
                out[index] = pushed_out if pushed_out not in out else NO_SOURCE
    return out


def _move_target(addon) -> None:
    from settings_utils import addon_get_setting_text

    for name in _OLD_TARGETS.get(addon_get_setting_text(addon, OLD_TARGET, ""), ()):
        if (addon_get_setting_text(addon, "online_upload_%s_api_key" % name, "") or "").strip():
            addon.setSetting("online_upload_to_%s" % name, "true")
    if addon_get_setting_text(addon, OLD_TARGET, "") in _OLD_TARGETS:
        addon.setSetting(OLD_TARGET, MOVED)


def settle(addon) -> None:
    global _before
    from settings_utils import addon_get_setting_text, invalidate_settings_cache, log

    if addon is None:
        return
    invalidate_settings_cache()
    _move_target(addon)
    read = [addon_get_setting_text(addon, key, name) or name for key, name in zip(TV_SOURCE_SETTINGS, TV_SOURCES)]
    places = list(read)
    if addon_get_setting_text(addon, OLD_SETTING, "") == ONLINE_MERGE_INTRODB_FIRST:
        if tuple(places) == TV_SOURCES:
            places[:2] = [INTRODB, THEINTRODB]
        addon.setSetting(OLD_SETTING, ONLINE_MERGE_THEINTRODB_FIRST)
    places = untangled(places, _before)
    _before = places
    for key, old, new in zip(TV_SOURCE_SETTINGS, read, places):
        if new != old:
            log("Online sources: %s is now %s" % (key, new))
            addon.setSetting(key, new)
