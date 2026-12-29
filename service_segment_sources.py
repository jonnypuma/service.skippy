"""Chapter XML / EDL / embedded chapter parsing and segment source cache."""

import copy
import time
import xml.etree.ElementTree as ET

import xbmcvfs

from edl_format import parse_edl_line
from playback_segment_cache import publish_parse_cache
from remote_http import TV_SOURCE_SETTINGS
from remote_introhater import SOURCE as INTROHATER_TAG, without_introhater
from remote_segments import (
    fetch_remote_movie_segments,
    fetch_remote_tv_segments,
)
from segment_editor_parser import dedupe_overlapping_same_label_segments, normalize_matroska_chapter_xml_text
from segment_item import SegmentItem
from service_embedded_chapters import parse_embedded_chapters
from service_online_policy import _normalize_segment_source_priority
from service_deferred_remote_probe import (
    pop_deferred_remote_for_playback,
    schedule_deferred_remote_probe,
)
from service_online_lookup_pause import (
    pause_during_online_lookup_enabled,
    run_blocking_online_lookup,
)
from service_player_snapshot import get_player_snapshot
from service_segment_prefetch import schedule_tv_successor_prefetch
from service_sidecar_paths import (
    _chapter_xml_paths_to_try,
    _edl_paths_to_try,
    _sidecar_signature,
    local_chapter_or_edl_file_exists,
    vfs_paths_match,
)
from settings_utils import (
    addon_get_bool,
    addon_get_setting_text,
    get_addon,
    get_edl_type_map,
    log,
    log_service_detail,
)
from time_format import hms_to_seconds


def _log_seg_detail(msg):
    log_service_detail(msg, tag="segments")


def _embedded_player_id(segment_monitor):
    snap = get_player_snapshot(segment_monitor)
    return snap.player_id if snap is not None else None


def _fetch_tv_remote_segments(segment_player, segment_monitor, has_local=False):
    def _do_fetch():
        try:
            total_time = segment_player.getTotalTime()
        except RuntimeError:
            total_time = 0
        return fetch_remote_tv_segments(
            total_time, segment_monitor.remote_segment_cache, last_resort=not has_local
        ) or []

    return run_blocking_online_lookup(segment_player, _do_fetch)


def _fetch_movie_remote_segments(segment_player, segment_monitor):
    def _do_fetch():
        try:
            total_time = segment_player.getTotalTime()
        except RuntimeError:
            total_time = 0
        return fetch_remote_movie_segments(
            total_time, segment_monitor.remote_segment_cache
        ) or []

    return run_blocking_online_lookup(segment_player, _do_fetch)


def has_known_type(segments) -> bool:
    """True when a segment is one of the catalog's types (Recap, Intro, Credits, ...), not only "Chapter 3"."""
    try:
        from segment_types import resolve_segment_type
    except Exception:
        return False
    for segment in segments or ():
        try:
            if resolve_segment_type(segment.segment_type_label):
                return True
        except Exception:
            continue
    return False


def _local_embedded(addon, priority, local_list, segment_player, segment_monitor, path) -> list:
    """Local first with no segment file: the file's own chapters, when they name known types. They are local
    data, so the online lookup stays the fallback it is meant to be (it used to replace them a few seconds in)."""
    if priority != "LocalFirst" or local_list:
        return []
    found = _known_embedded(addon, segment_player, segment_monitor, path)
    if found:
        log("📗 LocalFirst — the file's own chapters name known segments: using them, no online lookup")
    return found


def _known_embedded(addon, segment_player, segment_monitor, path) -> list:
    """The file's own chapters when they are in use and name known types, else ``[]``."""
    if not addon_get_bool(addon, "use_embedded_chapters_fallback", True):
        return []
    found = parse_embedded_chapters(segment_player, player_id=_embedded_player_id(segment_monitor), video_path=path)
    return found if found and has_known_type(found) else []


def _apply_source_choices(path, parsed, local_list, remote_list):
    try:
        from service_source_conflict import apply_source_choices

        return apply_source_choices(path, parsed, local_list, remote_list)
    except Exception as exc:
        log("⚠ Source choice apply failed: %s" % exc)
        return parsed


