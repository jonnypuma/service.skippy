# -*- coding: utf-8 -*-
"""Frames of a video for the designs that show them (Where you'll land, Filmstrip).

Two kinds of thumbnail file beside a video are read, as service.trickplay writes and reads them:

* ``<video>-320.bif`` (Roku/Emby): every frame a whole JPEG, found by an index at the start. No library needed.
* ``<video>.trickplay/<width> - <columns>x<rows>[ - <ms>]/<n>.jpg`` (Jellyfin): sprite sheets, cut with Pillow
  when Kodi has it (CoreELEC does).

A frame is written once to ``special://temp/skippy_thumbs/`` and that path is given back. Nothing here raises: a
video without thumbnails gives no frames and the design shows its plain form.
"""

from __future__ import annotations

import hashlib
import re
import struct
import threading
from io import BytesIO

BIF_MAGIC = b"\x89BIF\r\n\x1a\n"
SHEET_INTERVAL_MS = 10000  # a sheet folder that names no interval (Jellyfin's default)
WIDTHS = (320, 400, 480, 640, 220, 160)  # the .bif widths looked for, the usual one first
FOLDER = "special://temp/skippy_thumbs/"
_FOLDER_RE = re.compile(r"^\s*(\d+)\s*-\s*(\d+)x(\d+)(?:\s*-\s*(\d+))?\s*$")


def _vfs():
    import xbmcvfs

    return xbmcvfs


def _read(path, offset=0, size=None) -> bytes:
    handle = _vfs().File(path)
    try:
        if offset:
            handle.seek(offset, 0)
        data = handle.readBytes() if size is None else handle.readBytes(size)
        return bytes(data)
    finally:
        handle.close()


def _stem(video) -> str:
    cut = video.rfind(".")
    slash = max(video.rfind("/"), video.rfind("\\"))
    return video[:cut] if cut > slash else video


# --- .bif ----------------------------------------------------------------------------------------
def bif_index(header_and_index) -> tuple:
    """``[(milliseconds, offset, size)]`` of a .bif from its first bytes (header and index)."""
    data = header_and_index
    if len(data) < 64 or data[:8] != BIF_MAGIC:
        return ()
    _version, count, mult = struct.unpack_from("<III", data, 8)
    mult = mult or 1000
    if not 0 < count < 200000 or len(data) < 64 + (count + 1) * 8:
        return ()
    entries = [struct.unpack_from("<II", data, 64 + i * 8) for i in range(count + 1)]
    return tuple((entries[i][0] * mult, entries[i][1], entries[i + 1][1] - entries[i][1]) for i in range(count)
                 if entries[i + 1][1] > entries[i][1])


def bif_size(header) -> int:
    """How many bytes hold the header and the whole index (0 when it is no .bif)."""
    if len(header) < 16 or header[:8] != BIF_MAGIC:
        return 0
    count = struct.unpack_from("<I", header, 12)[0]
    return 64 + (count + 1) * 8 if 0 < count < 200000 else 0


def nearest(entries, ms):
    """The entry shown at ``ms``: the last that starts at or before it, else the first."""
    best = entries[0]
    for entry in entries:
        if entry[0] > ms:
            break
        best = entry
    return best


def find_bif(video) -> str:
    stem = _stem(video)
    for path in ["%s-%d.bif" % (stem, w) for w in WIDTHS] + [stem + ".bif"]:
        if _vfs().exists(path):
            return path
    return ""


def _bif_frames(path, times) -> list:
    size = bif_size(_read(path, 0, 64))
    if not size:
        return []
    entries = bif_index(_read(path, 0, size))
    if not entries:
        return []
    out = []
    for seconds in times:
        _ms, offset, length = nearest(entries, int(seconds * 1000))
        out.append(("b%d" % offset, lambda o=offset, n=length: _read(path, o, n)))
    return out


# --- .trickplay sheets ---------------------------------------------------------------------------
def parse_folder(name):
    """``(width, columns, rows, interval ms)`` of a sheet folder's name, or None."""
    found = _FOLDER_RE.match(name or "")
    if not found:
        return None
    width, cols, rows = int(found.group(1)), int(found.group(2)), int(found.group(3))
    interval = int(found.group(4) or SHEET_INTERVAL_MS)
    return (width, cols, rows, interval) if width and cols and rows and interval else None


def cell_of(seconds, cols, rows, interval_ms) -> tuple:
    """``(sheet number, column, row)`` of the frame at ``seconds``."""
    index = max(0, int(seconds * 1000) // interval_ms)
    per = cols * rows
    return index // per, index % cols, (index % per) // cols


def _sheet_frames(video, times) -> list:
    root = _stem(video) + ".trickplay"
    sep = "/" if "/" in video else "\\"
    folders, _files = _vfs().listdir(root + sep)
    usable = [(parse_folder(name), name) for name in folders]
    usable = [(info, name) for info, name in usable if info]
    if not usable:
        return []
    # the folder nearest to the width the designs draw (about 360 on a 1080 screen)
    info, name = min(usable, key=lambda item: abs(item[0][0] - 360))
    try:
        from PIL import Image
    except ImportError:
        return []
    _width, cols, rows, interval = info
    cache = {}

    def cut(sheet, col, row):
        image = cache.get(sheet)
        if image is None:
            image = cache[sheet] = Image.open(BytesIO(_read("%s%s%s%s%d.jpg" % (root, sep, name, sep, sheet))))
            image.load()
        w, h = image.width // cols, image.height // rows
        out = BytesIO()
        image.crop((col * w, row * h, (col + 1) * w, (row + 1) * h)).convert("RGB").save(out, "JPEG", quality=88)
        return out.getvalue()

    result = []
    for seconds in times:
        sheet, col, row = cell_of(seconds, cols, rows, interval)
        result.append(("s%d_%d_%d" % (sheet, col, row), lambda s=sheet, c=col, r=row: cut(s, c, r)))
    return result


# --- the one call --------------------------------------------------------------------------------
def frames(video, times) -> list:
    """A picture file for each time (seconds) of ``video``, in order; ``[]`` when it has no thumbnails (or one
    of them could not be read)."""
    if not video or not times or video.lower().startswith(("plugin://", "http://", "https://")):
        return []
    try:
        vfs = _vfs()
        found = []
        bif = find_bif(video)
        if bif:
            found = _bif_frames(bif, times)
        if not found:
            found = _sheet_frames(video, times)
        if not found:
            return []
        vfs.mkdirs(FOLDER)
        tag = hashlib.md5(video.encode("utf-8", "replace")).hexdigest()[:12]
        out = []
        for key, load in found:
            path = "%s%s_%s.jpg" % (FOLDER, tag, key)
            if not vfs.exists(path):
                data = load()
                if not data:
                    return []
                # written under another name first: a dialog never meets half a picture
                part = "%s.%d.part" % (path, threading.get_ident())
                handle = vfs.File(part, "w")
                try:
                    handle.write(bytearray(data))
                finally:
                    handle.close()
                if not vfs.rename(part, path):
                    vfs.delete(part)
                    if not vfs.exists(path):
                        return []
            out.append(vfs.translatePath(path))
        return out
    except Exception as exc:
        try:
            import xbmc

            xbmc.log("[service.skippy] thumbnails: %s" % exc, xbmc.LOGINFO)
        except Exception:
            pass
        return []


def strip_times(start, end, count) -> list:
    """``count`` times from ``start`` towards ``end``, the last one at ``end`` (where Skip lands)."""
    if count <= 1:
        return [end]
    step = (end - start) / float(count - 1)
    return [start + step * i for i in range(count)]
