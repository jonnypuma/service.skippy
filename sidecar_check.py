# -*- coding: utf-8 -*-
"""Sidecar check: which episodes have times that are out of line with the rest of their season.

The credits of a season's episodes nearly always start the same number of seconds before the end, and its
intros are equally long. Where an intro starts is not compared: the scene before it has another length each time. Measured on 913 episodes with a sidecar in a real library (2026-12): the spread
inside a season is 1 or 2 seconds, while 2 to 3 in 100 episodes are far off. Of 1,900 more, 44 were out of line.

What is called sure was looked at in the picture, about 150 of the 700 in a library of 67,000 episodes. In all but
three the story was still running at the sidecar's time, and the season's usual time was within some 15 seconds of
the credits, rarely 25 too early. So the season tells which episodes are wrong, but its time is never written: that
is an estimate. Only a time that an online source has for the very episode is (see ``pair_for``). The three: two episodes with
much longer credits than usual, which no arithmetic can tell (so the online sources are asked, and the picture is looked at before a sure one is changed, see the job), and a file
that Kodi thinks is 23 hours long.

A smaller difference can be no fault. Two of the five that were 100 to 240 seconds early were right: a season
opener with a preview in the middle of its credits, and a file with three black minutes at the end. Those are
listed to be looked at, and are only sure when an online source names the season's time too.

Arithmetic only: no Kodi, no files, no network (see ``sidecar_check_job`` and ``sidecar_files``).
"""
from __future__ import annotations

from collections import defaultdict, namedtuple
from statistics import median

CREDITS, INTRO = "credits", "intro"

EARLY = "early"  # the credits start too early: skipping them cuts the story
LATE = "late"  # the credits start too late: a part of them is shown
LONG = "long"  # the intro is longer than usual: skipping it may cut the story
SHORT = "short"  # the intro ends sooner than usual: a part of it is shown
PAST = "past"  # times after the end of the file: made for another version of it
FAULTS = (EARLY, LATE, LONG, SHORT, PAST)

MIN_PEERS = 4  # other episodes it takes to know what is usual
SURE_PEERS = 5
STEADY = 5.0  # a season that spreads no more than this (seconds, median) is a good measure
SURE_SECONDS = 240.0
SAME_CREDITS, SAME_INTRO = 5.0, 3.0  # as good as equal
COMPANY = 2  # so many other episodes with the same odd value: that is how the season is made
PAST_END = 30.0
SAME_LENGTH = 10.0  # the last segment ends where the file does: both speak of the same version of the episode
AGREES = 15.0  # an online source within this many seconds says the same
LONGEST_INTRO = 180.0  # more is a mark without a proper end (it runs to the credits), however many of the season are so
TOO_LONG = 3.0  # times its season's usual length: Kodi is wrong about the file (double episodes are twice as long)

# segments: [(type id, start, end)]; duration: of the file, 0 when it is not known for certain
Episode = namedtuple("Episode", "id file show_id show season number title duration segments")


def _spread(values, middle) -> float:
    return median(abs(value - middle) for value in values)


def _of_type(episode, kind):
    """The credits that come last, the intro that comes first; None without one."""
    found = [(start, end) for name, start, end in episode.segments if name == kind and end > start]
    if not found:
        return None
    return max(found) if kind == CREDITS else min(found)


def _measure(episode, kind):
    """What the episodes of a season have in common: seconds from the credits' start to the end of the file,
    or the length of the intro; one that is far too long says nothing about the others."""
    found = _of_type(episode, kind)
    if found is None:
        return None
    if kind == INTRO:
        length = found[1] - found[0]
        return length if length <= LONGEST_INTRO else None
    if episode.duration <= 0 or found[0] >= episode.duration:
        return None
    return episode.duration - found[0]


def _peers(episode, kind, season, show):
    """The same measure of the other episodes: of its season, else (a short season) of the whole show."""
    for group in (season, show):
        values = [value for other in group if other is not episode for value in (_measure(other, kind),) if value is not None]
        if len(values) >= MIN_PEERS:
            return values
    return []


def _length_agrees(episode) -> bool:
    """Kodi's length can be that of an earlier version of the file. Then the usual time would be wrong as well."""
    return abs(max(end for _name, _start, end in episode.segments) - episode.duration) <= SAME_LENGTH


def _finding(episode, kind, fault, seconds, start, end, sure=False, usual=None):
    return {"id": episode.id, "file": episode.file, "show_id": episode.show_id, "show": episode.show, "season": episode.season,
            "episode": episode.number, "title": episode.title, "duration": episode.duration, "type": kind, "fault": fault,
            "seconds": round(seconds, 1), "start": start, "end": end, "sure": sure, "usual": usual,
            "length_agrees": _length_agrees(episode)}


