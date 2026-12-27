# -*- coding: utf-8 -*-
"""The sidecar files of an episode: read their times quickly, change single times, look at a picture.

Reading is for thousands of files in a row: one folder listing serves a whole season, and nothing is logged
per file. Only files named after the episode count; a ``chapters.xml`` that belongs to a whole folder does not.

Changing (``retime``) touches nothing but the times themselves: chapter ids, languages, comments, the order and
the format of the numbers stay as they are. An episode with both an .edl and a chapters file gets both changed.

Pictures come from the ``.bif`` file of the seek thumbnails beside the video, when there is one.
"""
from __future__ import annotations

import os
import re
import struct

import xbmcvfs

from edl_format import EDL_DEFAULT_ACTION, parse_edl_line
from segment_editor_parser import CHAPTER_XML_SIDECAR_SUFFIXES
from service_sidecar_paths import playback_path_supports_sidecar_chapters_xml, vfs_join
from time_format import hms_to_seconds

CHAPTERS_FOLDER = ".chapters"
SAME = 1.0  # seconds: the same moment, written in two files
SAME_END = 30.0  # a segment that begins at the same moment is the same one, even when the other file ends it sooner
ROUNDING = 0.01  # the check keeps two decimals: no more than that is no change
TOUCHES = 1.5  # a neighbour that begins or ends this near to the old time moves along
KEEPS = 5.0  # what must be left of a segment that makes room

