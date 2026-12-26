"""Recurse OpenCode into NouGenCode.

Ingests an OpenCode configuration directory (agents, rules, MCP wiring,
helper scripts) and compiles it into a clean, shareable NouGenCode skill.

Hard rules enforced here, because the source is a live user config:
- Secrets never leave the source: credential files (``*.key``, ``auth.json``,
  anything matching a key pattern) are skipped, and key-shaped strings are
  redacted from every copied text.
- ``opencode.json`` is never copied verbatim; only a structural summary is
  written (provider names, model ids, base-URL hosts, MCP server names).
- Machine names, private IPs, user home paths, and personal names are
  rewritten to neutral forms ("operator", "~").
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SKIP_SUFFIXES = {".key", ".pem", ".p12", ".pfx", ".db", ".sqlite", ".lock"}
SKIP_NAMES = {"auth.json", "service.json", "node_modules", "package-lock.json", ".gitignore"}

_KEY_PATTERNS = [
    re.compile(r"nvapi-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{20,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{16,}"),
    re.compile(r"(?i)((?:api[_-]?key|token|password|secret)\s*[:=]\s*[\"']?)[^\s\"',}]{8,}"),
]


_PRIVATE_KEY_MARKER = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
GENERATED_SUBDIRS = ("agents", "scripts", "reference")
_SKILL_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _safe_endpoint(url: str) -> str:
    """Scheme and host only: user-info, path and query (where credentials hide) are dropped."""
    p = urlparse(url)
    if not p.hostname:
        return ""
    host = f"[{p.hostname}]" if ":" in p.hostname else p.hostname  # keep IPv6 readable
    return f"{p.scheme}://{host}"


def _safe_exec(command: object) -> str:
    """Executable file name only: no directory (home paths) and no arguments."""
    return Path(str(command).replace("\\", "/")).name


def resolve_opencode_dir() -> Path | None:
    """Locate the OpenCode config dir: OPENCODE_CONFIG_DIR, then ~/.config/opencode."""
    env_p = os.environ.get("OPENCODE_CONFIG_DIR")
    if env_p and Path(env_p).is_dir():
        return Path(env_p).resolve()
    cand = Path.home() / ".config" / "opencode"
    return cand.resolve() if cand.is_dir() else None


def sanitize_text(text: str) -> str:
    """Redact secrets and rewrite machine/user identifiers to neutral forms."""
    out = text
    for pat in _KEY_PATTERNS:
        if pat.groups:
            out = pat.sub(lambda m: m.group(1) + "<redacted>", out)
        else:
            out = pat.sub("<redacted>", out)
    # Swallow the whole dotted-number run, so odd forms (10.12.99, 10.0.0.7.8) leave no fragment.
    out = re.sub(r"(?<![\d.])(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2,}(?!\d)", "127.0.0.1", out)
    out = re.sub(r"(?i)[A-Z]:[\\/]+Users[\\/]+[^\\/\s\"']+", "~", out)
    # Node and machine names come from the NouGen mesh at runtime, never a list in code.
    from nougencode import siblings
    names = siblings.known_node_names()
    if names:
        out = re.sub(r"\b(" + "|".join(re.escape(n) for n in names) + r")\b", "NodeWorker", out,
                     flags=re.IGNORECASE)
    # Account emails first, so the local part is not left behind.
    out = re.sub(r"(?i)\b[\w.+-]*dave[\w.+-]*@[\w.-]+", "operator@example.com", out)
    # Identifier-style uses (KEY_DAVE_X, dave-x): keep the case, swap the name.
    out = re.sub(r"(?<![A-Za-z])DAVE(?![A-Za-z])", "OPERATOR", out)
    out = re.sub(r"(?<![A-Za-z])dave(?![A-Za-z])", "operator", out)
    out = re.sub(r"\bDave(?:'s)?\b", "the operator", out)
    return out


def _frontmatter_description(text: str) -> str:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if m:
        d = re.search(r"(?m)^description:\s*(.+)$", m.group(1))
        if d:
            return d.group(1).strip().strip("\"'")
    return ""


def summarize_config(config_path: Path) -> dict[str, Any]:
    """Structural summary of opencode.json with no credential material."""
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    providers = []
    for pname, p in (cfg.get("provider") or cfg.get("providers") or {}).items():
        opts = p.get("options") or {}
        host = urlparse(str(opts.get("baseURL", ""))).hostname or ""
        providers.append({
            "name": pname,
            "label": p.get("name", pname),
            "host": host,
            "models": sorted((p.get("models") or {}).keys()),
            "key_source": "file reference" if "{file:" in str(opts.get("apiKey", "")) else
                          ("env reference" if "{env:" in str(opts.get("apiKey", "")) else "none/other"),
        })
    mcp_raw = cfg.get("mcp") or {}
    servers = mcp_raw.get("servers", mcp_raw) if isinstance(mcp_raw, dict) else {}
    mcp = []
    for sname, s in servers.items():
        if not isinstance(s, dict):
            continue
        cmd = s.get("command") or []
        target = _safe_exec(cmd[0]) if cmd else _safe_endpoint(str(s.get("url", "")))
        mcp.append({"name": sname, "type": s.get("type", ""), "exec": target})
    return {
        "default_model": cfg.get("model", ""),
        "default_agent": cfg.get("default_agent", ""),
        "providers": providers,
        "mcp": mcp,
    }


def discover_opencode_assets(config_dir: Path | None = None) -> list[dict[str, Any]]:
    """List ingestible assets (agents, rules, scripts, config) with docs; never secrets."""
    base = Path(config_dir) if config_dir else resolve_opencode_dir()
    if not base or not base.is_dir():
        return []
    assets: list[dict[str, Any]] = []
    base_resolved = base.resolve()
    # Allowlist, not a recursive scan: only the config dir itself and agents/ one level
    # down. Nested folders (caches, vendored trees, anything unexpected) are never read.
    candidates = sorted(p for p in base.iterdir() if p.is_file())
    agents_dir = base / "agents"
    if agents_dir.is_dir() and not agents_dir.is_symlink():
        candidates += sorted(p for p in agents_dir.iterdir() if p.is_file())
    for p in candidates:
        if p.name in SKIP_NAMES or p.suffix.lower() in SKIP_SUFFIXES or p.is_symlink():
            continue
        try:
            p.resolve().relative_to(base_resolved)  # never follow a link out of the config dir
        except ValueError:
            continue
        rel = p.relative_to(base)
        in_agents = len(rel.parts) == 2
        if p.name == "opencode.json" and not in_agents:
            kind = "config"
        elif in_agents and p.suffix == ".md":
            kind = "agent"
        elif p.name == "AGENTS.md" and not in_agents:
            kind = "rules"
        elif p.suffix == ".py" and not in_agents:
            kind = "script"
        elif p.suffix == ".Modelfile" and not in_agents:
            kind = "modelfile"
        else:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if _PRIVATE_KEY_MARKER.search(text):
            continue  # a file carrying a private key block is never ingested, even renamed
        doc = _frontmatter_description(text) if kind == "agent" else ""
        if kind == "script":
            m = re.match(r'^(?:"""|\'\'\')(.*?)(?:"""|\'\'\')', text, re.DOTALL)
            doc = m.group(1).strip() if m else ""
        assets.append({"kind": kind, "name": p.stem, "file": str(rel).replace("\\", "/"),
                       "path": str(p), "doc": doc, "lines": len(text.splitlines())})
    return assets