def _invoke_local_to_online_sync(
    path,
    playback_type,
    local_list,
    local_file_found,
    remote_list,
    segment_monitor,
    segment_player,
    on_local_to_online_sync_check,
    addon,
):
    if not on_local_to_online_sync_check or not local_list or not local_file_found:
        return
    try:
        from service_local_to_online_sync import (
            probe_remote_segments_for_sync,
            sync_local_to_online_enabled,
        )
        from service_source_conflict import (
            maybe_prompt_source_conflict,
            source_conflict_enabled,
        )
    except Exception as exc:
        log("⚠ Local→online sync import failed: %s" % exc)
        return
    want_sync = sync_local_to_online_enabled(addon)
    want_conflict = source_conflict_enabled(addon)
    if not want_sync and not want_conflict:
        return
    remote_list = without_introhater(remote_list)
    if remote_list:
        remote_for_sync = remote_list
    else:
        remote_for_sync = probe_remote_segments_for_sync(
            playback_type, segment_monitor, segment_player
        )
    if want_sync:
        on_local_to_online_sync_check(
            path, playback_type, local_list, remote_for_sync, segment_monitor
        )
    if want_conflict:
        maybe_prompt_source_conflict(
            path, playback_type, local_list, remote_for_sync, segment_monitor
        )


def safe_file_read(*paths, skip_exists=False):
    for path in paths:
        if not path:
            continue
        _log_seg_detail(f"📂 Attempting to read: {path}")
        if not skip_exists:
            from service_sidecar_paths import vfs_file_exists

            if not vfs_file_exists(path):
                _log_seg_detail(f"📂 skip missing path (no File): {path}")
                continue
        try:
            f = xbmcvfs.File(path)
            content = f.read()
            f.close()
            if isinstance(content, bytes):
                content = content.decode("utf-8", errors="replace")
            if content:
                _log_seg_detail(f"✅ Successfully read file: {path}")
                return content
            log(f"⚠ File exists but read returned empty: {path}")
        except Exception as e:
            log(f"❌ Failed to read {path}: {e}")
    return None


def _source_settings_signature(addon, playback_type):
    if not addon:
        return ()
    if playback_type == "episode":
        keys = (
            "tv_use_local_chapter_edl",
            "tv_use_online_segment_lookup",
            "tv_segment_source_priority",
            *TV_SOURCE_SETTINGS,
        )
    elif playback_type == "movie":
        keys = (
            "movie_use_local_chapter_edl",
            "movie_use_online_segment_lookup",
            "movie_segment_source_priority",
            "movie_online_merge_priority",
        )
    else:
        keys = ()
    shared = (
        "use_embedded_chapters_fallback",
        "ignore_internal_edl_actions",
        "save_online_segments_to_chapters_xml",
        "save_online_segments_format",
        "save_online_chapters_existing_policy",
    )
    from segment_types import catalog_stamp

    return tuple((key, addon_get_setting_text(addon, key, "")) for key in keys + shared) + (
        ("segment_types", catalog_stamp()),
    )


def _clone_segments(segments):
    cloned = []
    for seg in segments or []:
        item = copy.copy(seg)
        item.next_segment_start = None
        item.next_segment_info = None
        cloned.append(item)
    return cloned


def _chapter_window_overlap(s1, e1, s2, e2, tol=1.5):
    return not (e1 + tol <= s2 or e2 + tol <= s1)


def _segment_from_chapter_atom(atom):
    """One ``ChapterAtom`` as a SegmentItem, or None when it is unusable.

    A chapter without an end time, with an unreadable time, or whose end is before
    its start is skipped on its own; it must never take the other chapters with it.
    """
    start = atom.findtext("ChapterTimeStart")
    end = atom.findtext("ChapterTimeEnd")
    if not start or not end:
        return None
    label = (atom.findtext(".//ChapterDisplay/ChapterString", default="") or "").strip()
    try:
        return SegmentItem(
            hms_to_seconds(start), hms_to_seconds(end), label, source="xml"
        )
    except (ValueError, TypeError, OverflowError) as exc:
        log("⚠ Skipping unusable chapter %r (%s → %s): %s" % (label, start, end, exc))
        return None


