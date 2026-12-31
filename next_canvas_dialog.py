# -*- coding: utf-8 -*-
"""The next episode popup in a drawn design (``next_canvas``).

It is ``next_episode_dialog.NextEpisodeDialog`` for everything that matters to the caller: the
answer, the countdown, when it closes by itself. The drawing is that of the drawn skip dialog: the
skin file ``SkipCanvas.xml`` holds picture slots and two buttons, and ``skip_canvas_draw.Canvas``
places everything. Play now is the engine's Skip button, Cancel its Close button.
"""

from __future__ import annotations

import os
import threading
import types

import next_canvas as nc
import next_canvas_extras
import next_episode_extras as extras_of
import next_episode_dialog as base
import next_episode_notice as notice
import next_movie_ideas as ideas
import next_layouts as nl
import skip_canvas as cv
import skip_canvas_dialog as scd
import skip_canvas_draw as draw
import skip_layouts as sl
from addon_skin_resolution import reconcile_window_xml_skin_resolution
from next_episode_appearance import FOCUS_CLOSE, KEY_FOCUS, KEY_POSITION, KEY_PROGRESS, seconds_left
from next_episode_lookup import is_movie_item, parse_int
from settings_utils import addon_get_setting_text, get_localized, log, log_always

PREFIX, OPTION_KEYS = nc.PREFIX, nc.OPTION_KEYS
# what the skip dialog calls a setting -> the Up Next name for the same choice
_TWINS = {
    scd.KEY_CORNERS: "corners", scd.KEY_CLOSE: "close", scd.KEY_ICONS: "icons", scd.KEY_PROGRESS: "progress",
    scd.KEY_ACCENT: "accent", scd.KEY_ZOOM: "zoom", "skip_canvas_place": "place", "skip_canvas_distance": "distance",
    sl.KEY_OVERLAY: "overlay", scd.KEY_GRADIENT_ON: "overlay_gradient", scd.KEY_GRADIENT: "gradient",
    sl.KEY_APPEAR: "appear", sl.KEY_LEAVE: "leave", sl.KEY_PULSE: "pulse", scd.KEY_TEXT_SHADOW: "text_shadow",
    scd.KEY_TEXT_OUTLINE: "outline", scd.KEY_TEXT_SIZE: "text_size", scd.KEY_KICKER: "kicker",
    scd.KEY_SUBTITLES: "subtitles",
}


def setting_keys() -> list:
    return [PREFIX + name for name in OPTION_KEYS]


def reader(addon, draft):
    """``get(name)``: an option of the drawn popup, from the draft when it has it, else from the settings."""
    def get(name):
        key = PREFIX + name
        if draft and draft.get(key) not in (None, ""):
            return str(draft[key])
        found = addon_get_setting_text(addon, key, "") if addon else ""
        return found if found not in (None, "") else OPTION_KEYS[name]
    return get


def _yes(text) -> bool:
    return str(text).strip().lower() in ("true", "1", "yes")


def look_for(addon, draft):
    """The look the popup of a draft is drawn in: its own, the skip dialog's or the one that goes with the skin."""
    get = reader(addon, draft)
    look = (draft or {}).get(nl.KEY_LAYOUT_LOOK)
    if _yes(get("follow_skin")):
        # Follow the skin style: the look that goes with what the skin is showing (a skin without one keeps the popup's)
        import skin_look

        return skin_look.current() or look
    if _yes(get("same_look")):
        # Same look as the skip dialog: whatever look that one has now
        return (addon_get_setting_text(addon, sl.KEY_LOOK, "") if addon else "") or look
    return look


