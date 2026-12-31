# -*- coding: utf-8 -*-
"""The Studio: Customize Skip Dialog as three panels (settings in six tabs, live preview, about).

It is the classic Customize screen underneath: the draft, what each choice does, the preview and
Save are ``skip_dialog_customize_ui.SkipDialogCustomize``. This class lays the same choices out as
the round-3 mockup does: it catches the name and value the classic screen would write on a row
(``_set_row``), and draws them on its own row slots, grouped in tabs, each row with the control
that suits it (a switch group, a toggle, colour dots, a slider, the nine places, or a value to
step through). Under the preview it says what the row in focus does.
"""

from __future__ import annotations

import os
import re
import threading

import xbmcvfs

import skip_canvas as cv
import skip_design_caps as caps
import studio_presets
import skip_dialog_customize_ui as base
import skip_dialog_presets as sp
import skip_layouts
import skip_studio as st
import studio_busy
from settings_utils import get_localized
from skip_dialog_appearance import (
    FULL_SKIP_PANEL_GROUP_ID,
    SKIP_DIALOG_SCREEN_MARGIN_720,
    card_top_on_screen,
)

MINIMAL_GROUP_ID = 5090
KICKER = "SKIPPY · CUSTOMIZE"

# The rows of each tab, as the row ids of the classic screen. A row shows only while it applies
# (the mode, the layout, what is switched on); a tab holds at most ``st.ROWS`` of them.
# The rows of the classic card, which the Studio no longer has (8.36.7): their settings keep their values.
CARD_ROWS = frozenset((base.ID_CARD, base.ID_FONT, base.ID_FOCUS_STYLE, base.ID_HIDE_CLOSE, base.ID_HIDE_ICONS,
                       base.ID_FOCUS_FRAME, base.ID_COMBINED, base.ID_PLATE, base.ID_MIN_FORMAT, base.ID_MIN_POSITION,
                       base.ID_HEIGHT, base.ID_PROGRESS_STYLE, base.ID_PROGRESS, base.ID_ALL_CAPS, base.ID_HIDE_ENDING,
                       base.ID_SKIP_FORMAT))
# 8.36.7: the rows of the classic card (and its presets) are gone: every design is a drawn one. The card's rows
# stay in the classic Customize screen underneath for a dialog still set to it, which the Studio turns into Stack.
TAB_ROWS = (
    # Look
    (base.ID_STYLE, base.ID_PRESET, base.ID_LOOK, base.ID_MODE, base.ID_PREVIEW_TYPE, base.ID_CORNERS, base.ID_CV_BACKGROUND,
     base.ID_OVERLAY, base.ID_CV_GRADIENT, base.ID_CV_GRADIENT_TYPE, base.ID_CV_PROGRESS,
     base.ID_CV_BAR_EDGES, base.ID_CV_ACCENT, base.ID_BAR_COLOR, base.ID_OPACITY),
    # Layout
    (base.ID_POSITION, base.ID_CV_DISTANCE, base.ID_CV_ZOOM, base.ID_CV_SUBTITLES, base.ID_CV_KICKER, base.ID_CV_NESTED),
    # Text
    (base.ID_CV_SKIP_LABEL, base.ID_CV_TIME, base.ID_DURATION_FORMAT, base.ID_DURATION_CONTENT, base.ID_CV_TEXT_SIZE,
     base.ID_CV_OUTLINE, base.ID_CV_SHADOW),
    # Buttons
    (base.ID_CV_CLOSE, base.ID_CV_ICONS, base.ID_CV_FOCUS),
    # Motion
    (base.ID_APPEAR, base.ID_LEAVE, base.ID_PULSE),
    # Behaviour: what the bar does, the extras, the segments; then Kodi's own dialog (Style Native)
    (base.ID_COUNTDOWN, base.ID_SMOOTH, base.ID_CV_SAVED, base.ID_CV_SCENE, base.ID_OVERLAP) + base.NATIVE_ROW_IDS,
)
# Rows that are a yes / no: drawn as a toggle.
TOGGLE_ROWS = frozenset((
    base.ID_ALL_CAPS, base.ID_HIDE_ENDING, base.ID_OVERLAP, base.ID_HIDE_CLOSE, base.ID_HIDE_ICONS,
    base.ID_FOCUS_FRAME, base.ID_COMBINED, base.ID_PROGRESS, base.ID_COUNTDOWN, base.ID_PULSE,
    base.ID_CV_CLOSE, base.ID_CV_ICONS, base.ID_CV_KICKER, base.ID_CV_NESTED, base.ID_CV_GRADIENT, base.ID_CV_TIME,
    base.ID_CV_SAVED, base.ID_CV_SCENE, base.ID_SMOOTH, base.ID_NATIVE_TOAST, base.ID_NATIVE_OK, base.ID_NATIVE_DURATION,
    base.ID_NATIVE_CLOSE, base.ID_NATIVE_JUMP, base.ID_CV_SUBTITLES,
))
# Rows whose few choices stand side by side: row id -> (draft key, ((stored, string id, English), ...), default)
SEG_ROWS = {
    base.ID_CORNERS: ("skip_canvas_corners", (("Skin", 49149, "Skin"), ("Hard", 49075, "Hard"), ("Rounded", 49076, "Rounded")),
                      "Skin"),
    base.ID_CV_ZOOM: ("skip_canvas_zoom", base.ZOOM_NAMES, "100"),
    base.ID_CV_FOCUS: ("skip_canvas_focus", base.FOCUS_NAMES, "Skip"),
    base.ID_CV_OUTLINE: ("skip_canvas_outline", base.OUTLINE_NAMES, "Medium"),
    base.ID_CV_BACKGROUND: ("skip_canvas_background", base.BACKGROUND_NAMES, "None"),
    base.ID_CV_BAR_EDGES: ("skip_canvas_bar_edges", base.BAR_EDGE_NAMES, "Straight"),
    base.ID_CV_SKIP_LABEL: ("skip_canvas_skip_label", base.SKIP_LABEL_NAMES, "Auto"),
    base.ID_STYLE: ("skip_dialog_type", base.STYLE_NAMES, "Custom"),
    base.ID_NATIVE_FORMAT: ("native_skip_format", base.NATIVE_FORMAT_NAMES, "Skip + Type"),
    base.ID_NATIVE_DUR_FORMAT: ("native_duration_format", base.NATIVE_DUR_FORMAT_NAMES, "1m30s"),
    base.ID_NATIVE_FOCUS: ("native_default_focus", base.NATIVE_FOCUS_NAMES, "Skip"),
}
# Why a row is dimmed: it belongs to the drawn designs, to the classic card, is not built yet, or
# does not go with the choices made (the size, a switch).
WHY = {
    "drawn": (49158, "For the drawn designs: choose a Preset other than Card (legacy) to use it."),
    "card": (49159, "For the classic Card only; the design in use does not have it."),
    "soon": (49160, "Not built for the drawn designs yet."),
    "other": (49163, "Not used with the choices made on this screen."),
    # 8.36.7: what the drawn design in use does not draw (skip_design_caps), and rows that wait on another
    "design": (49310, "Not used by this design: whatever you choose here, it looks the same."),
    "accent": (49311, "Applies while Accent colour is Auto: it decides where that colour comes from (the segment type, "
                      "the look or gold)."),
    "overlay": (49312, "Applies with the Overlay Square or Round."),
    "bottom": (49360, "Applies to a dialog at the bottom of the screen: see Position."),
    "native": (49313, "For Kodi's own dialog: choose Style Native to use it."),
}
GREYED_NOTE = (49314, "Greyed choices are not drawn by this design.")
DEAD_INK = "59FFFFFF"  # a choice the design does not draw: its name, faint
DRAWN_ROWS = frozenset(base.CANVAS_ROW_IDS + (base.ID_LOOK, base.ID_BAR_COLOR, base.ID_OVERLAY, base.ID_APPEAR, base.ID_LEAVE,
                                              base.ID_PULSE))
