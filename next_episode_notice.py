# -*- coding: utf-8 -*-
"""The Up Next popups that have something else to say than "here is the next episode": the end of a show, episodes that
are missing, movies to choose from. What they have in common: nothing starts by itself, whatever is set.

``of(item)`` gives the module that words the popup for an item, or None for a plain next episode or movie. Each has
``lines`` (the words of the toast, or of a skin's own popup), ``design_for``, ``word`` and ``told`` (a drawn design).
"""

from __future__ import annotations

import next_episode_missing as missing
import next_episode_show_end as show_end
import next_movie_ideas as ideas


def of(item):
    if show_end.is_show_end(item):
        return show_end
    if missing.is_missing(item):
        return missing
    if ideas.is_ideas(item):
        return ideas
    return None


def nothing_follows(item) -> bool:
    """Nothing comes after what is playing: the item is an offer of something else, not what comes next."""
    return of(item) in (show_end, ideas)


def about_the_next(item) -> bool:
    """Whether the popup is about an episode to come, which the extras (season, bedtime) can tell about."""
    return show_end.has_offer(item) if show_end.is_show_end(item) else not ideas.is_ideas(item)
