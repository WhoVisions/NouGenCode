"""Regression tests for review findings on the OpenCode recurse (PR 42)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from nougencode.opencode_recurse import (
    discover_opencode_assets,
    recurse_opencode,
    sanitize_text,
    summarize_config,
)

PEM = "-----BEGIN OPENSSH PRIVATE KEY-----\nAAAA\n-----END OPENSSH PRIVATE KEY-----\n"


@pytest.mark.parametrize("ip", ["192.168.1.50", "192.168.0.1", "10.0.0.7", "10.1.2.3", "172.16.0.5", "172.31.9.9"])
def test_private_ips_are_redacted(ip):
    assert ip not in sanitize_text(f"host {ip}")


@pytest.mark.parametrize("odd", ["10.12.99", "10.0.0.7.8", "192.168.1.50.9", "172.16.0.5.1.2"])
def test_odd_private_forms_leave_no_fragment(odd):
    out = sanitize_text(f"host {odd} end")
    assert out == "host 127.0.0.1 end"


def test_version_like_strings_are_left_alone():
    assert sanitize_text("Windows 10.0.26300 build") == "Windows 10.0.26300 build"


@pytest.mark.parametrize("ip", ["172.32.0.1", "8.8.8.8"])
def test_public_ips_are_left_alone(ip):
    assert ip in sanitize_text(f"host {ip}")


def _write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_discovery_is_an_allowlist_not_a_recursive_scan(tmp_path):
    d = tmp_path / "oc"
    _write(d / "AGENTS.md", "# rules\n")
    _write(d / "agents" / "ok.md", "---\ndescription: fine\n---\n")
    _write(d / "agents" / "deep" / "hidden.md", "# nested agent\n")
    _write(d / "deep" / "nest" / "creds.py", 'PW = "hunter2hunter2"\n' + PEM)
    _write(d / "vendor" / "tool.py", "print(1)\n")
    files = {a["file"] for a in discover_opencode_assets(d)}
    assert files == {"AGENTS.md", "agents/ok.md"}


def test_private_key_block_is_never_ingested_even_in_allowed_files(tmp_path):
    d = tmp_path / "oc"
    _write(d / "helper.py", '"""doc"""\n' + PEM)
    _write(d / "agents" / "leaky.md", "---\ndescription: x\n---\n" + PEM)
    _write(d / "agents" / "fine.md", "---\ndescription: ok\n---\n")
    assert {a["file"] for a in discover_opencode_assets(d)} == {"agents/fine.md"}
    out = recurse_opencode(tmp_path / "skills", config_dir=d)
    blob = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in out.rglob("*") if p.is_file())
    assert "PRIVATE KEY" not in blob


def test_mcp_summary_drops_credentials_in_urls_and_paths(tmp_path):
    cfg = tmp_path / "opencode.json"
    cfg.write_text(json.dumps({"mcp": {
        "remote": {"type": "remote", "url": "https://svc-user:S3cretPw@mcp.example.com/x?sig=abc123def456"},
        "local": {"type": "local", "command": ["C:\\Users\\someone\\bin\\tool.exe", "--k", "v"]},
    }}), encoding="utf-8")
    mcp = {m["name"]: m["exec"] for m in summarize_config(cfg)["mcp"]}
    assert mcp == {"remote": "https://mcp.example.com", "local": "tool.exe"}
    blob = json.dumps(mcp)
    assert "S3cretPw" not in blob and "svc-user" not in blob and "sig=" not in blob and "someone" not in blob


@pytest.mark.parametrize("bad", ["../victim", "..", ".", "a/b", "a\\b", "/abs", "", ".hidden", "x y"])
def test_skill_name_must_be_a_plain_segment(tmp_path, bad):
    d = tmp_path / "oc"
    _write(d / "AGENTS.md", "# rules\n")
    victim = tmp_path / "victim"
    _write(victim / "agents" / "keep.md", "# precious\n")
    skills = tmp_path / "skills"
    skills.mkdir()
    with pytest.raises(ValueError):
        recurse_opencode(skills, config_dir=d, skill_name=bad)
    assert (victim / "agents" / "keep.md").exists()


def test_ipv6_endpoints_keep_brackets():
    cfg_free = {"mcp": {"x": {"type": "remote", "url": "http://[::1]:8080/p?t=secretvalue1"}}}
    from nougencode.opencode_recurse import _safe_endpoint

    assert _safe_endpoint(cfg_free["mcp"]["x"]["url"]) == "http://[::1]"


def test_rerun_removes_copies_the_source_no_longer_has(tmp_path):
    d = tmp_path / "oc"
    _write(d / "agents" / "old.md", "---\ndescription: old\n---\n")
    _write(d / "agents" / "keep.md", "---\ndescription: keep\n---\n")
    _write(d / "AGENTS.md", "# rules\n")
    out = recurse_opencode(tmp_path / "skills", config_dir=d)
    assert (out / "agents" / "old.md").exists()
    (d / "agents" / "old.md").unlink()
    _write(d / "agents" / "keep.md", "---\ndescription: keep\n---\n" + PEM)  # now ineligible
    out = recurse_opencode(tmp_path / "skills", config_dir=d)
    assert not (out / "agents" / "old.md").exists()
    assert not (out / "agents" / "keep.md").exists()
    assert (out / "reference" / "AGENTS.md").exists()


def test_symlinks_out_of_the_config_dir_are_skipped(tmp_path):
    outside = _write(tmp_path / "outside" / "secret.py", '"""doc"""\nX = 1\n')
    d = tmp_path / "oc"
    d.mkdir()
    try:
        (d / "linked.py").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not permitted on this platform")
    assert discover_opencode_assets(d) == []


def _load_helper(monkeypatch, root: Path):
    src = Path(__file__).resolve().parents[1] / "skills" / "opencode-nougen" / "scripts" / "new-worktree.py"
    spec = importlib.util.spec_from_file_location("new_worktree_under_test", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "ROOT", root)
    return mod


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _git(r, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
    return r


def test_helper_remove_refuses_foreign_worktrees(monkeypatch, tmp_path, repo):
    root = tmp_path / "wt"
    helper = _load_helper(monkeypatch, root)
    root.mkdir()
    foreign = root / "repo-handmade"
    _git(repo, "worktree", "add", "-q", "-b", "feature/handmade", str(foreign))
    with pytest.raises(SystemExit, match="not a worktree created by this helper"):
        helper.remove(str(foreign))
    assert foreign.exists()
    nested = root / "sub" / "repo-x"
    nested.parent.mkdir()
    _git(repo, "worktree", "add", "-q", "-b", "opencode/x", str(nested))
    with pytest.raises(SystemExit, match="direct children"):
        helper.remove(str(nested))


def test_helper_remove_accepts_its_own_worktree(monkeypatch, tmp_path, repo, capsys):
    root = tmp_path / "wt"
    helper = _load_helper(monkeypatch, root)
    root.mkdir()
    own = root / "repo-slug1"
    _git(repo, "worktree", "add", "-q", "-b", "opencode/slug1", str(own))
    helper.remove(str(own))
    assert not own.exists()
    assert "removed" in capsys.readouterr().out


def test_module_imports_cleanly():
    assert "nougencode.opencode_recurse" in sys.modules
