# -*- coding: utf-8 -*-
"""Generate resources/settings.xml in Kodi settings version=\"1\" format."""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from next_episode_look import (  # noqa: E402
    FOLLOW_LOOK,
    KEY_ALL_CAPS,
    KEY_BAR_STYLE,
    KEY_CARD_OPACITY,
    KEY_FOCUS_STYLE,
    KEY_HEADING_COLOR,
    KEY_TEXT_COLOR,
    LOOK_CHOICES,
    LOOK_DEFAULT,
    LOOK_LABELS,
    override_pairs,
)

import skip_dialog_card  # noqa: E402
import next_layouts  # noqa: E402
import skip_layouts  # noqa: E402
import skippy_modal_style  # noqa: E402

ADDON_ID = "service.skippy"

# --- helpers for legacy labelenum orientation ---
# Type A: values="|" are DISPLAY, optionvalues="|" are STORED (getSetting returns these)


def enum_a(display_pipe: str, stored_pipe: str) -> list[tuple[str, str]]:
    d = display_pipe.split("|")
    s = stored_pipe.split("|")
    assert len(d) == len(s), (display_pipe, stored_pipe)
    return list(zip(d, s))


# Type B: values="|" are STORED, optionvalues="|" are DISPLAY (progress mid, button focus, minimal plate)


def enum_b(stored_pipe: str, display_pipe: str) -> list[tuple[str, str]]:
    stores = stored_pipe.split("|")
    labels = display_pipe.split("|")
    assert len(stores) == len(labels), (stored_pipe, display_pipe)
    return list(zip(labels, stores))


def sub(parent: ET.Element, tag: str, text: str | None = None, **attrib) -> ET.Element:
    e = ET.SubElement(parent, tag, attrib)
    if text is not None:
        e.text = text
    return e


def add_deps(root_setting: ET.Element, visible=None, enable=None, visible_or=None):
    if not visible and not enable and not visible_or:
        return
    dr = sub(root_setting, "dependencies")
    if visible_or:
        dep = ET.SubElement(dr, "dependency", type="visible")
        or_el = ET.SubElement(dep, "or")
        for set_id, val in visible_or:
            cond = ET.SubElement(or_el, "condition", setting=set_id)
            cond.text = val
    if visible:
        for set_id, val in visible:
            dep = ET.SubElement(dr, "dependency", type="visible", setting=set_id)
            dep.text = val
    if enable:
        for set_id, val in enable:
            dep = ET.SubElement(dr, "dependency", type="enable", setting=set_id)
            dep.text = val


def string_setting(
    g, sid, level, label, help_s, default="", hidden=False, vis=None, en=None, stored=False
):
    """``hidden`` masks what is typed (a key or password). ``stored`` is a value a screen of Skippy's own writes: no
    row on the settings page at any level."""
    s = ET.SubElement(g, "setting", id=sid, type="string", label=str(label), help=help_s)
    if stored:
        sub(s, "visible", "false")
    sub(s, "level", str(level))
    sub(s, "default", default)
    co = sub(s, "constraints")
    sub(co, "allowempty", "true")
    ctrl = sub(s, "control", type="edit", format="string")
    sub(ctrl, "heading", str(label))
    if hidden:
        sub(ctrl, "hidden", "true")
    add_deps(s, vis, en)
    return s


def bool_setting(g, sid, level, label, help_s, default: bool, vis=None, en=None, vis_or=None):
    s = ET.SubElement(g, "setting", id=sid, type="boolean", label=str(label), help=help_s)
    sub(s, "level", str(level))
    sub(s, "default", "true" if default else "false")
    sub(s, "control", type="toggle")
    add_deps(s, vis, en, vis_or)
    return s


def int_setting(
    g,
    sid,
    level,
    label,
    help_s,
    default: int,
    *,
    minimum=None,
    maximum=None,
    step=None,
    slider=False,
    vis=None,
    en=None,
    vis_or=None,
):
    s = ET.SubElement(g, "setting", id=sid, type="integer", label=str(label), help=help_s)
    sub(s, "level", str(level))
    sub(s, "default", str(default))
    co = sub(s, "constraints")
    if minimum is not None:
        sub(co, "minimum", str(minimum))
    if maximum is not None:
        sub(co, "maximum", str(maximum))
    if step is not None:
        sub(co, "step", str(step))
    if slider:
        # Spinner, not slider: Kodi addon sliders often ignore left/right and
        # cannot represent a negative minimum (jump offset stuck at 0).
        ctrl = sub(s, "control", type="spinner", format="integer")
    else:
        ctrl = sub(s, "control", type="edit", format="integer")
        sub(ctrl, "heading", str(label))
    add_deps(s, vis, en, visible_or=vis_or)
    return s


def _follow_pairs(key):
    """The Customize-popup choices of ``key`` with the first one ("Same as look") as a string id."""
    return [("47111", FOLLOW_LOOK)] + list(override_pairs(key))[1:]


# Option labels shown as translated strings (strings.po). Style, colour and texture names are
# left in English on purpose: they are names, not words to translate.
OPTION_LABEL_IDS = {
    'List and drawer': '49005',
    'Drawer': '49006',
    'Classic': '49007',
    'EDL only': '30100',
    'Chapters XML only': '30101',
    'Skip if exists': '30102',
    'Overwrite (no prompt)': '30103',
    'Overwrite (ask first)': '30104',
    'Merge with existing': '30105',
    'Update (no prompt)': '30106',
    'Update (ask first)': '30107',
    'Update All (no prompt)': '30108',
    'Update All (ask first)': '30109',
    'Native': '30110',
    'Skip + Type': '30111',
    'Skip + Type + Duration': '30112',
    'Short (1m30s)': '30113',
    'Clock (01:30)': '30114',
    'Dismiss': '30115',
    'Full': '30116',
    'Minimal': '30117',
    'Bottom Right': '30118',
    'Top Right': '30119',
    'Top Left': '30120',
    'Bottom Left': '30121',
    'Total segment time': '30122',
    'Elapsed (count up)': '30123',
    'Remaining (count down)': '30124',
    'Elapsed / Total': '30125',
    'Native toast': '30126',
    'Default': '30127',
    'Same as skip dialog': '30128',
    'TheIntroDB first': '30129',
    'IntroDB.app first': '30130',
    'Local first': '30131',
    'Online first': '30132',
    'Leave unchanged (no chmod)': '30133',
    'World-readable (644)': '30134',
    'World-writable (666)': '30135',
    'Merge non-overlapping': '30136',
    'Keep both (old starts after new)': '30137',
    'Overwrite overlapping': '30138',
    'Append always': '30139',
    'Replace file': '30140',
    'Ask each time': '30141',
    'Normal press': '30142',
    'Long press': '30143',
    'Ask': '30144',
    'Errors only': '30145',
    'All detail': '30146',
    'Custom': '30147',
    'Normal': '30148',
    'Compact Full': '32100',
    'On': '35029',
    'Off': '35030',
    'Both': '39010',
    'Skip': '40000',
    'Close': '40001',
    'Play now': '47050',
}
UNTRANSLATED_OPTION_SETTINGS = {
    "button_focus_style",
    "progress_bar_style",
    "minimal_button_style",
    "skip_dialog_font_color",
    "next_episode_popup_focus_style",
    "next_episode_popup_bar_style",
    "next_episode_popup_text_color",
    "next_episode_popup_heading_color",
    "modal_style",
    "skip_card_style",
    "skip_dialog_layout",
    "skip_layout_look",
    "next_episode_popup_layout",
    "next_episode_popup_layout_look",
}


# Kodi keeps the options of a string setting in two lists: those whose label is a string id and
# those whose label is plain text. As soon as one option has a string id, a value is valid only if
# it is one of the string-id options (CSettingString::CheckValidity), so every plain-text option
# of that setting is refused: setSetting fails without a word and the setting stays at its
# default. A list is therefore all string ids or all plain text. Names that must stay in English
# (looks, colours, textures, services) get string ids of their own from this registry, with the
# English name as the text in every language.
NAME_LABEL_IDS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "option_name_ids.json")
NAME_LABEL_FIRST_ID = 48200
_name_label_ids = None


def _name_registry() -> dict:
    global _name_label_ids
    if _name_label_ids is None:
        try:
            with open(NAME_LABEL_IDS_FILE, encoding="utf-8") as handle:
                _name_label_ids = {str(k): int(v) for k, v in json.load(handle).items()}
        except (OSError, ValueError):
            _name_label_ids = {}
    return _name_label_ids


def name_label_id(name: str) -> str:
    """The string id of an untranslated option name (a new id for a name seen the first time)."""
    registry = _name_registry()
    if name not in registry:
        registry[name] = max([NAME_LABEL_FIRST_ID - 1] + list(registry.values())) + 1
    return str(registry[name])


def uniform_option_labels(labels):
    """String ids for every label when any label is one, else the labels as they are."""
    if any(str(l).isdigit() for l in labels) and not all(str(l).isdigit() for l in labels):
        return [l if str(l).isdigit() else name_label_id(str(l)) for l in labels]
    return list(labels)