_RECIPE = """\
## Wiring recipe (what makes OpenCode work like a NouGen lane)

1. **Provider.** Add an OpenAI-compatible provider to `opencode.json`
   (`npm: @ai-sdk/openai-compatible`, `options.baseURL`, `options.apiKey`).
   Read the key from a file or env reference, never inline.
2. **MCP.** Register the shard server and the context-mode server under `mcp`
   (type `local`, command array, absolute `PYTHONPATH` / vault paths in `environment`).
3. **Agents.** Put a primary agent in `agents/<name>.md` (frontmatter `description`,
   `mode: primary`; body = system prompt). The body replaces the provider base prompt.
4. **Rules.** Global `AGENTS.md` in the config dir loads in every session.
5. **Keys.** The keymaker is the source of truth. A sync script rewrites the key
   files from it and prints fingerprints only.
6. **Model choice.** Pick the model in the session; new sessions inherit the last
   one used. There is no stored default-model setting in the desktop app.

## Observed limits (verified on a live run)

- OpenCode sends its own system prompt plus built-in tools, about 40k tokens per
  request. A model with a 4k context window cannot run it at all; 8k to 16k local
  models lose the task after a tool call or a context compaction.
- Local small models answered the identity prompt correctly under the custom agent
  but did not complete real tasks. A large hosted model completed them and its
  output matched the repository ground truth.
- The desktop app bundles its own OpenCode version, newer than the npm CLI. Config
  keys differ between them (`mcp.servers`, `providers`, `agents` in the newer one),
  so test against the app, not only the CLI.
- Never point an app agent at a live shared checkout: it will run git commands
  there. Give it a worktree: a helper (`scripts/new-worktree.py`) cuts one from
  `origin/<default>` on an `opencode/<slug>` branch, and the agent rules forbid git
  writes in any live checkout. Verified: the agent used the helper, edited only the
  worktree, and the live checkout stayed clean.
- Put worktrees inside the OpenCode workspace. A directory outside it triggers an
  `external_directory` permission prompt that auto-rejects in headless runs and
  blocks the agent from reading its own worktree.
"""


