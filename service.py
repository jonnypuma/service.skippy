import time
import re
import traceback
from collections import namedtuple
import xbmc
import xbmcvfs

from settings_utils import (
    addon_get_bool,
    get_addon,
    get_localized,
    log,
    log_always,
    log_service_detail,
    skippy_ignores_playback,
    skippy_notification_icon,
)
from keymap_utils import install_marker_keymap, install_editor_keymap
from service_playback_state import init_playback_session
from service_online_sidecar_save import (
    maybe_save_online_segments_to_sidecars as _maybe_save_online_segments_to_sidecars_impl,
)
from service_deferred_remote_probe import (
    clear_deferred_remote_probe_state,
    process_deferred_remote_probe,
)
from service_local_to_online_sync import maybe_prompt_sync_local_to_online
from service_sidecar_probe_cache import local_sidecar_exists
from service_playback_context import (
    _fetch_player_item_via_jsonrpc,
    evaluate_toast_allowed,
)
from service_segment_sources import (
    get_cached_source_segments as _get_cached_source_segments_impl,
)
from service_segment_processing import (
    is_nested_segment,
    parse_and_process_segments as _parse_and_process_segments_impl,
    re_evaluate_segment_jump_points,
    should_suppress_segment_dialog,
)
from service_main_loop import ServiceLoopBindings, run_service_main_loop
from service_skip_dialog_skin import (
    _skip_dialog_layout_suffix,
    warm_skip_dialog_skin_textures,
)


def log_if_changed(key, msg):
    """Only log if the message is different from the last logged message for this key."""
    if key not in monitor._last_log_state or monitor._last_log_state[key] != msg:
        monitor._last_log_state[key] = msg
        log(msg)


def log_detail_if_changed(key, msg, *, tag="service"):
    """All-detail equivalent of log_if_changed (same-text ticks stay quiet)."""
    if key not in monitor._last_log_state or monitor._last_log_state[key] != msg:
        monitor._last_log_state[key] = msg
        log_service_detail(msg, tag=tag)

CHECK_INTERVAL = 1
SIDECAR_MTIME_CHECK_INTERVAL = 5
# Drop orphaned first-press marker state after this many seconds (wall clock).
MARKER_PENDING_STALE_SECONDS = 86400
_MARKER_PENDING_TS_PROP = "skippy_marker_pending_ts"
ICON_PATH = skippy_notification_icon(get_addon()) or ""


class PlayerMonitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        init_playback_session(self)
        clear_deferred_remote_probe_state(self)

    def onNotification(self, sender, method, data):
        """Open segment editor when triggered via JSON-RPC NotifyAll (legacy: service.segmenteditor)."""
        try:
            ignored_methods = {
                "AudioLibrary.OnUpdate",
                "VideoLibrary.OnUpdate",
                "GUI.OnScreensaverActivated",
                "GUI.OnScreensaverDeactivated",
                "VideoLibrary.OnScanStarted",
                "VideoLibrary.OnScanFinished",
                "AudioLibrary.OnScanStarted",
                "AudioLibrary.OnScanFinished",
            }
            if method in ignored_methods:
                return

            if method.endswith("upnext_data"):
                # Up Next's signal from video add-ons: what comes after the episode that plays.
                from service_loop_next_episode import note_upnext_data

                note_upnext_data(self, sender, method, data)
                return

            # Only the method name counts. The data of any other add-on's notification may
            # happen to contain the words; that must not open the editor.
            if method.endswith("next_episode_play") or method.endswith("next_episode_close"):
                # A skin's own next episode popup (RunScript(service.skippy,next_episode_play|close)).
                from next_episode_skin import REQUEST_CLOSE, REQUEST_PLAY, request_next_episode

                request_next_episode(
                    self, REQUEST_PLAY if method.endswith("next_episode_play") else REQUEST_CLOSE
                )
                return

            if method.endswith("skip_current"):
                # A skin's own skip button (RunScript(service.skippy,skip_current)).
                from service_loop_skip import request_skip_current

                request_skip_current(self)
                return

            if method.endswith("sidecar_check"):
                # The sidecar check's window: start, stop, fix (it runs here, see sidecar_check_job).
                import sidecar_check_job

                sidecar_check_job.take_order(self, data)
                return

            if method.endswith("open_segment_editor"):
                log_always("Open segment editor (IPC / NotifyAll)")
                # 8.36.8: on a thread of its own with the modules the service loaded when the video started
                import editor_preload

                editor_preload.take_request(data)
        except Exception as exc:
            log(f"onNotification handler error: {exc}")

    def onSettingsChanged(self):
        try:
            # Kodi has stored the settings window's values: nothing is pending any more.
            from settings_pending import clear_pending

            clear_pending()
        except Exception:
            pass
        try:
            install_marker_keymap(get_addon())
        except Exception as exc:
            log(f"⚠️ Failed to refresh Segment Marker keymap after settings change: {exc}")
        try:
            install_editor_keymap(get_addon())
        except Exception as exc:
            log(f"⚠️ Failed to refresh Segment Editor keymap after settings change: {exc}")
        try:
            import segment_editor_utils as _editor_utils

            _editor_utils.refresh_verbose_setting()
        except Exception:
            pass

        try:
            warm_skip_dialog_skin_textures(get_addon())
        except Exception as exc:
            log(f"⚠️ Failed to refresh skip dialog skin textures after settings change: {exc}")

        try:
            from online_source_order import settle

            settle(get_addon())
        except Exception as exc:
            log(f"⚠️ Failed to check the order of the online sources after settings change: {exc}")

        try:
            from next_episode_limits import enforce_popup_duration_limit

            enforce_popup_duration_limit()
        except Exception as exc:
            log(f"⚠️ Failed to check the next episode prompt time after settings change: {exc}")