# Progress: the four choices of the mockup. Line is the design's own way; Off hides it.
PROGRESS_STATES = (("Line", 49113, "Line"), ("Circle", 49114, "Circle"), ("Fill", 49115, "Fill"), ("Off", 49088, "Off"))
# Rows with a strip of pictures under the preview, and a wall of them behind OK
PICTURE_ROWS = {base.ID_PRESET: "preset", base.ID_LOOK: "look"}
# What stays as it is when another design is chosen: where the dialog sits and how large it is
STAYS = ("skip_canvas_place", "skip_canvas_distance", "skip_canvas_zoom", "skip_canvas_text_size")
# Rows with a slider: row id -> (draft key, least, most)
SLIDER_ROWS = {
    base.ID_OPACITY: ("skip_card_opacity", 0, 100),
    base.ID_HEIGHT: ("progress_bar_height", 5, 32),
    base.ID_CV_DISTANCE: ("skip_canvas_distance", 0, base.DISTANCE_MAX),
}
# The preview plays: the dialog comes, counts down this many seconds (as fast as the clock), leaves, and
# after a short rest comes again.
PLAY_SECONDS, PLAY_REST_MS, PLAY_STEP_MS, PLAY_SMOOTH_MS = 9, 900, 250, 40
PLACE_STRING_FIRST = 49138  # the nine places, in the order of skip_canvas.PLACES
# The names the mockup gives a few rows (the classic screen has longer ones)
ROW_NAMES = {
    base.ID_LOOK: (49020, "Look"), base.ID_POSITION: (49151, "Position"), base.ID_MODE: (49152, "Size"),
    base.ID_MIN_POSITION: (49153, "Minimal position"), base.ID_CV_PROGRESS: (49154, "Progress"),
    base.ID_PREVIEW_TYPE: (49164, "Preview segment type"), base.ID_COUNTDOWN: (49168, "Progress countdown"),
}
# What "About this setting" says where the setting has no help of its own
ROW_ABOUT = {
    base.ID_POSITION: (49155, "The corner or edge the dialog sits in; the nine dots are the nine places of a drawn design. "
                              "The classic card knows the four corners."),
    base.ID_MIN_POSITION: (49156, "The corner the Minimal form sits in: it has a position of its own."),
    base.ID_PREVIEW_TYPE: (49167, "The segment type the live preview shows: step through all your types to see each in "
                                  "its own colour and wording. It is for the preview only and is not saved."),
}
# The setting behind a row: its help text is what "About this setting" says.
ROW_KEYS = {
    base.ID_MODE: "skip_dialog_mode", base.ID_PRESET: skip_layouts.KEY_LAYOUT, base.ID_LOOK: skip_layouts.KEY_LOOK,
    base.ID_BAR_COLOR: skip_layouts.KEY_BAR_COLOR, base.ID_OVERLAY: skip_layouts.KEY_OVERLAY,
    base.ID_APPEAR: skip_layouts.KEY_APPEAR, base.ID_LEAVE: skip_layouts.KEY_LEAVE, base.ID_PULSE: skip_layouts.KEY_PULSE,
    base.ID_CORNERS: "skip_canvas_corners", base.ID_CV_CLOSE: "skip_canvas_close", base.ID_CV_ICONS: "skip_canvas_icons",
    base.ID_CV_KICKER: "skip_canvas_kicker", base.ID_CV_NESTED: "skip_canvas_nested",
    base.ID_CV_SHADOW: "skip_canvas_text_shadow", base.ID_CV_TEXT_SIZE: "skip_canvas_text_size",
    base.ID_CV_ZOOM: "skip_canvas_zoom", base.ID_CV_ACCENT: "skip_canvas_accent", base.ID_CV_PROGRESS: "skip_canvas_progress",
    base.ID_CV_GRADIENT: "skip_canvas_overlay_gradient", base.ID_CV_GRADIENT_TYPE: "skip_canvas_gradient",
    base.ID_CV_OUTLINE: "skip_canvas_outline", base.ID_CV_DISTANCE: "skip_canvas_distance",
    base.ID_CV_FOCUS: "skip_canvas_focus", base.ID_CV_TIME: "skip_canvas_time",
    base.ID_CV_SAVED: "skip_canvas_saved", base.ID_CV_SCENE: "skip_canvas_scene",
    base.ID_CV_SUBTITLES: "skip_canvas_subtitles",
    base.ID_STYLE: "skip_dialog_type", base.ID_SMOOTH: "smooth_progress_bar",
    base.ID_NATIVE_TOAST: "native_use_toast", base.ID_NATIVE_OK: "native_toast_show_ok",
    base.ID_NATIVE_FORMAT: "native_skip_format", base.ID_NATIVE_DURATION: "native_show_duration",
    base.ID_NATIVE_DUR_FORMAT: "native_duration_format", base.ID_NATIVE_FOCUS: "native_default_focus",
    base.ID_NATIVE_CLOSE: "native_auto_close", base.ID_NATIVE_JUMP: "native_show_jump_hint",
    base.ID_CV_BACKGROUND: "skip_canvas_background", base.ID_CV_BAR_EDGES: "skip_canvas_bar_edges",
    base.ID_CV_SKIP_LABEL: "skip_canvas_skip_label", base.ID_CARD: "skip_card_style", base.ID_OPACITY: "skip_card_opacity",
    base.ID_HIDE_ENDING: "hide_ending_text", base.ID_FONT: "skip_dialog_font_color",
    base.ID_OVERLAP: "skip_overlapping_segments", base.ID_ALL_CAPS: "skip_dialog_all_caps",
    base.ID_PROGRESS: "show_progress_bar", base.ID_COUNTDOWN: "progress_bar_countdown",
    base.ID_HEIGHT: "progress_bar_height", base.ID_PROGRESS_STYLE: "progress_bar_style",
    base.ID_POSITION: "skip_dialog_position", base.ID_FOCUS_STYLE: "button_focus_style",
    base.ID_SKIP_FORMAT: "skip_button_format", base.ID_HIDE_CLOSE: "hide_close_button",
    base.ID_FOCUS_FRAME: "show_skip_button_focus_texture", base.ID_HIDE_ICONS: "hide_skip_icon",
    base.ID_COMBINED: "compact_full_combined", base.ID_DURATION_FORMAT: "skip_duration_format",
    base.ID_DURATION_CONTENT: "skip_duration_content", base.ID_PLATE: "minimal_button_style",
    base.ID_MIN_FORMAT: "minimal_skip_button_format", base.ID_MIN_POSITION: "minimal_skip_dialog_position",
}
_HELP_IDS = {}


