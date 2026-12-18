"""Markdown source invariant: markdown text -> styled HTML block,
live-updated when content changes. Dependency-free renderer; source
HTML is escaped, never passed through.
"""
import hashlib
import html
import re

HOUSE_CSS = """
:root{--bg:#0b0614;--panel:#170b2e;--ink:#f5f0ff;--dim:#9b8fc7;
--accent:#a855f7;--hot:#39FF14}
body{background:var(--bg);color:var(--ink);
font-family:"Noto Sans",system-ui,sans-serif;line-height:1.55;margin:0}
.md{max-width:46rem;margin:0 auto;padding:2rem 1.25rem}
.md h1,.md h2,.md h3{line-height:1.15;letter-spacing:-.01em}
.md h1{font-size:2.2rem;border-bottom:2px solid var(--accent);
padding-bottom:.4rem}
.md h2{font-size:1.6rem;color:var(--accent)}
.md h3{font-size:1.25rem}
.md a{color:var(--hot);text-decoration:none}
.md a:hover{text-decoration:underline}
.md code{font-family:"Noto Sans Mono",ui-monospace,monospace;
background:var(--panel);border:1px solid #2a1052;border-radius:.3rem;
padding:.1rem .35rem;font-size:.92em}
.md pre{background:var(--panel);border:1px solid #2a1052;
border-radius:.5rem;padding:1rem;overflow-x:auto}
.md pre code{background:none;border:0;padding:0}
.md blockquote{border-left:3px solid var(--hot);margin:1rem 0;
padding:.25rem 1rem;color:var(--dim)}
.md hr{border:0;border-top:1px solid #2a1052;margin:1.5rem 0}
.md ul,.md ol{padding-left:1.4rem}
.md li.task{list-style:none;margin-left:-1.4rem}
.md .box{display:inline-block;width:.95em;height:.95em;
border:2px solid var(--accent);border-radius:.25rem;
vertical-align:-.12em;margin-right:.5rem;text-align:center;
line-height:.95em;font-size:.85em;color:var(--hot)}
.md .box.done{background:#2a1052;border-color:var(--hot)}
.md li.done{color:var(--dim);text-decoration:line-through}
.md .chip{font-family:"Noto Sans Mono",ui-monospace,monospace;
font-size:.8em;border:1px solid var(--hot);color:var(--hot);
border-radius:999px;padding:.05rem .55rem}
""".strip()


def content_hash(md):
    return hashlib.sha256(md.encode("utf-8")).hexdigest()


def changed(md, previous_hash):
    """True when md differs from the hash a surface last rendered."""
    return content_hash(md) != previous_hash


_CODE = re.compile(r"`([^`]+)`")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")
_ITALIC = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)|(?<!_)_([^_]+)_(?!_)")


def _inline(text):
    # Stash code spans first so their contents are never parsed.
    spans = []

    def stash(m):
        spans.append("<code>" + html.escape(m.group(1)) + "</code>")
        return "\x00%d\x00" % (len(spans) - 1)

    text = _CODE.sub(stash, text)
    text = html.escape(text)
    text = _LINK.sub(
        lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), text)
    text = _BOLD.sub(lambda m: "<strong>%s</strong>" % (m.group(1) or m.group(2)), text)
    text = _ITALIC.sub(lambda m: "<em>%s</em>" % (m.group(1) or m.group(2)), text)
    return re.sub(r"\x00(\d+)\x00", lambda m: spans[int(m.group(1))], text)


_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_UL = re.compile(r"^\s*[-*+]\s+(.*)$")
_OL = re.compile(r"^\s*\d+[.)]\s+(.*)$")
_TASK = re.compile(r"^\[( |x|X)\]\s+(.*)$")
_HR = re.compile(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$")


def render_html(md):
    """Markdown -> HTML fragment (no document shell)."""
    out, lines, i = [], md.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1  # closing fence (or EOF)
            out.append("<pre><code>%s</code></pre>"
                       % html.escape("\n".join(buf)))
            continue
        if not line.strip():
            i += 1; continue
        m = _HEADING.match(line)
        if m:
            lvl = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (lvl, _inline(m.group(2).strip()), lvl))
            i += 1; continue
        if _HR.match(line):
            out.append("<hr>"); i += 1; continue
        if line.lstrip().startswith(">"):
            buf = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i])); i += 1
            out.append("<blockquote>%s</blockquote>"
                       % _inline(" ".join(buf).strip()))
            continue
        if _UL.match(line) or _OL.match(line):
            ordered = bool(_OL.match(line))
            items = []
            while i < len(lines):
                m = (_OL if ordered else _UL).match(lines[i])
                if not m:
                    break
                body = m.group(1)
                task = _TASK.match(body)
                if task and not ordered:
                    done = task.group(1).lower() == "x"
                    items.append(
                        '<li class="task%s"><span class="box%s">%s</span>%s</li>'
                        % (" done" if done else "", " done" if done else "",
                           "✓" if done else "", _inline(task.group(2))))
                else:
                    items.append("<li>%s</li>" % _inline(body))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (tag, "".join(items), tag))
            continue
        buf = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not (
                _HEADING.match(lines[i]) or _UL.match(lines[i])
                or _OL.match(lines[i]) or _HR.match(lines[i])
                or lines[i].lstrip().startswith((">", "```"))):
            buf.append(lines[i].strip()); i += 1
        out.append("<p>%s</p>" % _inline(" ".join(buf)))
    return "\n".join(out)


def render_block(md, theme=None):
    """Markdown -> full HTML document string, house theme by default.
    `theme` is a CSS string replacing HOUSE_CSS."""
    css = HOUSE_CSS if theme is None else theme
    return ("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\">"
            "<style>%s</style></head><body><div class=\"md\">%s</div>"
            "</body></html>" % (css, render_html(md)))


class MarkdownSource:
    """Live-update surface state: re-render only when content changes."""

    def __init__(self, theme=None):
        self.theme = theme
        self._hash = None
        self.html = ""

    def update(self, md):
        """Returns (html, changed). Unchanged content returns cached html."""
        if not changed(md, self._hash):
            return self.html, False
        self._hash = content_hash(md)
        self.html = render_block(md, self.theme)
        return self.html, True