monitor = PlayerMonitor()
player = xbmc.Player()

try:
    from online_source_order import settle as _settle_online_sources

    _settle_online_sources(get_addon())
except Exception as exc:
    log(f"⚠️ Failed to check the order of the online sources: {exc}")

try:
    warm_skip_dialog_skin_textures(get_addon())
except Exception as exc:
    log(f"⚠️ Failed to warm skip dialog skin textures at service start: {exc}")


def get_video_file():
    """Resolve the playing file path. Matches the main loop: use Player.HasVideo as well as isPlayingVideo,
    because during startup/buffering Kodi often reports HasVideo before isPlayingVideo becomes true — the old
    isPlayingVideo-only check caused get_video_file() to return None while the outer loop still thought a video
    was active, so segments/metadata were never parsed until a later stop/start.

    Live TV, PVR, and remote stream URLs return None before any VFS stat. There is no
    segment file beside those URLs, and ``xbmcvfs.exists`` on http(s) opens a connection.

    The path is checked once per playback, not every tick: on NFS or SMB each
    ``xbmcvfs.exists`` is a network round trip. A new path, or no video at all, starts over.
    """
    global _confirmed_video_path, _missing_video_path
    if skippy_ignores_playback():
        _confirmed_video_path = None
        return None
    path = None
    try:
        if player.isPlayingVideo() or xbmc.getCondVisibility("Player.HasVideo"):
            path = player.getPlayingFile()
    except RuntimeError:
        path = None
    if not path or skippy_ignores_playback(path):
        _confirmed_video_path = None
        _missing_video_path = None
        return None
    if path == _confirmed_video_path:
        return path

    if xbmcvfs.exists(path):
        _confirmed_video_path = path
        _missing_video_path = None
        return path

    _confirmed_video_path = None
    if path != _missing_video_path:
        _missing_video_path = path
        log(f"❓ Unrecognized or inaccessible path: {path}")
    return None


# The path ``get_video_file`` last found on disk (stat skipped while it keeps playing),
# and the last one it could not find (logged once).
_confirmed_video_path = None
_missing_video_path = None


SkipUiSuppression = namedtuple(
    "SkipUiSuppression",
    ("suppress", "marker_modal_open", "editor_modal_open", "pending_marker_blocks"),
)