def _po_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def save_name_label_strings() -> None:
    """Keep the registry file, and give every language a string for each name (the name itself)."""
    registry = _name_registry()
    with open(NAME_LABEL_IDS_FILE, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(dict(sorted(registry.items(), key=lambda kv: kv[1])), handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    lang_root = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "language"
    )
    if not os.path.isdir(lang_root):
        return
    for folder in sorted(os.listdir(lang_root)):
        path = os.path.join(lang_root, folder, "strings.po")
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as handle:
            raw = handle.read()
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        known = set(re.findall(r'msgctxt "#(\d+)"', text))
        missing = [(sid, name) for name, sid in sorted(registry.items(), key=lambda kv: kv[1])
                   if str(sid) not in known]
        if not missing:
            continue
        entries = [
            'msgctxt "#%d"\nmsgid "%s"\nmsgstr "%s"\n' % (sid, _po_escape(name), _po_escape(name))
            for sid, name in missing
        ]
        text = text.rstrip("\n") + "\n\n" + "\n".join(entries)
        if crlf:
            text = text.replace("\n", "\r\n")
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))


def labelenum_setting(g, sid, level, label, help_s, default_val, pairs, vis=None, en=None):
    """pairs: list of (display_label, stored_value)."""
    s = ET.SubElement(g, "setting", id=sid, type="string", label=str(label), help=help_s)
    sub(s, "level", str(level))
    sub(s, "default", default_val)
    co = sub(s, "constraints")
    opts = sub(co, "options")
    translate = sid not in UNTRANSLATED_OPTION_SETTINGS
    labels = [OPTION_LABEL_IDS.get(disp, disp) if translate else disp for disp, _val in pairs]
    for disp, (_label, val) in zip(uniform_option_labels(labels), pairs):
        o = ET.SubElement(opts, "option", {"label": str(disp)})
        o.text = val
    sub(co, "allowempty", "true")
    sub(s, "control", type="spinner", format="string")
    add_deps(s, vis, en)
    return s


def action_setting(g, sid, level, label, help_s, data, vis=None):
    s = ET.SubElement(g, "setting", id=sid, type="action", label=str(label), help=help_s)
    sub(s, "level", str(level))
    ctrl = sub(s, "control", type="button", format="action")
    sub(ctrl, "data", data)
    add_deps(s, vis, None)
    return s


_FULL = ("Full",)
_FULL_COMPACT = ("Full", "CompactFull")
_MINIMAL = ("Minimal",)
_ANY = ("Full", "CompactFull", "Minimal")

# Custom-mode options and the skip dialog modes they apply to. Every entry is also
# hidden in Native mode. Mirrors the rows of the Customize Skip Dialog screen.
_MODE_VISIBILITY = {
    # Playback & Dialog (g_pb)
    "settings_action_customize_skip_dialog": _ANY,
    "hide_ending_text": _FULL,
    "skip_dialog_mode": _ANY,
    "skip_dialog_layout": _FULL_COMPACT,
    "skip_layout_look": _FULL_COMPACT,
    "skip_layout_bar_color": _FULL_COMPACT,
    "skip_layout_overlay": _FULL_COMPACT,
    "skip_layout_appear": _FULL_COMPACT,
    "skip_layout_leave": _FULL_COMPACT,
    "skip_layout_pulse": _FULL_COMPACT,
    "skip_canvas_corners": _ANY,
    "skip_canvas_text_shadow": _ANY,
    "skip_canvas_outline": _ANY,
    "skip_canvas_background": _ANY,
    "skip_canvas_bar_edges": _ANY,
    "skip_canvas_skip_label": _ANY,
    "skip_canvas_time": _ANY,
    "skip_canvas_saved": _ANY,
    "skip_canvas_scene": _ANY,
    "skip_canvas_subtitles": _ANY,
    "skip_canvas_text_size": _ANY,
    "skip_canvas_zoom": _ANY,
    "skip_canvas_accent": _ANY,
    "skip_canvas_progress": _ANY,
    "skip_canvas_overlay_gradient": _ANY,
    "skip_canvas_gradient": _ANY,
    "skip_canvas_focus": _ANY,
    "skip_canvas_distance": _ANY,
    "skip_canvas_place": _ANY,
    "skip_canvas_close": _ANY,
    "skip_canvas_icons": _ANY,
    "skip_canvas_kicker": _ANY,
    "skip_canvas_nested": _ANY,
    "compact_full_combined": None,  # already limited to Full / Compact Full
    "skip_dialog_font_color": _ANY,
    "skip_dialog_all_caps": _ANY,
    "skip_card_enabled": _FULL,
    "skip_card_style": _FULL,
    "skip_card_opacity": _FULL,
    # Full mode group (g_prog)
    "show_progress_bar": _FULL_COMPACT,
    "progress_bar_countdown": _FULL_COMPACT,
    "progress_bar_style": _FULL_COMPACT,
    "progress_bar_height": _FULL,
    "smooth_progress_bar": _FULL_COMPACT,
    "skip_dialog_position": _FULL_COMPACT,
    "button_focus_style": _FULL_COMPACT,
    "skip_button_format": _FULL_COMPACT,
    "skip_duration_format": _ANY,
    "skip_duration_content": _ANY,
    "hide_close_button": _FULL_COMPACT,
    "show_skip_button_focus_texture": _FULL_COMPACT,
    "hide_skip_icon": _FULL,
    # Minimal mode group (g_min)
    "minimal_button_style": _MINIMAL,
    "minimal_skip_button_format": _MINIMAL,
    "minimal_skip_dialog_position": _MINIMAL,
}
_MODE_GROUPS = ("g_pb",)


def _add_mode_visibility(deps, modes):
    """AND a ``skip_dialog_mode`` condition (single value or OR of values)."""
    if not modes or set(modes) == set(_ANY):
        return
    if len(modes) == 1:
        dep = ET.SubElement(
            deps, "dependency", type="visible", setting="skip_dialog_mode"
        )
        dep.text = modes[0]
        return
    dep = ET.SubElement(deps, "dependency", type="visible")
    or_el = ET.SubElement(dep, "or")
    for value in modes:
        cond = ET.SubElement(or_el, "condition", setting="skip_dialog_mode")
        cond.text = value


_DURATION_FORMAT = "Skip + Type + Duration"
# Duration options only matter while the active mode's button format shows a duration.
_DURATION_ROWS = ("skip_duration_format", "skip_duration_content")


def _add_duration_visibility(deps):
    dep = ET.SubElement(deps, "dependency", type="visible")
    or_el = ET.SubElement(dep, "or")
    full = ET.SubElement(or_el, "and")
    modes = ET.SubElement(full, "or")
    for value in ("Full", "CompactFull"):
        cond = ET.SubElement(modes, "condition", setting="skip_dialog_mode")
        cond.text = value
    cond = ET.SubElement(full, "condition", setting="skip_button_format")
    cond.text = _DURATION_FORMAT
    minimal = ET.SubElement(or_el, "and")
    cond = ET.SubElement(minimal, "condition", setting="skip_dialog_mode")
    cond.text = "Minimal"
    cond = ET.SubElement(minimal, "condition", setting="minimal_skip_button_format")
    cond.text = _DURATION_FORMAT


def _hide_custom_only_in_native(cat):
    """Custom-dialog options show only in Custom mode, and only for the modes they apply to."""
    for grp in cat.findall("group"):
        gid = grp.get("id")
        if gid not in _MODE_GROUPS:
            continue
        for st in grp.findall("setting"):
            sid = st.get("id")
            if sid not in _MODE_VISIBILITY:
                continue
            deps = st.find("dependencies")
            if deps is None:
                deps = ET.SubElement(st, "dependencies")
            dep = ET.SubElement(
                deps, "dependency", type="visible", setting="skip_dialog_type"
            )
            dep.text = "Custom"
            if sid in _DURATION_ROWS:
                _add_duration_visibility(deps)
            else:
                _add_mode_visibility(deps, _MODE_VISIBILITY[sid])


# 8.36.2: every option of how the two dialogs look is set in its Studio (Customize skip dialog, Customize next
# episode popup), so it has no row of its own on the settings page any more; its stored value stays. Behaviour
# settings keep their rows. A test checks that each of these is a row of a Studio (tests/test_studio_coverage.py).
STUDIO_ONLY_SKIP = (
    "skip_dialog_type", "native_use_toast", "native_toast_show_ok", "native_skip_format", "native_show_duration",
    "native_duration_format", "native_default_focus", "native_auto_close", "native_show_jump_hint",
    "hide_ending_text", "skip_dialog_mode", "skip_dialog_layout", "skip_layout_look", "skip_layout_bar_color",
    "skip_layout_overlay", "skip_layout_appear", "skip_layout_leave", "skip_layout_pulse", "skip_canvas_corners",
    "skip_canvas_close", "skip_canvas_icons", "skip_canvas_kicker", "skip_canvas_nested", "skip_canvas_time",
    "skip_canvas_saved", "skip_canvas_scene", "skip_canvas_outline", "skip_canvas_text_shadow", "skip_canvas_text_size",
    "skip_canvas_zoom", "skip_canvas_accent", "skip_canvas_progress", "skip_canvas_overlay_gradient", "skip_canvas_focus",
    "skip_canvas_distance", "skip_canvas_place", "skip_canvas_background", "skip_canvas_bar_edges", "skip_canvas_gradient",
    "skip_canvas_skip_label", "skip_canvas_subtitles",
    "compact_full_combined", "skip_dialog_font_color", "skip_dialog_all_caps", "skip_card_enabled", "skip_card_style",
    "skip_card_opacity", "show_progress_bar", "progress_bar_countdown", "progress_bar_style", "progress_bar_height",
    "smooth_progress_bar", "skip_dialog_position", "button_focus_style", "skip_button_format", "skip_duration_format",
    "skip_duration_content", "hide_close_button", "show_skip_button_focus_texture", "hide_skip_icon",
    "minimal_button_style", "minimal_skip_button_format", "minimal_skip_dialog_position",
)
STUDIO_ONLY_NEXT = (
    "next_episode_popup_style", "next_episode_still_watching", "next_episode_still_watching_after",
    "next_episode_per_show", "next_episode_lead_seconds", "next_episode_start_at_credits",
    "next_episode_popup_end_action", "next_episode_resume", "next_episode_popup_layout", "next_canvas_form",
    "next_canvas_zoom", "next_episode_popup_layout_look", "next_episode_popup_look", "next_episode_popup_text_color",
    "next_episode_popup_heading_color", "next_episode_popup_all_caps", "next_episode_popup_focus_style",
    "next_episode_popup_bar_style", "next_episode_popup_card_opacity", "next_episode_popup_position",
    "next_episode_popup_size", "next_episode_popup_thumbnail", "next_episode_popup_picture",
    "next_episode_popup_countdown", "next_episode_popup_progress", "next_episode_popup_focus",
)
# the Customize buttons show whatever the style: the style itself is chosen in the Studio now
ALWAYS_SHOWN = ("settings_action_customize_skip_dialog",)


