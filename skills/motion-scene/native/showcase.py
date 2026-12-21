"""Native showcase catalog — reversed invariants, no donor code/deps.

Donor (Dave, 2026-12-20): spotify/spotify.github.io (Apache-2.0) —
showcase site for hand-picked open-source projects, Jekyll + GitHub
Actions, Node script fetches GitHub GraphQL data into a static YAML
file; generated data file is not committed to git.

Native invariants: curated entries are source of truth (hand-picked,
never auto-added); generated stats merge in but never override curated
fields; stale generated data is labeled, not hidden; render is static,
deterministic, escaped; refresh token referenced by env-var NAME only,
never value. No Jekyll/Actions/GraphQL dependency.
"""
from __future__ import annotations
import html
from dataclasses import dataclass, field

@dataclass
class ShowcaseEntry:
    slug: str; title: str; blurb: str; url: str
    category: str = "general"; hand_picked: bool = True
    stars: int | None = None; forks: int | None = None
    stats_fetched_at_ms: int = 0
    def validate(self):
        if not self.hand_picked: raise ValueError("showcase is hand-picked only")
        if not self.slug.strip() or not self.title.strip():
            raise ValueError("slug/title required")
        if not self.url.startswith("https://"): raise ValueError("https url only")
        return self
    def stats_stale(self, now_ms, max_age_ms=7*24*3600*1000):
        return self.stars is None or (now_ms - self.stats_fetched_at_ms) > max_age_ms

def merge_generated(curated, generated, fetched_at_ms):
    """Generated stats (donor: GraphQL->YAML) merge into curated entries.
    Generated data never creates entries and never overrides curated
    title/blurb/url/category — curation wins, stats are decoration."""
    by_slug = {e.slug: e for e in curated}
    merged, dropped = [], []
    for e in curated: e.validate()
    for g in generated:
        slug = g.get("slug","")
        if slug not in by_slug:
            dropped.append(slug); continue  # not hand-picked: refused
        e = by_slug[slug]
        if isinstance(g.get("stars"), int): e.stars = g["stars"]
        if isinstance(g.get("forks"), int): e.forks = g["forks"]
        e.stats_fetched_at_ms = fetched_at_ms
    return list(curated), dropped

def refresh_plan(token_env="GH_TOKEN"):
    """Donor refresh needs a token; native plan names the env var only.
    The value never enters code, docs, render, or chat."""
    if not token_env.isupper() or " " in token_env:
        raise ValueError("token_env must be an env var name")
    return {"token_env": token_env, "generated_file_committed": False,
            "render": "static", "source_of_truth": "curated"}

def render_showcase(entries, now_ms=0):
    """Deterministic static render (donor: Jekyll), escaped, stale labeled."""
    rows = []
    for e in sorted(entries, key=lambda x: (x.category, x.slug)):
        e.validate()
        stats = "" if e.stars is None else f" ★{e.stars}"
        stale = " (stats stale)" if e.stats_stale(now_ms) and e.stars is not None else ""
        rows.append(
            f'<li data-category="{html.escape(e.category)}">'
            f'<a href="{html.escape(e.url)}">{html.escape(e.title)}</a>'
            f' — {html.escape(e.blurb)}{stats}{stale}</li>')
    return "<ul class=\"showcase\">\n" + "\n".join(rows) + "\n</ul>"

def by_category(entries, category):
    return [e for e in entries if e.category == category]