def _parse_chapter_xml_string(xml_data):
    """Return SegmentItems from chapter XML text (Matroska-style); empty list on failure."""
    if not xml_data:
        return []
    xml_data = normalize_matroska_chapter_xml_text(xml_data)
    try:
        root = ET.fromstring(xml_data)
    except Exception as e:
        log("⚠️ chapter XML parse (sidecar save): %s" % e)
        return []
    out = []
    for atom in root.findall(".//ChapterAtom"):
        item = _segment_from_chapter_atom(atom)
        if item is not None:
            out.append(item)
    return dedupe_overlapping_same_label_segments(out)


def parse_chapters(video_path, update_monitor=True, segment_monitor=None):
    paths_to_try = _chapter_xml_paths_to_try(video_path)
    probe_confirmed = False

    if segment_monitor is not None:
        from service_sidecar_probe_cache import resolve_sidecar_paths

        probe = resolve_sidecar_paths(video_path, segment_monitor)
        if probe.probed and not probe.chapter_path:
            if update_monitor:
                segment_monitor.segment_file_found = False
                log("🚫 No chapter XML file found — segment_file_found set to False")
            return None
        if probe.probed and probe.chapter_path:
            paths_to_try = [probe.chapter_path]
            probe_confirmed = True

    _log_seg_detail(f"🔍 Attempting chapter XML paths: {paths_to_try}")

    if update_monitor:
        if segment_monitor is None:
            raise TypeError(
                "parse_chapters(..., update_monitor=True) requires segment_monitor="
            )
        if probe_confirmed:
            segment_monitor.segment_file_found = True
            _log_seg_detail(
                "✅ Chapter XML sidecar present — segment_file_found set to True"
            )
        else:
            any_xml = False
            seen_exist = set()
            for path in paths_to_try:
                if not path or path in seen_exist:
                    continue
                seen_exist.add(path)
                try:
                    if xbmcvfs.exists(path):
                        any_xml = True
                        break
                except Exception:
                    continue
            segment_monitor.segment_file_found = any_xml
            if not any_xml:
                log("🚫 No chapter XML file found — segment_file_found set to False")
                return None
            _log_seg_detail(
                "✅ Chapter XML sidecar present — segment_file_found set to True"
            )

    seen_paths = set()
    for path in paths_to_try:
        if not path or path in seen_paths:
            continue
        seen_paths.add(path)
        try:
            # The probe already listed this path in its directory, so skip the stat.
            exists_result = probe_confirmed
            if not exists_result:
                try:
                    exists_result = xbmcvfs.exists(path)
                except Exception:
                    pass
            if not exists_result:
                continue
            f = xbmcvfs.File(path)
            xml_data = f.read()
            f.close()
            if isinstance(xml_data, bytes):
                xml_data = xml_data.decode("utf-8", errors="replace")
            if not xml_data or not xml_data.strip():
                continue
            _log_seg_detail(f"✅ Successfully read file: {path}")
        except Exception as e:
            log(f"❌ Failed to read {path}: {e}")
            continue

        xml_norm = normalize_matroska_chapter_xml_text(xml_data)
        try:
            root = ET.fromstring(xml_norm)
        except Exception as e:
            _log_seg_detail(f"❌ XML parse failed for {path}: {e}")
            continue

        result = []
        for atom in root.findall(".//ChapterAtom"):
            item = _segment_from_chapter_atom(atom)
            if item is None:
                continue
            result.append(item)
            _log_seg_detail(
                "📘 Parsed XML segment: %s → %s | label='%s'"
                % (item.start_seconds, item.end_seconds, item.segment_type_label)
            )
        if result:
            n0 = len(result)
            result = dedupe_overlapping_same_label_segments(result)
            if len(result) != n0:
                log(
                    "✅ Deduped chapter XML segments: %d → %d"
                    % (n0, len(result))
                )
            log(f"✅ Total segments parsed from XML: {len(result)}")
            return result
        _log_seg_detail(
            f"⚠ Chapter XML parsed but no valid segments in {path} — trying next path"
        )

    log("⚠ No chapter XML file produced valid segments")
    return None