def options_for(addon, draft, design) -> cv.Options:
    """The options of a drawn Up Next design: the skip dialog's own reading of the same choices."""
    get = reader(addon, draft)
    draft = draft or {}

    def get_text(key, default):
        return get(_TWINS[key]) if key in _TWINS else default

    def get_bool(key, default):
        if key == "show_progress_bar":
            return bool(draft.get(KEY_PROGRESS, True))
        return _yes(get(_TWINS[key])) if key in _TWINS else default

    layout = types.SimpleNamespace(name=design, size=sl.SIZE_FULL)
    look = look_for(addon, draft)
    options = scd.options_from(get_text, get_bool, layout, look, draft.get(KEY_POSITION), preview=bool(draft.get("_preview")))
    picture = picture_choice(get("picture"))
    if nl.normalize_layout(draft.get(nl.KEY_LAYOUT)) == "Poster" and picture != "Off":
        picture = "Poster"  # the Poster card is the Card with the show's poster
    try:
        speed = max(0, min(600, int(float(get("speed")))))
    except (TypeError, ValueError):
        speed = 0
    return cv.dataclasses.replace(
        options, size=nc.form(get("form")), falling=True, plot=_yes(get("plot")), picture=picture,
        fallback=sl.normalize_choice(get("fallback"), ("Fanart", "Poster", "Nothing"), "Fanart"),
        fill_on=sl.normalize_choice(get("fill_on"), ("Button", "Card", "Picture"), "Button"),
        caps=sl.normalize_choice(get("caps"), ("Look", "On", "Off"), "Look"),
        time=_yes(get("time")), credits=_yes(get("credits")), speed=speed,
        focus_style=sl.normalize_choice(get("focus_style"), ("Look", "Accent", "Outline"), "Look"),
        background=sl.normalize_choice(get("background"), cv.BACKGROUNDS, "None"),
        art_edges=sl.normalize_choice(get("art_edges"), cv.ART_EDGES, "Look"),
        bar_edges=sl.normalize_choice(get("bar_edges"), cv.BAR_EDGES, "Straight"),
        # Takeover + video: what is playing small at the top right (the whole-screen form only)
        video=nl.normalize_layout(draft.get(nl.KEY_LAYOUT)) == nl.LAYOUT_TAKE_VIDEO and nc.form(get("form")) == "Full")


PICTURES = ("Episode", "Poster", "Both", "Fanart", "Off")


def picture_choice(stored) -> str:
    """The Picture choice as the designs know it. Earlier versions stored a yes or a no."""
    text = str(stored or "").strip()
    if text.lower() in ("true", "1", "yes", "episode", ""):
        return "On"
    if text.lower() in ("false", "0", "no", "off"):
        return "Off"
    return text if text in ("Poster", "Both", "Fanart") else "On"


def minutes(addon, episode) -> str:
    seconds = parse_int((episode or {}).get("runtime"))
    if not seconds or seconds <= 0:
        return ""
    return get_localized(addon, 49196, "%d min") % max(1, int(round(seconds / 60.0)))


def _template(text) -> str:
    """A translated line with ``%s`` for the time left, as a template of the designs (``{cd}``)."""
    return str(text).replace("{", "(").replace("}", ")").replace("%s", "{cd}")


def texts_for(addon, episode, countdown, seconds, percent, still_watching=False, queue=None) -> nc.Texts:
    """What a design writes for an episode (or a film)."""
    episode = episode or {}
    movie = is_movie_item(episode)
    season, number = parse_int(episode.get("season")), parse_int(episode.get("episode"))
    code = ""
    if not movie and season is not None and number is not None and season >= 0 and number >= 0:
        code = "S%d E%d" % (season, number)
    title = (episode.get("title") or "").strip() or code
    if still_watching:
        play, close = get_localized(addon, 47071, "Continue"), get_localized(addon, 47072, "Stop")
        up_next = get_localized(addon, 47070, "Still watching?")
    else:
        play, close = get_localized(addon, 47050, "Play now"), get_localized(addon, 35019, "Cancel")
        up_next = get_localized(addon, 49192, "Up next")
    starts = _template(get_localized(addon, 47124, "Next episode starts in %s"))
    return nc.Texts(
        up_next=up_next, episode=code, mins=minutes(addon, episode), title=title, plot=(episode.get("plot") or "").strip(),
        countdown=countdown, seconds=str(seconds), play=play, close=close,
        # a line with the time left in it keeps its place for the time; without one it ends the line
        starts=starts.replace("{cd}", "").strip(), starts_short=_template(get_localized(addon, 49193, "Starts in %s")).replace("{cd}", "").strip(),
        up_in=_template(get_localized(addon, 49194, "Up next in %s")).replace("{cd}", "").strip(),
        next_word=get_localized(addon, 49195, "Next"),
        thumb=episode.get("thumb") or "", poster=episode.get("poster") or "", fanart=episode.get("fanart") or "",
        logo=episode.get("logo") or "", percent=percent, show=(episode.get("showtitle") or "").strip(),
        play_one=_template(get_localized(addon, 49198, "Play %s")).replace("{cd}", "{ep}"),
        later=get_localized(addon, 49197, "Play a later one"),
        credits=get_localized(addon, 49218, "Watch credits"),
        queue=tuple(queue_row(addon, item) for item in (queue or [episode])),
    )