def skippy_skip_ui_suppression_state(win):
    """Defer skip-dialog work while marker/editor modals are open or a first-press mark is pending.

    Clears **skippy_marker_start** / path / timestamp when the marker feature is off or the pending
    start is stale. Caller should **continue** the service loop when **suppress** is true.
    """
    marker_modal_open = win.getProperty("skippy_marker_modal_open") == "true"
    editor_modal_open = win.getProperty("skippy_editor_modal_open") == "true"
    pending_marker_blocks = False
    if win.getProperty("skippy_marker_start") and not marker_modal_open:
        addon_guard = get_addon()
        marker_feature_on = (
            addon_get_bool(addon_guard, "segment_marker_enabled", False)
            if addon_guard
            else False
        )
        if not marker_feature_on:
            try:
                win.clearProperty("skippy_marker_start")
                win.clearProperty("skippy_marker_path")
                win.clearProperty(_MARKER_PENDING_TS_PROP)
            except RuntimeError:
                pass
            except Exception as e:
                log_service_detail(
                    "clear marker pending (feature off): %s: %s"
                    % (type(e).__name__, e),
                    tag="skipui",
                )
            log_if_changed(
                "marker_pending_cleared_disabled",
                "🧹 Cleared segment marker pending state (segment marker disabled in settings)",
            )
        else:
            ts_raw = win.getProperty(_MARKER_PENDING_TS_PROP)
            stale = False
            if ts_raw:
                try:
                    age = time.time() - float(ts_raw)
                    if age > MARKER_PENDING_STALE_SECONDS:
                        stale = True
                except (TypeError, ValueError):
                    stale = True
            if stale:
                try:
                    win.clearProperty("skippy_marker_start")
                    win.clearProperty("skippy_marker_path")
                    win.clearProperty(_MARKER_PENDING_TS_PROP)
                except RuntimeError:
                    pass
                except Exception as e:
                    log_service_detail(
                        "clear marker pending (stale): %s: %s"
                        % (type(e).__name__, e),
                        tag="skipui",
                    )
                log_if_changed(
                    "marker_pending_cleared_stale",
                    "🧹 Cleared segment marker pending start (stale: older than %ss)"
                    % int(MARKER_PENDING_STALE_SECONDS),
                )
            elif win.getProperty("skippy_marker_start"):
                playing_path = get_video_file()
                if playing_path:
                    pending_path = (win.getProperty("skippy_marker_path") or "").strip()
                    if not pending_path:
                        pending_marker_blocks = True
                    else:
                        try:
                            pending_marker_blocks = (
                                xbmcvfs.translatePath(pending_path)
                                == xbmcvfs.translatePath(playing_path)
                            )
                        except (TypeError, ValueError, OSError, RuntimeError, AttributeError):
                            pending_marker_blocks = pending_path == playing_path
                        except Exception as e:
                            log_service_detail(
                                "marker pending path compare: %s: %s\n%s"
                                % (
                                    type(e).__name__,
                                    e,
                                    traceback.format_exc(),
                                ),
                                tag="skipui",
                            )
                            pending_marker_blocks = pending_path == playing_path
    suppress = (
        marker_modal_open or editor_modal_open or pending_marker_blocks
    )
    return SkipUiSuppression(
        suppress,
        marker_modal_open,
        editor_modal_open,
        pending_marker_blocks,
    )


def infer_playback_type(item):
    showtitle = item.get("showtitle", "")
    episode = item.get("episode", -1)
    file_path = item.get("file", "")

    log_detail_if_changed(
        "playback_showtitle",
        "📺 showtitle: %s, episode: %s" % (showtitle, episode),
        tag="playback",
    )
    normalized_path = file_path.lower()

    if showtitle:
        return "episode"
    if isinstance(episode, int) and episode > 0:
        return "episode"
    # SxxExy in path (1-2 digits each); Kodi "unknown" file playback often lacks library fields
    if re.search(r"s\d{1,2}e\d{1,2}", normalized_path):
        log_service_detail(
            "🧠 Fallback heuristic matched SxxExx pattern — inferring episode",
            tag="playback",
        )
        return "episode"
    # Standalone E## (e.g. "... Insiderbericht E01 Inferno ...") common when season is omitted
    if re.search(
        r"(?:^|[\s.\-_/\\])e\d{1,2}(?:[\s.\-_/\\]|$)", normalized_path, re.I
    ):
        log_service_detail(
            "🧠 Fallback heuristic matched standalone E## pattern — inferring episode",
            tag="playback",
        )
        return "episode"

    return "movie"

def should_show_missing_file_toast(item=None, playback_type=None):
    """
    Return (toast_allowed, item). When item/type are supplied, skips JSON-RPC
    (used by the monitor loop playback context cache).
    """
    if item is not None and playback_type:
        allowed = evaluate_toast_allowed(
            item, playback_type, infer_playback_type=infer_playback_type
        )
        return allowed, item

    log_service_detail("🚦 Entered should_show_missing_file_toast()", tag="jsonrpc")
    fetched_item, allowed, _player_id = _fetch_player_item_via_jsonrpc(
        infer_playback_type, log_jsonrpc=True
    )
    return allowed, fetched_item


def _both_segment_sources_disabled_for_playback(playback_type):
    """True when both local chapter/EDL and online lookup are off for this type."""
    addon = get_addon()
    if not addon:
        return True
    if playback_type == "episode":
        loc = addon_get_bool(addon, "tv_use_local_chapter_edl", True)
        onl = addon_get_bool(addon, "tv_use_online_segment_lookup", False)
        return not loc and not onl
    if playback_type == "movie":
        loc = addon_get_bool(addon, "movie_use_local_chapter_edl", True)
        onl = addon_get_bool(addon, "movie_use_online_segment_lookup", False)
        return not loc and not onl
    return False