def parse_edl(video_path, update_monitor=True, segment_monitor=None):
    paths_to_try = _edl_paths_to_try(video_path)
    probe_confirmed = False

    if segment_monitor is not None:
        from service_sidecar_probe_cache import resolve_sidecar_paths

        probe = resolve_sidecar_paths(video_path, segment_monitor)
        if probe.probed and not probe.edl_path:
            if update_monitor:
                segment_monitor.segment_file_found = False
                log("🚫 No EDL file found — segment_file_found set to False")
            return []
        if probe.probed and probe.edl_path:
            paths_to_try = [probe.edl_path]
            probe_confirmed = True

    _log_seg_detail(f"🔍 Attempting EDL paths: {paths_to_try}")
    edl_data = safe_file_read(*paths_to_try, skip_exists=probe_confirmed)
    if not edl_data:
        if update_monitor:
            if segment_monitor is None:
                raise TypeError(
                    "parse_edl(..., update_monitor=True) requires segment_monitor="
                )
            segment_monitor.segment_file_found = False
            log("🚫 No EDL file found — segment_file_found set to False")
        return []

    if update_monitor:
        if segment_monitor is None:
            raise TypeError(
                "parse_edl(..., update_monitor=True) requires segment_monitor="
            )
        segment_monitor.segment_file_found = True
        _log_seg_detail("✅ EDL file found — segment_file_found set to True")
    _log_seg_detail(f"🧾 Raw EDL content:\n{edl_data}")

    segments = []
    mapping = get_edl_type_map()
    _ig = get_addon()
    ignore_internal = (
        addon_get_bool(_ig, "ignore_internal_edl_actions", True) if _ig else True
    )
    log(f"🔧 ignore_internal_edl_actions setting: {ignore_internal}")

    for line in edl_data.splitlines():
        try:
            parsed = parse_edl_line(line)
            if parsed is None:
                continue
            s_sec, e_sec, action = parsed
            label = mapping.get(action)

            if ignore_internal and label is None:
                _log_seg_detail(
                    f"⚠ Unrecognized EDL action type: {action} — not in mapping"
                )
                _log_seg_detail(
                    f"🚫 Ignoring unmapped EDL action {action} due to setting"
                )
                continue

            label = label or "segment"
            segments.append(SegmentItem(s_sec, e_sec, label, source="edl"))
            _log_seg_detail(
                f"📗 Parsed EDL line: {s_sec} → {e_sec} | action={action} | label='{label}'"
            )
        except (ValueError, TypeError, OverflowError) as e:
            # One unusable row (end before start, ...) must not drop the rest.
            log(f"⚠ Skipping unusable EDL row {line.strip()!r}: {e}")

    log(f"✅ Total segments parsed from EDL: {len(segments)}")
    return segments


