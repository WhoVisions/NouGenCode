"""Native Markdown Source invariants.

Provenance: OBS Forum markdown-source.1764 (Exeldro obs-markdown).
Donor not downloaded/copied/installed; behaviour reversed natively.
Markdown -> HTML for a browser/overlay source, styled by CSS.
Text mode (typed, live) or file mode (.md on disk, updates on save,
e.g. an Obsidian vault task list). GFM tables/strikethrough/tasklists.
"""
from __future__ import annotations
import stat
import hashlib, html, math, os, posixpath, re
from urllib.parse import quote, unquote, urlsplit
from dataclasses import dataclass, field
from html.parser import HTMLParser

# What every built-in theme needs to stay inside the frame and read over video.
# A theme's own rules come after and win; a note's own css replaces all of it.
_BASE_CSS = (
    "body{margin:0;padding:8px 14px;overflow-wrap:break-word;text-shadow:0 1px 3px rgba(0,0,0,.9)} "
    "img{max-width:100%;height:auto} a{color:#39ff6a} "
    "pre{white-space:pre-wrap;background:rgba(0,0,0,.6);padding:.6em .8em;border-radius:8px} "
    "code{background:rgba(0,0,0,.45);padding:.05em .3em;border-radius:4px} pre code{background:none;padding:0} "
    "blockquote{margin:.6em 0;padding:.1em .9em;border-left:4px solid #39ff6a;background:rgba(0,0,0,.35)} "
    "table{border-collapse:collapse;max-width:100%;margin:.6em 0;background:rgba(0,0,0,.35)} "
    "th,td{padding:.3em .8em;border-bottom:1px solid rgba(255,255,255,.3);overflow-wrap:anywhere} "
    + "".join(f'li[data-level="{n}"]{{margin-left:{n*1.2:g}em}} ' for n in range(1, 7)) +
    "ul.task-list{list-style:none;padding-left:0} "
    "ul.task-list li:not(.task)::before{content:'\\2022  '} "
    "li.task input{appearance:none;font:inherit;width:.7em;height:.7em;margin:0 .35em 0 0;border:2px solid #fff;border-radius:4px} "
    "li.task input:checked{background:#39ff6a;border-color:#39ff6a} "
)
DEFAULT_CSS = _BASE_CSS + "body{background:transparent;color:#fff;font-family:system-ui,sans-serif}"
THEMES = {
    "tasklist": _BASE_CSS + "body{background:transparent;color:#fff;font:600 28px system-ui} li.done{opacity:.55;text-decoration:line-through}",
    "lower": _BASE_CSS + "body{background:rgba(10,10,18,.72);color:#fff;font:700 32px system-ui;padding:12px 18px;border-left:6px solid #39ff6a}",
    "news": _BASE_CSS + "body{background:transparent;color:#fff;font:600 26px system-ui} h1{font-size:40px}",
    "plain": DEFAULT_CSS,
}
# Allowlist: anything not named here is dropped, so new browser features stay out by default.
_TAGS = frozenset("a abbr b blockquote br code del details div em figcaption figure h1 h2 h3 h4 h5 h6 hr i img "
                  "input ins kbd li mark ol p pre s small span strong sub summary sup table tbody td tfoot th "
                  "thead tr u ul".split())
_VOID = frozenset(("br", "hr", "img", "input"))
_DROP_WITH_CONTENT = frozenset("iframe math noscript object script style svg template textarea title".split())
_ATTRS = frozenset("align alt checked class colspan data-level dir disabled height href id lang open rowspan src "
                   "start style title type width".split())
_BAD_CSS = re.compile(r"url\s*\(|image-set|expression|javascript|@import|position\s*:\s*(?:fixed|sticky)|/\*|\\", re.I)
_MAX_QUOTE_DEPTH = 20

def _is_share(url: str) -> bool:
    """Is this an address no image may use: one that names another machine once
    the page is loaded from a file, or a relative file: address?
    //host/x, \\\\host\\x, file://host/x, file:////host/x and file://localhost//host/x
    all open a Windows network share. file:///C:/x, file:/x, file://localhost/x and
    file://C:/x stay on this machine."""
    u = re.sub(r"[\x00-\x20\x7f-\x9f]", "", url).lower()
    return any(_share_form(v.replace("\\", "/")) for v in (u, unquote(u)))

