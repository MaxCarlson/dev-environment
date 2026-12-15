"""Safe profile integration helpers."""

import os
from pathlib import Path
import sys
import tempfile


class ProfileError(ValueError):
    """A profile cannot be safely updated."""


def preview_profile(path, line):
    """Return the proposed profile bytes without creating or changing files."""
    return _prepare_profile(Path(path), line)[1]


def _read_checked_profile(path):
    if path.is_symlink():
        raise ProfileError("refusing to modify a symlinked profile")
    existing = b""
    old_mode = None
    if path.exists():
        stat = path.stat()
        if not path.is_file() or stat.st_nlink != 1:
            raise ProfileError("profile must be a regular file with one link")
        if os.name != "nt":
            if not hasattr(os, "geteuid") or stat.st_uid != os.geteuid():
                raise ProfileError("profile must be owned by the current user")
            if hasattr(os, "listxattr"):
                try:
                    if os.listxattr(path, follow_symlinks=False):
                        raise ProfileError("profile has extended attributes; refusing replacement")
                except OSError as error:
                    raise ProfileError("cannot verify profile extended attributes") from error
        existing = path.read_bytes()
        old_mode = stat.st_mode
    try:
        existing.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ProfileError("profile is not UTF-8; refusing to modify it") from error
    return existing, old_mode


def _prepare_profile(path, line):
    if "\n" in line or "\r" in line:
        raise ProfileError("profile loader must be a single line")
    existing, old_mode = _read_checked_profile(path)
    newline = b"\r\n" if b"\r\n" in existing else b"\n"
    begin = b"# dev-environment begin"
    end = b"# dev-environment end"
    block = newline.join((begin, line.encode("utf-8"), end)) + newline
    if begin in existing or end in existing:
        if existing.count(begin) == 1 and existing.count(end) == 1 and block in existing:
            return existing, existing, old_mode
        raise ProfileError("existing managed profile block differs or is malformed")
    separator = b"" if not existing or existing.endswith(b"\n") else newline
    content = existing + separator + block
    return existing, content, old_mode


def update_profile(path, line):
    path = Path(path)
    existing, content, old_mode = _prepare_profile(path, line)
    if existing == content:
        return
    _write_profile_bytes(path, existing, content, old_mode, lambda: _prepare_profile(path, line))


def remove_profile(path):
    """Remove a single well-formed dev-environment managed block, preserving unmanaged lines."""
    path = Path(path)
    if not path.exists():
        return False
    existing, old_mode = _read_checked_profile(path)
    begin = b"# dev-environment begin"
    end = b"# dev-environment end"
    if begin not in existing and end not in existing:
        return False
    if existing.count(begin) != 1 or existing.count(end) != 1:
        raise ProfileError("existing managed profile block is malformed")
    start = existing.index(begin)
    stop = existing.index(end)
    if stop < start:
        raise ProfileError("existing managed profile block is malformed")
    after_end = stop + len(end)
    if existing[after_end:after_end + 2] == b"\r\n":
        after_end += 2
    elif existing[after_end:after_end + 1] == b"\n":
        after_end += 1
    content = existing[:start] + existing[after_end:]
    _write_profile_bytes(path, existing, content, old_mode, lambda: (_read_checked_profile(path)[0], None, _read_checked_profile(path)[1]))
    return True


def _create_exclusive_profile(path, temp_name, content):
    """Create a new profile exclusively without overwriting concurrent files."""
    if hasattr(os, "link"):
        try:
            os.link(temp_name, path)
            return
        except FileExistsError as error:
            raise ProfileError("profile appeared during installation") from error
        except PermissionError:
            pass
    try:
        with open(path, "xb") as stream:
            stream.write(content)
    except FileExistsError as error:
        raise ProfileError("profile appeared during installation") from error


def _write_profile_bytes(path, existing, content, old_mode, recheck):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp_name = stream.name
            stream.write(content)
        if old_mode is not None:
            os.chmod(temp_name, old_mode)
            current, _, current_mode = recheck()
            if current != existing or current_mode != old_mode:
                raise ProfileError("profile changed during installation")
        if old_mode is None:
            _create_exclusive_profile(path, temp_name, content)
            os.unlink(temp_name)
        elif sys.platform == "win32":
            # Preserve the DACL and other attributes without ignoring merge errors.
            # https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-replacefilew
            import ctypes
            from ctypes import wintypes

            replace = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
            replace.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID]
            replace.restype = wintypes.BOOL
            if not replace(str(path), temp_name, None, 0, None, None):
                raise ctypes.WinError(ctypes.get_last_error())
        else:
            os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name is not None:
            os.unlink(temp_name)