def help_ids(path=None) -> dict:
    """``{setting id: help string id}`` from ``resources/settings.xml`` (read once)."""
    if _HELP_IDS and path is None:
        return _HELP_IDS
    found = {}
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "settings.xml")
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for match in re.finditer(r"<setting\b[^>]*>", text):
            tag = match.group(0)
            sid, helped = re.search(r'\bid="([^"]+)"', tag), re.search(r'\bhelp="(\d+)"', tag)
            if sid and helped:
                found[sid.group(1)] = int(helped.group(1))
    except OSError:
        pass
    _HELP_IDS.update(found)
    return found


def tab_rows(draft) -> list:
    """For every tab, the classic row ids it shows for this draft."""
    shown = set(base.customize_nav_ids(draft)) | set(base.customize_picker_ids(draft))
    layout_now = base.draft_layout(draft)
    if base.ID_PROGRESS_STYLE in shown or (layout_now is not None and draft.get("show_progress_bar", True)):
        shown.add(base.ID_SMOOTH)  # every design that shows a bar (8.36.3: the drawn ones too)
    if layout_now is not None and getattr(layout_now, "canvas", False):
        shown.add(base.ID_OPACITY)  # Card opacity: the panel of a drawn design too (8.36.3)
    layout = base.draft_layout(draft)
    if layout is not None:
        # rows of the Studio only
        shown.update((base.ID_BAR_COLOR, base.ID_OVERLAY, base.ID_APPEAR, base.ID_LEAVE, base.ID_PULSE))
    if layout is not None and getattr(layout, "canvas", False):
        # a drawn design: its own rows, and the bar switch
        shown.update(base.CANVAS_ROW_IDS + (base.ID_PROGRESS,))
        shown.discard(base.ID_PROGRESS)  # Off is one of the four choices of Progress there
        if not draft.get("skip_canvas_overlay_gradient"):
            shown.discard(base.ID_CV_GRADIENT_TYPE)
        # the time on Skip has its own switch there; its format and content go with it, whatever the button says
        if draft.get("skip_canvas_time", True):
            shown.update((base.ID_DURATION_FORMAT, base.ID_DURATION_CONTENT))
        else:
            shown.difference_update((base.ID_DURATION_FORMAT, base.ID_DURATION_CONTENT))
    return [[cid for cid in ids if cid in shown] for ids in TAB_ROWS]


def drop_card(draft) -> None:
    """8.36.7: the classic card is gone from the Studio: a draft still on it (a stored dialog, a saved preset of
    the card) is the Stack card, which is what it looks like most. Kodi's own dialog (Style Native) stays."""
    if draft is not None and base.draft_layout(draft) is None:
        draft[skip_layouts.KEY_LAYOUT] = skip_layouts.DEFAULT_LAYOUT


def is_native(draft) -> bool:
    return str((draft or {}).get("skip_dialog_type") or "Custom") == "Native"


def native_rows(draft) -> set:
    """The Native style's rows that apply: as the settings page had them, by their switches."""
    if not is_native(draft):
        return set()
    toast = bool(draft.get("native_use_toast", True))
    rows = {base.ID_NATIVE_TOAST, base.ID_NATIVE_FORMAT, base.ID_NATIVE_DURATION, base.ID_NATIVE_JUMP}
    rows |= {base.ID_NATIVE_OK} if toast else {base.ID_NATIVE_FOCUS, base.ID_NATIVE_CLOSE}
    if draft.get("native_show_duration", True):
        rows.add(base.ID_NATIVE_DUR_FORMAT)
    return rows


def tab_rows_all(draft) -> list:
    """For every tab, all its rows as ``(row id, why)``: ``why`` is empty for a row that applies, else
    the reason it is dimmed (a key of ``WHY``). Nothing is left out, so a tab looks the same whatever
    the design: only what can be changed differs."""
    used = tab_rows(draft)
    layout = base.draft_layout(draft)
    drawn = layout is not None and bool(getattr(layout, "canvas", False))
    native = is_native(draft)
    natives = native_rows(draft)
    out = []
    for ids, live in zip(TAB_ROWS, used):
        rows = []
        for cid in ids:
            if cid == base.ID_STYLE:
                why = ""
            elif cid in base.NATIVE_ROW_IDS:
                why = "" if cid in natives else ("native" if not native else "other")
            elif native:
                why = "other"  # Kodi's own dialog: only the style and its own rows apply
            elif cid in live:
                why = caps.reason(draft, cid) if drawn else ""  # what the drawn design does not draw (8.36.7)
            elif cid in DRAWN_ROWS:
                why = "drawn" if layout is None else "other"
            else:
                why = "card" if layout is not None else "other"
            rows.append((cid, why))
        out.append(rows)
    return out


scroll_for = st.scroll_for