def _share_form(u: str) -> bool:
    if u.startswith("//"): return True
    if not u.startswith("file:"):
        # /..//h/x and ../../..//h/x name no machine until the browser applies the dot steps.
        return not re.match(r"[a-z][a-z0-9+.-]*:", u) and _steps_to_share(u)
    rest = u[5:]; n = len(rest) - len(rest.lstrip("/"))
    # file:../x.png and file:x.png are relative: a file page resolves them from
    # its own folder, steps and all, so no folder rule can hold them. Refused
    # like a share. file:/x and file:C:/x name a full path and stay.
    if n == 0 and not re.match(r"[a-z][:|]", rest): return True
    if n >= 4: return True
    if n != 2: return _steps_to_share(rest)                  # file:x, file:/x, file:///x are local
    host, _, path = rest[2:].partition("/")
    if re.fullmatch(r"[a-z][:|]", host): return False        # file://C:/x is read as a drive
    if host in ("", "localhost"): return path.startswith("/") or _steps_to_share("/"+path)
    return True

def _steps_to_share(path: str) -> bool:
    """True when the path starts with // once . and .. steps are applied, as a
    browser does: file:///..//h/x.png becomes file:////h/x.png, a network share."""
    out=[]
    for seg in re.split(r"[?#]", path, maxsplit=1)[0].lstrip("/").split("/"):
        step=seg.replace("%2e", ".")
        if step == "..": del out[-1:]
        elif step != ".": out.append(seg)
    return len(out) > 1 and out[0] == ""

def _safe_url(url: str, attr: str) -> bool:
    u = re.sub(r"[\x00-\x20\x7f-\x9f]", "", url).lower()   # browsers ignore these inside a scheme
    m = re.match(r"([a-z][a-z0-9+.-]*):", u)
    if not m: return ":" not in re.split(r"[/?#]", u, maxsplit=1)[0]
    return m.group(1) in ("http", "https", "mailto", "file") or (attr == "src" and u.startswith("data:image/"))

_NOTE_SHARE = "removed network share image address"
_NOTE_OUTSIDE = "removed image address outside the note folder"

class _Sanitizer(HTMLParser):
    def __init__(self, base_dir: str|None=None):
        super().__init__(convert_charrefs=True)
        self.out=[]; self.notes=[]; self.open=[]; self.dropping=[]; self.base_dir=base_dir
        self.images=[]                                    # (address in the note, address on the page)
    def _note(self, n):
        if n not in self.notes: self.notes.append(n)
    def handle_starttag(self, tag, attrs):
        if self.dropping:
            if tag==self.dropping[-1]: self.dropping.append(tag)
            return
        if tag in _DROP_WITH_CONTENT:
            self._note("removed dangerous element"); self.dropping.append(tag); return
        first={}
        for k,v in attrs: first.setdefault(k,v)           # browsers use the first of a repeated attribute
        if tag not in _TAGS or (tag=="input" and (first.get("type") or "").lower()!="checkbox"):
            self._note("removed dangerous element"); return
        kept=[]
        for k,v in first.items():
            if k.startswith("on"): self._note("removed event handler"); continue
            if k not in _ATTRS: continue
            if v is None: kept.append(f" {k}"); continue
            written=v
            if k in ("href","src") and not _safe_url(v,k): self._note("neutralised javascript: url"); v="#"
            # An image loads with no click, so a share address in src would reach
            # another machine as soon as the note opens. Links are left alone.
            elif k=="src" and _is_share(v): self._note(_NOTE_SHARE); v="#"
            # A raw <img> in the note never passes _img, so a relative src gets the
            # same rule here: it stays inside the note's folder or it is removed.
            elif k=="src" and self.base_dir and not _ABS_SRC.match(v):
                v=_local_src(v, self.base_dir)
                if v is None: self._note(_NOTE_OUTSIDE); v="#"
            if tag=="img" and k=="src": self.images.append((written, v))
            if k=="style" and _BAD_CSS.search(v): self._note("removed unsafe style"); continue
            kept.append(f' {k}="{html.escape(v)}"')
        self.out.append(f"<{tag}{''.join(kept)}>")
        if tag not in _VOID: self.open.append(tag)
    def handle_startendtag(self, tag, attrs):
        if tag in _DROP_WITH_CONTENT:
            if not self.dropping: self._note("removed dangerous element")
            return
        self.handle_starttag(tag, attrs)
    def handle_endtag(self, tag):
        if self.dropping:
            if tag==self.dropping[-1]: self.dropping.pop()
            return
        if tag not in self.open: return
        while True:                                       # close anything left open inside it
            t=self.open.pop(); self.out.append(f"</{t}>")
            if t==tag: return
    def handle_data(self, data):
        if not self.dropping: self.out.append(html.escape(data, quote=False))

