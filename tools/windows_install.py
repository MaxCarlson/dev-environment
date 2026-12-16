"""Install a bounded Windows Lite environment under the current user's profile."""

import ctypes
import hashlib
import os
from pathlib import Path
import sys
import tempfile

try:
    from . import user_path
    from .profile import preview_profile, remove_profile, update_profile
    from .release import UPSTREAM_HASHES
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools import user_path
    from tools.profile import preview_profile, remove_profile, update_profile
    from tools.release import UPSTREAM_HASHES

PROFILE_LINE = ". (Join-Path $HOME '.local\\share\\dev-environment\\windows-lite\\config\\profile.ps1')"
# SHA-256 (LF-normalized) of earlier DevEnv-shipped versions of the DevEnv-owned files, keyed by
# destination under windows-lite/. An existing file whose content exactly matches one of these
# is a legitimate older installer-managed copy and may be upgraded in place; any other difference
# is treated as a user edit and refused. Upstream-sourced files are never listed (they are
# hash-pinned to the current revision instead). Append a new entry whenever a shipped file changes.
SUPERSEDED_SHA256 = {
    "config/profile.ps1": frozenset({
        "276492adf94f6f5fd07fa3e5c9c3500d8a605715503e891de32fc40dd421acf8",  # 358bc71
        "8f30dc3c0c7aafb90f6de84b2994ea25b5216331c51873d74100d3fd2c2afc53",  # 4f1bc77
    }),
    "tools/safe_zip_for_llms.py": frozenset({
        "60ef2a76f8056410bd94ac27eebf6337f6c7da42bb80eb8919e5276319cbdb51",  # bf7db3e
        "c355520010cd84126b66e33c339a7524bc6003ff324b5f84fc030d7b78859d75",  # 034a074
    }),
}
COMMANDS = ("c2c", "rwc", "gcb", "scb", "otc", "zip-for-llms")


def resolve_documents_dir(home):
    """Return the user's Documents directory, accounting for Windows folder redirection."""
    home = Path(home)
    # Folder redirection applies only to the real user's home; a fixture or relocated home
    # (also W11-powershell's USERPROFILE rule) must never resolve to the live Documents folder.
    if sys.platform == "win32" and _is_real_home(home):
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_PERSONAL (5) resolves redirected Documents (e.g. OneDrive).
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    return home / "Documents"


def _is_real_home(home):
    try:
        return Path(home).resolve() == Path.home().resolve()
    except OSError:
        return False


def default_profile_path(home):
    """Return the PowerShell 7 CurrentUserCurrentHost profile path."""
    return resolve_documents_dir(home) / "PowerShell" / "Microsoft.PowerShell_profile.ps1"


def _managed_files(root, home, python_exe=None):
    target = home / ".local" / "share" / "dev-environment" / "windows-lite"
    sources = {
        "tools/windows_clipboard.py": "tools/windows_clipboard.py",
        "tools/termux_clipboard.py": "tools/termux_clipboard.py",
        "tools/safe_zip_for_llms.py": "tools/safe_zip_for_llms.py",
        "upstream/scripts/pyscripts/zip_for_llms.py": "tools/zip_for_llms.py",
        "config/windows-lite/profile.ps1": "config/profile.ps1",
        "upstream/W11-powershell/Modules/SessionTools.psm1": "modules/SessionTools/SessionTools.psm1",
        "upstream/W11-powershell/Modules/ArgumentHelper.psm1": "modules/ArgumentHelper/ArgumentHelper.psm1",
    }
    files = {}
    for source, destination in sources.items():
        path = root / source
        if path.is_symlink() or not path.is_file() or root.resolve() not in path.resolve().parents:
            raise ValueError(f"missing or unsafe source: {source}")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if source in UPSTREAM_HASHES and hashlib.sha256(data).hexdigest() != UPSTREAM_HASHES[source]:
            raise ValueError(f"upstream source does not match pinned revision: {source}")
        if destination.endswith(".ps1") or destination.endswith(".psm1"):
            data = data.replace(b"\n", b"\r\n")
        files[target / destination] = data
    interpreter = python_exe or sys.executable or "python"
    for name in COMMANDS:
        if name == "zip-for-llms":
            script_rel = r"%~dp0..\share\dev-environment\windows-lite\tools\safe_zip_for_llms.py"
            line = f'"{interpreter}" "{script_rel}" %*'
        else:
            script_rel = r"%~dp0..\share\dev-environment\windows-lite\tools\windows_clipboard.py"
            line = f'"{interpreter}" "{script_rel}" {name} %*'
        wrapper = f"@echo off\r\nREM dev-environment windows-lite wrapper\r\n{line}\r\n".encode("utf-8")
        files[home / ".local" / "bin" / f"{name}.cmd"] = wrapper
    return files


def _check_path_links(root_anchor, path):
    try:
        parts = path.relative_to(root_anchor).parts
    except ValueError:
        parts = path.parts
        root_anchor = Path(path.anchor) if path.anchor else path.parent
    current = root_anchor
    for part in ("", *parts):
        if part and part != current.anchor:
            current = current / part
        if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
            raise ValueError(f"refusing linked path: {current}")


