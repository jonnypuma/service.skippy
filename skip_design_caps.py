# -*- coding: utf-8 -*-
"""Which rows of the Skip Studio (and which of their choices) each drawn design really uses (8.36.7).

Every design does not draw everything: a design without a bar has nothing for Progress countdown to turn, the
Poster card's Size Minimal has no room for the time on Skip, and so on. The Studio dims what a design does not use
and greys the choices of a row that it does not draw, so that every row that can be changed changes something.

What a design uses is found by drawing it (``probe``): the design is drawn with the defaults, then with each choice
of each row in turn; a row whose choices all draw the same picture is not used, and a choice that draws the same
picture as an earlier choice of the row is not drawn (Circle on a design that only has a line). A few rows act while
the dialog plays, not on the picture; they follow from what the picture has (``_runtime``). The result is written to
``skip_design_caps_table.py`` by ``tools/gen_design_caps.py``; ``tests/test_design_caps.py`` draws everything again
and fails when the table is out of date.
"""

from __future__ import annotations

import json

# The overlays a gradient changes (skip_canvas.overlay_ops), and the one whose direction can be chosen.
GRADIENT_OVERLAYS = ("Square", "Round")
DIRECTION_OVERLAYS = ("Square",)
# Rows whose choices are greyed one by one. Elsewhere two choices can draw alike by chance (a look whose own corners
# are round, an accent that is the look's own colour) without one of them being "not drawn".
PER_CHOICE = (4161,)  # Progress: Line, Circle, Fill, Off (skip_dialog_customize_ui.ID_CV_PROGRESS)


def _table():
    try:
        from skip_design_caps_table import TABLE
    except Exception:
        return {}
    return TABLE


def key_of(draft) -> str:
    import skip_layouts

    mode = str(draft.get("skip_dialog_mode") or "Full")
    return "%s/%s" % (skip_layouts.normalize_layout(draft.get(skip_layouts.KEY_LAYOUT)), mode)


def unused(draft, cid) -> bool:
    """True when the design of ``draft`` does not use row ``cid`` at all."""
    return _table().get(key_of(draft), {}).get(cid) == "all"


def dead_choices(draft, cid) -> tuple:
    """The stored values of row ``cid`` that the design of ``draft`` does not draw (they look like another)."""
    found = _table().get(key_of(draft), {}).get(cid)
    return tuple(found) if isinstance(found, (list, tuple)) else ()


def reason(draft, cid) -> str:
    """Why row ``cid`` does nothing for this draft: "design" (the design does not use it), "accent" (Bar colour
    while an Accent colour is chosen), "overlay" (a gradient without an overlay that fades), "bottom" (Keep clear of
    subtitles for a dialog that is not at the bottom), or "" when it works."""
    import skip_dialog_customize_ui as base
    import skip_layouts

    if unused(draft, cid):
        return "design"
    if cid == base.ID_BAR_COLOR:
        accent = skip_layouts.normalize_choice(draft.get("skip_canvas_accent"), [row[0] for row in base.ACCENT_NAMES], "Auto")
        return "" if accent == "Auto" else "accent"
    if cid in (base.ID_CV_GRADIENT, base.ID_CV_GRADIENT_TYPE):
        overlay = skip_layouts.normalize_overlay(draft.get(skip_layouts.KEY_OVERLAY))
        wanted = GRADIENT_OVERLAYS if cid == base.ID_CV_GRADIENT else DIRECTION_OVERLAYS
        return "" if overlay in wanted else "overlay"
    if cid == base.ID_CV_SUBTITLES:
        import skip_canvas as cv
        import skip_canvas_dialog as cvd
        import skip_studio_ui as su

        layout = base.draft_layout(draft)
        size = cvd.SIZE_NAMES.get(getattr(layout, "size", None), "Full")
        return "" if cv.stands_low(getattr(layout, "name", ""), size, su.place_of(draft)) else "bottom"
    return ""


# ---------------------------------------------------------------------------------------- the probe
def probed_rows() -> tuple:
    """The rows the probe steps through: the Studio's rows of a drawn design that change the picture."""
    import skip_dialog_customize_ui as base

    return (base.ID_LOOK, base.ID_CORNERS, base.ID_CV_BACKGROUND, base.ID_OVERLAY, base.ID_CV_PROGRESS, base.ID_CV_BAR_EDGES,
            base.ID_CV_ACCENT, base.ID_BAR_COLOR, base.ID_POSITION, base.ID_CV_DISTANCE, base.ID_CV_ZOOM, base.ID_CV_KICKER,
            base.ID_CV_NESTED, base.ID_CV_SKIP_LABEL, base.ID_CV_TIME, base.ID_DURATION_FORMAT, base.ID_DURATION_CONTENT,
            base.ID_CV_TEXT_SIZE, base.ID_CV_CLOSE, base.ID_CV_ICONS, base.ID_COUNTDOWN, base.ID_CV_SAVED,
            base.ID_CV_SUBTITLES)