def _judge_credits(episode, season, show):
    found = _of_type(episode, CREDITS)
    if found is None or episode.duration <= 0:
        return None
    start, end = found
    peers = _peers(episode, CREDITS, season, show)
    usual, spread = (median(peers), 0.0) if peers else (None, 0.0)
    if peers:
        spread = _spread(peers, usual)
        # a little later than the middle of the season: a second of credits is better than a lost second of story
        usual_start = round(max(0.0, episode.duration - usual + spread + 1.0), 2)
        usual_end = end if usual_start < end - 1.0 and end <= episode.duration + PAST_END else round(episode.duration, 2)
        suggested = [usual_start, usual_end] if usual_start < usual_end - 1.0 else None
    else:
        suggested = None
    if end > episode.duration + PAST_END:
        return _finding(episode, CREDITS, PAST, end - episode.duration, start, end, usual=suggested)
    if not peers:
        return None
    tail = episode.duration - start
    away = tail - usual
    if sum(abs(value - tail) <= SAME_CREDITS for value in peers) >= COMPANY:
        return None
    if away > max(60.0, 8 * spread):
        sure = away >= SURE_SECONDS and spread <= STEADY and len(peers) >= SURE_PEERS and suggested is not None and _length_agrees(episode)
        return _finding(episode, CREDITS, EARLY, away, start, end, sure, suggested)
    if away < -max(90.0, 8 * spread):
        return _finding(episode, CREDITS, LATE, -away, start, end, usual=suggested)
    return None


def _judge_intro(episode, season, show):
    found = _of_type(episode, INTRO)
    if found is None:
        return None
    start, end = found
    length = end - start
    peers = _peers(episode, INTRO, season, show)
    if length > LONGEST_INTRO:
        return _finding(episode, INTRO, LONG, length - (median(peers) if peers else 0.0), start, end)
    if not peers:
        return None
    usual = median(peers)
    spread = _spread(peers, usual)
    if sum(abs(value - length) <= SAME_INTRO for value in peers) >= COMPANY:
        return None
    if length - usual > max(30.0, 6 * spread):
        # where the real one lies inside the long one is not known: no time to suggest
        return _finding(episode, INTRO, LONG, length - usual, start, end)
    if usual - length > max(45.0, 6 * spread):
        return _finding(episode, INTRO, SHORT, usual - length, start, end, usual=[start, round(start + usual, 2)])
    return None


def _believed(episode, season, show):
    """The episode, without its length when that cannot be right."""
    for group in (season, show):
        lengths = [other.duration for other in group if other is not episode and other.duration > 0]
        if len(lengths) >= MIN_PEERS:
            return episode._replace(duration=0.0) if episode.duration > TOO_LONG * median(lengths) else episode
    return episode


def _by_season(episodes):
    seasons = defaultdict(list)
    for episode in episodes:
        seasons[episode.season].append(episode)
    return seasons


def judge_show(episodes) -> list:
    """The findings of one show: at most one for the credits and one for the intro of an episode."""
    seasons = _by_season(episodes)
    episodes = [_believed(episode, seasons[episode.season], episodes) for episode in episodes]
    seasons = _by_season(episodes)
    out = []
    for episode in episodes:
        season = seasons[episode.season]
        for judge in (_judge_credits, _judge_intro):
            finding = judge(episode, season, episodes)
            if finding is not None:
                out.append(finding)
    return out


def key_of(finding) -> str:
    return "%s|%s" % (finding["type"], finding["file"])


def with_opinion(finding, source, times):
    """``times``: the (start, end) windows an online source has for this type. None when it says the sidecar is right.

    A finding that was sure stays in the list then, no longer sure: of five that were looked at, one was right and
    four had the same wrong time online, minutes before the end of the story.
    """
    finding = dict(finding, online=dict(finding.get("online") or {}))
    finding["online"][source] = [list(pair) for pair in times]
    if finding["fault"] == PAST or not times:
        return finding
    edge = 0 if finding["type"] == CREDITS else 1  # what is in doubt: where credits start, where an intro ends
    mine = (finding["start"], finding["end"])[edge]
    if any(abs(pair[edge] - mine) <= AGREES for pair in times):
        return dict(finding, sure=False) if finding["sure"] else None
    if finding["fault"] == EARLY and finding["usual"]:
        later = [pair[0] - finding["usual"][0] for pair in times]
        if finding["length_agrees"] and any(abs(seconds) <= AGREES for seconds in later):
            finding["sure"] = True
        elif min(later) > AGREES or any(pair[0] < mine for pair in times):
            finding["sure"] = False  # the story may still be running at the season's time, or the credits be long
    return finding


def pair_for(finding, times):
    """The segment as it would be with the times of an online source; None when they do not fit the file."""
    end = finding["duration"] if finding["duration"] > 0 else finding["end"]
    fit = [(a, min(b, end)) for a, b in times if a < end - 1.0]
    if not fit:
        return None
    if finding["type"] == INTRO:
        return list(min(fit))
    start = max(fit)[0]
    return [start, finding["end"] if start < finding["end"] - 1.0 and finding["end"] <= end + PAST_END else end]


def can_be_fixed(finding, order) -> bool:
    """Sure to be wrong, and one of these online sources has a time for it, or was not asked yet."""
    if not finding["sure"] or not finding["usual"]:
        return False
    known = finding.get("online") or {}
    return any(name not in known or pair_for(finding, known[name]) for name in order)


def as_the_season(finding, pair) -> bool:
    """The online time is where the credits of the rest of the season are."""
    return bool(finding["usual"]) and abs(pair[0] - finding["usual"][0]) <= AGREES


def is_doubtful(finding, pair) -> bool:
    """The online time is the sidecar's own or before it, or well after the season's: to be looked at first."""
    return pair[0] <= finding["start"] + AGREES or pair[0] > finding["usual"][0] + AGREES


def in_order(findings) -> list:
    """Sure ones first, then by fault, the largest differences first."""
    return sorted(findings, key=lambda f: (not f["sure"], FAULTS.index(f["fault"]), -f["seconds"], f["show"].lower(), f["season"], f["episode"]))
