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
    open(os.path.join(d, fn), "w", encoding="utf-8", newline="").write(v.strip())
    print(name, "->", fn, "fp", hashlib.sha256(v.strip().encode()).hexdigest()[:12])
