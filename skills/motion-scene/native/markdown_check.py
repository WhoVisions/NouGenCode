"""Check page for a markdown note: the note as the stream shows it, next to every
problem and its fix.

    python markdown_check.py note.md              open the page, keep it current
    python markdown_check.py note.md --once       print the problems; exit 1 if any

The page is two files in a temp folder, opened as files, because a page served
over http may not load the note's local images.
"""
from __future__ import annotations
import argparse, html, os, shutil, sys, tempfile, time, webbrowser
from pathlib import Path
try: from .markdown_source import THEMES, MarkdownSource
except ImportError: from markdown_source import THEMES, MarkdownSource

_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>
*{{box-sizing:border-box}} body{{margin:0;height:100vh;display:grid;grid-template-columns:minmax(280px,380px) 1fr;background:#0b0e14;color:#e8edf5;font:16px/1.5 system-ui}}
aside{{padding:24px;overflow:auto;border-right:1px solid #232a38}} h1{{font-size:20px;margin:0 0 4px;overflow-wrap:anywhere}} p{{margin:0 0 20px;color:{tone}}}
ul{{list-style:none;margin:0 0 24px;padding:0}} li{{padding:12px 0;border-top:1px solid #232a38;overflow-wrap:anywhere}}
button{{font:600 16px system-ui;padding:10px 18px;border:0;border-radius:8px;background:#39ff6a;color:#06210e;cursor:pointer}} button:focus-visible{{outline:3px solid #fff}}
iframe{{width:100%;height:100%;border:0;background:#2a3140}} @media(max-width:760px){{body{{grid-template-columns:1fr;grid-template-rows:auto 1fr}}}}
</style></head><body><aside><h1>{title}</h1><p>{summary}</p><ul>{rows}</ul><button onclick="location.reload()">Check again</button></aside>
<iframe title="Note preview" sandbox="allow-same-origin" src="note.html"></iframe></body></html>"""

def check_page(name: str, problems: list[str]) -> str:
    n=len(problems)
    return _PAGE.format(title=html.escape(name), tone="#ffb84d" if n else "#39ff6a",
                        summary=f"{n} thing{'s' if n>1 else ''} to fix" if n else "Ready to stream",
                        rows="".join(f"<li>{html.escape(p)}</li>" for p in problems))

def write_page(src: MarkdownSource, folder: str) -> list[str]:
    """Write note.html and check.html into folder; the problems found."""
    problems=src.diagnostics()
    try: note=src.render()["html"]
    except (OSError,UnicodeError): note=""                  # the problems say why; never leave an old page up
    for name,text in (("note.html",note),("check.html",check_page(os.path.basename(src.path or "note"),problems))):
        tmp=os.path.join(folder,name+".tmp")
        with open(tmp,"w",encoding="utf-8") as f: f.write(text)
        os.replace(tmp,os.path.join(folder,name))           # a reload never sees half a page
    return problems

def main(argv: list[str]|None=None) -> int:
    ap=argparse.ArgumentParser(description="Check a markdown note before it goes on stream.")
    ap.add_argument("note"); ap.add_argument("--theme",default="plain",choices=sorted(THEMES)); ap.add_argument("--css",default=None)
    ap.add_argument("--once",action="store_true",help="print the problems and stop")
    a=ap.parse_args(argv)
    src=MarkdownSource(mode="file",path=a.note,theme=a.theme,css_path=a.css)
    if a.once:
        problems=src.diagnostics()
        print("\n".join(problems) or "Ready to stream")
        return 1 if problems else 0
    folder=tempfile.mkdtemp(prefix="nougen-note-")
    try:
        write_page(src,folder)
        webbrowser.open(Path(folder,"check.html").as_uri())
        print("Check page open. Save the note, then press Check again. Ctrl+C to stop.")
        while True:
            time.sleep(1)
            try: write_page(src,folder)
            except (OSError,UnicodeError) as e: print(f"skipped one check: {e}",file=sys.stderr)   # mid-save; try again
    except KeyboardInterrupt: return 0
    finally: shutil.rmtree(folder,ignore_errors=True)

if __name__=="__main__":
    if hasattr(sys.stdout,"reconfigure"): sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