def _sanitize(raw: str, base_dir: str|None) -> _Sanitizer:
    p=_Sanitizer(base_dir); p.feed(raw); p.close()
    if p.dropping: p._note(f"unclosed <{p.dropping[0]}> hides the rest of the document")
    return p

def sanitize_html(raw: str, base_dir: str|None=None) -> tuple[str, list[str]]:
    """Safe html and the notes on what was removed. With base_dir, a relative
    image address is tied to that folder and one that leaves it is removed."""
    p=_sanitize(raw, base_dir)
    return "".join(p.out)+"".join(f"</{t}>" for t in reversed(p.open)), p.notes

def _inline(text: str, base_dir: str|None=None) -> str:
    # finished html (code spans, link and image tags) is set aside so emphasis cannot rewrite it
    done=[]
    def keep(h):
        done.append(h); return f"\x00{len(done)-1}\x00"
    text=re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{html.escape(m.group(1))}</code>"), text)
    # raw html passthrough (sanitized later at document level) - escape rest
    parts=re.split(r"(<[^>]+>)", text)
    out=[]
    for p in parts:
        if p.startswith("<") and p.endswith(">"):
            out.append(p); continue
        p=html.escape(p)
        p=re.sub(r"!\[([^\[\]]*)\]\(([^)\s]+)\)", lambda m: keep(_img(m,base_dir)), p)
        p=re.sub(r"\[([^\[\]]+)\]\(([^)\s]+)\)", lambda m: keep(f'<a href="{m.group(2)}">')+m.group(1)+"</a>", p)
        p=re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", p)
        p=re.sub(r"__([^_]+)__", r"<strong>\1</strong>", p)
        p=re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", p)
        p=re.sub(r"~~([^~]+)~~", r"<del>\1</del>", p)
        out.append(p)
    s="".join(out)
    while "\x00" in s:                                      # an address can hold a code span
        n=re.sub(r"\x00(\d+)\x00", lambda m: done[int(m.group(1))], s)
        if n==s: break
        s=n
    return s

def _img(m, base_dir):
    alt,src=m.group(1),m.group(2)
    # //host/x, \\host\x and file://host/x are a network share once the page is
    # loaded from a file: no image, the alt text stays.
    if base_dir!=_AS_WRITTEN and _is_share(html.unescape(src)): return alt
    if base_dir and not _ABS_SRC.match(src):
        src=_local_src(html.unescape(src), base_dir)        # the text was escaped before this point
        if src is None: return alt
    return f'<img alt="{alt}" src="{src}">'

# In place of a folder: leave every image address as the note has it. Only for
# diagnostics(), which names the bad ones; the sanitizer still runs after it.
_AS_WRITTEN = ()

_ABS_SRC = re.compile(r"^(https?:|data:|file:|/|#)", re.I)   # not relative: left as written