def _is_superseded(home, path, existing):
    """True when ``existing`` is exactly a previously shipped version of a DevEnv-owned file."""
    base = Path(home) / ".local" / "share" / "dev-environment" / "windows-lite"
    try:
        rel = path.relative_to(base).as_posix()
    except ValueError:
        return False
    digest = hashlib.sha256(existing.replace(b"\r\n", b"\n")).hexdigest()
    return digest in SUPERSEDED_SHA256.get(rel, ())


def _preflight(home, files, profile_path):
    """Validate targets; return {path: old_bytes} for exactly-recognized older managed files."""
    upgrades = {}
    for path, data in files.items():
        _check_path_links(home, path)
        if not path.exists():
            continue
        if not path.is_file():
            raise ValueError(f"refusing to overwrite changed or unmanaged file: {path}")
        existing = path.read_bytes()
        if existing == data:
            continue
        if _is_superseded(home, path, existing):
            upgrades[path] = existing
            continue
        raise ValueError(f"refusing to overwrite changed or unmanaged file: {path}")
    _check_path_links(home, profile_path)
    preview_profile(profile_path, PROFILE_LINE)
    return upgrades


def _replace_bytes(path, data):
    """Atomically replace ``path`` content, preserving the file's other attributes."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = stream.name
        stream.write(data)
    try:
        os.replace(temp, path)
    except Exception:
        os.unlink(temp)
        raise


def launcher_dir(home):
    return Path(home) / ".local" / "bin"


def plan(root, home, profile_path=None, python_exe=None, user_path_store=None):
    """Describe an installation without writing files, the profile, or the User PATH."""
    root, home = Path(root), Path(home)
    resolved_profile = Path(profile_path) if profile_path is not None else default_profile_path(home)
    files = _managed_files(root, home, python_exe=python_exe)
    upgrades = _preflight(home, files, resolved_profile)
    store = user_path.resolve_store(home, user_path_store)
    entry = str(launcher_dir(home))
    path_plan = (
        user_path.plan_add(store, user_path.state_path(home), entry)
        if store is not None
        else {"action": "skipped", "reason": "no User PATH store for this home", "entry": entry}
    )
    return {
        "files": sorted(str(path) for path, data in files.items() if not path.exists()),
        "upgrades": sorted(str(path) for path in upgrades),
        "profile": str(resolved_profile),
        "user_path": path_plan,
    }


def install(root, home, profile_path=None, python_exe=None, user_path_store=None):
    """Install Windows Lite files, .cmd wrappers, persistent launcher PATH, and PowerShell 7 profile loader.

    The launcher directory is appended to the persistent User PATH (tracked, reversible) so
    ``pwsh -NoProfile`` and non-interactive sessions resolve the launchers. It is persisted to
    the live registry only for the real user home; fixture homes need an explicit store.
    """
    root, home = Path(root), Path(home)
    if not home.is_dir():
        raise ValueError(f"home directory does not exist: {home}")
    resolved_profile = Path(profile_path) if profile_path is not None else default_profile_path(home)
    files = _managed_files(root, home, python_exe=python_exe)
    upgrades = _preflight(home, files, resolved_profile)
    store = user_path.resolve_store(home, user_path_store)
    state_file = user_path.state_path(home)
    entry = str(launcher_dir(home))
    if store is not None:
        user_path.read_state(state_file)
        store.get()
    created = []
    upgraded = {}
    path_added = False
    try:
        for path, old in upgrades.items():
            _replace_bytes(path, files[path])
            upgraded[path] = old
        for path, data in files.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with path.open("xb") as stream:
                        stream.write(data)
                except FileExistsError as error:
                    raise ValueError(f"file appeared during installation: {path}") from error
                created.append(path)
        if store is not None:
            path_added = user_path.add_owned_entry(store, state_file, entry)
        update_profile(resolved_profile, PROFILE_LINE)
    except Exception:
        if path_added:
            user_path.remove_owned_entry(store, state_file, entry)
        for path in reversed(created):
            path.unlink(missing_ok=True)
        for path, old in upgraded.items():
            _replace_bytes(path, old)
        raise
    return 0


def uninstall(root, home, profile_path=None, python_exe=None, user_path_store=None):
    """Remove only what this installer owns: managed files, its profile block, its PATH entry.

    Files that differ from the managed content are left in place and reported by raising
    ``ValueError`` after everything else has been removed.
    """
    root, home = Path(root), Path(home)
    resolved_profile = Path(profile_path) if profile_path is not None else default_profile_path(home)
    files = _managed_files(root, home, python_exe=python_exe)
    store = user_path.resolve_store(home, user_path_store)
    entry = str(launcher_dir(home))
    if store is not None:
        user_path.remove_owned_entry(store, user_path.state_path(home), entry)
    remove_profile(resolved_profile)
    kept = []
    for path, data in files.items():
        _check_path_links(home, path)
        if path.is_file():
            existing = path.read_bytes()
            if existing == data or _is_superseded(home, path, existing):
                path.unlink()
            else:
                kept.append(path)
    if kept:
        raise ValueError("left modified managed files in place: " + ", ".join(str(path) for path in kept))
    return 0
