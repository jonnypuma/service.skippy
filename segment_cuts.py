# -*- coding: utf-8 -*-
"""Finds the cut near a time in a video: a black picture, a dip in the sound, or best both.

ffmpeg reads a few seconds round the time and prints two things: how bright each picture is and how much it
differs from the one before (``signalstats``), and the sound as plain samples. The rest is arithmetic on
those numbers, so everything but ``search`` works, and is tested, without ffmpeg and without Kodi.

Measured on a CoreELEC box (Amlogic S922X), a file on the network, 12 seconds of it:
every picture of a 1080p film takes a few seconds, of a 4K film half a minute. So for 4K only the key
frames are read first (about 2 seconds with the sound), and then every picture of the one or two short
stretches where the sound dips.

Real films are hardly ever silent: at the break before an opening the sound of an episode went from -20 dB
to -49 dB, not to nothing. So "quiet" is a dip below the sound around it, not a fixed level. Sentences have
such dips between them too: quiet counts as a cut only where the picture is black or changes at that moment.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from array import array
from collections import namedtuple

import cut_feed

TOOLS_ADDON = "tools.ffmpeg-tools"  # "FFmpeg Tools", in the add-on repository of CoreELEC and LibreELEC
ROOM = 6.0  # seconds read on both sides of the time
REACH = {"both": 5.0, "black": 5.0, "quiet": 3.0}  # how far a cut may be from the time to be offered
HANDICAP = {"both": 0.0, "black": 0.5, "quiet": 1.5}  # how much nearer a weaker one must be to win
CLOSE_ENOUGH = 0.2  # a time this near to the cut is already on it
RATE = 8000  # samples per second of the sound that is looked at
BUCKET = 0.05  # seconds per loudness value
FIRST_LIMIT, SECOND_LIMIT = 14.0, 7.0  # seconds the first reading, and each later one, may take
PICTURE_EVERY = 12  # when every picture is read: one in so many is kept to show

Frame = namedtuple("Frame", "time average high top change")
Spot = namedtuple("Spot", "kind first last time")  # kind: "both", "black" or "quiet"
Header = namedtuple("Header", "dark pq colourless")  # the level of black; HDR10 levels; Dolby Vision without a base picture
Cut = namedtuple("Cut", "time kind before after")  # before / after: a picture file or "" (a black picture has none)


# ----------------------------------------------------------------------
# Arithmetic
# ----------------------------------------------------------------------

def parse_header(text) -> Header:
    line = next((ln for ln in text.splitlines() if "Video:" in ln), "")
    found = re.search(r"compatibility id: (\d+)", text)
    profile = re.search(r"DOVI configuration record:.*?profile: (\d+)", text)
    colourless = bool(profile and profile.group(1) == "5") or bool(found and found.group(1) == "0")
    return Header(0 if re.search(r"\(pc\b|\(pc,", line) else 16, "smpte2084" in line or colourless, colourless)


def parse_frames(text, start) -> list:
    """The numbers ``signalstats,metadata=print`` writes, as Frames in the time of the film."""
    frames, now, values = [], None, {}

    def keep():
        if now is not None and "YAVG" in values:
            frames.append(Frame(start + now, values["YAVG"], values.get("YHIGH", 0.0), values.get("YMAX", 0.0), values.get("YDIF", 0.0)))

    for line in text.splitlines():
        head = re.search(r"\bpts_time:(-?[\d.]+)", line)
        if head:
            keep()
            now, values = float(head.group(1)), {}
            continue
        value = re.search(r"lavfi\.signalstats\.(YAVG|YHIGH|YMAX|YDIF)=([\d.]+)", line)
        if value:
            values[value.group(1)] = float(value.group(2))
    keep()
    return frames


def loudness(samples) -> list:
    """16-bit samples -> one level in dB per BUCKET seconds (0 = as loud as it can be, -99 = nothing)."""
    import math

    data = array("h")
    data.frombytes(samples[:len(samples) - len(samples) % 2])
    if sys.byteorder == "big":
        data.byteswap()
    size, levels = int(RATE * BUCKET), []
    for at in range(0, len(data) - size + 1, size):
        power = sum(v * v for v in data[at:at + size]) / float(size)
        levels.append(max(-99.0, 10.0 * math.log10(power / 1073741824.0)) if power > 0 else -99.0)
    return levels


def _median(values) -> float:
    ordered = sorted(values)
    return ordered[len(ordered) // 2] if ordered else 0.0


def quiet_stretches(levels, start) -> list:
    """(first, last) of every dip: 20 dB under the usual level here, for at least three values in a row."""
    usual = _median(levels)
    if not levels or usual < -62.0:
        return []  # hardly any sound at all: silence means nothing here
    limit = max(-62.0, min(-36.0, usual - 20.0))
    out, first = [], None
    for i, level in enumerate(list(levels) + [0.0]):
        if level <= limit:
            first = i if first is None else first
        elif first is not None:
            if i - first >= 3:
                out.append((start + first * BUCKET, start + i * BUCKET))
            first = None
    return out


def black_stretches(frames, dark, every_picture=True) -> list:
    """(first, last) of every run of black pictures. With key frames only, the last one is where it is
    known to be black, not where it ends."""
    step = _median([b.time - a.time for a, b in zip(frames, frames[1:])]) if every_picture else 0.0
    out, run = [], []
    for frame in list(frames) + [None]:
        if frame is not None and frame.average - dark <= 3.5 and frame.high - dark <= 8 and frame.top - dark <= 60:
            run.append(frame.time)
        elif run:
            out.append((run[0], run[-1] + step))
            run = []
    return out


def picture_changes(frames) -> list:
    """(time, how much) where the picture is suddenly another one."""
    usual = _median([f.change for f in frames])
    return [(f.time, f.change) for f in frames[1:] if f.change >= max(5.0, 5.0 * usual)]


def _place(first, last, edge) -> float:
    """Where in a black stretch the segment starts or ends: in the middle of a short one; in a long one half a
    second inside, so that little black is played before a skip and after it."""
    if last - first <= 1.0 or edge not in ("start", "end"):
        return (first + last) / 2.0
    return first + 0.5 if edge == "start" else last - 0.5


def find_spots(black, quiet, changes, edge) -> list:
    out = []
    for first, last in black:
        overlap = [(max(first, a), min(last, b)) for a, b in quiet if a - 0.3 <= last and b + 0.3 >= first]
        if overlap:
            a, b = max(overlap, key=lambda pair: pair[1] - pair[0])
            if b - a < 0.04:
                a, b = first, last
            out.append(Spot("both", first, last, _place(a, b, edge)))
        else:
            out.append(Spot("black", first, last, _place(first, last, edge)))
    for a, b in quiet:
        if b - a < 0.25 or any(a - 0.3 <= last and b + 0.3 >= first for first, last in black):
            continue  # a pause between two words is shorter
        inside = [(much, at) for at, much in changes if a - 0.15 <= at <= b + 0.15]
        if inside:
            _much, at = max(inside)
            out.append(Spot("quiet", at, at, at))
    return out


def choose(spots, wanted, low=0.0, high=None):
    """The spot worth offering for the time ``wanted``, or None: nothing near enough, or it is on a cut already.
    ``low`` / ``high``: a start has to stay before its end, and an end after its start."""
    if any(s.first <= wanted <= s.last or abs(s.time - wanted) < CLOSE_ENOUGH for s in spots):
        return None
    near = [s for s in spots if abs(s.time - wanted) <= REACH[s.kind] and s.time >= low and (high is None or s.time <= high)]
    return min(near, key=lambda s: abs(s.time - wanted) + HANDICAP[s.kind]) if near else None


def close_stretches(quiet, wanted, reach=5.0) -> list:
    """The two dips nearest to the time, as short stretches to read picture by picture (4K only)."""
    near = sorted((max(0.0, a - wanted, wanted - b), a, b) for a, b in quiet)
    near = [item for item in near if item[0] <= reach]
    if len(near) > 3:
        return []  # one dip after another: the pauses of a quiet scene, not a cut
    out = []
    for _distance, a, b in near[:2]:
        if b - a > 1.6:  # a long dip: its two ends are where the picture goes
            a, b = (b - 1.6, b) if abs(b - wanted) < abs(a - wanted) else (a, a + 1.6)
        out.append((max(0.0, a - 0.4), b + 0.4))
    return out


# ----------------------------------------------------------------------
# ffmpeg
# ----------------------------------------------------------------------

def find_ffmpeg() -> str:
    """The program, or "" when this device has none: the add-on of CoreELEC and LibreELEC, else one on the path."""
    try:
        import xbmcaddon

        base = xbmcaddon.Addon(TOOLS_ADDON).getAddonInfo("path")
        for name in ("bin/ffmpeg", "bin/ffmpeg.exe"):
            candidate = os.path.join(base, *name.split("/"))
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    except Exception:
        pass  # not installed
    return shutil.which("ffmpeg") or ""


def command(ffmpeg, address, start, length, key_frames, folder="", prefix="p", sound=True, keep_every=PICTURE_EVERY) -> list:
    """One reading of the file: the sound to stdout, the numbers of the pictures to stderr, some pictures to files."""
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-loglevel", "info"]
    if key_frames:
        cmd += ["-skip_frame", "nokey"]
    cmd += ["-ss", "%.3f" % start, "-t", "%.3f" % length, "-i", address]
    if sound:
        cmd += ["-map", "0:a:0", "-ac", "1", "-af", "aresample=%d:async=1:first_pts=0" % RATE, "-f", "s16le", "-"]
    cmd += ["-map", "0:v:0", "-vf", "scale=160:-2,format=yuv420p,signalstats,metadata=print", "-fps_mode", "passthrough", "-f", "null", "-"]
    if folder:
        pick = "" if key_frames else "select=not(mod(n\\,%d))," % keep_every
        cmd += ["-map", "0:v:0", "-vf", pick + "scale=526:-2", "-fps_mode", "passthrough", "-q:v", "4", "-start_number", "0",
                "-f", "image2", os.path.join(folder, prefix + "%d.jpg")]
    return cmd


def _run(cmd, limit, cancelled):
    """(stdout, stderr as text). Stopped at the limit or when nobody waits for it any more: what it had is used."""
    nice = shutil.which("nice")
    options = {}
    if os.name == "nt":
        options["creationflags"] = 0x08000000 | 0x00004000  # no window, below normal priority
    process = subprocess.Popen(([nice, "-n", "19"] if nice and os.name != "nt" else []) + cmd,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options)
    until, killed = time.time() + limit, False
    while True:
        try:
            out, err = process.communicate(timeout=0.15)
            return out or b"", (err or b"").decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            if not killed and (cancelled() or time.time() > until):
                process.kill()
                killed = True


def _tone(ffmpeg, header, source, target) -> str:
    """HDR pictures are dull (HDR10) or green and purple (Dolby Vision profile 5) as they are: brought near to
    what the screen shows; the second kind without colour."""
    if not source or not header.pq:
        return source
    curve = "curves=all='0/0 0.25/0.1 0.5/0.6 0.65/0.88 0.75/1 1/1'"
    look = "format=gray," + curve if header.colourless else curve + ",eq=saturation=1.5"
    _run([ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", source, "-vf", look, "-q:v", "4", target], 3.0, lambda: False)
    return target if os.path.isfile(target) else source


def _pictures(folder, prefix, frames, key_frames, keep_every) -> list:
    """[(time, file)] of the pictures that were kept."""
    out = []
    for i, frame in enumerate(frames if key_frames else frames[::keep_every]):
        path = os.path.join(folder, "%s%d.jpg" % (prefix, i)) if folder else ""
        if path and os.path.isfile(path):
            out.append((frame.time, path, frame))
    return out


def _shown(spot, pictures, dark):
    """(the last picture before the cut, the first one after it or "" for black)."""
    before = [p for p in pictures if p[0] < spot.first - 0.02 and p[2].average - dark > 3.5]
    after = [p for p in pictures if p[0] >= spot.last - 0.001] if spot.kind == "quiet" else []
    return (max(before)[1] if before else ""), (min(after)[1] if after else "")


def search(path, wanted, edge="start", duration=0.0, low=0.0, high=None, heavy=False, folder="", cancelled=lambda: False,
           ffmpeg=None, opener=None, log=lambda text: None):
    """The Cut to offer for the time ``wanted``, or None. ``heavy``: a 4K film (see the top of this file).
    ``folder``: where pictures of the cut may be written; empty = none."""
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg or not cut_feed.is_readable(path):
        return None
    began = time.time()
    start = max(0.0, wanted - ROOM)
    length = min(wanted + ROOM, duration if duration > 0 else wanted + ROOM) - start
    if length < 0.5:
        return None
    if folder:
        os.makedirs(folder, exist_ok=True)
    stamp = "%d_" % int(began * 1000)  # Kodi remembers pictures by name: never the same name twice
    with cut_feed.Feed(path, opener) as feed:
        samples, text = _run(command(ffmpeg, feed.address, start, length, heavy, folder, stamp + "a"), FIRST_LIMIT, cancelled)
        if "matches no streams" in text and not cancelled():  # a film without sound
            samples, text = _run(command(ffmpeg, feed.address, start, length, heavy, folder, stamp + "a", sound=False), FIRST_LIMIT, cancelled)
        if cancelled():
            return None
        header, frames = parse_header(text), parse_frames(text, start)
        quiet = quiet_stretches(loudness(samples), start)
        black = black_stretches(frames, header.dark, every_picture=not heavy)
        pictures = _pictures(folder, stamp + "a", frames, heavy, PICTURE_EVERY)
        changes = [] if heavy else picture_changes(frames)
        if heavy and not any(abs((a + b) / 2.0 - wanted) <= REACH["black"] for a, b in black):
            for n, (a, b) in enumerate(close_stretches(quiet, wanted)):
                if cancelled():
                    return None
                if time.time() - began > SECOND_LIMIT:
                    break
                name = "%sb%d_" % (stamp, n)
                _none, more = _run(command(ffmpeg, feed.address, a, b - a, False, folder, name, sound=False, keep_every=6), SECOND_LIMIT, cancelled)
                exact = parse_frames(more, a)
                black += black_stretches(exact, header.dark)
                changes += picture_changes(exact)
                pictures += _pictures(folder, name, exact, False, 6)
                if choose(find_spots(black, quiet, changes, edge), wanted, low, high) is not None:
                    break
        spots = find_spots(black, quiet, changes, edge)
        spot = choose(spots, wanted, low, high)
    log("cut search at %.2f: %d pictures, %d quiet, %d black, %s, %.1f s" % (
        wanted, len(frames), len(quiet), len(black), "%s at %.2f" % (spot.kind, spot.time) if spot else "nothing to offer", time.time() - began))
    if not frames and text.strip():
        log("cut search, ffmpeg said: " + text.strip().splitlines()[-1][:200])
    if spot is None or cancelled():
        return None
    before, after = _shown(spot, pictures, header.dark)
    return Cut(round(spot.time, 3), spot.kind,
               _tone(ffmpeg, header, before, os.path.join(folder, stamp + "x.jpg")),
               _tone(ffmpeg, header, after, os.path.join(folder, stamp + "y.jpg")))


def clear_pictures(folder, keep=()) -> None:
    """Removes the pictures this module wrote (their names start with a time in milliseconds)."""
    try:
        for name in os.listdir(folder):
            path = os.path.join(folder, name)
            if re.match(r"^\d{13}_\w+\.jpg$", name) and path not in keep:
                os.remove(path)
    except OSError:
        pass
