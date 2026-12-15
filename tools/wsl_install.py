"""Install a bounded WSL Lite environment under the current user's home."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys

try:
    from .profile import preview_profile, update_profile
    from .release import UPSTREAM_HASHES
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools.profile import preview_profile, update_profile
    from tools.release import UPSTREAM_HASHES

PACKAGES = (
    "python3", "git", "zsh", "tmux", "wl-clipboard", "fzf", "zoxide",
    "fd-find", "ripgrep", "bat", "tree", "curl", "zip", "unzip",
)
PROFILE_LINE = 'source "$HOME/.local/share/dev-environment/wsl-lite/config/zshrc"'


def _managed_files(root, home):
    target = home / ".local/share/dev-environment/wsl-lite"
    sources = {
        "tools/wsl_clipboard.py": "tools/wsl_clipboard.py",
        "tools/termux_clipboard.py": "tools/termux_clipboard.py",
        "tools/safe_zip_for_llms.py": "tools/safe_zip_for_llms.py",
        "upstream/scripts/pyscripts/zip_for_llms.py": "tools/zip_for_llms.py",
        "config/wsl-lite/zshrc": "config/zshrc",
        "config/termux-lite/tmux.conf": "config/tmux.conf",
    }
    files = {}
    for source, destination in sources.items():
        path = root / source
        if path.is_symlink() or not path.is_file() or root.resolve() not in path.resolve().parents:
            raise ValueError(f"missing or unsafe source: {source}")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if source in UPSTREAM_HASHES and hashlib.sha256(data).hexdigest() != UPSTREAM_HASHES[source]:
            raise ValueError(f"upstream source does not match pinned revision: {source}")
        files[target / destination] = (data, 0o644)
    for name in ("c2c", "rwc", "gcb", "scb", "otc", "tmuxcp", "zip-for-llms"):
        if name == "zip-for-llms":
            command = 'exec python3 "$HOME/.local/share/dev-environment/wsl-lite/tools/safe_zip_for_llms.py" "$@"'
        else:
            command = f'exec python3 "$HOME/.local/share/dev-environment/wsl-lite/tools/wsl_clipboard.py" {name} "$@"'
        wrapper = f"#!/usr/bin/env sh\n# dev-environment wsl-lite wrapper\n{command}\n".encode("utf-8")
        files[home / ".local/bin" / name] = (wrapper, 0o755)
    return files


def _check_path(home, path):
    try:
        parts = path.relative_to(home).parts
    except ValueError as error:
        raise ValueError(f"path outside home: {path}") from error
    current = home
    for part in ("", *parts):
        if part:
            current = current / part
        if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
            raise ValueError(f"refusing linked path: {current}")


def _preflight(home, files):
    for path, (data, _) in files.items():
        _check_path(home, path)
        if path.exists() and (not path.is_file() or path.read_bytes() != data):
            raise ValueError(f"refusing to overwrite changed or unmanaged file: {path}")
    profile = home / ".zshrc"
    _check_path(home, profile)
    preview_profile(profile, PROFILE_LINE)


def install(root, home, run=None):
    root, home = Path(root), Path(home)
    if not home.is_dir():
        raise ValueError(f"home directory does not exist: {home}")
    files = _managed_files(root, home)
    _preflight(home, files)
    runner = run or subprocess.run
    for command in (["sudo", "apt-get", "update"], ["sudo", "apt-get", "install", "-y", *PACKAGES]):
        result = runner(command, check=False)
        if result.returncode:
            return result.returncode
    _preflight(home, files)
    created = []
    try:
        for path, (data, mode) in files.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with path.open("xb") as stream:
                        stream.write(data)
                except FileExistsError as error:
                    raise ValueError(f"file appeared during installation: {path}") from error
                os.chmod(path, mode)
                created.append(path)
        update_profile(home / ".zshrc", PROFILE_LINE)
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    return 0