def render_skill_md(skill_name: str, assets: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    lines = [
        "---",
        f"name: {skill_name}",
        'description: "Wire OpenCode to NouGen: provider, MCP servers, primary agent, rules, key sync, and verified limits. Recursed from a live OpenCode config."',
        "---",
        "",
        f"# {skill_name.replace('-', ' ').title()}",
        "",
        "Recursed from a live OpenCode config into NouGenCode. Secrets are never copied.",
        "",
    ]
    if summary:
        lines += ["## Config summary", ""]
        if summary.get("default_model"):
            lines.append(f"- default model: `{summary['default_model']}`")
        if summary.get("default_agent"):
            lines.append(f"- default agent: `{summary['default_agent']}`")
        for p in summary.get("providers", []):
            models = ", ".join(f"`{m}`" for m in p["models"]) or "none"
            lines.append(f"- provider `{p['name']}` ({p['label']}), host `{p['host'] or 'n/a'}`, key via {p['key_source']}; models: {models}")
        for s in summary.get("mcp", []):
            lines.append(f"- MCP `{s['name']}` ({s['type'] or 'n/a'}): `{s['exec']}`")
        lines.append("")
    agents = [a for a in assets if a["kind"] == "agent"]
    if agents:
        lines += ["## Agents", ""]
        for a in agents:
            lines.append(f"- `{a['file']}`: {a['doc'] or 'no description'}")
        lines.append("")
    scripts = [a for a in assets if a["kind"] == "script"]
    if scripts:
        lines += ["## Scripts", ""]
        for a in scripts:
            first = (a["doc"] or "helper script").splitlines()[0]
            lines.append(f"- `scripts/{a['name']}.py`: {first}")
        lines.append("")
    lines.append(_RECIPE)
    return sanitize_text("\n".join(lines))


def recurse_opencode(dest_skills_dir: Path, config_dir: Path | None = None,
                     skill_name: str = "opencode-nougen") -> Path | None:
    """Compile an OpenCode config dir into ``<dest_skills_dir>/<skill_name>/``.

    The ``agents/``, ``scripts/`` and ``reference/`` folders of the skill are rebuilt on every
    run, so anything hand-placed in them is removed. ``skill_name`` must be a single plain path
    segment: it is the target of a delete, so traversal names are rejected.
    """
    if not _SKILL_NAME_RE.fullmatch(skill_name):
        raise ValueError(f"unsafe skill_name: {skill_name!r}")
    dest_root = Path(dest_skills_dir).resolve()
    if (dest_root / skill_name).resolve().parent != dest_root:
        raise ValueError(f"skill_name escapes the skills directory: {skill_name!r}")
    base = Path(config_dir) if config_dir else resolve_opencode_dir()
    if not base or not base.is_dir():
        return None
    assets = discover_opencode_assets(base)
    cfg_path = base / "opencode.json"
    summary = summarize_config(cfg_path) if cfg_path.is_file() else {}
    skill_dir = Path(dest_skills_dir) / skill_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    # The generated folders mirror the source: drop copies from earlier runs so a removed or
    # now-ineligible file cannot linger in the skill.
    for sub in GENERATED_SUBDIRS:
        shutil.rmtree(skill_dir / sub, ignore_errors=True)
    (skill_dir / "SKILL.md").write_text(render_skill_md(skill_name, assets, summary), encoding="utf-8")
    for a in assets:
        if a["kind"] == "agent":
            sub, name = "agents", Path(a["file"]).name
        elif a["kind"] == "script":
            sub, name = "scripts", Path(a["file"]).name
        elif a["kind"] in ("rules", "modelfile"):
            sub, name = "reference", Path(a["file"]).name
        else:
            continue
        out = skill_dir / sub
        out.mkdir(parents=True, exist_ok=True)
        text = Path(a["path"]).read_text(encoding="utf-8", errors="replace")
        (out / name).write_text(sanitize_text(text), encoding="utf-8")
    return skill_dir