def _local_src(rel: str, base_dir: str) -> str|None:
    """The file URL of a relative image inside base_dir, or None when it leaves it.
    ../ steps, a drive path (C:/other/x.png) and their percent-coded forms
    (%2e%2e/, which a browser reads as ../) are refused."""
    base=posixpath.normpath(_unslash(base_dir))
    joined=_inside(base, rel)
    if joined is None or _inside(base, unquote(rel)) is None: return None
    if _steps_back_after_mark(rel): return None
    # # ? space and the like in a folder or file name are percent-coded, or
    # the browser cuts the address there. % is left alone: my%20pic.png works.
    joined=quote(joined, safe="/:%")
    # A file URL uses forward slashes and starts at a root slash, also for
    # a Windows drive path: file:///C:/vault/i.png, never file://C:\\vault\\i.png.
    return "file://"+(joined if joined.startswith("/") else "/"+joined)

def _steps_back_after_mark(rel: str) -> bool:
    """True for a.png?x=../../y and the like. ? and # are file name characters
    here, so a .. step after one would load some other file than the one named."""
    parts=_unslash(rel).split("/")
    first=next((i for i,p in enumerate(parts) if "?" in p or "#" in p), len(parts))
    return any(unquote(p)==".." for p in parts[first+1:])

def _unslash(path: str) -> str:
    return path.replace("\\", "/")

def _inside(base: str, rel: str) -> str|None:
    """base/rel with forward slashes when it stays under base, else None.
    Worked out on the text alone, so the answer is the same on every OS."""
    rel=_unslash(rel)
    if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel): return None
    full=posixpath.normpath(posixpath.join(base, rel))
    return full if full==base or full.startswith(base.rstrip("/")+"/") else None

_FIND_LIMIT = 20000                                       # files looked at, so a huge vault cannot stall the check

def _find_files(names: set[str], base_dir: str) -> dict[str, str]:
    """Where each file name is inside base_dir: lower-case name -> relative path,
    the one nearest the note. Hidden folders and links are not entered."""
    found={}; seen=0; level=[base_dir]
    while level and seen<_FIND_LIMIT and len(found)<len(names):
        below=[]
        for folder in level:
            try: entries=sorted(os.scandir(folder), key=lambda e: e.name)
            except OSError: continue
            for e in entries:
                seen+=1
                if e.is_dir(follow_symlinks=False):
                    if not (e.name.startswith(".") or _is_junction(e)): below.append(e.path)
                elif e.name.lower() in names: found.setdefault(e.name.lower(), _unslash(os.path.relpath(e.path, base_dir)))
            if seen>=_FIND_LIMIT: break
        level=below
    return found

def _is_junction(entry) -> bool:
    """A Windows junction: a link to a folder that is_dir() still calls a folder.
    Other reparse points (OneDrive folders) are ordinary folders and are entered."""
    if os.name!="nt": return False       # elsewhere stat() is a real call, and a junction cannot be
    try: tag=getattr(entry.stat(follow_symlinks=False), "st_reparse_tag", 0)
    except OSError: return False
    return tag!=0 and tag==getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)

def _file_name(address: str) -> str:
    return posixpath.basename(re.sub(r"^\s*file:", "", _unslash(unquote(address)), flags=re.I)).strip().lower()

def _unreadable(what: str, read) -> list[str]:
    try: read()
    except UnicodeError: return [f"{what} is not saved as UTF-8"]
    except OSError: return [f"{what} cannot be read"]
    return []

def _image_problems(images: list[tuple[str, str]], base_dir: str|None=None) -> list[str]:
    """One line for each image that will not show, with its address as the note has
    it, and where a file of that name is in the note's folder when there is one."""
    bad=[]
    for written,src in images:
        if not written.strip(): why="image has no address"
        elif re.match(r"^\s*file:(?![/\\])", written, re.I) and _is_share(written): why="image has a relative file: address, which is not loaded"
        elif _is_share(written): why="image is on another machine"
        elif re.match(r"^[A-Za-z]:[\\/]", written): why="image has a drive path, which is not loaded"
        elif src=="#" and not _ABS_SRC.match(written) and _safe_url(written,"src"): why="image is outside the note folder"
        elif src.lower().startswith("file:") and not os.path.isfile(_file_path(src)): why="image not found"
        else: continue
        if (why,written) not in bad: bad.append((why,written))
    names={_file_name(w) for _,w in bad}-{""}
    found=_find_files(names, base_dir) if base_dir and names else {}
    d=[]
    for why,written in bad:
        at=found.get(_file_name(written))
        d.append(f"{why}{': ' if written.strip() else ''}{written.strip() if len(written)<=120 else written[:117]+'...'}"
                 +(f" (use {quote(at, safe='/')})" if at else ""))
    return d