def first_tab_with_rows(rows, wanted) -> int:
    """``wanted`` when that tab has rows, else the nearest tab that has."""
    if rows[wanted]:
        return wanted
    for index, ids in enumerate(rows):
        if ids:
            return index
    return 0


def next_tab(rows, current, delta) -> int:
    """The next tab with rows in a direction (wrapping); ``current`` when there is no other."""
    count = len(rows)
    for step in range(1, count + 1):
        index = (current + delta * step) % count
        if rows[index]:
            return index
    return current


def mode_choices(addon) -> list:
    """``[(stored, shown)]`` of the three sizes, for the switch row. A choice has room for one word,
    so "Compact Full" is shown by its first."""
    return [(m, (base._pair_label(base.MODE_LABELS, m) or m).split()[0]) for m in base.MODES]


def progress_state(draft) -> str:
    """Which of the four Progress choices a draft shows."""
    if not draft.get("show_progress_bar", True):
        return "Off"
    stored = skip_layouts.normalize_choice(draft.get("skip_canvas_progress"), cv.PROGRESS, "Auto")
    return stored if stored in ("Circle", "Fill") else "Line"


def set_progress_state(draft, state) -> None:
    draft["show_progress_bar"] = state != "Off"
    if state != "Off":
        draft["skip_canvas_progress"] = "Auto" if state == "Line" else state


def place_of(draft, minimal=False) -> str:
    """The place (one of nine) a draft puts the dialog at."""
    if minimal:
        return cv.place_name(draft.get("minimal_skip_dialog_position"))
    return cv.place_name(draft.get("skip_canvas_place") or draft.get("skip_dialog_position"))


def nearest_corner(place) -> str:
    """The corner the classic card would use for a place: a drawn design knows nine, the card four."""
    place = cv.place_name(place)
    return ("Top" if place.startswith("Top") else "Bottom") + ("Left" if "Left" in place else "Right")


def own_keys() -> list:
    """The settings behind the rows of the Studio that a preset keeps, but for the design, its look and its place."""
    kept = sp.whole_defaults()
    keys = {ROW_KEYS[cid] for rows in TAB_ROWS for cid in rows if cid in ROW_KEYS} | {"show_progress_bar"}
    return sorted(key for key in keys if key in kept and key not in (
        skip_layouts.KEY_LAYOUT, skip_layouts.KEY_LOOK, "skip_canvas_place", "skip_canvas_distance"))