def _missing_segments_toast_message(playback_type, video_path):
    """Copy for the 'no segments' notification from current TV/movie source toggles."""
    addon = get_addon()
    if playback_type == "episode":
        loc = addon_get_bool(addon, "tv_use_local_chapter_edl", True) if addon else True
        onl = (
            addon_get_bool(addon, "tv_use_online_segment_lookup", False) if addon else False
        )
        type_word = get_localized(addon, 43008, "episode")
    elif playback_type == "movie":
        loc = addon_get_bool(addon, "movie_use_local_chapter_edl", True) if addon else True
        onl = (
            addon_get_bool(addon, "movie_use_online_segment_lookup", False)
            if addon
            else False
        )
        type_word = get_localized(addon, 43009, "movie")
    else:
        return get_localized(addon, 43005, "No skip segments found for this video.")

    has_sidecar = bool(video_path) and local_sidecar_exists(
        video_path, segment_monitor=monitor
    )

    if not loc and onl:
        if has_sidecar:
            return get_localized(
                addon,
                43010,
                "No online segment data found; local segment data is available for this %s.",
                type_word,
            )
        return get_localized(
            addon, 43011, "No online segment data found for this %s.", type_word
        )

    if loc and not onl:
        return get_localized(
            addon, 43012, "No local segment data found for this %s.", type_word
        )

    if loc and onl:
        return get_localized(
            addon,
            43006,
            "No segments found locally or online for this %s.",
            type_word,
        )

    return get_localized(
        addon, 43007, "No skip segments found for this %s.", type_word
    )

def maybe_save_online_segments_to_sidecars(video_path, segments):
    _maybe_save_online_segments_to_sidecars_impl(
        video_path, segments, monitor
    )


def get_cached_source_segments(path, playback_type):
    return _get_cached_source_segments_impl(
        path,
        playback_type,
        segment_monitor=monitor,
        segment_player=player,
        on_remote_segments_saved=maybe_save_online_segments_to_sidecars,
        on_local_to_online_sync_check=maybe_prompt_sync_local_to_online,
        sidecar_mtime_check_interval=SIDECAR_MTIME_CHECK_INTERVAL,
    )


def parse_and_process_segments(path, current_time=None, playback_type=None):
    try:
        import editor_preload

        editor_preload.preload()  # a video plays: the segment editor is loaded before anyone asks for it
    except Exception:
        pass
    return _parse_and_process_segments_impl(
        path,
        current_time,
        playback_type,
        get_cached_source_segments=get_cached_source_segments,
        segment_monitor=monitor,
        segment_player=player,
        overlap_toast_icon_path=ICON_PATH,
        log_if_changed=log_if_changed,
    )


def _process_deferred_remote_probe_for_playback(video, playback_type):
    if not video or not playback_type:
        return
    try:
        process_deferred_remote_probe(
            monitor,
            video,
            playback_type,
            maybe_save_online_segments_to_sidecars,
            maybe_prompt_sync_local_to_online,
            player,
        )
    except Exception as exc:
        log_service_detail(
            'deferred remote probe apply failed: %s' % exc,
            tag='remote_probe',
        )


log_always('📡 XML-EDL Intro Skipper service started.')
# left behind when the service was stopped in the middle of a sidecar check (an update of the add-on)
xbmc.executebuiltin('ClearProperty(skippy_sidecar_check,home)')
install_marker_keymap(get_addon())
install_editor_keymap(get_addon())
try:
    import marker_overlay

    marker_overlay.start(monitor, get_addon)
except Exception as _overlay_error:
    log_always('Segment marker overlay not started: %s' % _overlay_error)

run_service_main_loop(
    ServiceLoopBindings(
        monitor=monitor,
        player=player,
        check_interval=CHECK_INTERVAL,
        icon_path=ICON_PATH,
        get_video_file=get_video_file,
        skippy_skip_ui_suppression_state=skippy_skip_ui_suppression_state,
        log_if_changed=log_if_changed,
        infer_playback_type=infer_playback_type,
        should_show_missing_file_toast=should_show_missing_file_toast,
        both_segment_sources_disabled_for_playback=_both_segment_sources_disabled_for_playback,
        missing_segments_toast_message=_missing_segments_toast_message,
        parse_and_process_segments=parse_and_process_segments,
        should_suppress_segment_dialog=should_suppress_segment_dialog,
        re_evaluate_segment_jump_points=re_evaluate_segment_jump_points,
        is_nested_segment=is_nested_segment,
        skip_dialog_layout_suffix=_skip_dialog_layout_suffix,
        warm_skip_dialog_skin_textures=warm_skip_dialog_skin_textures,
        process_deferred_remote_probe=_process_deferred_remote_probe_for_playback,
        clear_deferred_remote_probe_state=clear_deferred_remote_probe_state,
    )
)
