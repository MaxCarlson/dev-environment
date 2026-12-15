"""Install a bounded Windows Lite environment under the current user's profile."""

import ctypes
import hashlib
from pathlib import Path
import sys

try:
    from .profile import preview_profile, update_profile
    from .release import UPSTREAM_HASHES
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools.profile import preview_profile, update_profile
    from tools.release import UPSTREAM_HASHES

PROFILE_LINE = ". (Join-Path $HOME '.local\\share\\dev-environment\\windows-lite\\config\\profile.ps1')"
COMMANDS = ("c2c", "rwc", "gcb", "scb", "otc", "zip-for-llms")


def resolve_documents_dir(home):
    """Return the user's Documents directory, accounting for Windows folder redirection."""
    home = Path(home)
    if sys.platform == "win32":
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_PERSONAL (5) resolves redirected Documents (e.g. OneDrive).
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    return home / "Documents"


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


def _preflight(home, files, profile_path):
    for path, data in files.items():
        _check_path_links(home, path)
        if path.exists() and (not path.is_file() or path.read_bytes() != data):
            raise ValueError(f"refusing to overwrite changed or unmanaged file: {path}")
    _check_path_links(home, profile_path)
    preview_profile(profile_path, PROFILE_LINE)


def install(root, home, profile_path=None, python_exe=None):
    """Install Windows Lite files, .cmd wrappers, and PowerShell 7 profile loader."""
    root, home = Path(root), Path(home)
    if not home.is_dir():
        raise ValueError(f"home directory does not exist: {home}")
    resolved_profile = Path(profile_path) if profile_path is not None else default_profile_path(home)
    files = _managed_files(root, home, python_exe=python_exe)
    _preflight(home, files, resolved_profile)
    created = []
    try:
        for path, data in files.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with path.open("xb") as stream:
                        stream.write(data)
                except FileExistsError as error:
                    raise ValueError(f"file appeared during installation: {path}") from error
                created.append(path)
        update_profile(resolved_profile, PROFILE_LINE)
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    return 0
