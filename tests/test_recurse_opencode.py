import json
from pathlib import Path

import pytest

from nougencode.opencode_recurse import (
    discover_opencode_assets,
    recurse_opencode,
    resolve_opencode_dir,
    sanitize_text,
    summarize_config,
)
from nougencode.recurse_engine import RecurseEngine

NVAPI = "nvapi-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


@pytest.fixture()
def cfg_dir(tmp_path: Path) -> Path:
    d = tmp_path / "opencode"
    (d / "agents").mkdir(parents=True)
    (d / "opencode.json").write_text(json.dumps({
        "model": "nvidia/nemotron",
        "default_agent": "nougen",
        "provider": {"nvidia": {
            "name": "NVIDIA NIM",
            "options": {"baseURL": "https://integrate.api.nvidia.com/v1",
                        "apiKey": "{file:~/.config/opencode/nvidia.key}"},
            "models": {"nemotron": {}},
        }},
        "mcp": {"nougen-shards": {"type": "local", "command": ["python", "-m", "nougen_shards.mcp"],
                                  "environment": {"TOKEN": NVAPI}}},
    }), encoding="utf-8")
    (d / "agents" / "nougen.md").write_text(
        "---\ndescription: NouGen agent\nmode: primary\n---\nDave runs C:\\Users\\super\\Outpost on WhoArt.\n",
        encoding="utf-8")
    (d / "AGENTS.md").write_text("# Rules\nHost 192.168.1.50 token: " + NVAPI + "\n", encoding="utf-8")
    (d / "sync.py").write_text('"""Sync keys from the keymaker."""\nKEY = "' + NVAPI + '"\n', encoding="utf-8")
    (d / "nvidia.key").write_text(NVAPI, encoding="utf-8")
    (d / "auth.json").write_text('{"k": "' + NVAPI + '"}', encoding="utf-8")
    return d


def _all_text(root: Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in root.rglob("*") if p.is_file())


def test_sanitize_redacts_keys_ips_paths_and_names(monkeypatch):
    from nougencode import siblings
    monkeypatch.setattr(siblings, "known_node_names", lambda: ["blade"])   # as the mesh would report
    out = sanitize_text(f"Dave uses {NVAPI} on 10.0.0.7 at C:\\Users\\super\\x via blade")
    assert NVAPI not in out
    assert "10.0.0.7" not in out and "Dave" not in out and "blade" not in out
    assert "super" not in out
    assert "the operator" in out and "<redacted>" in out


def test_sanitize_rewrites_personal_account_identifiers():
    out = sanitize_text('MAP = {"NVIDIA_KEY_DAVE_WHOVISIONS_COM": 1}  # (dave@whovisions) and dave-ai')
    assert "dave" not in out.lower()
    assert "operator@example.com" in out and "NVIDIA_KEY_OPERATOR_WHOVISIONS_COM" in out


def test_discover_skips_secret_files_and_lists_assets(cfg_dir):
    assets = discover_opencode_assets(cfg_dir)
    files = {a["file"] for a in assets}
    assert "agents/nougen.md" in files and "AGENTS.md" in files and "sync.py" in files
    assert "nvidia.key" not in files and "auth.json" not in files
    agent = next(a for a in assets if a["kind"] == "agent")
    assert agent["doc"] == "NouGen agent"


def test_summary_has_structure_but_no_credentials(cfg_dir):
    s = summarize_config(cfg_dir / "opencode.json")
    assert s["default_agent"] == "nougen"
    assert s["providers"][0]["host"] == "integrate.api.nvidia.com"
    assert s["providers"][0]["key_source"] == "file reference"
    assert s["mcp"][0]["name"] == "nougen-shards"
    assert NVAPI not in json.dumps(s)


def test_recurse_writes_clean_skill_package(cfg_dir, tmp_path, monkeypatch):
    from nougencode import siblings
    monkeypatch.setattr(siblings, "known_node_names", lambda: ["WhoArt"])   # as the mesh would report
    dest = tmp_path / "skills"
    out = recurse_opencode(dest, config_dir=cfg_dir)
    assert out == dest / "opencode-nougen"
    assert (out / "SKILL.md").is_file()
    assert (out / "agents" / "nougen.md").is_file()
    assert (out / "scripts" / "sync.py").is_file()
    assert (out / "reference" / "AGENTS.md").is_file()
    assert not (out / "opencode.json").exists()
    assert not list(out.rglob("*.key")) and not list(out.rglob("auth.json"))
    blob = _all_text(out)
    assert NVAPI not in blob
    assert "192.168.1.50" not in blob and "Dave" not in blob and "WhoArt" not in blob
    skill = (out / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: opencode-nougen")
    assert "integrate.api.nvidia.com" in skill and "nougen-shards" in skill


def test_recurse_missing_dir_returns_none(tmp_path):
    assert recurse_opencode(tmp_path / "skills", config_dir=tmp_path / "nope") is None


def test_resolve_prefers_env(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path))
    assert resolve_opencode_dir() == tmp_path.resolve()


def test_engine_method_delegates_and_logs(cfg_dir, tmp_path, monkeypatch):
    ctx = tmp_path / "context"
    ctx.mkdir()
    monkeypatch.setenv("NOUGEN_CONTEXT_DIR", str(ctx))
    engine = RecurseEngine(dest_skills_dir=tmp_path / "skills")
    out = engine.recurse_opencode(config_dir=cfg_dir)
    assert out is not None and (out / "SKILL.md").is_file()
    assert (ctx / "session.db").is_file()
