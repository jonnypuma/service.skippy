# -*- coding: utf-8 -*-
"""An add-on handle whose settings are all unset, so a draft has the defaults (for skip_design_caps.probe).
It wraps the stub add-on instead of changing it, so other tests keep theirs."""

import xbmcaddon


class _Defaults:
    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def getSetting(self, *_args):
        return ""

    getSettingString = getSetting

    def getSettingBool(self, *_args):
        raise RuntimeError("unset")

    getSettingInt = getSettingBool


def defaults_addon():
    return _Defaults(xbmcaddon.Addon("service.skippy"))
