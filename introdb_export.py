# -*- coding: utf-8 -*-
"""IntroDB.app's open data: its times for many episodes at once, without a question for each.

Its terms forbid going through many episodes with the API and point to this file instead: every segment it has,
once a day, under the ODbL ("Contains data from IntroDB (introdb.app), available under the ODbL"). Under 2 MB to
fetch (2026-12), some 15 MB of text. It is kept in memory while the sidecar check needs it, and never saved.
"""
from __future__ import annotations

import gzip
import io
from contextlib import closing
from urllib.request import Request, urlopen

from remote_http import ADDON_ID, normalize_imdb_id, parse_int
from settings_utils import log

URL = "https://data.introdb.app/latest/segments.csv.gz"
COLUMNS = b"imdb_id,is_movie,season,episode,segment,start_ms,end_ms,"
TIMEOUT = 20
MAX_BYTES = 80 * 1024 * 1024  # of text; more than this is not that file


class Export:
    def __init__(self, text: bytes):
        if not text.startswith(COLUMNS):
            raise ValueError("other columns than expected: %r" % text[:80])
        self._text = b"\n" + text.replace(b"\r\n", b"\n")

    def payload(self, imdb_id, season, episode) -> dict:
        """What the API would say about this episode: ``{type: [{"start_ms":, "end_ms":}]}``."""
        key = ("\n%s,f,%d,%d," % (imdb_id, season, episode)).encode("ascii")
        out, at = {}, self._text.find(key)
        while at >= 0:
            end = self._text.find(b"\n", at + 1)
            line = self._text[at + len(key): end if end >= 0 else len(self._text)].decode("utf-8", "replace")
            kind, start_ms, end_ms = (line.split(",") + ["", "", ""])[:3]
            out.setdefault(kind, []).append({"start_ms": start_ms or None, "end_ms": end_ms or None})
            at = self._text.find(key, at + 1)
        return out

    def segments(self, context, total_time) -> list:
        """SegmentItems for the episode, as ``remote_lookup.fetch_introdb_segments`` gives them."""
        from remote_lookup import _introdb_segment_entries

        imdb_id = normalize_imdb_id(context.get("show_imdb_id"))
        season, episode = parse_int(context.get("season")), parse_int(context.get("episode"))
        if not imdb_id or not season or not episode:
            return []
        payload = self.payload(imdb_id, season, episode)
        for row in (row for rows in payload.values() for row in rows):
            if row["end_ms"] is None and total_time > 0:
                row["end_ms"] = total_time * 1000.0  # to the end of the file
        return _introdb_segment_entries(payload, total_time)


def fetch():
    """Today's ``Export``, or None when it did not come."""
    try:
        with closing(urlopen(Request(URL, headers={"User-Agent": ADDON_ID}), timeout=TIMEOUT)) as response:
            packed = response.read(MAX_BYTES)
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as unpacked:
            text = unpacked.read(MAX_BYTES + 1)
        if len(text) > MAX_BYTES:
            raise ValueError("too large")
        return Export(text)
    except Exception as error:
        log("IntroDB.app's open data did not come: %r" % error)
        return None