def _file_path(url: str) -> str:
    """The path on this machine that a file URL opens."""
    path=unquote(urlsplit(url).path)
    return path[1:] if re.match(r"^/[A-Za-z]:", path) else path

def _is_table_rule(line: str) -> bool:
    """A |---|:-:| row. A set test, because a regex here backtracks for seconds on a long blank run."""
    return "-" in line and not line.strip().strip("|-: \t")

def render_markdown(md: str, base_dir: str|None=None) -> str:
    return sanitize_html(_render_blocks(md.replace("\x00",""), base_dir), base_dir)[0]

def _render_blocks(md: str, base_dir: str|None=None, depth: int=0) -> str:
    """Markdown to html that is NOT yet safe: callers pass it through sanitize_html."""
    lines=md.replace("\r\n","\n").split("\n"); out=[]; i=0
    while i<len(lines):
        line=lines[i]
        if line.startswith("```"):
            lang=line[3:].strip(); buf=[]; i+=1
            while i<len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i]); i+=1
            i+=1
            cls=f' class="language-{html.escape(lang)}"' if lang else ""
            out.append(f"<pre><code{cls}>{html.escape(chr(10).join(buf))}</code></pre>"); continue
        if not line.strip(): i+=1; continue
        m=re.match(r"^(#{1,6})\s+(.*)$", line)
        if m: out.append(f"<h{len(m.group(1))}>{_inline(m.group(2),base_dir)}</h{len(m.group(1))}>"); i+=1; continue
        if re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", line): out.append("<hr>"); i+=1; continue
        if line.lstrip().startswith(">"):
            buf=[]
            while i<len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?" if depth<_MAX_QUOTE_DEPTH else r"^[\s>]+","",lines[i])); i+=1
            out.append(f"<blockquote>{_render_blocks(chr(10).join(buf),base_dir,depth+1)}</blockquote>"); continue
        # table: header | sep
        if "|" in line and i+1<len(lines) and _is_table_rule(lines[i+1]):
            def cells(r): return [c.strip() for c in r.strip().strip("|").split("|")]
            head=cells(line); aligns=[]
            for c in cells(lines[i+1]):
                aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left")
            i+=2; rows=[]
            while i<len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(cells(lines[i])); i+=1
            th="".join(f'<th style="text-align:{aligns[j] if j<len(aligns) else "left"}">{_inline(c,base_dir)}</th>' for j,c in enumerate(head))
            trs="".join("<tr>"+"".join(f'<td style="text-align:{aligns[j] if j<len(aligns) else "left"}">{_inline(c,base_dir)}</td>' for j,c in enumerate(r))+"</tr>" for r in rows)
            out.append(f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>"); continue
        # lists (task / ul / ol), one level + indent nesting flattened with level class
        if re.match(r"^\s*([-*+]|\d+[.)])\s+", line):
            items=[]; ordered=bool(re.match(r"^\s*\d+[.)]\s+", line)); task=False
            while i<len(lines) and re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[i]):
                raw=lines[i]; indent=len(raw)-len(raw.lstrip())
                body=re.sub(r"^\s*([-*+]|\d+[.)])\s+","",raw)
                tm=re.match(r"^\[([ xX])\]\s+(.*)$", body)
                if tm:
                    task=True; done=tm.group(1).lower()=="x"
                    # native fix: checkbox replaces bullet, never bullet+checkbox
                    items.append(f'<li class="task{" done" if done else ""}" data-level="{indent//2}"><input type="checkbox" disabled{" checked" if done else ""}> {_inline(tm.group(2),base_dir)}</li>')
                else:
                    items.append(f'<li data-level="{indent//2}">{_inline(body,base_dir)}</li>')
                i+=1
            tag="ol" if ordered and not task else "ul"
            cls=' class="task-list"' if task else ""
            out.append(f"<{tag}{cls}>"+"".join(items)+f"</{tag}>"); continue
        # paragraph (join until blank/block)
        buf=[line]; i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r"^(#{1,6}\s|```|\s*([-*+]|\d+[.)])\s+|\s*>)", lines[i]):
            buf.append(lines[i]); i+=1
        out.append(f"<p>{_inline(' '.join(buf),base_dir)}</p>")
    return "\n".join(out)

