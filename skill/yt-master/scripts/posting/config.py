"""Where secrets and tokens live. Nothing here is ever committed.

- App ids and secrets: environment variables, or KEY=VALUE lines in ~/.config/yt-master/.env
  (real environment variables win).
- Per-account tokens: ~/.config/yt-master/<name>.json, written by auth.py, mode 600.
Set YT_MASTER_CONFIG_DIR to keep them somewhere else (for example a mounted secret volume).
"""
import json, os, tempfile


def config_dir():
    return os.path.expanduser(os.environ.get("YT_MASTER_CONFIG_DIR", "~/.config/yt-master"))


_loaded = False


def load_env_file():
    global _loaded
    if _loaded:
        return
    _loaded = True
    path = os.path.join(config_dir(), ".env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            os.environ.setdefault(k, v)


def env(name, default=None):
    load_env_file()
    v = os.environ.get(name)
    return v if v else default


def token_path(name):
    return os.path.join(config_dir(), f"{name}.json")


def read_tokens(name):
    path = token_path(name)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_tokens(name, data):
    """Atomic write with owner-only permissions, so a crash never leaves half a token file."""
    d = config_dir()
    os.makedirs(d, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=f".{name}.", suffix=".tmp")
    try:
        os.chmod(tmp, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        os.replace(tmp, token_path(name))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
