# -*- coding: utf-8 -*-
"""Skippy usage statistics: skips, time saved, and online segment traffic.

Counters live in ``addon_data/service.skippy/statistics.json`` and are updated from
both the playback loop and background prefetch/upload threads, so every mutation goes
through one lock and a write-through cache.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone

from settings_utils import log_service_detail, normalize_label
from skippy_profile_store import file_stamp, profile_path, read_json, write_json

STATS_FILENAME = "statistics.json"
SCHEMA = "skippy_statistics_v1"

_lock = threading.RLock()
_cache: dict | None = None
# Stamp of the file as we last read or wrote it. Another script (the statistics
# window's reset, a backup restore) can change the file behind the service's back.
_cache_stamp = None


def _log(msg: str) -> None:
    log_service_detail(msg, tag="stats")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _empty_stats() -> dict:
    return {
        "schema": SCHEMA,
        "since_utc": _utc_now(),
        "skips": {"total": 0, "seconds_saved": 0.0, "by_type": {}, "by_title": {}, "by_day": {}},
        "online": {"segments_downloaded": 0, "segments_uploaded": 0},
    }


def _as_int(value, default=0) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _as_float(value, default=0.0) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return default


def _stats_type_key(label) -> str:
    """Canonical type id when the label is a known alias, else the normalized text."""
    norm = normalize_label(label)
    if not norm:
        return ""
    try:
        from segment_types import canonical_type_id

        return canonical_type_id(label) or norm
    except Exception:
        return norm


def _fold_by_type(raw) -> dict:
    """Sum counts that are aliases of the same type (behind the scenes + behind_the_scenes)."""
    folded = {}
    if not isinstance(raw, dict):
        return folded
    for label, count in raw.items():
        key = _stats_type_key(label)
        if not key:
            continue
        folded[key] = folded.get(key, 0) + _as_int(count)
    return folded


def _normalized_titles(raw) -> dict:
    """``{key: {"name", "skips", "seconds_saved"}}`` with bad rows dropped."""
    titles = {}
    if not isinstance(raw, dict):
        return titles
    for key, row in raw.items():
        if not isinstance(key, str) or not key.strip() or not isinstance(row, dict):
            continue
        titles[key] = {
            "name": str(row.get("name") or "").strip(),
            "skips": _as_int(row.get("skips")),
            "seconds_saved": _as_float(row.get("seconds_saved")),
        }
        if isinstance(row.get("seasons"), dict) and row["seasons"]:
            titles[key]["seasons"] = {str(k): _as_float(v) for k, v in row["seasons"].items()}
    return titles


DAYS_KEPT = 400  # time saved per day, for the last week / month / year (statistics screen)


def _normalized_days(raw) -> dict:
    """``{"YYYY-MM-DD": seconds}``, the newest ``DAYS_KEPT`` days."""
    days = {}
    if isinstance(raw, dict):
        for day, value in raw.items():
            if isinstance(day, str) and len(day) == 10 and day[4] == "-" and day[7] == "-":
                days[day] = _as_float(value)
    return dict(sorted(days.items())[-DAYS_KEPT:])


def _today() -> str:
    import datetime

    return datetime.date.today().isoformat()


def _copy_titles(titles) -> dict:
    return {key: dict(row, **({"seasons": dict(row["seasons"])} if "seasons" in row else {}))
            for key, row in (titles or {}).items()}


def _normalized(data) -> dict:
    stats = _empty_stats()
    if not isinstance(data, dict):
        return stats
    if isinstance(data.get("since_utc"), str) and data["since_utc"].strip():
        stats["since_utc"] = data["since_utc"].strip()
    skips = data.get("skips")
    if isinstance(skips, dict):
        stats["skips"]["total"] = _as_int(skips.get("total"))
        stats["skips"]["seconds_saved"] = _as_float(skips.get("seconds_saved"))
        by_type = skips.get("by_type")
        if isinstance(by_type, dict):
            stats["skips"]["by_type"] = _fold_by_type(by_type)
        stats["skips"]["by_title"] = _normalized_titles(skips.get("by_title"))
        stats["skips"]["by_day"] = _normalized_days(skips.get("by_day"))
    online = data.get("online")
    if isinstance(online, dict):
        stats["online"]["segments_downloaded"] = _as_int(
            online.get("segments_downloaded")
        )
        stats["online"]["segments_uploaded"] = _as_int(online.get("segments_uploaded"))
    return stats


def _stats_path() -> str | None:
    return profile_path(STATS_FILENAME)


def load_statistics() -> dict:
    """Current counters (normalized); reads from disk once, then from cache."""
    global _cache, _cache_stamp
    with _lock:
        if _cache is not None and file_stamp(_stats_path()) != _cache_stamp:
            _cache = None
        if _cache is None:
            _cache_stamp = file_stamp(_stats_path())
            raw = read_json(_stats_path(), default=None)
            _cache = _normalized(raw)
            raw_skips = raw.get("skips") if isinstance(raw, dict) else None
            raw_by = (
                raw_skips.get("by_type")
                if isinstance(raw_skips, dict)
                else None
            )
            if isinstance(raw_by, dict) and raw_by != _cache["skips"]["by_type"]:
                _flush()
        return {
            "schema": _cache["schema"],
            "since_utc": _cache["since_utc"],
            "skips": {
                "total": _cache["skips"]["total"],
                "seconds_saved": _cache["skips"]["seconds_saved"],
                "by_type": dict(_cache["skips"]["by_type"]),
                "by_title": _copy_titles(_cache["skips"]["by_title"]),
                "by_day": dict(_cache["skips"].get("by_day") or {}),
            },
            "online": dict(_cache["online"]),
        }


def _flush() -> None:
    global _cache_stamp
    if _cache is None:
        return
    if not write_json(_stats_path(), _cache):
        _log("could not write statistics file")
        return
    _cache_stamp = file_stamp(_stats_path())


def record_skip(segment_label, seconds_saved=0.0, title=None, season=None) -> None:
    """Count one skip and the playback time it saved.

    ``title`` is ``(key, name)`` of the show or film (``playback_identity``); its skips and
    time saved are added up too, for the per-title list in the statistics window.
    """
    try:
        from segment_types import canonical_type_id

        label = canonical_type_id(segment_label) or "segment"
    except Exception:
        label = normalize_label(segment_label) or "segment"
    with _lock:
        load_statistics()
        _cache["skips"]["total"] += 1
        _cache["skips"]["seconds_saved"] = round(
            _cache["skips"]["seconds_saved"] + _as_float(seconds_saved), 3
        )
        by_type = _cache["skips"]["by_type"]
        by_type[label] = by_type.get(label, 0) + 1
        days = _cache["skips"].setdefault("by_day", {})
        today = _today()
        days[today] = round(_as_float(days.get(today)) + _as_float(seconds_saved), 3)
        if len(days) > DAYS_KEPT:
            _cache["skips"]["by_day"] = _normalized_days(days)
        if isinstance(title, (tuple, list)) and len(title) == 2 and title[0]:
            key, name = str(title[0]), str(title[1] or "").strip()
            row = _cache["skips"]["by_title"].setdefault(
                key, {"name": name, "skips": 0, "seconds_saved": 0.0}
            )
            if name:
                row["name"] = name
            row["skips"] += 1
            row["seconds_saved"] = round(row["seconds_saved"] + _as_float(seconds_saved), 3)
            if season:
                seasons = row.setdefault("seasons", {})
                seasons[str(season)] = round(_as_float(seasons.get(str(season))) + _as_float(seconds_saved), 3)
        _flush()


def take_back_skip(segment_label, seconds_saved=0.0, title=None, season=None) -> None:
    """Undo (``skip_undo``): take one skip recorded by :func:`record_skip` out again."""
    try:
        from segment_types import canonical_type_id

        label = canonical_type_id(segment_label) or "segment"
    except Exception:
        label = normalize_label(segment_label) or "segment"
    seconds = _as_float(seconds_saved)

    def less(value):
        return round(max(0.0, _as_float(value) - seconds), 3)

    with _lock:
        load_statistics()
        skips = _cache["skips"]
        skips["total"] = max(0, skips["total"] - 1)
        skips["seconds_saved"] = less(skips["seconds_saved"])
        skips["by_type"][label] = max(0, skips["by_type"].get(label, 0) - 1)
        if not skips["by_type"][label]:
            del skips["by_type"][label]
        days = skips.setdefault("by_day", {})
        if _today() in days:
            days[_today()] = less(days[_today()])
        row = skips["by_title"].get(str(title[0])) if isinstance(title, (tuple, list)) and len(title) == 2 else None
        if row:
            row["skips"] = max(0, row["skips"] - 1)
            row["seconds_saved"] = less(row["seconds_saved"])
            if season and str(season) in row.get("seasons", {}):
                row["seasons"][str(season)] = less(row["seasons"][str(season)])
            if not row["skips"]:
                del skips["by_title"][str(title[0])]
        _flush()


def record_online_segments_downloaded(count) -> None:
    """Count segments received from a fresh online lookup (cache hits excluded)."""
    added = _as_int(count)
    if added <= 0:
        return
    with _lock:
        load_statistics()
        _cache["online"]["segments_downloaded"] += added
        _flush()


def record_online_segment_uploaded(count=1) -> None:
    """Count segments accepted by an online database."""
    added = _as_int(count)
    if added <= 0:
        return
    with _lock:
        load_statistics()
        _cache["online"]["segments_uploaded"] += added
        _flush()


def merge_statistics_from_backup(incoming) -> bool:
    """
    Merge backup counters into local statistics.

    Uses the larger value for each counter (idempotent on re-restore of the same
    backup) and keeps the earlier ``since_utc`` when both are present.
    Returns True when anything changed.
    """
    incoming_stats = _normalized(incoming)
    with _lock:
        load_statistics()
        changed = False

        local_since = _cache.get("since_utc") or ""
        incoming_since = incoming_stats.get("since_utc") or ""
        if incoming_since and (
            not local_since or incoming_since < local_since
        ):
            _cache["since_utc"] = incoming_since
            changed = True

        local_skips = _cache["skips"]
        incoming_skips = incoming_stats["skips"]
        by_type = local_skips["by_type"]
        for label, count in (incoming_skips.get("by_type") or {}).items():
            if count > by_type.get(label, 0):
                by_type[label] = count
                changed = True
        type_total = sum(by_type.values())
        best_total = max(local_skips["total"], incoming_skips["total"], type_total)
        if best_total != local_skips["total"]:
            local_skips["total"] = best_total
            changed = True
        titles = local_skips["by_title"]
        for key, row in (incoming_skips.get("by_title") or {}).items():
            mine = titles.get(key)
            if mine is None:
                titles[key] = dict(row)
                changed = True
                continue
            for field in ("skips", "seconds_saved"):
                if row[field] > mine[field]:
                    mine[field] = row[field]
                    changed = True
            for number, value in (row.get("seasons") or {}).items():
                if value > mine.setdefault("seasons", {}).get(number, 0.0):
                    mine["seasons"][number] = value
                    changed = True
            if row["name"] and not mine["name"]:
                mine["name"] = row["name"]
                changed = True
        days = local_skips.setdefault("by_day", {})
        for day, value in (incoming_skips.get("by_day") or {}).items():
            if value > days.get(day, 0.0):
                days[day] = value
                changed = True
        if incoming_skips["seconds_saved"] > local_skips["seconds_saved"]:
            local_skips["seconds_saved"] = incoming_skips["seconds_saved"]
            changed = True

        local_online = _cache["online"]
        incoming_online = incoming_stats["online"]
        for field in ("segments_downloaded", "segments_uploaded"):
            if incoming_online.get(field, 0) > local_online.get(field, 0):
                local_online[field] = incoming_online[field]
                changed = True

        if changed:
            _flush()
        return changed


def reset_statistics() -> None:
    global _cache
    with _lock:
        _cache = _empty_stats()
        _flush()


def clear_cache() -> None:
    global _cache, _cache_stamp
    with _lock:
        _cache = None
        _cache_stamp = None