def _parse_source_segments_uncached(
    path,
    playback_type,
    segment_monitor,
    segment_player,
    on_remote_segments_saved,
    on_local_to_online_sync_check=None,
):
    """Read/select segment sources. Per-time filtering/linking remains in parse_and_process_segments.

    Returns (segments, segment_origin) where segment_origin is one of:
    ``remote``, ``local``, ``embedded``, ``none`` — which family of sources won
    priority for the returned list (used by the segment editor when online data
    is active before sidecar save).
    """
    addon = get_addon()
    if not addon:
        return [], "none"

    parsed = []
    segment_origin = "none"

    if playback_type == "episode":
        tv_local = addon_get_bool(addon, "tv_use_local_chapter_edl", True)
        tv_online = addon_get_bool(addon, "tv_use_online_segment_lookup", False)
        priority_raw = addon_get_setting_text(
            addon, "tv_segment_source_priority", "LocalFirst"
        ) or "LocalFirst"
        priority = _normalize_segment_source_priority(priority_raw)

        if not tv_local and not tv_online:
            log("📺 TV episode: local and online segment sources disabled — no segments")
            segment_monitor.segment_file_found = False
            return [], "none"

        local_list = []
        if tv_local:
            pxml = parse_chapters(path, update_monitor=False, segment_monitor=segment_monitor)
            if pxml:
                local_list = pxml
            else:
                local_list = parse_edl(path, update_monitor=False, segment_monitor=segment_monitor)
        local_file_found = (
            local_chapter_or_edl_file_exists(path, segment_monitor)
            if tv_local
            else False
        )
        chapters_local = _local_embedded(addon, priority, local_list, segment_player, segment_monitor, path)
        if chapters_local:
            tv_online = False  # the file's chapters are the local data: nothing to look up online for this parse

        remote_list = []
        defer_remote = priority == "LocalFirst" and tv_online
        if defer_remote and not local_list:
            remote_list = pop_deferred_remote_for_playback(
                segment_monitor, path, playback_type
            ) or []
        if tv_online and not defer_remote:
            remote_list = _fetch_tv_remote_segments(segment_player, segment_monitor, bool(local_list)) or []
            if any(getattr(s, "source", None) == INTROHATER_TAG for s in remote_list):
                # Online first is meant for the sources that are usually right: IntroHater gives way to
                # a sidecar and to the file's own chapters.
                if not local_list:
                    chapters_local = _known_embedded(addon, segment_player, segment_monitor, path)
                if local_list or chapters_local:
                    log("📺 OnlineFirst — IntroHater gives way to the local segments")
                    remote_list = without_introhater(remote_list)
            if remote_list:
                on_remote_segments_saved(path, remote_list)
        elif tv_online and defer_remote and not remote_list and not local_list:
            if pause_during_online_lookup_enabled(addon):
                log(
                    "📺 LocalFirst — synchronous online lookup (pause during lookup enabled)"
                )
                remote_list = _fetch_tv_remote_segments(
                    segment_player, segment_monitor
                )
                if remote_list:
                    on_remote_segments_saved(path, remote_list)
            else:
                log(
                    "📺 LocalFirst — deferring online segment lookup to background"
                )
                schedule_deferred_remote_probe(
                    segment_monitor,
                    path,
                    playback_type,
                    local_list,
                    local_file_found,
                    segment_player,
                )
        elif tv_online and defer_remote and not remote_list and local_list:
            log(
                "📺 LocalFirst with local sidecar — deferring online segment lookup (dialog path)"
            )
            schedule_deferred_remote_probe(
                segment_monitor,
                path,
                playback_type,
                local_list,
                local_file_found,
                segment_player,
            )

        if priority == "OnlineFirst":
            parsed = remote_list if remote_list else local_list
        else:
            parsed = local_list if local_list else remote_list

        embedded_list = list(chapters_local)
        if chapters_local:
            parsed = embedded_list
        elif not parsed and addon_get_bool(addon, "use_embedded_chapters_fallback", True):
            embedded_list = parse_embedded_chapters(
                segment_player,
                player_id=_embedded_player_id(segment_monitor),
                video_path=path,
            )
            if embedded_list:
                parsed = embedded_list

        parsed = _apply_source_choices(path, parsed, local_list, remote_list)
        segment_monitor.segment_file_found = (
            local_file_found or bool(remote_list) or bool(embedded_list)
        )
        if priority == "OnlineFirst":
            segment_origin = (
                "remote"
                if remote_list
                else "local"
                if local_list
                else ("embedded" if embedded_list else "none")
            )
        else:
            segment_origin = (
                "local"
                if local_list
                else "remote"
                if remote_list
                else ("embedded" if embedded_list else "none")
            )
        _src_tags = sorted({getattr(s, "source", "?") for s in (parsed or [])})
        log(
            "📺 Episode segment summary: local=%d remote=%d embedded=%d priority=%s → using %s (%d segs, sources %s)"
            % (
                len(local_list),
                len(remote_list),
                len(embedded_list),
                priority,
                segment_origin,
                len(parsed or []),
                _src_tags,
            )
        )
        if not defer_remote:
            _invoke_local_to_online_sync(
                path,
                playback_type,
                local_list,
                local_file_found,
                remote_list,
                segment_monitor,
                segment_player,
                on_local_to_online_sync_check,
                addon,
            )

    elif playback_type == "movie":
        movie_local = addon_get_bool(addon, "movie_use_local_chapter_edl", True)
        movie_online = addon_get_bool(addon, "movie_use_online_segment_lookup", False)
        priority_raw = addon_get_setting_text(
            addon, "movie_segment_source_priority", "LocalFirst"
        ) or "LocalFirst"
        priority = _normalize_segment_source_priority(priority_raw)
        log(
            f"🎬 Movie source settings: local={movie_local}, online={movie_online}, priority={priority}"
        )

        if not movie_local and not movie_online:
            log("🎬 Movie: local and online segment sources disabled — no segments")
            segment_monitor.segment_file_found = False
            return [], "none"

        local_list = []
        if movie_local:
            log(f"🎬 Movie: attempting local chapter/EDL parsing for {path}")
            pxml = parse_chapters(path, update_monitor=False, segment_monitor=segment_monitor)
            if pxml:
                local_list = pxml
                log(f"🎬 Movie: found {len(pxml)} segments from chapters.xml")
            else:
                local_list = parse_edl(path, update_monitor=False, segment_monitor=segment_monitor)
                log(f"🎬 Movie: found {len(local_list)} segments from EDL")
        local_file_found = (
            local_chapter_or_edl_file_exists(path, segment_monitor)
            if movie_local
            else False
        )
        chapters_local_m = _local_embedded(addon, priority, local_list, segment_player, segment_monitor, path)
        if chapters_local_m:
            movie_online = False  # the file's chapters are the local data: nothing to look up online for this parse

        remote_list = []
        movie_defer_remote = priority == "LocalFirst" and movie_online
        if movie_defer_remote and not local_list:
            remote_list = pop_deferred_remote_for_playback(
                segment_monitor, path, playback_type
            ) or []
        if movie_online and not movie_defer_remote:
            remote_list = _fetch_movie_remote_segments(
                segment_player, segment_monitor
            )
            if remote_list:
                on_remote_segments_saved(path, remote_list)
        elif movie_online and movie_defer_remote and not remote_list and not local_list:
            if pause_during_online_lookup_enabled(addon):
                log(
                    "🎬 LocalFirst — synchronous online lookup (pause during lookup enabled)"
                )
                remote_list = _fetch_movie_remote_segments(
                    segment_player, segment_monitor
                )
                if remote_list:
                    on_remote_segments_saved(path, remote_list)
            else:
                log(
                    "🎬 LocalFirst — deferring online segment lookup to background"
                )
                schedule_deferred_remote_probe(
                    segment_monitor,
                    path,
                    playback_type,
                    local_list,
                    local_file_found,
                    segment_player,
                )
        elif movie_online and movie_defer_remote and not remote_list and local_list:
            log(
                "🎬 LocalFirst with local sidecar — deferring online segment lookup (dialog path)"
            )
            schedule_deferred_remote_probe(
                segment_monitor,
                path,
                playback_type,
                local_list,
                local_file_found,
                segment_player,
            )

        if priority == "OnlineFirst":
            parsed = remote_list if remote_list else local_list
        else:
            parsed = local_list if local_list else remote_list

        embedded_list_m = list(chapters_local_m)
        if chapters_local_m:
            parsed = embedded_list_m
        elif not parsed and addon_get_bool(addon, "use_embedded_chapters_fallback", True):
            embedded_list_m = parse_embedded_chapters(
                segment_player,
                player_id=_embedded_player_id(segment_monitor),
                video_path=path,
            )
            if embedded_list_m:
                parsed = embedded_list_m

        parsed = _apply_source_choices(path, parsed, local_list, remote_list)
        segment_monitor.segment_file_found = (
            local_file_found or bool(remote_list) or bool(embedded_list_m)
        )
        if priority == "OnlineFirst":
            segment_origin = (
                "remote"
                if remote_list
                else "local"
                if local_list
                else ("embedded" if embedded_list_m else "none")
            )
        else:
            segment_origin = (
                "local"
                if local_list
                else "remote"
                if remote_list
                else ("embedded" if embedded_list_m else "none")
            )
        _src_tags_m = sorted({getattr(s, "source", "?") for s in (parsed or [])})
        log(
            "🎬 Movie segment summary: local=%d remote=%d embedded=%d priority=%s → using %s (%d segs, sources %s)"
            % (
                len(local_list),
                len(remote_list),
                len(embedded_list_m),
                priority,
                segment_origin,
                len(parsed or []),
                _src_tags_m,
            )
        )
        if not movie_defer_remote:
            _invoke_local_to_online_sync(
                path,
                playback_type,
                local_list,
                local_file_found,
                remote_list,
                segment_monitor,
                segment_player,
                on_local_to_online_sync_check,
                addon,
            )
    else:
        pxml = parse_chapters(path, segment_monitor=segment_monitor)
        if pxml:
            parsed = pxml
            segment_origin = "local"
        else:
            pedl = parse_edl(path, segment_monitor=segment_monitor)
            if pedl:
                parsed = pedl
                segment_origin = "local"
        if not parsed and addon_get_bool(addon, "use_embedded_chapters_fallback", True):
            parsed = parse_embedded_chapters(
                segment_player,
                player_id=_embedded_player_id(segment_monitor),
                video_path=path,
            )
            if parsed:
                segment_origin = "embedded"

    if segment_origin == "embedded":
        # 8.37.0: the file's own chapters are all there is: written beside it when the setting asks for it
        try:
            from service_embedded_sidecar_save import maybe_save

            maybe_save(path, parsed, segment_origin, segment_monitor)
        except Exception as exc:
            log("⚠ Embedded chapter sidecar save failed: %s" % exc)

    return parsed or [], segment_origin


