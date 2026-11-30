"""Create an isolated git worktree for an OpenCode agent so it never edits a live checkout.

Usage:
    python new-worktree.py create <repo> <slug>   -> prints the new worktree path
    python new-worktree.py list                   -> lists OpenCode worktrees
    python new-worktree.py remove <path>          -> removes a clean worktree

<repo> is a folder name under ~/Outpost (for example NouGenShards) or an absolute path.
The worktree is cut from origin/<default branch> on a new branch opencode/<slug> and lives
under ~/Outpost/.opencode-wt/. Nothing is pushed or merged here.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
# Inside the OpenCode workspace (~/Outpost) so the app needs no external-directory permission.
ROOT = HOME / "Outpost" / ".opencode-wt"


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def resolve_repo(name: str) -> Path:
    p = Path(name)
    if not p.is_absolute():
        p = HOME / "Outpost" / name
    if not (p / ".git").exists():
        raise SystemExit(f"not a git repository: {p}")
    return p


def default_branch(repo: Path) -> str:
    try:
        ref = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        return ref.split("/", 1)[1]
    except SystemExit:
        return "main"


def create(repo_name: str, slug: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,40}", slug):
        raise SystemExit("slug must be letters, digits, dot, dash or underscore (max 41 chars)")
    repo = resolve_repo(repo_name)
    git(repo, "fetch", "-q", "origin")
    base = default_branch(repo)
    dest = ROOT / f"{repo.name}-{slug}"
    if dest.exists():
        raise SystemExit(f"worktree already exists: {dest}")
    ROOT.mkdir(parents=True, exist_ok=True)
    git(repo, "worktree", "add", "-q", "-b", f"opencode/{slug}", str(dest), f"origin/{base}")
    print(dest)


def list_all() -> None:
    if not ROOT.is_dir():
        print("none")
        return
    for p in sorted(ROOT.iterdir()):
        if (p / ".git").exists():
            br = subprocess.run(["git", "-C", str(p), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
            print(f"{p}  [{br}]")


def remove(path: str) -> None:
    p = Path(path).resolve()
    if ROOT.resolve() not in p.parents:
        raise SystemExit(f"refusing: {p} is not under {ROOT}")
    if p.parent != ROOT.resolve():
        raise SystemExit("refusing: only direct children of the worktree root can be removed")
    branch = git(p, "branch", "--show-current")
    if not branch.startswith("opencode/") or not p.name.endswith("-" + branch.split("/", 1)[1]):
        raise SystemExit("refusing: not a worktree created by this helper (branch/name mismatch)")
    if git(p, "status", "--porcelain"):
        raise SystemExit("refusing: worktree has uncommitted changes")
    common = git(p, "rev-parse", "--git-common-dir")
    repo = (p / common).resolve().parent if not Path(common).is_absolute() else Path(common).resolve().parent
    git(repo, "worktree", "remove", str(p))
    print(f"removed {p}")


def main(argv: list[str]) -> None:
    if len(argv) >= 3 and argv[0] == "create" and len(argv) == 3:
        create(argv[1], argv[2])
    elif argv[:1] == ["list"]:
        list_all()
    elif len(argv) == 2 and argv[0] == "remove":
        remove(argv[1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