def queue_row(addon, episode) -> tuple:
    """A card of the Queue: ``(episode, title, minutes, picture)``."""
    season, number = parse_int(episode.get("season")), parse_int(episode.get("episode"))
    code = "S%d E%d" % (season, number) if season is not None and number is not None and season >= 0 and number >= 0 else ""
    if is_movie_item(episode) and (parse_int(episode.get("year")) or 0) > 0:
        code = str(parse_int(episode["year"]))  # a movie has its year there
    return (code, (episode.get("title") or "").strip() or code, minutes(addon, episode),
            episode.get("thumb") or episode.get("fanart") or episode.get("poster") or "")


def sample_queue(addon, episode, design, options):
    """The episodes a Studio preview shows: its one sample, numbered on."""
    count = queue_length(design, options)
    if not count:
        return None
    word = get_localized(addon, 49365, "Episode")
    number = parse_int(episode.get("episode")) or 1
    return [episode] + [dict(episode, episode=number + step, title="%s %d" % (word, number + step)) for step in range(1, count)]


def tick(canvas, shown, secs) -> None:
    """Write the time left wherever a design shows it (the popup every second, the Studio's preview as it plays)."""
    canvas.set_text("countdown", shown)
    canvas.set_text("skip_time", shown)
    canvas.set_text("secs_digits", str(secs))  # Big count: the seconds in large figures
    over = int(secs) <= 0
    # every line that has the time left in it is written again from its template
    for key, (_control, op) in list(canvas.by_key.items()):
        if op and op.get("fmt") and not str(key).startswith("shade:"):
            canvas.set_text(key, op["at_end"] if over and op.get("at_end") else op["fmt"].format(cd=shown, secs=secs))
    canvas.set_left(secs)


# how many of the coming episodes a design shows
QUEUES = {"NQueue": 3, "NBoard": 4, "NLeader": 2, "NFront": 5}


# What was made ready ahead of time for an episode: {"key": its file or title, "queue": [...]}
_READY = {}


def _episode_key(episode) -> str:
    episode = episode or {}
    return str(episode.get("file") or "%s|%s|%s" % (episode.get("showtitle"), episode.get("season"), episode.get("episode")))


def cache_picture(path) -> bool:
    """Have Kodi put a picture into its picture cache now, so it is there when the popup shows it. A
    picture on a network share otherwise loads while the popup is already on screen."""
    if not path:
        return False
    try:
        from urllib.parse import quote

        import xbmcvfs

        url = path if str(path).startswith("image://") else "image://%s/" % quote(str(path), safe="")
        handle = xbmcvfs.File(url)
        try:
            handle.readBytes(16)  # opening it is what makes Kodi cache it
        finally:
            handle.close()
        return True
    except Exception:
        return False