def get_cached_source_segments(
    path,
    playback_type,
    *,
    segment_monitor,
    segment_player,
    on_remote_segments_saved,
    on_local_to_online_sync_check=None,
    sidecar_mtime_check_interval,
):
    addon = get_addon()
    if not addon:
        return []

    now = time.time()
    settings_sig = _source_settings_signature(addon, playback_type)
    cache = segment_monitor.segment_parse_cache

    if (
        cache
        and vfs_paths_match(cache.get("path"), path)
        and cache.get("playback_type") == playback_type
        and cache.get("settings_signature") == settings_sig
    ):
        last_check = cache.get("last_sidecar_check", 0)
        if now - last_check < sidecar_mtime_check_interval:
            segment_monitor.segment_file_found = cache.get("segment_file_found", False)
            return _clone_segments(cache.get("segments", []))

        sidecar_sig = _sidecar_signature(path, segment_monitor)
        cache["last_sidecar_check"] = now
        if sidecar_sig == cache.get("sidecar_signature"):
            segment_monitor.segment_file_found = cache.get("segment_file_found", False)
            return _clone_segments(cache.get("segments", []))

        log("🔄 Sidecar file change detected — reparsing segments")

    from service_sidecar_probe_cache import sidecar_probe_stamp

    sidecar_sig_before = _sidecar_signature(path, segment_monitor)
    probe_stamp_before = sidecar_probe_stamp(segment_monitor, path)
    parsed, segment_origin = _parse_source_segments_uncached(
        path,
        playback_type,
        segment_monitor,
        segment_player,
        on_remote_segments_saved,
        on_local_to_online_sync_check,
    )
    # Only a sidecar write during the parse can stale the signature, and every writer
    # invalidates the probe cache. An unchanged probe stamp means we can reuse the
    # signature instead of paying for another round of stats over the network.
    if sidecar_probe_stamp(segment_monitor, path) == probe_stamp_before:
        sidecar_sig_after = sidecar_sig_before
    else:
        sidecar_sig_after = _sidecar_signature(path, segment_monitor)
    segment_monitor.segment_parse_cache = {
        "path": path,
        "playback_type": playback_type,
        "settings_signature": settings_sig,
        "sidecar_signature": sidecar_sig_after or sidecar_sig_before,
        "last_sidecar_check": now,
        "segment_file_found": segment_monitor.segment_file_found,
        "segments": _clone_segments(parsed),
        "segment_origin": segment_origin,
    }
    publish_parse_cache(segment_monitor.segment_parse_cache)
    try:
        schedule_tv_successor_prefetch(segment_monitor, path, playback_type)
    except Exception as exc:
        log("⚠ TV successor prefetch schedule failed: %s" % exc)
    return _clone_segments(parsed)
