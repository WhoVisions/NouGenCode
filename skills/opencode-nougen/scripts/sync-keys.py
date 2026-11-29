"""Rewrite OpenCode NVIDIA key files from the NouGen keymaker (source of truth). Run from ~/Outpost/NouGen. Prints fingerprints only."""
import hashlib, os, sys
os.environ.setdefault("NOUGEN_SECRETS_VAULT_DIR", os.path.expanduser("~/.nougen/secrets"))
os.environ.setdefault("NOUGEN_VAULT_DIR", os.path.expanduser("~/.nougen/shards"))
sys.path.insert(0, os.path.expanduser("~/Outpost/NouGen/src"))
from nougen_shards.keymaker import get_secret
MAP = {"NVIDIA_API_KEY": "nvidia.key", "NVIDIA_KEY_OPERATOR_WHOVISIONS_COM": "nvidia-operator.key"}
d = os.path.expanduser("~/.config/opencode")
for name, fn in MAP.items():
    v = get_secret(name)
    if not v:
        print(name, "MISSING from keymaker; left", fn, "untouched"); continue
    path = os.path.join(d, fn)
    # Owner-only from creation (no window where another local user could read it).
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
        fh.write(v.strip())
    try:
        os.chmod(path, 0o600)
        from nougen_shards.keymaker import _harden_path  # Windows: icacls, current user only
        _harden_path(path)
    except Exception:
        pass  # best effort; the 0o600 create above already applies on POSIX
    print(name, "->", fn, "fp", hashlib.sha256(v.strip().encode()).hexdigest()[:12])
