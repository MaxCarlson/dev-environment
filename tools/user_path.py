"""Ownership-aware, reversible persistence of one directory in the Windows User PATH.

The contract mirrors ``dotfiles/setup.ps1`` (``addedPathEntries`` ownership state, append-only
insertion, removal only of entries this installer introduced, a file-backed test store) so the
two installers can coexist without competing writers for the same entry.

Live registry access is confined to :class:`RegistryStore`. Tests and fixture homes use
:class:`FileStore`; nothing in this module touches ``HKCU`` unless a ``RegistryStore`` is passed.
"""

import json
import os
from pathlib import Path
import sys
import tempfile

TEST_STORE_ENV = "DEVENV_TEST_USER_ENV_STORE"
STATE_RELATIVE = Path(".local") / "state" / "dev-environment" / "user-path-state.json"


class UserPathError(ValueError):
    """The User PATH or its ownership state cannot be safely changed."""


def _split(value):
    return [part for part in (value or "").split(";") if part.strip()]


def _literal_key(entry):
    return entry.strip().rstrip("\\/").casefold()


def _expanded_key(entry):
    return os.path.expandvars(entry).strip().rstrip("\\/").casefold()


def _same(left, right):
    return _literal_key(left) == _literal_key(right) or _expanded_key(left) == _expanded_key(right)


class FileStore:
    """JSON-file stand-in for HKCU\\Environment (same shape as dotfiles' test store)."""

    kind = "file"

    def __init__(self, path):
        self.path = Path(path)

    def get(self):
        if not self.path.is_file():
            return None, None
        raw = self.path.read_text(encoding="utf-8-sig").strip()
        if not raw:
            return None, None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as error:
            raise UserPathError(f"user environment store is not valid JSON: {self.path}") from error
        value = data.get("Path")
        return (None, None) if value is None else (str(value), None)

    def set(self, value, value_type=None):
        data = {}
        if self.path.is_file() and self.path.read_text(encoding="utf-8-sig").strip():
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
        if value:
            data["Path"] = value
        else:
            data.pop("Path", None)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")


class RegistryStore:
    """HKCU\\Environment\\Path. Preserves REG_SZ/REG_EXPAND_SZ and broadcasts the change."""

    kind = "registry"

    def get(self):
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ) as key:
            try:
                value, value_type = winreg.QueryValueEx(key, "Path")
            except FileNotFoundError:
                return None, None
        if value_type not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
            raise UserPathError("HKCU Environment Path has an unsupported value type")
        return value, value_type

    def set(self, value, value_type=None):
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
            if not value:
                try:
                    winreg.DeleteValue(key, "Path")
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(key, "Path", 0, value_type or winreg.REG_EXPAND_SZ, value)
        self._broadcast()

    @staticmethod
    def _broadcast():
        import ctypes

        result = ctypes.c_ulong()
        # WM_SETTINGCHANGE (0x1A) to HWND_BROADCAST so new processes see the change.
        ctypes.windll.user32.SendMessageTimeoutW(
            0xFFFF, 0x1A, 0, "Environment", 0x2, 5000, ctypes.byref(result)
        )


def resolve_store(home, store=None):
    """Return the store to use, or None when persistence must not happen.

    An explicit store or ``DEVENV_TEST_USER_ENV_STORE`` always wins. The live registry is used
    only on Windows and only when ``home`` is the real user's home, so fixture homes can never
    modify the host environment.
    """
    if store is not None:
        return store
    override = os.environ.get(TEST_STORE_ENV)
    if override:
        return FileStore(override)
    if sys.platform == "win32":
        try:
            if Path(home).resolve() == Path.home().resolve():
                return RegistryStore()
        except OSError:
            return None
    return None


def state_path(home):
    return Path(home) / STATE_RELATIVE


def read_state(path):
    path = Path(path)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        entries = data["addedPathEntries"]
        if not isinstance(entries, list) or not all(isinstance(item, str) for item in entries):
            raise TypeError
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise UserPathError(f"user PATH ownership state is malformed: {path}") from error
    return list(entries)


def _write_state(path, entries):
    path = Path(path)
    if not entries:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as stream:
        temp = stream.name
        json.dump({"addedPathEntries": entries}, stream, indent=2)
    os.replace(temp, path)


def _owned(entries, entry):
    return any(_same(item, entry) for item in entries)


def plan_add(store, state_file, entry):
    """Read-only: describe what ``add_owned_entry`` would do. Never writes."""
    owned = read_state(state_file)
    value, _ = store.get()
    present = any(_same(part, entry) for part in _split(value))
    if present:
        return {"action": "none", "reason": "owned" if _owned(owned, entry) else "preexisting", "entry": entry}
    return {"action": "append", "reason": "absent", "entry": entry}


def add_owned_entry(store, state_file, entry):
    """Append ``entry`` once and record ownership. Returns True when the PATH changed."""
    owned = read_state(state_file)
    value, value_type = store.get()
    parts = _split(value)
    if any(_same(part, entry) for part in parts):
        return False  # preexisting or already ours: never duplicate, never claim a foreign entry
    new_owned = owned + [entry]
    _write_state(state_file, new_owned)  # record intent first so a crash cannot orphan the entry
    try:
        store.set(";".join(parts + [entry]), value_type)
    except Exception:
        _write_state(state_file, owned)
        raise
    return True


def remove_owned_entry(store, state_file, entry):
    """Remove ``entry`` only if this installer added it. Returns True when the PATH changed."""
    owned = read_state(state_file)
    if not _owned(owned, entry):
        return False
    value, value_type = store.get()
    parts = _split(value)
    kept = [part for part in parts if not _same(part, entry)]
    changed = len(kept) != len(parts)
    if changed:
        store.set(";".join(kept), value_type)
    _write_state(state_file, [item for item in owned if not _same(item, entry)])
    return changed