def preload(addon, episode) -> dict:
    """Everything the drawn popup can have ready before it is due (the next episode is known from the
    start of playback): its code and the skin's fonts, its design built once, the episodes of a Queue, and
    its pictures in Kodi's picture cache. Returns what it did, for the log."""
    import time

    from next_episode_appearance import load_popup_draft

    started = time.time()
    episode = episode or {}
    draft = load_popup_draft(addon)
    if not nl.is_drawn(draft.get(nl.KEY_LAYOUT)):
        return {"drawn": False}
    design = nc.design_for(draft.get(nl.KEY_LAYOUT))
    draw.read_fonts()
    queue = []
    options = options_for(addon, draft, design)
    special = notice.of(episode)
    if special:
        design, options = special.design_for(design, options, episode)
    if queue_length(design, options):
        try:
            queue = coming(episode, queue_length(design, options)) or []
        except Exception:
            queue = []
    _READY.clear()
    _READY.update(key=_episode_key(episode), queue=queue)
    texts = texts_for(addon, episode, "0:45", 45, 100.0, queue=queue or None)
    if special:
        special.word(addon, texts, episode, design)
    next_canvas_extras.fill(addon, texts, design, episode, queue)  # (frames of the video are cut here, ahead of time)
    nc.draw(options, texts)
    pictures = [episode.get(name) for name in ("thumb", "fanart", "poster", "logo")]
    pictures += [item.get("thumb") or item.get("fanart") for item in queue]
    cached = sum(1 for path in dict.fromkeys(p for p in pictures if p) if cache_picture(path))
    done = {"drawn": True, "design": design, "queue": len(queue), "pictures": cached, "ms": int((time.time() - started) * 1000)}
    log_always("Up Next made ready ahead: %s" % done)
    return done


def coming(episode, count) -> list:
    """The items of a design that shows several: the episodes that follow each other, or the movies to choose from."""
    if ideas.is_ideas(episode):
        return ideas.queue_of(episode)[:count]
    from next_episode_lookup import find_queue

    return find_queue(episode, count)


def queue_length(design, options) -> int:
    """How many of the coming episodes this design shows in this size (0: only the next one)."""
    return QUEUES.get(design, 0) if design == "NQueue" or options.size == "Full" else 0