def _studio_only(root) -> None:
    hide = set(STUDIO_ONLY_SKIP) | set(STUDIO_ONLY_NEXT)
    found = set()
    for setting in root.iter("setting"):
        sid = setting.get("id")
        if sid in ALWAYS_SHOWN:
            for deps in setting.findall("dependencies"):
                setting.remove(deps)
        if sid not in hide:
            continue
        found.add(sid)
        for deps in setting.findall("dependencies"):
            setting.remove(deps)  # a visibility dependency would bring the row back
        if setting.find("visible") is None:
            setting.insert(0, ET.Element("visible"))
            setting[0].text = "false"
    missing = hide - found
    assert not missing, "studio-only settings not found: %s" % sorted(missing)


def main():
    root = ET.Element("settings", version="1")
    section = ET.SubElement(root, "section", id=ADDON_ID)

    # ---- 30000 segments ----
    cat = ET.SubElement(section, "category", id="segments", label="30000")

    # The look of every Skippy window except the skip dialog and the next episode popup.
    g = ET.SubElement(cat, "group", id="g_windows", label="49000")
    assert skippy_modal_style.SETTING_KEY == "modal_style"
    labelenum_setting(
        g, "modal_style",
        0,
        "49001",
        "49002",
        skippy_modal_style.DEFAULT_STYLE,
        [(skippy_modal_style.STYLE_NAMES[key], key) for key in skippy_modal_style.STYLE_CODES],
    )

    g = ET.SubElement(cat, "group", id="g_seg_keywords", label="31010")
    action_setting(
        g,
        "settings_action_edit_segment_types",
        0,
        "32106",
        "32107",
        "RunScript(service.skippy,edit_segment_types)",
    )

    g = ET.SubElement(cat, "group", id="g_seg1", label="31001")
    bool_setting(
        g,
        "ignore_internal_edl_actions",
        1,
        "31005",
        "31015",
        True,
    )
    bool_setting(
        g,
        "skip_overlapping_segments",
        2,
        "31007",
        "31016",
        True,
    )
    bool_setting(
        g,
        "open_segment_editor_on_overlap",
        2,
        "31011",
        "31012",
        False,
        vis=[("skip_overlapping_segments", "false")],
    )
    bool_setting(g, "use_embedded_chapters_fallback", 1, "31008", "31009", True)
    # 8.37.0: write the file's own chapters beside it when they are all there is (service_embedded_sidecar_save)
    labelenum_setting(
        g,
        "save_embedded_chapters_to_sidecars",
        1,
        "49317",
        "49318",
        "Off",
        enum_a("Off|Chapters XML|EDL|Both", "Off|XML|EDL|Both"),
        en=[("use_embedded_chapters_fallback", "true")],
    )

    g = ET.SubElement(cat, "group", id="g_binge", label="48040")
    bool_setting(g, "binge_mode_enabled", 0, "48041", "48042", False)
    bool_setting(
        g,
        "binge_mode_skip_recap",
        0,
        "48043",
        "48044",
        True,
        vis=[("binge_mode_enabled", "true")],
    )
    int_setting(
        g,
        "binge_mode_gap_minutes",
        2,
        "48045",
        "48046",
        10,
        minimum=1,
        maximum=240,
        vis=[("binge_mode_enabled", "true")],
    )

    g = ET.SubElement(cat, "group", id="g_online", label="32045")
    labelenum_setting(
        g,
        "save_online_segments_format",
        2,
        "32077",
        "32078",
        "Both",
        enum_a("Both|EDL only|Chapters XML only", "Both|EDL|XML"),
    )
    bool_setting(g, "save_online_segments_to_chapters_xml", 2, "32046", "32047", False)
    labelenum_setting(
        g,
        "save_online_chapters_existing_policy",
        2,
        "32069",
        "32070",
        "SkipIfExists",
        enum_a(
            "Skip if exists|Overwrite (no prompt)|Overwrite (ask first)|Merge with existing|Update (no prompt)|Update (ask first)|Update All (no prompt)|Update All (ask first)",
            "SkipIfExists|OverwriteSilent|OverwriteAsk|Merge|UpdateSilent|UpdateAsk|UpdateAllSilent|UpdateAllAsk",
        ),
    )
    bool_setting(
        g,
        "save_online_fill_missing_types",
        2,
        "32104",
        "32105",
        False,
        vis=[("save_online_segments_to_chapters_xml", "true")],
    )
    bool_setting(
        g, "save_online_chapters_backup_before_overwrite", 2, "32071", "32072", True
    )
    bool_setting(
        g,
        "online_sidecar_snap_neighbor_start",
        3,
        "32093",
        "32094",
        False,
        vis=[("save_online_segments_to_chapters_xml", "true")],
    )
    bool_setting(
        g,
        "online_sidecar_snap_neighbor_end",
        3,
        "32095",
        "32096",
        False,
        vis=[("save_online_segments_to_chapters_xml", "true")],
    )
    bool_setting(
        g,
        "tv_prefetch_next_episode",
        3,
        "31013",
        "31014",
        True,
        en=[("tv_use_online_segment_lookup", "true")],
    )

    # ---- 30001 playback ----
    cat = ET.SubElement(section, "category", id="playback", label="30001")
    playback_cat = cat
    # 32019 = Global options
    g = ET.SubElement(cat, "group", id="g_pb", label="32019")
    labelenum_setting(
        g,
        "skip_dialog_type",
        0,
        "46000",
        "46001",
        "Custom",
        enum_a("Custom|Native", "Custom|Native"),
    )
    # Native-mode options sit right under the selector in this first group. Kodi (22
    # alpha) stops showing the groups that follow a group whose settings are all hidden,
    # and these are all hidden in Custom mode, so they must not form a group of their own.
    bool_setting(
        g, "native_use_toast", 0, "46009", "46010", True,
        vis=[("skip_dialog_type", "Native")],
    )
    bool_setting(
        g, "native_toast_show_ok", 0, "46035", "46036", True,
        vis=[("skip_dialog_type", "Native"), ("native_use_toast", "true")],
    )
    labelenum_setting(
        g,
        "native_skip_format",
        0,
        "32013",
        "32013",
        "Skip + Type",
        enum_a("Skip|Skip + Type", "Skip|Skip + Type"),
        vis=[("skip_dialog_type", "Native")],
    )
    bool_setting(
        g, "native_show_duration", 0, "46007", "46007", True,
        vis=[("skip_dialog_type", "Native")],
    )
    labelenum_setting(
        g,
        "native_duration_format",
        0,
        "32102",
        "32102",
        "1m30s",
        enum_a("Short (1m30s)|Clock (01:30)", "1m30s|mm:ss"),
        vis=[("skip_dialog_type", "Native"), ("native_show_duration", "true")],
    )
    labelenum_setting(
        g,
        "native_default_focus",
        0,
        "46003",
        "46003",
        "Skip",
        enum_a("Skip|Dismiss", "Skip|Dismiss"),
        vis=[("skip_dialog_type", "Native"), ("native_use_toast", "false")],
    )
    bool_setting(
        g, "native_auto_close", 0, "46004", "46005", True,
        vis=[("skip_dialog_type", "Native"), ("native_use_toast", "false")],
    )
    bool_setting(
        g, "native_show_jump_hint", 0, "46006", "46033", True,
        vis=[("skip_dialog_type", "Native")],
    )

    action_setting(
        g,
        "settings_action_customize_skip_dialog",
        0,
        "44100",
        "44101",
        "RunScript(service.skippy,customize_skip_dialog)",
    )
    # (no "Skip dialog look" row since 8.36.2: the Studio's Preset row and preset wall do it;
    # RunScript(service.skippy,skip_dialog_presets) still opens the old list for a keymap)
    int_setting(
        g,
        "rewind_threshold_seconds",
        3,
        "32008",
        "31017",
        8,
        minimum=2,
        maximum=30,
    )
    int_setting(
        g,
        "skip_jump_offset_seconds",
        2,
        "32091",
        "32092",
        0,
        minimum=-5,
        maximum=5,
        step=1,
        slider=True,
    )
    int_setting(
        g,
        "ask_dialog_debounce_ms",
        2,
        "32097",
        "32098",
        0,
        minimum=0,
        maximum=500,
        step=10,
        slider=True,
    )
    bool_setting(
        g,
        "signal_skipping_for_skins",
        1,
        "38017",
        "38018",
        True,
    )
    bool_setting(g, "enable_skip_movies", 0, "32010", "32087", True)
    bool_setting(
        g,
        "show_skip_dialog_movies",
        0,
        "32017",
        "32089",
        True,
        vis=[("enable_skip_movies", "true")],
    )
    bool_setting(g, "enable_skip_episodes", 0, "32011", "32088", True)
    bool_setting(
        g,
        "show_skip_dialog_episodes",
        0,
        "32018",
        "32090",
        True,
        vis=[("enable_skip_episodes", "true")],
    )
    bool_setting(g, "hide_ending_text", 1, "32016", "32016", False)
    labelenum_setting(
        g,
        "skip_dialog_mode",
        0,
        "32020",
        "32020",
        "CompactFull",
        enum_a("Full|Compact Full|Minimal", "Full|CompactFull|Minimal"),
    )
    labelenum_setting(
        g,
        "skip_dialog_layout",
        0,
        "49010",
        "49011",
        skip_layouts.DEFAULT_LAYOUT,
        skip_layouts.layout_options(),
    )
    labelenum_setting(
        g,
        "skip_layout_look",
        0,
        "49012",
        "49013",
        skip_layouts.DEFAULT_SKIP_LOOK,
        skip_layouts.look_options(),
    )
    labelenum_setting(
        g,
        "skip_layout_bar_color",
        1,
        "49031",
        "49034",
        skip_layouts.BAR_TYPE,
        [("49032", skip_layouts.BAR_TYPE), ("49020", skip_layouts.BAR_LOOK), ("49104", skip_layouts.BAR_GOLD)],
    )
    labelenum_setting(g, "skip_layout_overlay", 1, "49050", "49051", skip_layouts.OVERLAY_AUTO,
                      [(str(sid), value) for value, sid, _name in skip_layouts.OVERLAY_NAMES])
    labelenum_setting(g, "skip_layout_appear", 1, "49059", "49060", skip_layouts.APPEARS[0],
                      [(str(sid), value) for value, sid, _name in skip_layouts.APPEAR_NAMES])
    labelenum_setting(g, "skip_layout_leave", 1, "49065", "49066", skip_layouts.LEAVES[0],
                      [(str(sid), value) for value, sid, _name in skip_layouts.LEAVE_NAMES])
    bool_setting(g, "skip_layout_pulse", 1, "49069", "49070", False)
    labelenum_setting(g, "skip_canvas_corners", 1, "49072", "49073", "Skin",
                      [("49074", "Skin"), ("49075", "Hard"), ("49076", "Rounded")])
    bool_setting(g, "skip_canvas_close", 1, "49077", "49078", True)
    bool_setting(g, "skip_canvas_icons", 1, "49079", "49080", True)
    bool_setting(g, "skip_canvas_kicker", 1, "49081", "49082", True)
    bool_setting(g, "skip_canvas_nested", 1, "49083", "49084", True)
    bool_setting(g, "skip_canvas_time", 1, "49165", "49166", True)
    bool_setting(g, "skip_canvas_saved", 1, "49287", "49288", False)
    bool_setting(g, "skip_canvas_scene", 1, "49289", "49290", False)
    bool_setting(g, "skip_canvas_subtitles", 1, "49209", "49359", False)
    labelenum_setting(g, "skip_canvas_outline", 1, "49124", "49162", "Medium",
                      [("49088", "Off"), ("49161", "Light"), ("49090", "Medium"), ("49091", "Strong")])
    labelenum_setting(g, "skip_canvas_text_shadow", 1, "49086", "49087", "Mild",
                      [("49088", "Off"), ("49089", "Mild"), ("49090", "Medium"), ("49091", "Strong"), ("49092", "Heavy")])
    labelenum_setting(g, "skip_canvas_text_size", 1, "49093", "49094", "100",
                      [("49095", "85"), ("49096", "100"), ("49097", "115"), ("49098", "130")])
    labelenum_setting(g, "skip_canvas_zoom", 1, "49099", "49100", "100",
                      [("49095", "70"), ("49090", "85"), ("49097", "100")])
    labelenum_setting(g, "skip_canvas_accent", 1, "49101", "49102", "Auto",
                      [("49103", "Auto"), ("49104", "Gold"), ("49105", "Blue"), ("49106", "Red"), ("49107", "Green"),
                       ("49108", "Teal"), ("49109", "Purple"), ("49110", "White")])
    labelenum_setting(g, "skip_canvas_progress", 1, "49111", "49112", "Auto",
                      [("49085", "Auto"), ("49113", "Line"), ("49114", "Circle"), ("49115", "Fill")])
    bool_setting(g, "skip_canvas_overlay_gradient", 1, "49116", "49117", False)
    labelenum_setting(g, "skip_canvas_focus", 1, "49130", "49132", "Skip", [("40000", "Skip"), ("40001", "Close")])
    int_setting(g, "skip_canvas_distance", 1, "49129", "49131", 64, minimum=0, maximum=160, step=8, slider=True)
    labelenum_setting(g, "skip_canvas_place", 3, "49137", "49137", "",
                      [("49138", "TopLeft"), ("49139", "Top"), ("49140", "TopRight"), ("49141", "Left"), ("49142", "Center"),
                       ("49143", "Right"), ("49144", "BottomLeft"), ("49145", "Bottom"), ("49146", "BottomRight")])
    labelenum_setting(g, "skip_canvas_background", 1, "49227", "49232", "None",
                      [("49052", "None"), ("49039", "Fanart"), ("49228", "Colour")])
    labelenum_setting(g, "skip_canvas_bar_edges", 1, "49230", "49233", "Straight",
                      [("49231", "Straight"), ("49076", "Rounded")])
    labelenum_setting(g, "skip_canvas_skip_label", 1, "49308", "49309", "Auto",
                      [("49224", "Auto"), ("40000", "Skip"), ("30111", "SkipType")])
    labelenum_setting(g, "skip_canvas_gradient", 1, "49118", "49119", "Auto",
                      [("49120", "Auto"), ("49121", "Vertical"), ("49122", "Horizontal"), ("49123", "Radial")])
    bool_setting(
        g,
        "compact_full_combined",
        1,
        "32101",
        "32101",
        True,
        vis_or=[("skip_dialog_mode", "Full"), ("skip_dialog_mode", "CompactFull")],
    )
    labelenum_setting(
        g,
        "skip_dialog_font_color",
        1,
        "32026",
        "32026",
        "FFFFFFFF",
        enum_a(
            "White|Light grey|Grey|Dark grey|Black|Blue|Red|Green|Aquamarine|Pink|Purple|Peach|Orange|Yellow",
            "FFFFFFFF|FF8E8E8E|FF6E6E6E|FF3D3D3D|FF000000|FF1976D2|FFE5392F|FF43A047|FF00ACC1|FFE91E63|FF8E24AA|FFFF8A65|FFEF6C00|FFF9A825",
        ),
    )
    bool_setting(g, "skip_dialog_all_caps", 1, "32099", "32099", True)
    bool_setting(g, "skip_card_enabled", 1, "46011", "46011", True)
    labelenum_setting(
        g,
        "skip_card_style",
        1,
        "49008",
        "49009",
        skip_dialog_card.STYLE_FLAT,
        skip_dialog_card.options(),
        en=[("skip_card_enabled", "true")],
    )
    int_setting(
        g,
        "skip_card_opacity",
        1,
        "46012",
        "46012",
        95,
        minimum=0,
        maximum=100,
        step=5,
        slider=True,
        en=[("skip_card_enabled", "true")],
    )

    # One group for all Skip dialog options: Kodi builds the list of groups once when the
    # page opens and leaves out any group whose settings are all hidden at that moment,
    # so a separate "Full mode" / "Minimal mode" group would never appear after a mode
    # change. Settings inside one group do show and hide live.
    g = cat.find("group[@id='g_pb']")
    bool_setting(g, "show_progress_bar", 1, "32007", "32007", True)
    bool_setting(
        g,
        "progress_bar_countdown",
        1,
        "32027",
        "32027",
        False,
        en=[("show_progress_bar", "true")],
    )
    labelenum_setting(
        g,
        "progress_bar_style",
        2,
        "32079",
        "32079",
        "progress_mid.png",
        enum_b(
            "progress_mid.png|progress_mid_blue_purple.png|progress_mid_darkyellow.png|progress_mid_green_blue.png|progress_mid_lightblue.png|progress_mid_lightgreen.png|progress_mid_lightyellow.png|progress_mid_pink.png|progress_mid_pink_lightblue.png|progress_mid_purple.png|progress_mid_yellow_red.png|progress_mid_3d_cyan.png|progress_mid_3d_silver.png|progress_mid_3d_orange.png|progress_mid_3d_violet.png|progress_mid_3d_graphite.png|progress_mid_3d_ice.png|progress_mid_flat_blue.png|progress_mid_flat_teal.png|progress_mid_flat_green.png|progress_mid_flat_rose.png|progress_mid_flat_orange.png|progress_mid_flat_violet.png|progress_mid_flat_slate.png|progress_mid_flat_white.png|progress_mid_grad_ocean.png|progress_mid_grad_aurora.png|progress_mid_grad_sunset.png|progress_mid_segmented_white.png|progress_mid_segmented_teal.png|progress_mid_segmented_green.png|progress_mid_glow_cyan.png|progress_mid_glow_magenta.png|progress_mid_striped_blue.png|progress_mid_striped_orange.png|progress_mid_grad_gold.png|progress_mid_fuse_gold.png|progress_mid_fuse_white.png",
            "Green (Default)|Blue/purple gradient|Dark yellow|Green/blue gradient|Light blue|Light green|Light yellow|Pink|Pink/light blue gradient|Purple|Yellow/red gradient|Cyan 3D|Silver 3D|Orange 3D|Violet 3D|Graphite 3D|Ice 3D|Flat Blue|Flat Teal|Flat Green|Flat Rose|Flat Orange|Flat Violet|Flat Slate|Flat White|Gradient Ocean|Gradient Aurora|Gradient Sunset|Segmented White|Segmented Teal|Segmented Green|Glow Cyan|Glow Magenta|Striped Blue|Striped Orange|Gradient Gold|Fuse Gold|Fuse White",
        ),
        en=[("show_progress_bar", "true")],
    )
    int_setting(
        g,
        "progress_bar_height",
        2,
        "32080",
        "32080",
        16,
        minimum=5,
        maximum=32,
        step=1,
        slider=True,
        en=[("show_progress_bar", "true")],
    )
    bool_setting(
        g,
        "smooth_progress_bar",
        2,
        "32083",
        "32084",
        True,
        en=[("show_progress_bar", "true")],
    )
    labelenum_setting(
        g,
        "skip_dialog_position",
        0,
        "32009",
        "32009",
        "BottomRight",
        enum_a(
            "Bottom Right|Top Right|Top Left|Bottom Left",
            "BottomRight|TopRight|TopLeft|BottomLeft",
        ),
    )
    labelenum_setting(
        g,
        "button_focus_style",
        1,
        "32000",
        "32000",
        "button_focus_flat_teal.png",
        enum_b(
            "button_focus.png|button_focus_aqua.png|button_focus_aqua_bevel.png|button_focus_aqua_dark.png|button_focus_aqua_vignette.png|button_focus_aqua_rounded.png|button_focus_blue.png|button_focus_blue_rectangular_3d.png|button_focus_blue_rounded_3d.png|button_focus_gold_rectangular_3d.png|button_focus_3d_green.png|button_focus_3d_pink.png|button_focus_3d_light_pink.png|button_focus_3d_cyan.png|button_focus_3d_silver.png|button_focus_3d_orange.png|button_focus_3d_violet.png|button_focus_3d_graphite.png|button_focus_3d_ice.png|button_focus_flat_blue.png|button_focus_flat_teal.png|button_focus_flat_green.png|button_focus_flat_rose.png|button_focus_flat_orange.png|button_focus_flat_violet.png|button_focus_flat_slate.png|button_focus_flat_white.png|button_focus_glass_white.png|button_focus_glass_blue.png|button_focus_glass_dark.png|button_focus_outline_white.png|button_focus_outline_cyan.png|button_focus_underline_white.png|button_focus_underline_cyan.png|button_focus_frosted_white.png|button_focus_steel.png|button_focus_neon_cyan.png|button_focus_neon_magenta.png|button_focus_gold.png|button_focus_pastel_mint.png|button_focus_pastel_peach.png|button_focus_pastel_lavender.png|button_focus_bracket_white.png|button_focus_bracket_cyan.png|button_focus_bracket_green.png|button_focus_fuse_square.png|button_focus_fuse_glass.png|button_focus_fuse_bar.png",
            "Default|Aqua|Aqua Bevel|Aqua Dark|Aqua Vignette|Aqua Rounded|Blue|Blue Rectangular 3D|Blue Rounded 3D|Gold Rectangular 3D|Green 3D|Pink 3D|Light Pink 3D|Cyan 3D|Silver 3D|Orange 3D|Violet 3D|Graphite 3D|Ice 3D|Flat Blue|Flat Teal|Flat Green|Flat Rose|Flat Orange|Flat Violet|Flat Slate|Flat White|Glass White|Glass Blue|Glass Dark|Outline White|Outline Cyan|Underline White|Underline Cyan|Frosted White|Brushed Steel|Neon Cyan|Neon Magenta|Gold Leaf|Pastel Mint|Pastel Peach|Pastel Lavender|Bracket White|Bracket Cyan|Bracket Green|Fuse Square|Fuse Glass|Fuse Bar",
        ),
    )
    labelenum_setting(
        g,
        "skip_button_format",
        1,
        "32013",
        "32013",
        "Skip + Type",
        enum_a(
            "Skip|Skip + Type|Skip + Type + Duration",
            "Skip|Skip + Type|Skip + Type + Duration",
        ),
    )
    labelenum_setting(
        g,
        "skip_duration_format",
        1,
        "32102",
        "32102",
        "1m30s",
        enum_a("Short (1m30s)|Clock (01:30)", "1m30s|mm:ss"),
    )
    labelenum_setting(
        g,
        "skip_duration_content",
        1,
        "32103",
        "32103",
        "total",
        enum_a(
            "Total segment time|Elapsed (count up)|Remaining (count down)|Elapsed / Total",
            "total|elapsed_up|elapsed_down|elapsed_total",
        ),
    )
    bool_setting(g, "hide_close_button", 1, "32014", "32014", True)
    bool_setting(
        g,
        "show_skip_button_focus_texture",
        1,
        "32081",
        "32082",
        True,
        en=[("hide_close_button", "true")],
    )
    bool_setting(g, "hide_skip_icon", 1, "32015", "32015", False)

    g = cat.find("group[@id='g_pb']")
    MINIMAL_FN = (
        "minimal_rounded_gray_640.png|minimal_rectangular_aquamarine-blue_640.png|"
        "minimal_rectangular_blue_640.png|minimal_rectangular_yellow_640.png|"
        "minimal_3d_blue.png|minimal_3d_glossy_blue.png|minimal_3d_red_glossy.png|"
        "minimal_black_beveled.png|"
        "minimal_rounded_baby-purple_640.png|minimal_rounded_blue-red-gradient_640.png|"
        "minimal_rounded_bright-aqua_640.png|minimal_rounded_bright-blue-sky_640.png|"
        "minimal_rounded_bright-cyan_640.png|minimal_rounded_burnt-pink_640.png|"
        "minimal_rounded_cranberry_640.png|minimal_rounded_deep-pink_640.png|"
        "minimal_rounded_greyish-blue_640.png|minimal_rounded_languid-lavender_640.png|"
        "minimal_rounded_light-green-7284348_640.png|minimal_rounded_light-grey_640.png|"
        "minimal_rounded_light-yellow_640.png|minimal_rounded_minty-green_640.png|"
        "minimal_rounded_mustard-yellow_640.png|minimal_rounded_pale-gold_640.png|"
        "minimal_rounded_pale-sky-blue_640.png|minimal_rounded_pastel-green_640.png|"
        "minimal_rounded_pattens-blue_640.png|minimal_rounded_peach-orange_640.png|"
        "minimal_rounded_pink-daisy_640.png|minimal_rounded_pink-lemonade_640.png|"
        "minimal_rounded_pinkish-orange_640.png|minimal_rounded_sunset_640.png|"
        "minimal_rounded_white_640.png|minimal_flat_black_640.png|minimal_flat_charcoal_640.png|minimal_flat_white_640.png|minimal_flat_blue_640.png|minimal_flat_teal_640.png|minimal_flat_rose_640.png|minimal_glass_dark_640.png|minimal_glass_light_640.png|minimal_outline_white_640.png|minimal_grad_midnight_640.png|minimal_grad_sunset_640.png|minimal_pastel_mint_640.png|minimal_pastel_peach_640.png|minimal_pastel_lavender_640.png|minimal_steel_640.png|minimal_frosted_640.png|minimal_gold_640.png|minimal_neon_cyan_640.png|minimal_fuse_dark_640.png|minimal_fuse_frost_640.png|minimal_fuse_clear_640.png|minimal_fuse_square_640.png|minimal_fuse_grid_640.png|minimal_fuse_glass_640.png"
    )
    MINIMAL_LB = (
        "Rounded Gray|Rectangular Aquamarine Blue|Rectangular Blue|Rectangular Yellow|"
        "Blue 3D|Glossy Blue 3D|Red Glossy 3D|Black Beveled|"
        "Rounded Baby Purple|Rounded Blue Red Gradient|Rounded Bright Aqua|"
        "Rounded Bright Blue Sky|Rounded Bright Cyan|Rounded Burnt Pink|Rounded Cranberry|"
        "Rounded Deep Pink|Rounded Greyish Blue|Rounded Languid Lavender|"
        "Rounded Light Green 7284348|Rounded Light Grey|Rounded Light Yellow|"
        "Rounded Minty Green|Rounded Mustard Yellow|Rounded Pale Gold|"
        "Rounded Pale Sky Blue|Rounded Pastel Green|Rounded Pattens Blue|"
        "Rounded Peach Orange|Rounded Pink Daisy|Rounded Pink Lemonade|"
        "Rounded Pinkish Orange|Rounded Sunset|Rounded White|Flat Black|Flat Charcoal|Flat White|Flat Blue|Flat Teal|Flat Rose|Glass Dark|Glass Light|Outline White|Gradient Midnight|Gradient Sunset|Pastel Mint|Pastel Peach|Pastel Lavender|Brushed Steel|Frosted|Gold Leaf|Neon Cyan|Fuse Dark|Fuse Frost|Fuse Clear|Fuse Square|Fuse Grid|Fuse Glass"
    )
    labelenum_setting(
        g,
        "minimal_button_style",
        1,
        "32023",
        "32023",
        "minimal_rounded_gray_640.png",
        enum_b(MINIMAL_FN, MINIMAL_LB),
    )
    labelenum_setting(
        g,
        "minimal_skip_button_format",
        1,
        "32025",
        "32025",
        "Skip + Type",
        enum_a(
            "Skip|Skip + Type|Skip + Type + Duration",
            "Skip|Skip + Type|Skip + Type + Duration",
        ),
    )
    labelenum_setting(
        g,
        "minimal_skip_dialog_position",
        0,
        "32024",
        "32024",
        "BottomRight",
        enum_a(
            "Bottom Right|Top Right|Top Left|Bottom Left",
            "BottomRight|TopRight|TopLeft|BottomLeft",
        ),
    )

    # ---- 47000 next episode ----
    cat = ET.SubElement(section, "category", id="next_episode", label="47000")
    g = ET.SubElement(cat, "group", id="g_next_episode", label="")
    _ne_on = [("next_episode_enabled", "true")]
    bool_setting(g, "next_episode_enabled", 0, "47001", "47002", False)
    # the popup's style and its Studio first, as Skip dialog type and Customize skip dialog are
    labelenum_setting(
        g,
        "next_episode_popup_style",
        0,
        "47030",
        "47031",
        "Custom",
        enum_a("Custom|Native toast", "Custom|Native"),
        vis=_ne_on,
    )
    action_setting(
        g,
        "settings_action_customize_next_episode_popup",
        0,
        "47032",
        "47033",
        "RunScript(service.skippy,customize_next_episode_popup)",
        vis=_ne_on,
    )
    bool_setting(g, "next_episode_autoplay", 0, "47003", "47004", False, vis=_ne_on)
    # The still watching question does not depend on automatic play: it also counts the episodes
    # Kodi or a playlist starts by itself.
    bool_setting(g, "next_episode_still_watching", 1, "47060", "47061", True, vis=_ne_on)
    int_setting(
        g,
        "next_episode_still_watching_after",
        1,
        "47062",
        "47063",
        3,
        minimum=1,
        maximum=10,
        step=1,
        slider=True,
        vis=_ne_on + [("next_episode_still_watching", "true")],
    )
    bool_setting(g, "next_episode_per_show", 0, "47082", "47083", False, vis=_ne_on)
    action_setting(
        g,
        "settings_action_manage_next_episode_shows",
        0,
        "47084",
        "47085",
        "RunScript(service.skippy,manage_next_episode_shows)",
        vis=_ne_on,
    )
    action_setting(
        g,
        "settings_action_clear_next_episode_shows",
        0,
        "47086",
        "47087",
        "RunScript(service.skippy,clear_next_episode_shows)",
        vis=_ne_on,
    )

    int_setting(
        g,
        "next_episode_lead_seconds",
        0,
        "47005",
        "47006",
        45,
        minimum=10,
        maximum=300,
        step=5,
        slider=True,
        vis=_ne_on,
    )
    bool_setting(g, "next_episode_start_at_credits", 0, "47064", "47065", True, vis=_ne_on)
    int_setting(
        g,
        "next_episode_popup_duration",
        1,
        "47118",
        "47119",
        0,
        minimum=0,
        maximum=120,
        step=5,
        slider=True,
        vis=_ne_on,
    )
    labelenum_setting(
        g,
        "next_episode_popup_end_action",
        1,
        "47120",
        "47121",
        "Close",
        [("47122", "Close"), ("47123", "Play")],
        vis=_ne_on,
    )
    bool_setting(g, "next_episode_hide_skip_dialogs", 1, "47007", "47008", True, vis=_ne_on)
    bool_setting(g, "next_episode_mark_watched", 1, "47009", "47010", True, vis=_ne_on)
    bool_setting(g, "next_episode_movies", 1, "47149", "47150", True, vis=_ne_on)
    bool_setting(g, "next_episode_movie_ideas", 0, "49463", "49464", False, vis=_ne_on, en=[("next_episode_movies", "true")])
    action_setting(
        g,
        "settings_action_movie_ideas_preview",
        0,
        "49465",
        "49466",
        "RunScript(service.skippy,movie_ideas_preview)",
        vis=_ne_on + [("next_episode_movie_ideas", "true")],
    )
    bool_setting(g, "next_episode_missing", 0, "49459", "49460", False, vis=_ne_on)
    bool_setting(g, "next_episode_show_end", 0, "49346", "49347", True, vis=_ne_on)
    bool_setting(g, "next_episode_air_date", 0, "49461", "49462", False, vis=_ne_on, en=[("next_episode_show_end", "true")])
    action_setting(
        g,
        "settings_action_show_end_preview",
        0,
        "49357",
        "49358",
        "RunScript(service.skippy,show_end_preview)",
        vis=_ne_on + [("next_episode_show_end", "true")],
    )
    bool_setting(g, "next_episode_skip_watched", 2, "47011", "47012", False, vis=_ne_on)
    bool_setting(g, "next_episode_resume", 2, "47013", "47014", True, vis=_ne_on)
    bool_setting(g, "next_episode_use_provider_data", 2, "47126", "47127", True, vis=_ne_on)
    _ne_custom = _ne_on + [("next_episode_popup_style", "Custom")]
    labelenum_setting(
        g,
        "next_episode_popup_layout",
        1,
        "49041",
        "49042",
        next_layouts.DEFAULT_LAYOUT,
        next_layouts.layout_options(),
        vis=_ne_custom,
    )
    # the options of a drawn popup design (next_canvas_dialog.OPTION_KEYS): set in the popup's Customize screen
    # (one line each, as next_canvas.OPTION_KEYS has them: a test reads the ids from this file)
    labelenum_setting(g, "next_canvas_form", 1, "49152", "49042", "Full",
                      [("30116", "Full"), ("49199", "Compact"), ("30117", "Minimal")], vis=_ne_custom)
    string_setting(g, "next_canvas_corners", 3, "49041", "49042", "Skin", stored=True)
    string_setting(g, "next_canvas_close", 3, "49041", "49042", "true", stored=True)
    string_setting(g, "next_canvas_icons", 3, "49041", "49042", "true", stored=True)
    string_setting(g, "next_canvas_plot", 3, "49041", "49042", "true", stored=True)
    string_setting(g, "next_canvas_picture", 3, "49041", "49042", "Episode", stored=True)
    string_setting(g, "next_canvas_progress", 3, "49041", "49042", "Auto", stored=True)
    string_setting(g, "next_canvas_accent", 3, "49041", "49042", "Auto", stored=True)
    labelenum_setting(g, "next_canvas_zoom", 1, "49099", "49100", "100",
                      [("49095", "70"), ("49090", "85"), ("49097", "100")], vis=_ne_custom)
    string_setting(g, "next_canvas_place", 3, "49041", "49042", "", stored=True)
    string_setting(g, "next_canvas_distance", 3, "49041", "49042", "64", stored=True)
    string_setting(g, "next_canvas_overlay", 3, "49041", "49042", "Auto", stored=True)
    string_setting(g, "next_canvas_overlay_gradient", 3, "49041", "49042", "false", stored=True)
    string_setting(g, "next_canvas_gradient", 3, "49041", "49042", "Auto", stored=True)
    string_setting(g, "next_canvas_appear", 3, "49041", "49042", "Auto", stored=True)
    string_setting(g, "next_canvas_leave", 3, "49041", "49042", "Fade", stored=True)
    string_setting(g, "next_canvas_pulse", 3, "49041", "49042", "false", stored=True)
    string_setting(g, "next_canvas_text_shadow", 3, "49041", "49042", "Mild", stored=True)
    string_setting(g, "next_canvas_outline", 3, "49041", "49042", "Medium", stored=True)
    string_setting(g, "next_canvas_text_size", 3, "49041", "49042", "100", stored=True)
    string_setting(g, "next_canvas_kicker", 3, "49041", "49042", "true", stored=True)
    string_setting(g, "next_canvas_logo", 3, "49041", "49042", "true", stored=True)
    string_setting(g, "next_canvas_same_look", 3, "49041", "49042", "false", stored=True)
    string_setting(g, "next_canvas_fill_on", 3, "49041", "49042", "Button", stored=True)
    string_setting(g, "next_canvas_caps", 3, "49041", "49042", "Look", stored=True)
    string_setting(g, "next_canvas_fallback", 3, "49041", "49042", "Fanart", stored=True)
    string_setting(g, "next_canvas_time", 3, "49041", "49042", "true", stored=True)
    string_setting(g, "next_canvas_credits", 3, "49041", "49042", "false", stored=True)
    string_setting(g, "next_canvas_bar", 3, "49041", "49042", "Smooth", stored=True)
    string_setting(g, "next_canvas_speed", 3, "49041", "49042", "0", stored=True)
    string_setting(g, "next_canvas_follow_skin", 3, "49041", "49042", "false", stored=True)
    string_setting(g, "next_canvas_subtitles", 3, "49041", "49042", "false", stored=True)
    string_setting(g, "next_canvas_focus_style", 3, "49041", "49042", "Look", stored=True)
    string_setting(g, "next_canvas_background", 3, "49041", "49042", "None", stored=True)
    string_setting(g, "next_canvas_art_edges", 3, "49041", "49042", "Look", stored=True)
    string_setting(g, "next_canvas_bar_edges", 3, "49041", "49042", "Straight", stored=True)
    string_setting(g, "next_canvas_extra_bedtime", 3, "49277", "49278", "false", stored=True)
    string_setting(g, "next_canvas_extra_season", 3, "49279", "49280", "false", stored=True)
    string_setting(g, "next_canvas_extra_rate", 3, "49281", "49282", "false", stored=True)
    string_setting(g, "next_canvas_extra_spoiler", 3, "49283", "49284", "false", stored=True)
    string_setting(g, "next_canvas_extra_mark", 3, "49285", "49286", "false", stored=True)
    labelenum_setting(
        g,
        "next_episode_popup_layout_look",
        1,
        "49012",
        "49043",
        next_layouts.DEFAULT_LOOK,
        next_layouts.look_options(),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_look",
        1,
        "47080",
        "47081",
        LOOK_DEFAULT,
        [(LOOK_LABELS[choice], choice) for choice in LOOK_CHOICES],
        vis=_ne_custom,
    )
    # What can be changed on top of the look. "Same as look" leaves a part to the look.
    labelenum_setting(
        g,
        "next_episode_popup_text_color",
        1,
        "47105",
        "47112",
        FOLLOW_LOOK,
        _follow_pairs(KEY_TEXT_COLOR),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_heading_color",
        2,
        "47106",
        "47113",
        FOLLOW_LOOK,
        _follow_pairs(KEY_HEADING_COLOR),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_all_caps",
        1,
        "47107",
        "47114",
        FOLLOW_LOOK,
        _follow_pairs(KEY_ALL_CAPS),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_focus_style",
        1,
        "47108",
        "47115",
        FOLLOW_LOOK,
        _follow_pairs(KEY_FOCUS_STYLE),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_bar_style",
        2,
        "47109",
        "47116",
        FOLLOW_LOOK,
        _follow_pairs(KEY_BAR_STYLE),
        vis=_ne_custom + [("next_episode_popup_progress", "true")],
    )
    labelenum_setting(
        g,
        "next_episode_popup_card_opacity",
        2,
        "47110",
        "47117",
        FOLLOW_LOOK,
        _follow_pairs(KEY_CARD_OPACITY),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_position",
        1,
        "47034",
        "47035",
        "BottomRight",
        enum_a(
            "Bottom Right|Top Right|Top Left|Bottom Left",
            "BottomRight|TopRight|TopLeft|BottomLeft",
        ),
        vis=_ne_custom,
    )
    labelenum_setting(
        g,
        "next_episode_popup_size",
        1,
        "47151",
        "47152",
        "Normal",
        [("47153", "Normal"), ("47154", "Large")],
        vis=_ne_custom,
    )
    bool_setting(g, "next_episode_popup_thumbnail", 1, "47036", "47037", True, vis=_ne_custom)
    labelenum_setting(
        g,
        "next_episode_popup_picture",
        1,
        "49035",
        "49040",
        "Episode",
        [("49036", "Episode"), ("49037", "Poster"), ("49038", "Both"), ("49039", "Fanart"),
         ("49048", "FanartPoster"), ("49049", "FanartEpisode")],
        vis=_ne_custom,
    )
    bool_setting(g, "next_episode_popup_countdown", 1, "47038", "47039", True, vis=_ne_custom)
    bool_setting(g, "next_episode_popup_progress", 1, "47040", "47041", True, vis=_ne_custom)
    labelenum_setting(
        g,
        "next_episode_popup_focus",
        2,
        "47042",
        "47043",
        "Play",
        enum_a("Play now|Close", "Play|Close"),
        vis=_ne_custom,
    )

    # ---- 30004 sources ----
    cat = ET.SubElement(section, "category", id="sources", label="30004")
    g = ET.SubElement(cat, "group", id="g_tv0", label="32036")
    bool_setting(g, "tv_tmdb_resolve_missing_ids", 3, "32031", "32035", True)
    string_setting(g, "tv_tmdb_api_key", 3, "32032", "32033", "", hidden=True)
    bool_setting(g, "tv_tmdb_use_helper_api_key", 3, "32034", "32037", True)
    int_setting(
        g,
        "remote_api_failure_cooldown_seconds",
        3,
        "32073",
        "32074",
        120,
        minimum=0,
        maximum=3600,
    )
    bool_setting(g, "pause_during_online_lookup", 1, "38015", "38016", False)
    g = ET.SubElement(cat, "group", id="g_tv1", label="32059")
    bool_setting(g, "tv_use_local_chapter_edl", 0, "32028", "32061", True)
    bool_setting(g, "tv_use_online_segment_lookup", 0, "32029", "32062", False)
    # Names and defaults as in remote_http.TV_SOURCES. The service keeps a source from standing in two places.
    sources = [(name, name) for name in ("TheIntroDB", "IntroDB.app", "IntroHater", "AniSkip")] + [("49052", "None")]
    lookup_on = [("tv_use_online_segment_lookup", "true")]
    labelenum_setting(g, "tv_online_source_1", 0, "49428", "32066", "TheIntroDB", sources, en=lookup_on)
    labelenum_setting(g, "tv_online_source_2", 0, "49429", "32066", "IntroDB.app", sources, en=lookup_on)
    labelenum_setting(g, "tv_online_source_3", 0, "49430", "32066", "IntroHater", sources, en=lookup_on)
    labelenum_setting(g, "tv_online_source_4", 0, "49431", "32066", "AniSkip", sources, en=lookup_on)
    # Up to 8.44: which of two sources came first. online_source_order.py carries it over.
    string_setting(g, "tv_online_merge_priority", 0, "49428", "32066", "TheIntroDBFirst", stored=True)
    labelenum_setting(
        g,
        "tv_segment_source_priority",
        0,
        "32030",
        "32063",
        "LocalFirst",
        enum_a("Local first|Online first", "LocalFirst|OnlineFirst"),
    )
    g = ET.SubElement(cat, "group", id="g_mov", label="32060")
    bool_setting(g, "movie_use_local_chapter_edl", 0, "32028", "32052", True)
    bool_setting(g, "movie_use_online_segment_lookup", 0, "32029", "32064", False)
    labelenum_setting(
        g,
        "movie_online_merge_priority",
        0,
        "32067",
        "32068",
        "TheIntroDBFirst",
        enum_a(
            "TheIntroDB first|IntroDB.app first", "TheIntroDBFirst|IntroDBFirst"
        ),
    )
    labelenum_setting(
        g,
        "movie_segment_source_priority",
        0,
        "32030",
        "32054",
        "LocalFirst",
        enum_a("Local first|Online first", "LocalFirst|OnlineFirst"),
    )

    g = ET.SubElement(cat, "group", id="g_conflict", label="")
    bool_setting(g, "source_conflict_prompt", 0, "46043", "46044", False)

    # ---- 30002 toasts ----
    cat = ET.SubElement(section, "category", id="toasts", label="30002")
    g = ET.SubElement(cat, "group", id="g_toast", label="")
    bool_setting(
        g,
        "show_not_found_toast_for_tv_episodes",
        0,
        "33000",
        "31018",
        True,
    )
    bool_setting(
        g,
        "show_not_found_toast_for_movies",
        0,
        "33001",
        "31019",
        False,
    )
    bool_setting(
        g,
        "show_toast_for_overlapping_nested_segments",
        2,
        "33002",
        "31020",
        False,
    )
    bool_setting(
        g,
        "show_toast_for_skipped_segment",
        0,
        "33003",
        "31021",
        True,
    )
    bool_setting(
        g,
        "show_toast_for_segment_marker",
        0,
        "33004",
        "33005",
        True,
        vis=[("segment_marker_enabled", "true")],
    )
    bool_setting(
        g,
        "toast_online_segments_applied",
        1,
        "33006",
        "33007",
        True,
    )

    # ---- 30005 marker ----
    cat = ET.SubElement(section, "category", id="marker", label="30005")
    g = ET.SubElement(cat, "group", id="g_marker", label="")
    v_marker = [("segment_marker_enabled", "true")]
    bool_setting(g, "segment_marker_enabled", 0, "36000", "36001", False)
    bool_setting(
        g, "segment_marker_auto_save", 1, "36002", "36003", False, vis=v_marker
    )
    labelenum_setting(
        g,
        "segment_marker_save_format",
        2,
        "36017",
        "36018",
        "Both",
        enum_a("Both|EDL only|Chapters XML only", "Both|EDL|XML"),
        vis=v_marker,
    )
    labelenum_setting(
        g,
        "segment_marker_file_permissions",
        2,
        "36006",
        "36007",
        "Default",
        enum_a(
            "Leave unchanged (no chmod)|World-readable (644)|World-writable (666)",
            "Default|644|666",
        ),
        vis=v_marker,
    )
    labelenum_setting(
        g,
        "segment_marker_existing_policy",
        2,
        "36031",
        "36032",
        "MergeNonOverlapping",
        enum_a(
            "Merge non-overlapping|Keep both (old starts after new)|Overwrite overlapping|Append always|Replace file|Ask each time",
            "MergeNonOverlapping|KeepBothOldAfterNew|OverwriteOverlapping|AppendAlways|ReplaceFile|AskEachTime",
        ),
        vis=v_marker,
    )
    bool_setting(g, "segment_marker_overlay", 1, "49300", "49301", True, vis=v_marker)
    int_setting(g, "segment_marker_overlay_seconds", 2, "49302", "49303", 8, minimum=3, maximum=30, step=1, slider=True,
                vis=v_marker + [("segment_marker_overlay", "true")])
    bool_setting(
        g,
        "segment_marker_backup_before_write",
        1,
        "36033",
        "36034",
        True,
        vis=v_marker,
    )
    string_setting(
        g,
        "segment_marker_keyboard_shortcut",
        2,
        "36019",
        "36020",
        "ctrl+e",
        vis=v_marker,
    )
    labelenum_setting(
        g,
        "segment_marker_keyboard_press_type",
        2,
        "36029",
        "36030",
        "normal",
        enum_a("Normal press|Long press", "normal|longpress"),
        vis=v_marker,
    )
    string_setting(
        g,
        "segment_marker_remote_button",
        2,
        "36021",
        "36022",
        "",
        vis=v_marker,
    )
    labelenum_setting(
        g,
        "segment_marker_remote_press_type",
        2,
        "36027",
        "36028",
        "normal",
        enum_a("Normal press|Long press", "normal|longpress"),
        vis=v_marker,
    )
    action_setting(
        g,
        "segment_marker_action_discover",
        2,
        "36023",
        "36024",
        "RunScript(service.skippy,discover_button)",
        vis=v_marker,
    )
    action_setting(
        g,
        "segment_marker_action_keymap",
        2,
        "36025",
        "36026",
        "RunScript(service.skippy,install_keymap)",
        vis=v_marker,
    )

    # ---- 30006 editor ----
    cat = ET.SubElement(section, "category", id="editor", label="30006")
    g = ET.SubElement(cat, "group", id="g_edit", label="")
    v_ed = [("segment_editor_enabled", "true")]
    bool_setting(g, "segment_editor_enabled", 1, "37000", "37001", False)
    labelenum_setting(
        g,
        "segment_editor_save_format",
        2,
        "36017",
        "37002",
        "Both",
        enum_a("Both|EDL only|Chapters XML only", "Both|EDL|XML"),
        vis=v_ed,
    )
    labelenum_setting(
        g,
        "segment_editor_file_permissions",
        2,
        "36006",
        "36007",
        "Default",
        enum_a(
            "Leave unchanged (no chmod)|World-readable (644)|World-writable (666)",
            "Default|644|666",
        ),
        vis=v_ed,
    )
    bool_setting(
        g,
        "segment_editor_backup_before_write",
        2,
        "36033",
        "36034",
        True,
        vis=v_ed,
    )
    bool_setting(
        g,
        "segment_editor_fullscreen_overlay",
        1,
        "37010",
        "37011",
        False,
        vis=v_ed,
    )
    labelenum_setting(g, "segment_editor_style", 1, "49190", "49191", "fg_dark",
                      [("49187", "fg_dark"), ("49188", "fg_frost"), ("49189", "fg_clear")], vis=v_ed)
    # List and drawer: the video small above the timeline (the user's default, 2026-11-19) or full screen
    bool_setting(g, "segment_editor_small_video", 1, "49237", "49238", True, vis=v_ed)
    # after a start or end was set: looks for a black or quiet cut near it and offers to move there (8.39.0)
    bool_setting(g, "segment_editor_offer_cut", 1, "49326", "49327", True, vis=v_ed)
    labelenum_setting(
        g, "segment_editor_layout",
        1,
        "49003",
        "49004",
        "side",
        enum_a("List and drawer|Drawer|Classic", "side|drawer|classic"),
        vis=v_ed,
    )
    string_setting(
        g,
        "segment_editor_keyboard_shortcut",
        2,
        "37004",
        "37005",
        "ctrl+shift+e",
        vis=v_ed,
    )
    labelenum_setting(
        g,
        "segment_editor_keyboard_press_type",
        2,
        "36029",
        "36030",
        "normal",
        enum_a("Normal press|Long press", "normal|longpress"),
        vis=v_ed,
    )
    string_setting(
        g,
        "segment_editor_remote_button",
        2,
        "37006",
        "37007",
        "",
        vis=v_ed,
    )
    labelenum_setting(
        g,
        "segment_editor_remote_press_type",
        2,
        "37008",
        "37009",
        "normal",
        enum_a("Normal press|Long press", "normal|longpress"),
        vis=v_ed,
    )
    action_setting(
        g,
        "segment_editor_action_discover",
        2,
        "37014",
        "37015",
        "RunScript(service.skippy,discover_editor_button)",
        vis=v_ed,
    )
    action_setting(
        g,
        "segment_editor_action_keymap",
        2,
        "37016",
        "37017",
        "RunScript(service.skippy,install_editor_keymap)",
        vis=v_ed,
    )
    g = ET.SubElement(cat, "group", id="g_sidecar_check", label="")
    action_setting(
        g,
        "settings_action_check_sidecars",
        0,
        "49377",
        "49378",
        "RunScript(service.skippy,check_sidecars)",
    )

    # ---- 39000 online segment upload (Expert) ----
    cat = ET.SubElement(section, "category", id="online_upload", label="39000")
    g = ET.SubElement(cat, "group", id="g_online_upload", label="")
    bool_setting(
        g,
        "online_upload_enabled",
        3,
        "39025",
        "39026",
        False,
    )
    bool_setting(g, "online_upload_to_theintrodb", 3, "49432", "39002", False, en=[("online_upload_enabled", "true")])
    string_setting(g, "online_upload_theintrodb_api_key", 3, "39003", "39004", hidden=True, vis=[("online_upload_to_theintrodb", "true")])
    bool_setting(g, "online_upload_to_introdb", 3, "49433", "39002", False, en=[("online_upload_enabled", "true")])
    string_setting(g, "online_upload_introdb_api_key", 3, "39005", "39006", hidden=True, vis=[("online_upload_to_introdb", "true")])
    bool_setting(g, "online_upload_to_introhater", 3, "49434", "39002", False, en=[("online_upload_enabled", "true")])
    string_setting(g, "online_upload_introhater_api_key", 3, "49435", "49436", hidden=True, vis=[("online_upload_to_introhater", "true")])
    # Up to 8.44: one target for all uploads. online_source_order.py turns it into the switches above.
    string_setting(g, "online_upload_default_target", 3, "39001", "39002", "Both", stored=True)
    labelenum_setting(
        g,
        "sync_local_to_online",
        3,
        "39057",
        "39058",
        "Off",
        enum_a("Off|Ask", "Off|Ask"),
        en=[("online_upload_enabled", "true")],
    )

    # ---- 30007 backup / restore ----
    cat = ET.SubElement(section, "category", id="backup", label="30007")
    g = ET.SubElement(cat, "group", id="g_backup", label="")
    action_setting(
        g,
        "settings_action_backup",
        2,
        "38000",
        "38001",
        "RunScript(service.skippy,backup_settings)",
    )
    action_setting(
        g,
        "settings_action_restore",
        2,
        "38002",
        "38003",
        "RunScript(service.skippy,restore_settings)",
    )
    action_setting(
        g,
        "settings_action_backup_profile_data",
        2,
        "38009",
        "38010",
        "RunScript(service.skippy,backup_profile_data)",
    )
    action_setting(
        g,
        "settings_action_restore_profile_data",
        2,
        "38011",
        "38012",
        "RunScript(service.skippy,restore_profile_data)",
    )

    # ---- 44060 title autoskip ----
    cat = ET.SubElement(section, "category", id="title_autoskip", label="44060")
    g = ET.SubElement(cat, "group", id="g_title_autoskip", label="")
    bool_setting(g, "per_show_autoskip_override", 0, "44005", "44006", False)
    int_setting(g, "per_show_autoskip_after", 0, "49306", "49307", 3, minimum=1, maximum=10, step=1, slider=True,
                vis=[("per_show_autoskip_override", "true")])
    action_setting(
        g,
        "settings_action_manage_show_overrides",
        0,
        "44061",
        "44062",
        "RunScript(service.skippy,manage_show_overrides)",
    )
    action_setting(
        g,
        "settings_action_clear_show_overrides",
        1,
        "44007",
        "44008",
        "RunScript(service.skippy,clear_show_overrides)",
    )

    # ---- 44020 statistics ----
    cat = ET.SubElement(section, "category", id="statistics", label="44020")
    g = ET.SubElement(cat, "group", id="g_stats", label="")
    action_setting(
        g,
        "settings_action_show_statistics",
        0,
        "44020",
        "44034",
        "RunScript(service.skippy,show_statistics)",
    )
    action_setting(
        g,
        "settings_action_reset_statistics",
        1,
        "44032",
        "44035",
        "RunScript(service.skippy,reset_statistics)",
    )

    # ---- 30003 debug ----
    cat = ET.SubElement(section, "category", id="debug", label="30003")
    g = ET.SubElement(cat, "group", id="g_diag", label="")
    action_setting(
        g,
        "settings_action_show_diagnostics",
        0,
        "48010",
        "48011",
        "RunScript(service.skippy,show_diagnostics)",
    )
    g = ET.SubElement(cat, "group", id="g_dbg", label="")
    bool_setting(g, "enable_verbose_logging", 3, "34000", "34001", False)
    labelenum_setting(
        g,
        "skippy_log_detail_level",
        3,
        "34002",
        "34003",
        "Normal",
        enum_a("Errors only|Normal|All detail", "ErrorOnly|Normal|All"),
        en=[("enable_verbose_logging", "true")],
    )

    ET.indent(root, space="    ")
    out_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "resources",
        "settings.xml",
    )
    _hide_custom_only_in_native(playback_cat)
    _studio_only(root)
    tree = ET.ElementTree(root)
    # Avoid `<tag />` for empty elements — some Kodi builds mishandle `<default />` for strings.
    tree.write(
        out_path,
        encoding="utf-8",
        xml_declaration=True,
        short_empty_elements=False,
    )
    with open(out_path, encoding="utf-8") as f:
        x = f.read()
    x = x.replace(
        '<?xml version=\'1.0\' encoding=\'utf-8\'?>',
        '<?xml version="1.0" encoding="utf-8" standalone="yes"?>',
    )
    x = x.replace(
        "<?xml version='1.0' encoding='utf-8'?>",
        '<?xml version="1.0" encoding="utf-8" standalone="yes"?>',
    )
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(x)
    save_name_label_strings()
    print("Wrote", out_path)


if __name__ == "__main__":
    main()