_ATOM = re.compile(r"<ChapterAtom\b[^>]*>.*?</ChapterAtom\s*>", re.S | re.I)
_START = re.compile(r"(<ChapterTimeStart\b[^>]*>\s*)([0-9:.]+)(\s*</ChapterTimeStart\s*>)", re.I)
_END = re.compile(r"(<ChapterTimeEnd\b[^>]*>\s*)([0-9:.]+)(\s*</ChapterTimeEnd\s*>)", re.I)
_NAME = re.compile(r"<ChapterString\b[^>]*>(.*?)</ChapterString\s*>", re.S | re.I)
_ENTITIES = (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&amp;", "&"))


class NotChanged(Exception):
    """The files are not as expected (or cannot be written): nothing was changed. The text is for the log."""


# ----------------------------------------------------------------------
# Finding and reading
# ----------------------------------------------------------------------
def supported(video_path) -> bool:
    return playback_path_supports_sidecar_chapters_xml(video_path) and not str(video_path).lower().startswith("stack://")


class Folder:
    """What lies beside the videos: every folder is listed once."""

    def __init__(self):
        self._listed = {}

    def _names(self, folder, hidden=False):
        if folder not in self._listed:
            names = {}
            try:
                # a listing can leave out hidden folders (.chapters on CoreELEC): only ``exists`` tells
                if not hidden or xbmcvfs.exists(folder.rstrip("/\\") + "/"):
                    names = {str(name).lower(): name for name in xbmcvfs.listdir(folder)[1] or [] if name}
            except Exception:
                pass
            self._listed[folder] = names
        return self._listed[folder]

    def _find(self, folder, name, hidden=False):
        found = self._names(folder, hidden).get(name.lower())
        return vfs_join(folder, found) if found else None

    def holds(self, video_path) -> bool:
        """Kodi's library can still have videos that are gone, while their sidecars stayed."""
        folder, name = os.path.split(video_path)
        return name.lower() in self._names(folder)

    def sidecars(self, video_path) -> list:
        """[(path, "xml" or "edl")], in the order the playback prefers them."""
        folder, name = os.path.split(video_path)
        stem = os.path.splitext(name)[0]
        out = []
        for kind, endings in (("xml", CHAPTER_XML_SIDECAR_SUFFIXES), ("edl", (".edl",))):
            for place, hidden in ((folder, False), (vfs_join(folder, CHAPTERS_FOLDER), True)):
                for ending in endings:
                    path = self._find(place, stem + ending, hidden)
                    if path and (path, kind) not in out:
                        out.append((path, kind))
        return out

    def thumbnails(self, video_path):
        """The .bif file with the most detail, or None."""
        folder, name = os.path.split(video_path)
        stem = os.path.splitext(name)[0].lower()
        found = []
        for low, real in self._names(folder).items():
            match = re.match(re.escape(stem) + r"(?:-(\d+))?\.bif$", low)
            if match:
                found.append((int(match.group(1) or 0), real))
        return vfs_join(folder, max(found)[1]) if found else None


def _read(path) -> str:
    """The text exactly as it is (byte order mark and line ends too); not UTF-8 raises."""
    handle = xbmcvfs.File(path)
    try:
        return bytes(handle.readBytes()).decode("utf-8")
    finally:
        handle.close()


def _plain(text) -> str:
    text = text.strip()
    for coded, sign in _ENTITIES:
        text = text.replace(coded, sign)
    return text


class _Row:
    """One segment of a file, and where its two times stand in the text."""

    def __init__(self, start, end, kind, start_at, end_at, whole):
        self.start, self.end, self.kind = start, end, kind
        self.start_at, self.end_at, self.whole = start_at, end_at, whole


def _rows_of_xml(text, type_of) -> list:
    rows = []
    for atom in _ATOM.finditer(text):
        body = atom.group(0)
        if len(re.findall(r"<ChapterAtom\b", body, re.I)) > 1:
            raise NotChanged("chapters inside chapters")
        start, end, name = _START.search(body), _END.search(body), _NAME.search(body)
        if not start or not end:
            continue
        try:
            first, last = float(hms_to_seconds(start.group(2))), float(hms_to_seconds(end.group(2)))
        except ValueError:
            continue
        if last <= first or first < 0:
            continue
        at = atom.start()
        rows.append(_Row(first, last, type_of(_plain(name.group(1)) if name else "segment"),
                         (at + start.start(2), at + start.end(2)), (at + end.start(2), at + end.end(2)), atom.span()))
    return rows


def _rows_of_edl(text, type_of) -> list:
    rows, at = [], 0
    for line in text.splitlines(True):
        parsed = parse_edl_line(line.lstrip("\ufeff"), default_action=EDL_DEFAULT_ACTION)
        if parsed is not None and parsed[1] > parsed[0]:
            words = [match.span() for match in re.finditer(r"[^\s\ufeff]+", line)]
            rows.append(_Row(parsed[0], parsed[1], type_of(parsed[2]), *[(at + a, at + b) for a, b in words[:2]], (at, at + len(line))))
        at += len(line)
    return rows


def _types():
    """(name -> type id, EDL number -> type id)"""
    from segment_types import canonical_type_id, get_edl_type_map

    numbers = get_edl_type_map()
    return canonical_type_id, lambda number: numbers.get(number) or "segment"


def _rows(text, kind) -> list:
    by_name, by_number = _types()
    return _rows_of_xml(text, by_name) if kind == "xml" else _rows_of_edl(text, by_number)


def read_segments(folder, video_path) -> list:
    """[(type id, start, end)] of the first sidecar that has any, as the playback reads them; [] without the video."""
    if not folder.holds(video_path):
        return []
    for path, kind in folder.sidecars(video_path):
        try:
            rows = _rows(_read(path), kind)
        except Exception:
            continue
        if rows:
            return [(row.kind, row.start, row.end) for row in rows]
    return []


# ----------------------------------------------------------------------
# Changing
# ----------------------------------------------------------------------
def _clock(seconds, like) -> str:
    """The time written the way ``like`` is: with colons and as many decimals, or as plain seconds."""
    decimals = len(like.partition(".")[2]) if "." in like else 0
    if ":" not in like:
        return "%.3f" % seconds
    decimals = min(max(decimals, 2), 9)
    total = round(seconds * 1000)  # nothing here is more exact than a thousandth
    if decimals == 2:
        total = round(seconds * 100) * 10
    hours, rest = divmod(total, 3600000)
    minutes, rest = divmod(rest, 60000)
    return "%02d:%02d:%02d.%s" % (hours, minutes, rest // 1000, ("%03d" % (rest % 1000)).ljust(9, "0")[:decimals])


def _jumps(others, row, start) -> bool:
    """The new place lies behind another segment, as when "credits" in the middle belong at the end."""
    return start >= row.end - TOUCHES and any(row.end - TOUCHES <= other.start < start - 1.0 for other in others)


def _between_others(others, row, start, end, move) -> None:
    """The segment stays between its neighbours: those that touch it move along."""
    for other in others:
        if abs(other.end - row.start) <= TOUCHES and abs(start - row.start) > ROUNDING:  # the one before it
            if start - other.start < 1.0:
                raise NotChanged("the segment before it would be gone")
            move(other.end_at, start)
        elif abs(other.start - row.end) <= TOUCHES and abs(end - row.end) > ROUNDING:  # the one after it
            if other.end - end < 1.0:
                raise NotChanged("the segment after it would be gone")
            move(other.start_at, end)
        elif other.start < row.end and other.end > row.start:
            continue  # one inside the other: it was so before
        elif other.start < end and other.end > start:
            raise NotChanged("another segment is in the way")


def _past_others(others, row, start, end, move) -> None:
    """The one that ran to the end of the file makes room. Where the segment was, nothing is marked any more."""
    for other in others:
        if other.end <= start + ROUNDING or other.start >= end - ROUNDING:
            continue
        if other.start < row.end - TOUCHES and other.end > row.start:
            continue  # one inside the other: it was so before
        if start - other.start < KEEPS or other.end > end + TOUCHES:
            raise NotChanged("another segment is in the way")
        move(other.end_at, start)


def changed_text(text, kind, type_id, old, new):
    """The file's text with the segment ``old`` (start, end) of this type at ``new``; ``new`` None takes it out.

    None when the file has no such segment. NotChanged when another segment is in the way."""
    rows = _rows(text, kind)
    hits = [row for row in rows if row.kind == type_id and abs(row.start - old[0]) <= SAME and abs(row.end - old[1]) <= SAME_END]
    if not hits:
        return None
    edits = set()  # a segment can be there twice: both change, and a neighbour of both only once
    if new is None:
        for row in hits:
            first, last = row.whole
            if kind == "xml":  # with the empty line it would leave
                blank = re.search(r"[ \t]*$", text[:first]).start()
                first, last = blank, last + re.match(r"[ \t]*(?:\r?\n)?", text[last:]).end()
            edits.add((first, last, ""))
    else:
        start, end = new
        if end - start < 1.0:
            raise NotChanged("nothing would be left of the segment")

        def move(span, seconds):
            edits.add((span[0], span[1], _clock(seconds, text[span[0]:span[1]])))

        for row in hits:
            for span, before, after in ((row.start_at, row.start, start), (row.end_at, row.end, end)):
                if abs(before - after) > ROUNDING:
                    move(span, after)
        others = [row for row in rows if row not in hits]
        place = _past_others if _jumps(others, hits[0], start) else _between_others
        place(others, hits[0], start, end, move)
    for first, last, words in sorted(edits, reverse=True):
        text = text[:first] + words + text[last:]
    return text


def _keep_old(path) -> bool:
    """The file as it is, beside it as .bck (the name the editor uses)."""
    backup = path + ".bck"
    try:
        if xbmcvfs.exists(backup):
            xbmcvfs.delete(backup)
        return bool(xbmcvfs.copy(path, backup)) and bool(xbmcvfs.exists(backup))
    except Exception:
        return False


def retime(video_path, type_id, old, new) -> int:
    """Change the segment in every sidecar of the video that has it; the old files are kept as .bck.

    Returns how many files were changed. NotChanged: none of them was, or not all could be written."""
    from segment_editor_parser import safe_file_write

    plans = []
    for path, kind in Folder().sidecars(video_path):
        try:
            text = _read(path)
        except Exception as error:
            raise NotChanged("%s cannot be read: %s" % (path, error))
        fresh = changed_text(text, kind, type_id, old, new)
        if fresh is not None and fresh != text:
            plans.append((path, text, fresh))
    if not plans:
        raise NotChanged("no sidecar has this segment any more")
    done = []
    for path, text, fresh in plans:
        if not _keep_old(path) or not safe_file_write(path, fresh)[0]:
            for written, before in done:  # all of them or none: two files that disagree are worse
                safe_file_write(written, before)
            raise NotChanged("%s cannot be written" % path)
        done.append((path, text))
    try:
        from service_sidecar_probe_cache import request_sidecar_probe_invalidation

        request_sidecar_probe_invalidation(video_path)
    except Exception:
        pass
    return len(done)


# ----------------------------------------------------------------------
# Pictures
# ----------------------------------------------------------------------
class Thumbnails:
    """The pictures of a .bif file. The index gives each picture the start of its 10 seconds, but it was taken in
    their middle: ``times`` has the real ones (measured on 17 episodes: 4 to 6 seconds after the index)."""

    MAGIC = b"\x89BIF\r\n\x1a\n"

    def __init__(self, path):
        self._file = xbmcvfs.File(path)
        try:
            head = bytes(self._file.readBytes(64))
            if head[:8] != self.MAGIC:
                raise ValueError("not a .bif file")
            count, unit = struct.unpack("<II", head[12:20])
            if not 0 < count < 100000:
                raise ValueError("%d pictures" % count)
            unit = (unit or 1000) / 1000.0
            table = bytes(self._file.readBytes(8 * (count + 1)))
            rows = [struct.unpack_from("<II", table, 8 * i) for i in range(count + 1)]
            starts = [row[0] * unit for row in rows[:-1]]
            self.times = [start + (starts[1] - starts[0]) / 2.0 if count > 1 else start for start in starts]
            self._places = [row[1] for row in rows]
        except Exception:
            self.close()
            raise

    def number_at(self, seconds, after=False) -> int:
        """The last picture up to that time, or the first one from it on."""
        if after:
            return next((i for i, time in enumerate(self.times) if time >= seconds), len(self.times) - 1)
        return max((i for i, time in enumerate(self.times) if time <= seconds), default=0)

    def picture(self, number) -> bytes:
        first, last = self._places[number], self._places[number + 1]
        if not 0 < last - first < 5000000:
            return b""
        self._file.seek(first, 0)
        return bytes(self._file.readBytes(last - first))

    def close(self):
        try:
            self._file.close()
        except Exception:
            pass
