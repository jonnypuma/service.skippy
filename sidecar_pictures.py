# -*- coding: utf-8 -*-
"""Pictures of an episode at single times, for the sidecar check: is this still the story, or the credits?

From the ``.bif`` file of the seek thumbnails beside the video when there is one (one picture in 10 seconds, read
in a tenth of a second), else from the video itself with the ffmpeg the cut search uses (one to two seconds each).
"""
from __future__ import annotations

import os
import re
import time
from collections import Counter

import cut_feed
import segment_cuts
from sidecar_files import Folder, Thumbnails

GRAB_LIMIT = 12.0  # seconds one picture from the video may take
SMALL = (256, 144)  # the size a picture is measured at
CREDITS_AT = (5.0, 25.0)  # seconds after the start of the credits: a dark scene seldom looks like them twice
APART = 40.0  # more than there ever is between two pictures


def looks_like_credits(grey) -> bool:
    """``grey``: the brightness of each point. Letters on a plain ground: nearly all of it has one brightness, and a
    little, but not nothing, is different. It can be very little and dim (Westworld), or a dense column (Spooks).
    Credits over a moving picture are not recognised."""
    count = Counter(grey)
    ground = max(range(256), key=lambda level: sum(count[near] for near in range(level - 6, level + 7)))
    plain = sum(count[near] for near in range(ground - 12, ground + 13)) / len(grey)
    letters = sum(number for level, number in count.items() if abs(level - ground) > 30) / len(grey)
    return plain >= 0.85 and 0.001 <= letters <= 0.15


class Pictures:
    """``at(seconds, after)`` -> (the time of the picture, its file), or None. ``source``: "bif", "video" or ""."""

    def __init__(self, video_path, folder, log=lambda text: None):
        self.video, self.folder, self.log = video_path, folder, log
        self._known = {}
        self._thumbnails = None
        self.source = ""
        found = Folder().thumbnails(video_path)
        if found:
            try:
                self._thumbnails = Thumbnails(found)
                self.source = "bif"
            except Exception as error:
                log("Thumbnails of %s cannot be read: %r" % (video_path, error))
        self._ffmpeg = "" if self.source else segment_cuts.find_ffmpeg()
        if self._ffmpeg and cut_feed.is_readable(video_path):
            self.source = "video"
        if self.source:
            os.makedirs(folder, exist_ok=True)
            segment_cuts.clear_pictures(folder)

    def _name(self) -> str:
        """Never the same name twice (Kodi remembers pictures by name), and one ``clear_pictures`` knows."""
        return os.path.join(self.folder, "%d_s%d.jpg" % (int(time.time() * 1000), len(self._known)))

    def at(self, seconds, after=False, cancelled=lambda: False):
        """The last picture before that time, or with ``after`` the first one from it on."""
        key = (round(seconds, 1), after)
        if key not in self._known:
            try:
                found = self._from_thumbnails(seconds, after) if self.source == "bif" else self._from_video(seconds, after, cancelled)
            except Exception as error:
                self.log("No picture at %.1f: %r" % (seconds, error))
                found = None
            if found is None and cancelled():
                return None
            self._known[key] = found
        return self._known[key]

    def _from_thumbnails(self, seconds, after):
        number = self._thumbnails.number_at(seconds if after else seconds - 0.5, after)
        data = self._thumbnails.picture(number)
        if not data:
            return None
        path = self._name()
        with open(path, "wb") as handle:
            handle.write(data)
        return self._thumbnails.times[number], path

    def _from_video(self, seconds, after, cancelled):
        if self.source != "video":
            return None
        seconds = seconds + 1.0 if after else max(0.0, seconds - 1.0)
        path = self._name()
        with cut_feed.Feed(self.video) as feed:
            # the nearest key frame on the right side is near enough, and many times faster than the exact picture
            _out, text = segment_cuts._run(
                [self._ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-y", "-skip_frame", "nokey", "-copyts",
                 *(() if after else ("-noaccurate_seek",)), "-ss", "%.3f" % seconds, "-i", feed.address, "-map", "0:v:0",
                 "-frames:v", "1", "-vf", "scale=512:-2,showinfo", "-q:v", "4", path],
                GRAB_LIMIT, cancelled)
        if not os.path.isfile(path):
            return None
        header, real = segment_cuts.parse_header(text), re.search(r"\bpts_time:\s*(\d+(?:\.\d+)?)", text)
        return float(real.group(1)) if real else seconds, segment_cuts._tone(self._ffmpeg, header, path, path[:-4] + "t.jpg")

    def against(self, old, new, cancelled=lambda: False):
        """What speaks against moving the start of the credits from ``old`` to ``new``: "credits" when they are on
        screen at the old time, "end" when the new one lies after the end of the video (Kodi's length was wrong), ""
        when nothing does or this device cannot look. None when no picture came, or when ``cancelled``.

        Tried on 291 episodes whose sidecar was called wrong for its times, all of them looked at by eye: 3 were right,
        and it found all of them. It also took 8 dark scenes for credits."""
        ffmpeg = self._ffmpeg or segment_cuts.find_ffmpeg()
        if not ffmpeg or not self.source:
            return ""
        credits = 0
        for later in CREDITS_AT:
            found = self.at(old + later, True, cancelled)
            if not found:
                return None
            grey, _text = segment_cuts._run(
                [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-i", found[1], "-frames:v", "1",
                 "-vf", "scale=%d:%d,format=gray" % SMALL, "-f", "rawvideo", "-"], 5.0, cancelled)
            if len(grey) != SMALL[0] * SMALL[1]:
                return None
            if not looks_like_credits(grey):
                break
            credits += 1
        if credits == len(CREDITS_AT):
            return "credits"
        last = self.at(new, False, cancelled)  # past the end this is the very last picture
        if not last:
            return None
        return "end" if last[0] < new - APART else ""

    def close(self) -> None:
        if self._thumbnails is not None:
            self._thumbnails.close()
            self._thumbnails = None