class SkipStudio(studio_presets.StudioPresets, base.SkipDialogCustomize):
    KEY_DESIGN = skip_layouts.KEY_LAYOUT
    EXPORT_PREFIX = "skippy-presets"

    def __init__(self, *args, **kwargs):
        super(SkipStudio, self).__init__(*args, **kwargs)
        self._tab = 0
        self._cells = {}  # classic row id -> (name, value)
        self._rows = []  # classic row ids on screen, in slot order
        self._all = []  # every row of the open tab: (row id, why it is dimmed or "")
        self._scroll = 0
        self._tab_rows = [[] for _ in st.TABS]
        self._props = {}  # what is written on the window: a property is only set when it changes
        self._title = None  # (control, text) of the large title
        self._about_for = None
        drop_card(self._draft)
        drop_card(self._original)  # Reset goes back to what is stored, as the Studio shows it
        self._came_from = self._p_saved_name()  # saving again offers its name

    # ----------------------------------------------------------------- set-up
    def onInit(self):
        from addon_skin_resolution import FULL_SKIP_PROBE_ID, reconcile_window_xml_skin_resolution

        import time

        marks = [("start", time.time())]
        self.setProperty("st_loading", get_localized(self.addon, 49315, "Loading…"))  # the capsule shown until drawn
        asked = getattr(self, "_skin_resolution", None)
        locked = reconcile_window_xml_skin_resolution(self, asked, control_ids=(FULL_SKIP_PROBE_ID,))
        marks.append(("resolution", time.time()))
        if locked != asked:
            self._skin_resolution = locked
        addon = self.addon
        suffix = "720" if str(self._skin_resolution).startswith("720") else "1080"
        self._props, self._title, self._about_for = {}, None, None
        self._prop("st_well", "st_well_%s.png" % suffix)
        self._prop("st_chip", "st_chip_%s.png" % suffix)
        self._prop("st_kicker", KICKER)
        self._prop("st_hint", get_localized(addon, *studio_presets.HINT))
        self._prop("st_tag", get_localized(addon, 49027, "LIVE PREVIEW"))
        for index, (sid, text) in enumerate(zip(st.TAB_LABEL_IDS, st.TAB_LABELS)):
            name = get_localized(addon, sid, text)
            self._prop("st_tab%d" % index, name)
            self._set_button(st.tab_id(index), name)
        self._label_foot()
        marks.append(("labels", time.time()))
        self._load_fanart()
        marks.append(("fanart", time.time()))
        # a drawn design is not drawn standing still here: the thread started below plays it at once, and two
        # drawings one after the other showed as a blink
        self._opening = True
        try:
            self.refresh_mockup()
        finally:
            self._opening = False
            studio_busy.hide()  # drawn: the spinner shown while it opened goes
            self.setProperty("st_ready", "true")  # and the Studio's own Loading capsule (8.36.7)
        marks.append(("rows and preview", time.time()))
        self._focus(st.row_id(0))
        self._update_about()
        marks.append(("focus", time.time()))
        try:
            import xbmc

            xbmc.log("[service.skippy] Skip Studio opened: %s" % ", ".join(
                "%s %d ms" % (what, (when - marks[index][1]) * 1000) for index, (what, when) in enumerate(marks[1:])), xbmc.LOGINFO)
        except Exception:
            pass
        self._playing = True
        threading.Thread(target=self._play_preview, name="skippy-studio-preview", daemon=True).start()

    # ------------------------------------------------------- the preview plays
    def _play_preview(self):
        """Show the drawn design the way it will be seen: it appears, its countdown and its bar run, it
        beats in its last seconds if Pulse is on, it leaves, and then it comes again."""
        import xbmc

        import preview_art
        import skip_canvas_dialog as cvd

        monitor = xbmc.Monitor()

        def rest(ms) -> bool:
            return monitor.waitForAbort(ms / 1000.0) or not getattr(self, "_playing", False)

        while getattr(self, "_playing", False):
            canvas, show = getattr(self, "_mock_canvas", None), getattr(self, "_mock_show", None)
            if canvas is None or show is None or not self._is_canvas():
                if rest(500):
                    return
                continue
            options, texts, heading, kicker = show
            try:
                # hidden, drawn afresh with its motion, then shown: Appears plays
                for name in ("ready", "out", "pulse", "done"):
                    self.setProperty("cv_mock_" + name, "")
                with self._mock_lock():
                    if getattr(self, "_mock_show", None) is not show:
                        continue  # a choice changed meanwhile: play the new one
                    preview_art.fill(texts)
                    canvas.draw(options, texts, animate=True)
                self.setProperty("cv_mock_ready", "true")
                # 8.36.7: the bar runs as the dialog's will. Smooth: it glides (a frame every 40 ms); off: it moves
                # on whole steps, about once a second, as on a segment of a minute or two. Countdown: it empties.
                smooth = bool(self._draft.get("smooth_progress_bar", True))
                countdown = bool(self._draft.get("progress_bar_countdown", False))
                step_ms = PLAY_SMOOTH_MS
                steps = int(PLAY_SECONDS * 1000 / step_ms)
                for step in range(steps + 1):
                    if rest(step_ms):
                        return
                    if getattr(self, "_mock_show", None) is not show or preview_art.came_late(texts):
                        break  # the preview was drawn again for a new choice; it stands still until the next round
                    left = PLAY_SECONDS * (1.0 - step / float(steps))
                    done = step / float(steps) if smooth else int(step * step_ms / 1000.0) / float(PLAY_SECONDS)
                    with self._mock_lock():
                        canvas.set_percent(100.0 * ((1.0 - done) if countdown else done))
                        cvd.tick(canvas, heading, kicker, "%d:%02d" % divmod(int(round(left)), 60), left)
                    self.setProperty("cv_mock_pulse", "true" if options.pulse and left <= cv.PULSE_SECONDS else "")
                else:
                    self.setProperty("cv_mock_pulse", "")
                    if canvas.ends_apart:  # what the design does when Skip is pressed
                        self.setProperty("cv_mock_done", "true")
                        if rest(cv.DONE_MS):
                            return
                    self.setProperty("cv_mock_out", "true")  # Leaves plays
                    if rest(canvas.leave_ms + PLAY_REST_MS):
                        return
                    continue
                if rest(1200):
                    return
            except Exception:
                if rest(1000):
                    return

    def _stop_preview(self):
        self._playing = False

    def _save_and_close(self):
        self._stop_preview()
        super(SkipStudio, self)._save_and_close()

    def _cancel_and_close(self):
        self._stop_preview()
        super(SkipStudio, self)._cancel_and_close()

    def _prop(self, name, value):
        value = "" if value is None else str(value)
        # a property that was never written is empty already: writing "" to it would only cost a call
        if self._props.get(name, "") != value:
            self._props[name] = value
            if self._batch is not None:
                self._batch[name] = value  # written with the rest of the drawing, side by side
            else:
                self.setProperty(name, value)

    _batch = None

    def _draw(self):
        """Draw the rows. Every call into Kodi waits for a frame on a slow box, and a screen of rows is a few
        hundred window properties: written one after the other, the Studio filled from top to bottom over
        several seconds. They are collected and written side by side."""
        import skip_canvas_draw as cvdraw

        import time

        started = time.time()
        self._batch = {}
        try:
            self._draw_rows()
        finally:
            batch, self._batch = self._batch, None
            built = time.time()
            cvdraw._side_by_side([(self.setProperty, pair) for pair in batch.items()])
            if len(batch) > 20:
                try:
                    import xbmc

                    xbmc.log("[service.skippy] Studio rows drawn: %d properties, built in %d ms, written in %d ms"
                             % (len(batch), (built - started) * 1000, (time.time() - built) * 1000), xbmc.LOGINFO)
                except Exception:
                    pass

    def _set_button(self, cid, text):
        ctrl = self._ctrl(cid)
        if ctrl:
            try:
                ctrl.setLabel(text)
            except Exception:
                pass

    def _load_fanart(self):
        ctrl = self._ctrl(st.ID_FANART)
        if not ctrl or not self.addon:
            return
        path = os.path.join(self.addon.getAddonInfo("path") or "", "fanart.png")
        if xbmcvfs.exists(path):
            try:
                ctrl.setImage(path)
            except Exception:
                pass

    def _focus(self, cid):
        try:
            self.setFocusId(cid)
        except Exception:
            pass

    def _is_canvas(self) -> bool:
        layout = base.draft_layout(self._draft)
        return layout is not None and bool(getattr(layout, "canvas", False))

    # -------------------------------------------- what the classic screen calls
    def _set_row(self, cid, name, value):
        self._cells[cid] = (str(name), str(value))

    def _layout_left_pane(self):
        return  # the rows are drawn once their names and values are known (_refresh_row_labels)

    def _refresh_row_labels(self):
        super(SkipStudio, self)._refresh_row_labels()
        self._draw()

    def refresh_mockup(self):
        drop_card(self._draft)
        # the preview of a drawn design always has a segment inside another, so that the Nested line
        # switch shows what it does; the classic card follows the overlap setting, as before
        self._preview_nested = True if self._is_canvas() else None
        super(SkipStudio, self).refresh_mockup()
        self._place_on_screen()
        kind = base.display_segment_label(getattr(self, "_preview_type", base.MOCK_SEGMENT_LABEL))
        self._prop("st_tag0", "·   %s" % kind)

    # --------------------------------------------- presets (see studio_presets.py)
    def _p_designs(self):
        # the classic card is no longer one of the designs (8.36.7)
        return [name for name in skip_layouts.LAYOUTS if name != skip_layouts.LAYOUT_CARD]

    def _p_design(self):
        return skip_layouts.normalize_layout(self._draft.get(skip_layouts.KEY_LAYOUT))

    def _p_design_name(self, design):
        return dict(skip_layouts.LAYOUT_NAMES)[design]

    def _p_look(self):
        return skip_layouts.normalize_look(self._draft.get(skip_layouts.KEY_LOOK))

    def _p_set_look(self, look):
        # the bar goes with the look (its own colour, or the segment type's), unless another colour was chosen for it
        draft, now = self._draft, self._p_look()
        if skip_layouts.normalize_bar_color(draft.get(skip_layouts.KEY_BAR_COLOR)) == sp.bar_of(now):
            draft[skip_layouts.KEY_BAR_COLOR] = sp.bar_of(look)
        draft[skip_layouts.KEY_LOOK] = look

    def _p_tile(self, design, look):
        return {"thumb": skip_layouts.thumb(design, look)}

    def _p_drawn(self):
        return dict({key: value for key, value in sp.DESIGN_DEFAULTS.items() if key not in STAYS},
                    **{skip_layouts.KEY_OVERLAY: skip_layouts.OVERLAY_AUTO, "show_progress_bar": True})

    def _p_plain(self):
        plain = dict(sp.whole_defaults(), **{"skip_dialog_mode": "Full", skip_layouts.KEY_BAR_COLOR: sp.bar_of(self._p_look())})
        return {key: plain[key] for key in own_keys()}

    def _p_part(self, draft):
        return sp.snapshot(draft)

    def _p_changed(self):
        return base.draft_setting_payload(self._draft) != base.draft_setting_payload(self._original)

    def _p_native(self):
        return is_native(self._draft)

    def _p_facts(self):
        addon, draft = self.addon, self._draft
        size = sp.mode_name(draft.get("skip_dialog_mode"))
        return [self._p_design_name(self._p_design()), dict(skip_layouts.LOOK_NAMES)[self._p_look()],
                dict(mode_choices(addon)).get(size, size),
                get_localized(addon, PLACE_STRING_FIRST + cv.PLACES.index(place_of(draft)), place_of(draft))]

    def _p_saved(self):
        return sp.saved_presets()

    def _p_saved_name(self):
        presets = sp.saved_presets()
        found = sp.detect_preset(self._draft, [(name, values, False) for name, values in presets])
        if not found and self._p_design() == skip_layouts.DEFAULT_LAYOUT and not is_native(self._draft):
            # a preset of the classic card is a Stack card here: the draft has it when loading it changes nothing
            for name, values in presets:
                if not sp.layout_values(values) and self._p_part(self._p_given(values)) == self._p_part(self._draft):
                    return name
        return found or ""

    def _p_given(self, values) -> dict:
        """The draft as it would be with a saved preset."""
        kept, self._draft = self._draft, dict(self._draft)
        try:
            self._p_apply(values)
            return self._draft
        finally:
            self._draft = kept

    def _p_apply(self, values):
        """The whole preset: an option that did not exist when it was saved is as the design was drawn, not as the
        dialog before it had it."""
        draft = self._draft
        draft["skip_dialog_type"] = "Custom"  # a preset is Skippy's own dialog
        draft[skip_layouts.KEY_LOOK] = sp.layout_values(values).get(skip_layouts.KEY_LOOK) or skip_layouts.DEFAULT_LOOK
        draft.update(self._p_plain())
        sp.apply_preset(draft, values)
        drop_card(self._draft)

    def _p_store(self, name):
        return sp.save_user_preset(name, self._draft)

    def _p_forget(self, name):
        return sp.delete_user_preset(name)

    def _p_reserved(self):
        return sp.reserved_names()

    def _p_most(self):
        return sp.MAX_USER_PRESETS

    def _p_export(self):
        return sp.export_user_presets()

    def _p_import(self, blob):
        return sp.merge_user_presets_from_backup(blob)

    def _p_refresh(self):
        self.refresh_mockup()

    def _offer_preset(self):
        return  # Save has asked for the name already

    # ------------------------------------------------------------ the preview
    def _mock_stage(self):
        """The small screen of the Studio's live preview: its corner and its zoom."""
        left, top = st.screen_origin()
        return self._sc(left), self._sc(top), st.SCREEN_ZOOM

    def _place_on_screen(self):
        """The classic screen puts the card and the chip in its own small stage; here they sit on
        the whole (small) screen, where the real dialog would be."""
        settings = base.DictSettingsReader(self._draft)
        sc = self._sc
        margin = SKIP_DIALOG_SCREEN_MARGIN_720
        for group_id, key, fallback_w, fallback_h, home_top in (
            (FULL_SKIP_PANEL_GROUP_ID, "skip_dialog_position", 430, 100, 620),
            (MINIMAL_GROUP_ID, "minimal_skip_dialog_position", 120, 46, 674),
        ):
            group = self._ctrl(group_id)
            if not group:
                continue
            corner = settings.get_text(key, "BottomRight")
            try:
                width = int(group.getWidth()) or sc(fallback_w)
                height = int(group.getHeight()) or sc(fallback_h)
            except Exception:
                width, height = sc(fallback_w), sc(fallback_h)
            if group_id == FULL_SKIP_PANEL_GROUP_ID:
                width = int(getattr(self, "_skip_panel_w", width))
            left = sc(margin) if "Left" in corner else sc(st.CANVAS_W - margin) - width
            top = 0 if "Top" in corner else card_top_on_screen(sc(home_top), height, sc(st.CANVAS_H), sc(margin))
            try:
                group.setPosition(int(left), int(top))
            except Exception:
                pass

    # ---------------------------------------------------------------- drawing
    def _draw_title(self, text):
        """The large title, at the mockup's size: a label of the skin's nearest font, zoomed the rest."""
        if self._title and self._title[1] == text:
            return
        import xbmcgui

        import skip_canvas_draw as cvdraw

        if self._title:
            try:
                self.removeControl(self._title[0])
            except Exception:
                pass
            self._title = None
        try:
            left, top = self._sc(st.PANEL[0] + st.PAD), self._sc(st.TITLE_TOP)
            width, height = self._sc(st.PANEL[2] - 2 * st.PAD), self._sc(st.TITLE_H)
            font, percent, wrap = cvdraw.pick_font(cvdraw.read_fonts(), self._sc(st.TITLE_SIZE), True)
            zoom = percent / 100.0
            shown = "[B]%s[/B]" % text if wrap else text
            control = xbmcgui.ControlLabel(left, int(round(top + height / 2.0 - height / zoom / 2.0)), int(width / zoom),
                                           int(height / zoom), shown, font=font, textColor="FFFFFFFF", alignment=0x4)
            self.addControl(control)
            if abs(zoom - 1.0) > 1e-3:
                control.setAnimations([("conditional", "effect=zoom start=%.3f end=%.3f center=%d,%d time=0 condition=true"
                                        % (percent, percent, left, int(top + height / 2.0)))])
            self._title = (control, text)
        except Exception:
            self._title = None

    def _row_view(self, cid) -> dict:
        """How a row is drawn: its kind and what its control shows."""
        addon, draft = self.addon, self._draft
        name, value = self._cells.get(cid, ("", ""))
        if cid in ROW_NAMES:
            name = get_localized(addon, *ROW_NAMES[cid])
        view = {"name": name, "kind": "pick", "value": value, "seg": [], "on": -1, "toggle": "", "dots": [], "dot": -1,
                "share": None, "place": ""}
        if cid == base.ID_PRESET:
            view["value"] = "‹  %s  ›" % self._preset_text()
        elif cid == base.ID_MODE:
            pairs = mode_choices(addon)
            stored = sp.mode_name(draft.get("skip_dialog_mode"))
            view.update(kind="seg", seg=[shown for _stored, shown in pairs],
                        on=[s for s, _n in pairs].index(stored) if stored in [s for s, _n in pairs] else -1)
        elif cid in SEG_ROWS:
            key, names, default = SEG_ROWS[cid]
            values = [row[0] for row in names]
            stored = skip_layouts.normalize_choice(draft.get(key), values, default)
            view.update(kind="seg", seg=[get_localized(addon, sid, english) for _v, sid, english in names],
                        on=values.index(stored))
        elif cid == base.ID_CV_PROGRESS:
            states = [row[0] for row in PROGRESS_STATES]
            dead = caps.dead_choices(draft, cid)
            view.update(kind="seg", seg=[("[COLOR %s]%s[/COLOR]" % (DEAD_INK, get_localized(addon, sid, english)))
                                         if value in dead else get_localized(addon, sid, english)
                                         for value, sid, english in PROGRESS_STATES],
                        on=states.index(progress_state(draft)))
        elif cid in TOGGLE_ROWS:
            view.update(kind="toggle", toggle="on" if value == base._yes_no(addon, True) else "off")
        elif cid == base.ID_CV_ACCENT:
            import skip_canvas_dialog as cvd

            names = [row[0] for row in cvd.ACCENTS]
            stored = skip_layouts.normalize_choice(draft.get("skip_canvas_accent"), names, "Auto")
            view.update(kind="swatch", dot=names.index(stored),
                        dots=[("st_dot.png", argb) if argb else ("st_dot_auto.png", "FFFFFFFF") for _n, argb in cvd.ACCENTS])
        elif cid in SLIDER_ROWS:
            key, least, most = SLIDER_ROWS[cid]
            try:
                number = float(draft.get(key))
            except (TypeError, ValueError):
                number = float(least)
            view.update(kind="slider", share=(number - least) / float(most - least))
            if cid == base.ID_OPACITY and "%" not in value:
                view["value"] = "%s %%" % value
        elif cid in (base.ID_POSITION, base.ID_MIN_POSITION):
            minimal = cid == base.ID_MIN_POSITION
            place = place_of(draft, minimal) if (minimal or self._is_canvas()) else nearest_corner(place_of(draft))
            index = cv.PLACES.index(place)
            view.update(kind="pos", place=str(index), value=get_localized(addon, PLACE_STRING_FIRST + index, place))
        else:
            view["value"] = "‹  %s  ›" % value
        return view

    def _draw_rows(self):
        if self._listing:
            self._draw_list()
            return
        addon, draft = self.addon, self._draft
        everything = tab_rows_all(draft)
        self._tab_rows = [[cid for cid, _why in rows] for rows in everything]
        self._tab = first_tab_with_rows(self._tab_rows, self._tab)
        self._all = everything[self._tab]
        self._scroll = scroll_for(self._scroll, self._scroll, len(self._all), st.ROWS)
        self._rows = [cid for cid, _why in self._all[self._scroll: self._scroll + st.ROWS]]
        why = dict(self._all)
        self._prop("st_more", "%d – %d / %d" % (self._scroll + 1, self._scroll + len(self._rows), len(self._all))
                   if len(self._all) > st.ROWS else "")
        self._prop("st_tab", str(self._tab))
        self._draw_title("%s %s" % (get_localized(addon, 49147, "Skip dialog"), self._props.get("st_tab%d" % self._tab, "").lower()))
        for index in range(len(st.TABS)):
            tab = self._ctrl(st.tab_id(index))
            if tab:
                try:
                    tab.setEnabled(bool(self._tab_rows[index]))
                except Exception:
                    pass
        for slot in range(st.ROWS):
            cid = self._rows[slot] if slot < len(self._rows) else None
            self._draw_slot(slot, self._row_view(cid) if cid else studio_presets.EMPTY_VIEW, cid is not None,
                            bool(cid and why.get(cid)))
        self._about_for = None
        self._update_about()

    def _place_slider(self, slot, share):
        track = st.slider_box(slot)
        fill, knob = self._ctrl(st.ID_SLIDER_FILL + slot), self._ctrl(st.ID_SLIDER_KNOB + slot)
        share = max(0.0, min(1.0, float(share)))
        try:
            if fill:
                fill.setWidth(max(1, self._sc(int(round(track[2] * share)))))
            if knob:
                knob.setPosition(self._sc(st.knob_left(slot, share)), self._sc(track[1] + track[3] // 2 - st.KNOB // 2))
        except Exception:
            pass

    def about_text(self, cid) -> str:
        """What "About this setting" says for a row of the classic screen."""
        addon = self.addon
        name = self._cells.get(cid, ("", ""))[0]
        if cid in ROW_NAMES:
            name = get_localized(addon, *ROW_NAMES[cid])
        why = dict(self._all).get(cid, "")
        if why:
            body = get_localized(addon, *WHY[why])
        elif caps.dead_choices(self._draft, cid):
            body = "%s %s" % (self._row_help(cid), get_localized(addon, *GREYED_NOTE))
        elif cid in ROW_ABOUT:
            body = get_localized(addon, *ROW_ABOUT[cid])
        else:
            sid = help_ids().get(ROW_KEYS.get(cid, ""))
            body = get_localized(addon, sid, "") if sid else ""
            if body.strip().lower() == self._cells.get(cid, ("", ""))[0].strip().lower():
                body = ""  # a help text that only repeats the name says nothing
        return ("[B]%s[/B]   %s" % (name, body)).strip() if name else body

    def _row_help(self, cid) -> str:
        sid = help_ids().get(ROW_KEYS.get(cid, ""))
        return get_localized(self.addon, sid, "") if sid else ""

    def _update_about(self):
        """The panel under the preview follows the focus: pictures on the Preset and Look rows, else the help of the row."""
        if self._listing:
            return
        slot = self._row_slot(self._focus_id())
        cid = self._rows[slot] if slot is not None else None
        if cid == self._about_for and self._about_for is not None:
            return
        self._about_for = cid
        if cid in PICTURE_ROWS and not dict(self._all).get(cid):
            self._show_strip(PICTURE_ROWS[cid])
        else:
            self._show_about(self._foot_text(self._focus_id()) if cid is None else self.about_text(cid))

    # ------------------------------------------------------------- navigation
    def _row_slot(self, cid):
        try:
            index = int(cid) - st.ID_ROW_FIRST
        except (TypeError, ValueError):
            return None
        return index if 0 <= index < len(self._rows) else None

    def _show_row(self, index):
        """Bring row ``index`` of the open tab on screen (scrolling when it is not) and give it the focus."""
        scroll = scroll_for(index, self._scroll, len(self._all), st.ROWS)
        if scroll != self._scroll:
            self._scroll = scroll
            self._draw()
        self._focus(st.row_id(index - self._scroll))

    def _move(self, delta):
        """Up / Down: the open tab, its rows (a long tab scrolls), then the three buttons."""
        if self._listing:
            self._list_move(delta)
            return
        cid = self._focus_id()
        count = len(self._all)
        slot = self._row_slot(cid)
        if slot is not None:
            index = self._scroll + slot + delta
            if index < 0:
                self._focus(st.tab_id(self._tab))
            elif index >= count:
                self._focus(st.ID_SAVE)
            else:
                self._show_row(index)
        elif cid in (st.ID_SAVE, st.ID_LOAD, st.ID_RESET):
            if delta < 0 and count:
                self._show_row(count - 1)
            else:
                self._focus(st.tab_id(self._tab))
        else:  # a tab
            if delta > 0 and count:
                self._show_row(0)
            else:
                self._focus(st.ID_SAVE)
        self._update_about()

    def _side(self, delta):
        """Left / Right: another tab, another choice of the row, or another of the three buttons."""
        if self._listing:
            self._list_side(delta)
            return
        cid = self._focus_id()
        foot = (st.ID_SAVE, st.ID_LOAD, st.ID_RESET)
        if cid in foot:
            self._focus(foot[(foot.index(cid) + delta) % len(foot)])
            return
        if st.ID_TAB_FIRST <= cid < st.ID_TAB_FIRST + len(st.TABS):
            self._open_tab(next_tab(self._tab_rows, self._tab, delta))
            return
        slot = self._row_slot(cid)
        if slot is not None:
            self._change(self._rows[slot], delta)

    def _change(self, row, delta):
        """Step a row's choice. A choice can add or remove rows (a layout hides the card's rows), so the
        focus goes back to the row that was changed, wherever it now is."""
        draft = self._draft
        if dict(self._all).get(row):
            return  # dimmed: it does not apply to the design in use
        if row == base.ID_CV_PROGRESS:
            # the next choice the design draws (a greyed one looks like another: it is passed over)
            states = [state for state, _sid, _name in PROGRESS_STATES]
            dead = caps.dead_choices(draft, row)
            index = states.index(progress_state(draft))
            for _ in states:
                index = (index + delta) % len(states)
                if states[index] not in dead:
                    break
            set_progress_state(draft, states[index])
            self.refresh_mockup()
        elif row in PICTURE_ROWS:
            self._step_choice(PICTURE_ROWS[row], delta)
            self.refresh_mockup()
        elif row == base.ID_POSITION and self._is_canvas():
            place = cv.PLACES[(cv.PLACES.index(place_of(draft)) + delta) % len(cv.PLACES)]
            draft["skip_canvas_place"] = place
            draft["skip_dialog_position"] = nearest_corner(place)
            self.refresh_mockup()
        else:
            self._nudge(row, delta)
            if row == base.ID_POSITION:
                draft["skip_canvas_place"] = ""  # the card knows the four corners only
        everything = [cid for cid, _why in self._all]
        if row in everything:
            self._show_row(everything.index(row))
        elif self._rows:
            self._show_row(0)
        self._update_about()

    def _open_tab(self, index):
        self._tab = index
        self._scroll = 0
        self._draw()
        self._focus(st.tab_id(self._tab))
        self._update_about()

    def onFocus(self, controlId):
        if self._listing:
            self._list_focus(controlId)
        else:
            self._update_about()

    def onClick(self, controlId):
        try:
            cid = int(controlId)
        except (TypeError, ValueError):
            return
        if self._listing:
            self._list_click(cid)
        elif cid == st.ID_SAVE:
            self._save()
        elif cid == st.ID_LOAD:
            self._open_list()
        elif cid == st.ID_RESET:
            self._draft = dict(self._original)
            self._came_from, self._loaded_part = self._p_saved_name(), None
            self.refresh_mockup()
        elif st.ID_TAB_FIRST <= cid < st.ID_TAB_FIRST + len(st.TABS):
            if self._tab_rows[cid - st.ID_TAB_FIRST]:
                self._open_tab(cid - st.ID_TAB_FIRST)
        else:
            slot = self._row_slot(cid)
            if slot is None:
                return
            row = self._rows[slot]
            if row in PICTURE_ROWS and not dict(self._all).get(row):
                self._open_wall(PICTURE_ROWS[row])
                self.refresh_mockup()
                self._show_row([cid for cid, _why in self._all].index(row))
            else:
                self._change(row, 1)

    def onAction(self, action):
        aid = action.getId()
        if aid in base._CANCEL_ACTIONS:
            if self._listing:
                self._close_list(False)
            else:
                self._cancel_and_close()
        elif aid == base._MOVE_DOWN:
            self._move(1)
        elif aid == base._MOVE_UP:
            self._move(-1)
        elif aid in (base._MOVE_LEFT, base._MOVE_RIGHT):
            self._side(1 if aid == base._MOVE_RIGHT else -1)


def show_skip_studio(draft=None, original=None) -> bool:
    """Open the Studio. ``draft`` previews unsaved values (a preset); ``original`` is what is stored."""
    addon = base.with_pending(base.get_addon())
    if not addon:
        return False
    kwargs = {"addon": addon}
    if draft is not None:
        kwargs["draft"] = draft
        kwargs["original"] = original or base.load_skip_dialog_draft(addon)
    studio_busy.show()  # from any way in (settings, a preset): the spinner until it is drawn
    studio_presets.drop_old_pictures()
    try:
        dialog = SkipStudio(st.XML, addon.getAddonInfo("path"), "default", **kwargs)
        dialog.doModal()
    finally:
        studio_busy.hide()
    saved = bool(getattr(dialog, "_saved", False))
    del dialog
    return saved
