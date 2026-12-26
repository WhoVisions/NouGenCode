# Source Copy — native

Provenance: OBS Forum resource `source-copy.1261` (Exeldro), public
feature description and update notes only. Donor not downloaded, copied,
installed, or depended on. Native module:
`skills/motion-scene/native/source_copy.py` (35 tests).

## Invariants reversed

- **Clipboard JSON**: scenes, sources and filters copy/paste as JSON text
  (`to_clipboard_text` / `from_clipboard_text`, canonical sorted keys —
  pasteable into a text editor, diffable, byte-deterministic).
- **JSON preset files**: the same envelope saves/loads as a `.json` file
  (`save_json` / `load_json`) — filter presets in folders, scene backups,
  transport between collections and machines.
- **One scene, whole**: `copy_scene` carries the full dependency closure —
  nested scenes, groups, and every referenced source — plus scene
  filters and canvas. Script settings are opt-in
  (`include_scripts=True`), matching the donor option.
- **Source copy** carries filters and scene-item placement data;
  **filter copy** works off a source or a scene (scene-filter option);
  **script settings** copy by name.
- **Transform copy/paste is focus-gated** (`focused=False` refuses), so a
  hotkey pressed in another window cannot clobber the payload. Paste
  preserves the target item's identity and non-transform fields.
- **Path repair on load**: a missing file path is re-rooted at the folder
  the payload was loaded from, trying progressively longer suffixes of
  the original path (donor order). Existing paths are untouched;
  unresolvable paths stay as-is and are reported — never invented.
- **Vendor requests**: `version`, `get_current_scene`, `get_scene`,
  `get_source` return envelopes; `add_scene` / `add_source` return paste
  plans. Unknown requests are refused by name.
- **Diagnostics**: scene/source name overlap, key≠payload name, duplicate
  filters, missing references, nested-scene cycles, bad current scene.

## Collision policy (the donor's sharp edge, made explicit)

Scenes and sources share one namespace; pasting into a collection that
already holds a name is where the donor confuses people. `plan_paste`
takes an explicit policy instead of guessing:

- `rename` (default): lands as `name (1)`, `name (2)`, … and rewires
  every reference field (`source`, `scene`, `group`, `target`, …) in the
  whole closure.
- `fail`: refuses the paste, naming every collision.
- `reuse`: keeps the existing node; references point at it.
- `replace`: overwrites the existing node in place.

Filter paste renames the same way on its target owner. A dependency with
no payload (missing at copy time) is warned about, never fabricated.

## Host contract

Pure planning: the host supplies a collection snapshot (shape documented
in the module docstring) and applies the returned plan — `apply_plan` is
the reference implementation for snapshot hosts. This module touches no
clipboard, no OBS state, no network; file I/O happens only in the
explicit `save_json` / `load_json` helpers.

Copying script settings leaves out values that look like stored credentials and
lists them in `secrets_omitted`. A script already in the target is overwritten
only by `replace`, or when that one script's settings are what you paste.