def clock(seconds) -> str:
    seconds = max(0, int(round(float(seconds))))
    return "%d:%02d" % (seconds // 60, seconds % 60)


class NextCanvasDialog(scd.Shrinks, base.NextEpisodeDialog):
    def __init__(self, *args, **kwargs):
        self._nc_design = kwargs.pop("design")
        # The flag is off when the window opens (Kodi does not undo an animation whose condition already held then:
        # the dialog stayed unseen for good). The window is empty until the drawing starts, which sets the flag.
        draw.reveal()
        super(NextCanvasDialog, self).__init__(*args, **kwargs)
        self._canvas = None
        self._nc_last = None
        self._nc_queue = []  # the Queue: the episodes of its cards
        self._nc_card = 0  # and the chosen one
        self._nc_names = {}  # control id -> the name the drawing knows it by
        self._nc_facts = None  # what the switched-on extras say about the next episode
        self._nc_revealed = False  # Spoiler-safe: Up has shown what was hidden
        self._nc_stars = 0
        self._nc_was = 0  # where the focus was after the last key (Kodi has moved it before a key is told here)

    def _build(self, head):
        """The options and the texts of the popup as it is now, drawn."""
        left = seconds_left(head, self.total)
        options = options_for(self.addon, self.draft, self._nc_design)
        special = None if self.still_watching else notice.of(self.next_episode)  # it has something else to say
        if special:
            self._nc_design, options = special.design_for(self._nc_design, options, self.next_episode)
        if queue_length(self._nc_design, options) and not self._nc_queue:
            self._nc_queue = self._find_queue(queue_length(self._nc_design, options))
        texts = texts_for(self.addon, self.next_episode, clock(left), max(0, int(round(float(left)))),
                          self._bar_percent(head) or 0.0, self.still_watching, queue=self._nc_queue)
        if not _yes(reader(self.addon, self.draft)("logo")):
            texts.logo = ""
        if special:
            special.word(self.addon, texts, self.next_episode, self._nc_design, self.timed)
        next_canvas_extras.fill(self.addon, texts, self._nc_design, self.next_episode, self._nc_queue)
        if self.still_watching:
            texts.play_word, texts.play_from, texts.start_at = texts.play, "", 0.0
            if self._nc_design in next_canvas_extras.ROUND7:
                # the question stands where these designs say what comes and when
                texts.up_in = texts.long_episode = texts.show = texts.up_next
            elif self._nc_design in next_canvas_extras.ROUND8:
                next_canvas_extras.ask(texts, self._nc_design, options.size)
        if self._nc_facts is None:
            wanted = extras_of.wanted_from(reader(self.addon, self.draft))
            # the preview of a show's end has a real episode to tell about; the Studio's has none
            self._nc_facts = extras_of.sample(wanted) if getattr(self, "preview", False) and not special \
                else extras_of.read(self.next_episode, wanted)
        self._nc_facts["size"] = options.size
        extras_of.apply(self.addon, texts, self._nc_design, self._nc_facts, self.next_episode,
                        revealed=self._nc_revealed, still_watching=self.still_watching)
        self._nc_stars = max(0, getattr(texts.extras, "stars", 0) or 0)
        # Where you'll start: Play, and the countdown running out, begin after the recap and intro
        if texts.start_at and self._nc_design == "NLanding":
            self.next_episode["start_at"] = texts.start_at
        else:
            self.next_episode.pop("start_at", None)
        self._nc_drawn = (options, texts)
        self._canvas.draw(options, texts, build=nc.draw)
        return options

    def _draw_form(self, small):
        """The Island in its small form, or open again, with the time as it is now."""
        options, texts = self._nc_drawn
        head = self._head()
        left = seconds_left(head, self.total)
        texts = cv.dataclasses.replace(texts, countdown=clock(left), seconds=str(max(0, int(round(float(left))))),
                                       percent=self._bar_percent(head) or 0.0)
        if small:
            options, texts.extras = cv.dataclasses.replace(options, size="Minimal"), None
        self._canvas.draw(options, texts, build=nc.draw)
        self._nc_last = self._nc_shown = None
        self._wire_focus()

    def onInit(self):
        draw.conceal()  # as early as can be: Kodi takes a frame or two to act on it
        self._skin_resolution = reconcile_window_xml_skin_resolution(
            self, getattr(self, "_skin_resolution", None), control_ids=(cv.ID_PROBE,)
        )
        head = self._head()
        options = None
        try:
            folder = "720" if str(self._skin_resolution).startswith("720") else "1080"
            media = os.path.join(self.addon.getAddonInfo("path"), "resources", "skins", "default", "media")
            self._canvas = draw.Canvas(self, folder, media)
            self.next_episode.pop("last_one", None)
            options = self._build(head)
            if not self.still_watching and not notice.of(self.next_episode):
                self._form_start(options)  # (a question stays open)
            self._wire_focus()
        except Exception as exc:
            log("Next episode popup (drawn): set-up failed: %s" % exc)
        self._update_countdown(head)
        try:
            # Still unseen: the focus goes where it starts and the buttons take its colours, so that the
            # dialog comes complete and in one piece. Then it is shown, and its parts come as Appears says.
            close_first = (self.draft.get(KEY_FOCUS) == FOCUS_CLOSE and not self.still_watching
                           and options is not None and options.close
                           and self._canvas is not None and self._canvas.drawing.find("close_label") is not None)
            self.setFocusId(cv.ID_CLOSE if close_first else cv.ID_SKIP)
            if self._canvas is not None:
                self._wire_focus()  # (a second time: set before the focus, the directions did not always take)
                self._canvas.set_focus("close" if close_first else "skip")
                log_always("Up Next drawn: %s %s (%s, %s) %s" % (options.design, options.size, options.look, options.place,
                                                         self._canvas.timing))
        except Exception:
            pass
        finally:
            # Uncovered first (every part is still at nothing: each waits for "ready"), then "ready": the parts
            # come from nothing, all together, the way Appears says.
            draw.settle()
            draw.reveal()
            self.setProperty("skippy_dialog_ready", "true")
        self._start_progress_driver()
        threading.Thread(target=self._watch, daemon=True).start()

    def _find_queue(self, count=3) -> list:
        """The next episode and those after it (the preview shows its one so many times)."""
        if _READY.get("key") == _episode_key(self.next_episode) and _READY.get("queue"):
            queue = list(_READY["queue"])  # looked up ahead of time
            queue[0] = self.next_episode  # (the popup rewrites this one in place when a later card is chosen)
        else:
            try:
                queue = coming(self.next_episode, count)
            except Exception:
                queue = []
        queue = queue or [self.next_episode]
        if len(queue) == 1 and getattr(self, "preview", False):
            queue = queue * count
        return queue

    def _wire_board(self, rate):
        """Departure board: the rows stand under each other, Stop after next under them, the stars over them."""
        ops = {op["name"]: op for op in self._canvas.drawing.ops if op["t"] == "hot"}
        names = ["skip"] + sorted(name for name in ops if name.startswith("q"))
        if any(op["t"] == "button" and op["which"] == "last" for op in self._canvas.drawing.ops):
            names.append("last")
        if rate is not None:
            names.insert(0, "rate")
        ids = [cv.HOT_IDS[name] if name in cv.HOT_IDS else cv.BUTTON_IDS[name] for name in names]
        self._nc_names = dict(zip(ids, names))
        controls = [self.getControl(cid) for cid in ids]
        for index, control in enumerate(controls):
            up, down = controls[max(0, index - 1)], controls[min(len(controls) - 1, index + 1)]
            if names[index] == "skip" and self._nc_hiding():
                up = control  # Up shows what Spoiler-safe hides (onAction)
            control.setNavigation(up, down, control, control)
        self._canvas.set_card(self._nc_card)

    def _wire_focus(self):
        """Where Left, Right, Up and Down go: along the cards, along the buttons, and between the two rows."""
        drawing = self._canvas.drawing
        cards = sorted((op for op in drawing.ops if op["t"] == "hot" and op["name"] != "rate"), key=lambda op: op["rect"][0])
        rate = next((op for op in drawing.ops if op["t"] == "hot" and op["name"] == "rate"), None)
        if self._nc_design == "NBoard" and cards:
            self._wire_board(rate)
            return
        buttons = sorted((op for op in drawing.ops if op["t"] == "button"),
                         key=lambda op: (round(op["rect"][1]), op["rect"][0]))
        card_ids = [cv.HOT_IDS[op["name"]] for op in cards]
        button_ids = [cv.BUTTON_IDS[op["which"]] for op in buttons]
        self._nc_names = {cv.HOT_IDS[op["name"]]: op["name"] for op in cards}
        self._nc_names.update({cv.BUTTON_IDS[op["which"]]: op["which"] for op in buttons})
        hiding = self._nc_hiding()
        if rate is not None:
            self._nc_names[cv.HOT_IDS["rate"]] = "rate"
        if not cards and len(buttons) <= 2 and rate is None and not hiding:
            return  # two buttons: the skin file already sends each to the other
        controls = {cid: self.getControl(cid) for cid in card_ids + button_ids}
        stacked = len(buttons) > 1 and len({round(op["rect"][1]) for op in buttons}) == len(buttons)
        stars = self.getControl(cv.HOT_IDS["rate"]) if rate is not None else None

        def step(ids, index, delta):
            return controls[ids[max(0, min(len(ids) - 1, index + delta))]]

        for index, cid in enumerate(card_ids):
            down = controls[button_ids[0]] if button_ids else controls[cid]
            controls[cid].setNavigation(controls[cid], down, step(card_ids, index, -1), step(card_ids, index, 1))
        beside = rate is not None and bool(buttons) and abs(rate["rect"][1] - buttons[0]["rect"][1]) < buttons[0]["rect"][3]
        for index, cid in enumerate(button_ids):
            up = controls[card_ids[min(self._nc_card, len(card_ids) - 1)]] if card_ids else controls[cid]
            left, right, down = step(button_ids, index, -1), step(button_ids, index, 1), controls[cid]
            if stacked:
                up, down = step(button_ids, index, -1), step(button_ids, index, 1)
                left = right = controls[cid]
            if stars is not None:
                # the stars: over the buttons, or in the small form before the first of them
                if beside and index == 0:
                    left = stars
                elif not beside and (index == 0 or not stacked):
                    up = stars
            if hiding:
                up = controls[cid]  # Up shows what Spoiler-safe hides (onAction)
            controls[cid].setNavigation(up, down, left, right)
        if stars is not None:
            back = controls[button_ids[0]] if button_ids else stars
            stars.setNavigation(back, back, stars, stars)  # Left and Right give the stars (onAction)
        if cards:
            self._canvas.set_card(self._nc_card)
        log("Up Next focus wired: cards %s, buttons %s" % (card_ids, button_ids))

    def _choose_card(self, index):
        """The Queue: this card is the chosen one. Play names its episode."""
        self._nc_card = index
        self._canvas.set_card(index)
        if index < len(self._nc_queue):
            row = queue_row(self.addon, self._nc_queue[index])
            label = cv._caps(self._nc_drawn[1].play_one.format(ep=row[0] or row[1]), self._canvas.look or {"caps": False})
            self._canvas.set_text("skip_label", label)

    def _play_card(self, index):
        """A later card of the Queue: that episode becomes the one to play."""
        if 0 < index < len(self._nc_queue) and self._nc_queue[index] is not self.next_episode:
            chosen = dict(self._nc_queue[index])
            if self.next_episode.get("last_one"):
                chosen["last_one"] = True
            self.next_episode.clear()
            self.next_episode.update(chosen)
        self._finish(True)

    # ----------------------------------------------------------------- progress
    def _set_bar_percent(self, pct):
        canvas = self._canvas
        if canvas is None or self._form_busy:
            return
        key = int(round(float(pct) * 10))
        if key != self._nc_last:
            self._nc_last = key
            canvas.set_percent(pct)

    def _start_progress_driver(self):
        if getattr(self, "_closing", False):
            return
        if str(reader(self.addon, self.draft)("bar")).strip().lower() == "steps":
            return  # Bar: Steps. It moves once a second, with the countdown (``_update_countdown``)
        from smooth_progress import ProgressDriver

        self._progress_driver = ProgressDriver(
            "skippy-next-canvas-progress",
            self._bar_percent,
            self._set_bar_percent,
            position=self._head,
            still_wanted=lambda: not getattr(self, "_closing", False),
        ).start()

    def _update_countdown(self, head, bar=True):
        canvas = self._canvas
        if canvas is None or self._form_busy:
            return
        self._form_tick()
        try:
            left = seconds_left(head, self.total)
            shown, secs = clock(left), str(max(0, int(round(float(left)))))  # the same second in both
            if (shown, secs) != getattr(self, "_nc_shown", None):
                self._nc_shown = (shown, secs)
                tick(canvas, shown, secs)
            beating = "true" if left <= cv.PULSE_SECONDS else ""
            if beating != getattr(self, "_beating", ""):
                self._beating = beating
                self.setProperty("skippy_dialog_pulse", beating)
            if bar:
                self._set_bar_percent(self._bar_percent(head) or 0.0)
        except Exception as exc:
            log("Next episode popup (drawn): updating the countdown failed: %s" % exc)

    def close(self):
        """Leave the way Leaves says, then close."""
        canvas = self._canvas
        if canvas is not None and not getattr(self, "_left", False):
            self._left = True
            try:
                taken = self.result is True or self.result == base.TIMED_OUT
                if taken and canvas.ends_apart:
                    tick(canvas, clock(0), "0")  # "Starting now"
                scd.leave(self, canvas, taken)
            except Exception:
                pass
        draw.reveal()  # never leave the flag behind
        super(NextCanvasDialog, self).close()

    # -------------------------------------------------------------------- input
    def _nc_hiding(self) -> bool:
        return bool(self._nc_facts) and not self._nc_revealed and not self.still_watching \
            and extras_of.hidden(self._nc_facts, self.next_episode)

    def _reveal_spoiler(self):
        self._nc_revealed = True
        focus = self.getFocusId()
        try:
            self._canvas.clear()
            self._nc_shown = None
            self._build(self._head())
            self._wire_focus()
            self.setFocusId(focus)
            self._canvas.focused = None
            self._canvas.set_focus(self._nc_names.get(focus) or "skip")
        except Exception as exc:
            log("Up Next: showing the hidden episode failed: %s" % exc)

    def onAction(self, action):
        try:
            aid, focus = action.getId(), self.getFocusId()
        except Exception:
            aid, focus = 0, 0
        if self._form_key(aid):
            return
        # Left, Right on the stars; the Left that only brought the focus there changes nothing
        if focus == self._nc_was == cv.HOT_IDS["rate"] and aid in (1, 2) and self._canvas is not None:
            self._nc_stars = max(0, min(5, self._nc_stars + (1 if aid == 2 else -1)))
            self._canvas.set_stars(self._nc_stars)
        elif aid == 3 and self._nc_hiding() and self._canvas is not None:  # Up
            self._reveal_spoiler()
            return
        super(NextCanvasDialog, self).onAction(action)
        self._follow_focus()
        try:
            self._nc_was = self.getFocusId()
        except Exception:
            self._nc_was = 0

    def onFocus(self, controlId):
        self._follow_focus()

    def _follow_focus(self):
        canvas = self._canvas
        if canvas is None or self._form_busy or getattr(self, "_closing", False):
            return
        try:
            name = self._nc_names.get(self.getFocusId()) or ("close" if self.getFocusId() == cv.ID_CLOSE else "skip")
            canvas.set_focus(name)
            if name.startswith("q") and int(name[1:]) - 1 != self._nc_card:
                self._choose_card(int(name[1:]) - 1)
                if self._nc_design != "NBoard":
                    self._wire_focus()  # Up from the buttons comes back to this card
            elif self._nc_design == "NBoard" and name in ("skip", "last") and self._nc_card:
                self._choose_card(0)  # the first row; Stop after next, under the rows, is about it as well
        except Exception:
            pass

    def onClick(self, controlId):
        try:
            cid = int(controlId)
        except (TypeError, ValueError):
            return
        name = self._nc_names.get(cid, "")
        if name == "rate":
            extras_of.save_rating(self._nc_facts or {}, self._nc_stars)
            self.setFocusId(cv.ID_SKIP)  # on with the countdown
            self._nc_was = cv.ID_SKIP
            self._follow_focus()
        elif cid == cv.ID_LAST:
            # Stop after next: play it, and ask nothing when it ends
            self.next_episode["last_one"] = True
            self._play_card(self._nc_card)
        elif name.startswith("q"):
            self._play_card(int(name[1:]) - 1)
        elif cid == cv.ID_SKIP:
            self._play_card(self._nc_card)
        elif cid == cv.ID_MORE and self._nc_design != "NQueue":
            # Watch credits: the popup goes, the next episode starts when the credits have run
            from next_episode_state import AFTER_CREDITS

            self._finish(AFTER_CREDITS)
        elif cid == cv.ID_MORE:
            # Play a later one: on to the cards, the one after the chosen
            later = min(self._nc_card + 1, len(self._nc_queue) - 1)
            try:
                self.setFocusId(cv.HOT_IDS["q%d" % (later + 1)])
            except Exception:
                pass
            self._follow_focus()
        elif cid == cv.ID_CLOSE:
            self._finish(False)
