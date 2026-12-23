# -*- coding: utf-8 -*-
"""Settings UI for the per-title skip rules: always skip, ask or never skip a segment type in one show or film."""

from __future__ import annotations

import xbmc

from per_show_overrides import (
    MODE_ASK,
    MODE_AUTO,
    MODE_NEVER,
    RULE_MODES,
    clear_rule,
    delete_override,
    list_title_entries,
    load_overrides,
    override_key_for_identity,
    save_override,
)
from settings_utils import (
    format_segment_label_for_ui,
    get_addon,
    get_localized,
    log,
    notify_skippy,
)

_MODE_TEXT = {
    MODE_AUTO: (48026, "Skip automatically"),
    MODE_ASK: (48027, "Ask"),
    MODE_NEVER: (48028, "Never skip"),
}


def mode_text(addon, mode) -> str:
    string_id, default = _MODE_TEXT.get(mode, _MODE_TEXT[MODE_NEVER])
    return get_localized(addon, string_id, default)


def title_entry_row(entry: dict, addon=None):
    """``(title, "Rules: 2")`` for the panel row; the value column is too narrow to spell the rules out."""
    title = (entry.get("title") or entry.get("key") or "?").strip() or "?"
    count = len(entry.get("rules") or {})
    return title, get_localized(addon, 49325, "Rules: %s", count) if count else ""


def playing_title():
    """``(key, title)`` of the show or film playing now, or ``(None, "")``."""
    try:
        player = xbmc.Player()
        if not player.isPlayingVideo():
            return None, ""
        from remote_segments import get_enriched_item_for_path, library_title_identity

        identity = library_title_identity(get_enriched_item_for_path(player.getPlayingFile()))
        return override_key_for_identity(identity), (identity or {}).get("title") or ""
    except Exception as exc:
        log("⚠ Title rules: could not read the playing title (%s)" % exc)
        return None, ""


def _saved_rules(key) -> dict:
    return {label: mode for label, mode in load_overrides(key).items() if mode in RULE_MODES}


def _type_choices(rules) -> list:
    """Every segment type, then rules on names that are no longer a type."""
    from segment_types import get_types

    ids = [row["id"] for row in get_types()]
    return ids + sorted(label for label in rules if label not in ids)


def _pick_mode(addon, title, label, current) -> None:
    from segment_types import get_user_skip_mode

    from skippy_panel_ui import show_panel_list_pick

    general = get_localized(
        addon, 49321, "As in Segment types (%s)", mode_text(addon, get_user_skip_mode(label))
    )
    modes = [None] + list(RULE_MODES)
    key, name = title
    index = show_panel_list_pick(
        format_segment_label_for_ui(label),
        [general] + [mode_text(addon, mode) for mode in RULE_MODES],
        subtitle=name,
        preselect=modes.index(current) if current in modes else 0,
        cancel_label=get_localized(addon, 35019, "Cancel"),
    )
    if index < 0 or index >= len(modes) or modes[index] == current:
        return
    ok = save_override(key, label, modes[index], title=name) if modes[index] else clear_rule(key, label)
    if not ok:
        notify_skippy(
            addon,
            get_localized(addon, 44068, "Could not change the rules for that title."),
            title=get_localized(addon, 43000, "Skippy"),
        )


def _remove_all(addon, key, name) -> bool:
    from skippy_panel_ui import show_panel_yesno

    message = "%s\n\n%s" % (
        get_localized(addon, 44065, "Remove the rules for %s?", name),
        get_localized(addon, 44066, "Your general settings then apply to this title again."),
    )
    if not show_panel_yesno(
        get_localized(addon, 44060, "Title rules"),
        message,
        get_localized(addon, 44070, "Delete"),
        get_localized(addon, 35019, "Cancel"),
    ):
        return False
    removed = delete_override(key)
    notify_skippy(
        addon,
        get_localized(addon, 44067, "Removed the rules for %s", name)
        if removed
        else get_localized(addon, 44068, "Could not change the rules for that title."),
        title=get_localized(addon, 43000, "Skippy"),
    )
    return removed


def edit_title_rules(addon, key, name) -> None:
    """One title: its segment types with what Skippy does with each; loops until closed."""
    from skippy_panel_ui import show_panel_list_pick

    position = 0
    while True:
        rules = _saved_rules(key)
        labels = _type_choices(rules)
        rows = [
            (
                format_segment_label_for_ui(label),
                mode_text(addon, rules[label]) if label in rules else "–",
            )
            for label in labels
        ]
        if rules:
            rows.append(get_localized(addon, 49324, "Remove all rules for this title"))
        index = show_panel_list_pick(
            name,
            rows,
            subtitle=get_localized(addon, 49323, "Choose what Skippy does with each segment type in this title."),
            preselect=position,
            cancel_label=get_localized(addon, 40001, "Close"),
        )
        if index < 0 or index >= len(rows):
            return
        position = index
        if index < len(labels):
            _pick_mode(addon, (key, name), labels[index], rules.get(labels[index]))
        elif _remove_all(addon, key, name):
            return


def show_manage_title_autoskip_modal() -> None:
    """
    The titles with rules, the title playing now first; selecting one opens its rules.

    Loops until the user closes the window, or there is nothing to list.
    """
    from skippy_panel_ui import show_panel_list_pick, show_panel_message

    addon = get_addon()
    heading = get_localized(addon, 44060, "Title rules")
    playing_key, playing_name = playing_title()
    position = 0
    try:
        while True:
            entries = [entry for entry in list_title_entries(auto_only=False) if entry["rules"]]
            rows = [title_entry_row(entry, addon) for entry in entries]
            targets = [(entry["key"], entry["title"]) for entry in entries]
            if playing_key:
                at = next((i for i, target in enumerate(targets) if target[0] == playing_key), None)
                value = rows.pop(at)[1] if at is not None else ""
                target = targets.pop(at) if at is not None else (playing_key, playing_name or playing_key)
                rows.insert(0, (get_localized(addon, 49322, "Playing now: %s", target[1]), value))
                targets.insert(0, target)
            if not rows:
                show_panel_message(
                    heading,
                    get_localized(
                        addon,
                        44063,
                        "No title rules saved yet. Open this window while a show or film from your library plays to add one.",
                    ),
                    get_localized(addon, 40001, "Close"),
                )
                return
            index = show_panel_list_pick(
                heading,
                rows,
                subtitle=get_localized(addon, 44064, "Select a title to change its rules."),
                preselect=min(position, len(rows) - 1),
                cancel_label=get_localized(addon, 40001, "Close"),
            )
            if index < 0 or index >= len(targets):
                return
            position = index
            edit_title_rules(addon, *targets[index])
    except Exception as exc:
        log("⚠ Title rules window failed (%s)" % exc)
