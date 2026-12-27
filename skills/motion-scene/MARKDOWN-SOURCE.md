# Markdown Source (native)

Provenance: OBS Forum markdown-source.1764, Exeldro obs-markdown 0.3.1.
Donor not downloaded/copied/installed; invariants reversed natively.

Type markdown, get HTML in a browser/overlay source, styled by CSS —
instead of a barely-configurable text source or static image blocks.

- Modes: `text` (typed, live) / `file` (.md on disk, updates on save —
  Obsidian vault task lists). `poll()` hash-detects change; version bumps.
- CSS: inline, `css_path` file (one edit restyles every source), or theme
  presets `tasklist` / `lower` / `news` / `plain`. Rendered into
  `<style id='obsBrowserCustomStyle'>`; host events `setMarkdownHtml` /
  `setMarkdownCss` for live swap without reload.
- GFM: tables (alignment), strikethrough, task lists. Native fix for the
  donor's bullet+checkbox bug: checkbox replaces the bullet.
- Headings, lists, blockquote, hr, fenced/inline code, links, images
  (relative paths resolve against the .md file's folder for local images
  and must stay inside it: `../`, a drive path or a `//host` share shows the
  alt text and no image).
- Raw HTML/CSS passthrough for styled blocks, sanitized: script/iframe/
  object/embed/form, event handlers, javascript: URLs stripped.
- `auto_size`: deterministic size hint for resize-to-content; host measures
  real DOM and applies (donor needed an obs-browser resize patch).
- Diagnostics: missing file/css, unknown theme, bad size, sanitized bits, and
  each image that will not show, by address and reason (not found, outside
  the note's folder, on another machine), with the right path when a file of
  that name is elsewhere in the note's folder.
- Check page: `python native/markdown_check.py note.md` opens the note as the
  stream shows it beside its problems, with a Check again button. `--once`
  prints the problems and exits 1 if there are any.

- Built-in themes keep images and long lines inside the frame, indent nested
  items and style links, quotes, tables and code for video. Your own `css` or
  `css_path` replaces all of it.

Code: `native/markdown_source.py`, 26 tests.