def _style_text(css: str) -> str:
    """CSS that cannot close its own <style> tag. The backslash is a no-op escape in CSS."""
    return re.sub(r"</(?=style)", r"<\\/", css, flags=re.I)

@dataclass
class MarkdownSource:
    mode: str = "text"            # text | file
    text: str = ""
    path: str|None = None
    css: str = ""
    css_path: str|None = None
    theme: str = "plain"
    width: int = 800
    height: int = 600
    auto_size: bool = False
    _hash: str = field(default="", repr=False)
    _css_hash: str = field(default="", repr=False)
    version: int = 0

    def _read(self):
        if self.mode=="file":
            if not self.path: raise ValueError("file mode needs path")
            with open(self.path, encoding="utf-8-sig") as f: return f.read()
        return self.text
    def _folder(self) -> str|None:
        """The note's own folder, which its relative images belong to."""
        return os.path.dirname(os.path.abspath(self.path)) if self.mode=="file" and self.path else None
    def _css(self):
        if self.css_path:
            with open(self.css_path, encoding="utf-8") as f: return f.read()
        return self.css or THEMES.get(self.theme, DEFAULT_CSS)
    def poll(self) -> bool:
        """True if content/css changed since last render (file save / typing)."""
        h=hashlib.sha256(self._read().encode()).hexdigest()
        ch=hashlib.sha256(self._css().encode()).hexdigest()
        changed=(h!=self._hash or ch!=self._css_hash)
        if changed: self._hash,self._css_hash=h,ch; self.version+=1
        return changed
    def estimate_size(self, md: str) -> tuple[int,int]:
        # deterministic host hint for resize-to-content; host measures real DOM
        plain=re.sub(r"[#>*`_~\[\]()|-]","",md)
        longest=max((len(l) for l in plain.split("\n")), default=0)
        lines=sum(max(1, math.ceil(len(l)/max(1,self.width//14))) for l in plain.split("\n") if l.strip())
        return min(self.width, max(120, longest*14+24)), max(40, lines*34+24)
    def render(self) -> dict:
        md=self._read(); css=self._css()
        self.poll()
        body=render_markdown(md, self._folder())
        w,h=self.estimate_size(md) if self.auto_size else (self.width,self.height)
        doc=(f"<!doctype html><html><head><meta charset='utf-8'>"
             f"<style id='obsBrowserCustomStyle'>{_style_text(css)}</style></head>"
             f"<body>{body}</body></html>")
        return {"html":doc,"body":body,"css":css,"width":w,"height":h,
                "version":self.version,"mode":self.mode,
                "events":["setMarkdownHtml","setMarkdownCss"]}
    def diagnostics(self) -> list[str]:
        d=[]
        if self.mode=="file" and (not self.path or not os.path.exists(self.path)): d.append("file missing")
        if self.css_path and not os.path.exists(self.css_path): d.append("css file missing")
        if self.theme not in THEMES and not self.css and not self.css_path: d.append(f"unknown theme {self.theme}")
        if self.width<=0 or self.height<=0: d.append("non-positive size")
        if self.css_path and "css file missing" not in d: d+=_unreadable("css file", self._css)
        if "file missing" in d: return d
        unread=_unreadable("note", self._read)
        if unread: return d+unread
        p=_sanitize(_render_blocks(self._read().replace("\x00",""), _AS_WRITTEN), self._folder())
        # these two notes give way to a line that names the image
        d+=[n for n in p.notes if n not in (_NOTE_SHARE, _NOTE_OUTSIDE)]
        d+=_image_problems(p.images, self._folder())
        return d

def preset(name: str, **kw) -> MarkdownSource:
    if name not in THEMES: raise ValueError(f"unknown preset {name}")
    return MarkdownSource(theme=name, auto_size=(name in ("tasklist","lower")), **kw)