def _value(draft, cid):
    """What row ``cid`` is set to in ``draft`` (the value its choices are known by)."""
    import skip_dialog_customize_ui as base
    import skip_layouts
    import skip_studio_ui as su

    if cid == base.ID_CV_PROGRESS:
        return su.progress_state(draft)
    if cid == base.ID_POSITION:
        return su.place_of(draft)
    if cid in base.CANVAS_CHOICES:
        key, names, default = base.CANVAS_CHOICES[cid][:3]
        return skip_layouts.normalize_choice(draft.get(key), [row[0] for row in names], default)
    key = su.ROW_KEYS.get(cid)
    return draft.get(key) if key else None


def _signature(addon, draft) -> str:
    """The picture a draft draws (the Studio's preview, with a segment inside another), as text."""
    import skip_canvas as cv
    import skip_dialog_customize_ui as base

    layout = base.draft_layout(draft)
    options, texts, _heading, _kicker = base.preview_parts(addon, draft, layout, False)
    drawing = cv.draw(options, texts)
    # the corners count too: the pictures of the panels and buttons are taken for them
    return json.dumps([round(drawing.width, 1), round(drawing.height, 1), round(drawing.left, 1), round(drawing.top, 1),
                       drawing.zoom, drawing.corners, drawing.ops], sort_keys=True, default=str)


def _choices(addon, draft, cid) -> list:
    """``[(value, signature)]`` of every choice of row ``cid``, the draft's own first."""
    import skip_dialog_customize_ui as base
    import skip_studio_ui as su

    class Stepper(base.SkipDialogCustomize):
        def __init__(self, start):  # pylint: disable=super-init-not-called
            self._draft = dict(start)
            self.addon = addon
            self._preview_type = base.MOCK_SEGMENT_LABEL

        def refresh_mockup(self):
            pass

    step = Stepper(draft)
    out, seen = [], set()
    for _ in range(12):
        value = _value(step._draft, cid)
        marker = json.dumps(value, default=str)
        if marker in seen:
            break
        seen.add(marker)
        out.append((value, _signature(addon, step._draft)))
        if cid == base.ID_CV_PROGRESS:
            states = [state for state, _sid, _name in su.PROGRESS_STATES]
            su.set_progress_state(step._draft, states[(states.index(su.progress_state(step._draft)) + 1) % len(states)])
        elif cid == base.ID_POSITION:
            import skip_canvas as cv

            place = cv.PLACES[(cv.PLACES.index(su.place_of(step._draft)) + 1) % len(cv.PLACES)]
            step._draft["skip_canvas_place"] = place
        else:
            step._nudge(cid, 1)
    return out


def _runtime(addon, draft, rows) -> dict:
    """The rows that act while the dialog plays, from what the picture has."""
    import skip_canvas as cv
    import skip_dialog_customize_ui as base

    layout = base.draft_layout(draft)
    options, texts, _heading, _kicker = base.preview_parts(addon, draft, layout, False)
    ops = cv.draw(options, texts).ops
    buttons = {op.get("which") for op in ops if op.get("t") == "button"}
    bar = rows.get(base.ID_COUNTDOWN) != "all"  # the countdown turns a bar the design shows
    out = {}
    if not bar:
        out[base.ID_SMOOTH] = "all"
    if not {"skip", "close"} <= buttons:
        out[base.ID_CV_FOCUS] = "all"
    if not any(str(op.get("slot", "")).startswith("plate") or (op.get("t") == "button" and op.get("panel")) for op in ops):
        out[base.ID_OPACITY] = "all"
    if not any(op.get("shadow") for op in ops):
        out[base.ID_CV_OUTLINE] = "all"
    if not any(op.get("shadow") and op.get("t") == "text" for op in ops):
        out[base.ID_CV_SHADOW] = "all"
    return out


def probe(addon, designs=None) -> dict:
    """``{"Design/Mode": {row id: "all" | [values not drawn]}}`` for every drawn design in every size."""
    import skip_dialog_customize_ui as base
    import skip_layouts

    start = base.load_skip_dialog_draft(addon)
    start.update({"skip_dialog_type": "Custom", "skip_canvas_place": "", "skip_dialog_position": "BottomRight"})
    names = designs or sorted({layout.name for layout in skip_layouts._CANVAS})
    table = {}
    for name in names:
        for mode in base.MODES:
            draft = dict(start, **{skip_layouts.KEY_LAYOUT: name, "skip_dialog_mode": mode})
            rows = {}
            for cid in probed_rows():
                choices = _choices(addon, draft, cid)
                pictures = [signature for _value, signature in choices]
                if len(set(pictures)) <= 1:
                    rows[cid] = "all"
                    continue
                if cid not in PER_CHOICE:
                    continue  # a choice that draws like another is only greyed where that is what it means
                dead, kept = [], []
                for value, signature in choices:
                    if signature in kept:
                        dead.append(value)
                    else:
                        kept.append(signature)
                if dead:
                    rows[cid] = sorted(dead, key=str)
            rows.update(_runtime(addon, draft, rows))
            table["%s/%s" % (name, mode)] = rows
    return table
