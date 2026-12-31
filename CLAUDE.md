# Skippy (service.skippy) — project notes for Claude

Kodi add-on (Python 3, `xbmc.python 3.0.0`) for timed video segments: intros, recaps, credits, ads and user-defined types. Read `README.md` for the feature list. There is no compiled build and no database server; see the sections below for what stands in for each.

## Rules that always apply

- **Bump the version whenever anything is changed, added or fixed.** The version lives only in `addon.xml` (`<addon ... version="X.Y.Z">`) and `CHANGELOG.md` (newest section on top, `## [X.Y.Z] - YYYY-MM-DD`). Every bump needs a changelog entry. Each number goes 0–9 (7.1.9 → 7.2.0). **Never mention version numbers in `README.md`.**
- Toast text is never truncated and never gets a second overlay: Kodi's toast scrolls long text itself.
- A native toast must never be force-closed without `unstick_toast()` (`_dismiss_toast` does it) and every post goes through `ready_toast_window()`: Kodi shows the next queued toast only once the message fade label has scrolled through, and a closed window does not scroll, so a toast closed early blocks all later toasts until Kodi restarts (the invisible OK catcher still answers).
- Non-English strings are written by hand (no translation service); keep placeholders (`%s`, `%d`, `\n`, `\"`) identical to English.
- Do not reproduce or paste secrets (Kodi web password, API keys) into files or chat.

## Build

There is nothing to compile. The "build" is regenerating derived files, then packaging the add-on folder as a zip (the GitHub zip must **include** the screenshots; they are shown in the Kodi add-on info page — keep `.gitattributes` so they are not export-ignored).

Run generators from the add-on root:

| Command | What it does |
|---|---|
| `python3 tools/gen_settings_v1.py` | Regenerates `resources/settings.xml` (Kodi settings v1). Edit the generator, not the XML. Setting levels (0 Basic … 3 Expert) are defined there. |
| `python3 tools/gen_skin_1080i.py` | **720p is the source of truth.** Reports drift between `skins/default/720p` and `1080i` (1080i = ×1.5, rounded half up). `--write` only creates missing 1080i files; `--overwrite` regenerates every non-`MANUAL` file (changes hand-tuned values by up to 1 px — review the diff). Exit code 1 when drift is found. Files ending `-Jon.xml` are personal variants; leave them alone. |
| `python3 tools/gen_preset_textures.py` | Flat / glass / outline / underline button focus textures. |
| `python3 tools/gen_button_focus_nine_slice.py` | Rebuilds the 9-slice focus textures. |
| `python3 tools/gen_minimal_plate_variants.py` | Pre-renders Minimal plates per width into `media/plates/`. |
| `python3 tools/gen_progress_tiled_textures.py` | Pre-renders the segmented progress bar per bar height (`progress_tiled_*_h<N>.png`). |
| `python3 tools/gen_skip_layouts.py` | The skip dialog layouts besides the card: `SkipLayout_*.xml` for `720p` and `1080i` and the `sl_*.png` pictures, from `skip_layouts.py`; also the preview block in `SkipDialogCustomize.xml` (run `gen_modal_style_variants.py` after it). `--check` exits 1 when one is missing or differs. |
| `python3 tools/gen_next_layouts.py` | The next episode popup layouts besides the card: `NextLayout_*.xml` for both folders, from `next_layouts.py` (looks and pictures are those of `gen_skip_layouts.py`). `--check` exits 1 when one is missing or differs. |
| `python3 tools/gen_skip_canvas.py` | The drawn skip dialog designs: `SkipCanvas.xml` (picture slots and the two buttons) and the `cv_*.png` pictures of every look, from `skip_canvas_looks.py`. Run before `gen_skip_layouts.py` (the Customize preview borrows its slots). `--check` exits 1 when something is missing or differs. |
| `python3 tools/gen_preset_thumbs.py` | The pictures of the built-in presets on the walls of both Studios (`pt_<Layout>_<look>.jpg` skip, `pn_<Layout>_<look>.jpg` Up Next, 426 x 240), painted by `tools/preset_picture.py` with the dialog's own drawing list and pictures. Run it after every change to a design or a look (about 30 seconds; `--only Stack,NQueue` for some designs). `--check` exits 1 when one is missing, differs or is left over. |
| `python3 tools/gen_preset_art.py` | The scene, the episodes, the poster and the logo of the made-up show in those pictures (`tools/preset_art`; the painter and its art are not part of the add-on's zip). Needs numpy. |
| `python3 tools/gen_skip_studio.py` | The Studio (Customize Skip Dialog): `SkipStudio.xml` and the preset wall `SkipPresetWall.xml` for both folders and the `st_*.png` pictures, from `skip_studio.py`. It borrows the preview copies in `SkipDialogCustomize.xml`, so run `gen_skip_layouts.py` first. `--check` exits 1 when one is missing or differs. |
| `python3 tools/gen_fuse_preset_textures.py` | The textures of the Aeon Fuse presets: card pictures (`skip_card_*.png`), `button_focus_fuse_*`, `progress_mid_fuse_*` (16 px high, like the track picture) and the `minimal_fuse_*` plates with their widths. `--check` exits 1 when one is missing or differs. |
| `python3 tools/gen_modal_style_textures.py` | The textures of the five window looks (`ms_<code>_panel/inset/row/focus/dim.png`). |
| `python3 tools/gen_segment_editor_layouts.py` | The two new segment editor layouts, `SegmentEditorDialogA.xml` (List and drawer) and `SegmentEditorDialogB.xml` (Drawer), for 720p and 1080i. Edit the tool, not the files; then run `gen_modal_style_variants.py`. `SegmentEditorDialog.xml` (Classic) is still a hand-maintained file. |
| `python3 tools/gen_modal_style_variants.py` | Per-look copies of the styled windows (`Name_fgd.xml`, `_fgc`, `_aeo`, `_agl`) from `Name.xml` in both `720p` and `1080i`. `--check` exits 1 when a copy is stale. Run it after every edit of a styled window. |

Layout changes: edit `720p`, then run `gen_skin_1080i.py` (add `--overwrite` only when you mean it). The user runs 1080i.

Strings: add the new id to `resources/language/resource.language.en_gb/strings.po`, then to every other folder under `resources/language/` (10 languages). Folder names must be Kodi's language add-on ids (`resource.language.de_de`, `resource.language.pt_br`, ...), never English names such as `German`: Kodi 23 nightlies no longer find those, and then every settings label is blank (`tests/test_language_pack_sync.py` guards this). Ids used so far reach 48334 (47000-47154 is the Next episode block; 48000-48046 statistics per title, Current video and binge mode; 48200 up: untranslated option names, assigned by the generator). `addon.xml` also carries translated `<summary>` / `<description>` per language.

Window looks: the setting `modal_style` (**Window style**) gives every Skippy window except the skip dialog and the next episode popup one of five looks (`skippy_modal_style.py`: Fused Glass Dark / Frost / Clear, Aeon, Aeon Glass; Frost is the default). `Name.xml` is the Frost file and the only one to edit; the copies are generated. Textures come from the file (a button cannot take a texture from a window property), colours from the `ms_*` window properties that `skippy_modal_style.apply(self)` sets in the window's `__init__` and `onInit`. The preview mock-ups inside the two Customize screens are not styled: they must stay copies of the real dialogs.

Do not add files named `_*.png`, `tools/_*.py` or `*-Jon.*` to commits — they are scratch/personal files.

## "Database" and migrations

Skippy has no SQL database. Persistent data is:

- Kodi add-on settings (`resources/settings.xml` ↔ `addon_data/service.skippy/settings.xml`).
- JSON files in `addon_data/service.skippy/` handled by `skippy_profile_store.py`: segment-type catalog, per-title auto-skip rules, statistics, upload fingerprints, saved skip-dialog presets.
- Sidecar files next to videos: `.edl` and Matroska-style `*_chapters.xml`.

Migration rules when changing any of that:

- Settings keys: never rename or reuse an id without reading the old value on first run. `segment_types.migrate_from_legacy_settings` shows the pattern (first 7.0 run converts old settings into the catalog).
- Profile JSON: keep reads tolerant (missing keys → defaults); never drop unknown keys on write.
- Backups: `settings_backup.py` and `skippy_profile_backup.py` import older backups (the profile backup also reads the old upload-history-only files). Keep older formats importable and cover changes with tests.
- Saved presets are matched **by values** (`detect_preset`), so two built-in presets with identical values break apply → detect.

## Tests

Offline unit tests with Kodi stubbed (`tests/kodi_stubs.py`); no Kodi needed. From the add-on root:

```
python3 -m unittest discover -s tests -t .
```

Run one module: `python3 -m unittest tests.test_skin_resolution_sync`. Always run the full suite before finishing (about 1,700 tests, under half a minute).

`tests/test_lint_undefined_names.py` fails on any name a module uses but never defines or imports (a standard-library check that always runs, plus pyflakes when it is installed). Tests that touch sidecar or keymap files use `tests/fake_vfs.py`, a stand-in for `xbmcvfs` that reads and writes a temp folder (it can also fail writes and skip truncation, like a network share). `tests/test_setting_defaults_match.py` fails when a default written in the code (`addon_get_bool(addon, key, default)` and friends) differs from `resources/settings.xml`; change both together.

`tests/test_strings_used_exist.py` fails when the code asks for a string id (`get_localized`, `getLocalizedString`, `_T`, `_t`) that is missing from a language, or whose placeholders differ from English. Dialogs built in Python (`skippy_editor_modal_skin.py`, `segment_editor_dialog.py`) are tested through `tests/fake_gui.py`, a stand-in for `xbmcgui` that keeps labels, focus, scrolling and positions; `fake_gui.load(module, test)` imports a fresh copy of a module against it.

Notable guards: `test_language_pack_sync.py` (every language has the same ids and English `msgid`s), `test_skin_resolution_sync.py` (1080i matches 720p, label offsets), `test_skip_dialog_presets.py` (apply → detect round trip), `test_progress_tiled_bar.py`.

### Lint and coverage

Run these before finishing a change that touches Python (install once with `pip install --user pyflakes vulture coverage`):

| Command | Expect |
|---|---|
| `python3 tools/lint.py` | Exit 0, nothing printed. It runs pyflakes over every `.py` file except `-Jon` and `tools/_*` scratch files, and skips re-exports marked `# noqa: F401` (the `remote_segments.py` facade and friends). An undefined name is a crash waiting for its code path (`tests/test_lint_undefined_names.py` also catches those); unused imports and variables get removed. |
| `python3 -m vulture . --exclude '*-Jon*' --min-confidence 80` | Nothing. Below 80 it lists Kodi callbacks (`onInit`, `onClick`, `onAction`, `onNotification`), which Kodi calls by name. |
| `python3 -m coverage run --source=. --omit='tests/*,tools/*' -m unittest discover -s tests -t .` then `python3 -m coverage report` | Total does not drop (64% after 7.11.6). New code that writes files or talks to a server gets a test that runs it. |

## Verifying in Kodi

Python and skin XML are cached by Kodi: after changing Python or a skip-dialog XML, restart Kodi, or disable then enable the add-on from its info page. The Full skip dialog must open from the add-on path: the textures it gets from window properties and from Python (`setImage`) are bare file names that Kodi looks up in the `media` folder next to the XML it loaded. Opening it from a copy elsewhere loses them (tried in 7.11.6, reverted). The Customize modal reloads its own XML each time it opens. A running service does not pick up `.py` edits.

Settings option lists: Kodi accepts a value only from the options with a numeric (string id) label as soon as one option has one, and refuses the rest without a word. `gen_settings_v1.py` therefore makes a list all string ids or all plain text; untranslated names get ids from `tools/option_name_ids.json` (48200 up). Never hand-edit an option label in `settings.xml`.

Settings windows: a RunScript started from the add-on's settings window that calls `setSetting` does not write to disk. Kodi hands the value to the open settings window, which stores it only when the user closes it with **OK**; Back or Cancel reloads the settings from disk and the value is lost, and `getSetting` returns the old value until then. Anything that saves from a screen opened in the settings (the Customize screens) goes through `settings_pending.with_pending(addon)`, which also writes the values into `addon_data/.../settings.xml` and remembers them for a screen opened again.

Skip-dialog notes learned the hard way:

- Progress bars are drawn by a `smooth_progress.ProgressDriver` thread per open dialog (video frame rate, steady clock, `Player.getTime()` every update). Keep its per-update path to the position, one `getControl` and one `setPercent` / `setWidth`: no settings reads and no logging there. Every way a dialog closes must call its `_stop_progress_driver()` before `close()`.

- Skip/Close buttons are repositioned from Python (`skip_dialog_appearance.py`) when the dialog opens, so skin `<left>/<top>` values are only defaults.
- The Customize skip dialog and Customize next episode popup screens share one look: navy panel, tinted rows with a rounded teal highlight, the name of a row at the left and its value at the right (`setLabel(label=…, label2=…)`), the same footer buttons. A change to the look of one goes into the other; `tests/test_skip_customize_style.py` compares their skin files. The small list / message windows (Statistics, Manage saved auto-skips, Manage autoplay by show and the choices and confirmations inside them) use the same look through `SkippyPanel.xml` + `skippy_panel_ui.py`; `tests/test_skippy_panel.py` compares it with the next episode screen. Those fall back to the grey editor dialogs (`skippy_editor_modal_skin.py`) and then Kodi's own if the panel cannot open. Do not run `gen_skin_1080i.py --overwrite` to add a file: it rewrites the hand-tuned 1080i skip dialog files (use `--write`).
- Kodi ignores `<textoffsety>` on buttons with `<aligny>center</aligny>`; the Customize preview uses label controls and is nudged in Python (`preview_label_nudge`).
- Python writes to add-on settings do not refresh an open settings page.
- The seek bar (`Player.HasPerformedSeek`) cannot be suppressed from an add-on; the optional `Skippy.Skipping` Home property needs a per-skin edit (see README).
