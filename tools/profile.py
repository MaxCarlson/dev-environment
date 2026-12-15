"""Safe profile integration helpers."""

import os
from pathlib import Path
import sys
import tempfile


class ProfileError(ValueError):
    """A profile cannot be safely updated."""


def update_profile(path, line):
    path = Path(path)
    if "\n" in line or "\r" in line:
        raise ProfileError("profile loader must be a single line")
    if path.is_symlink():
        raise ProfileError("refusing to modify a symlinked profile")
    existing = b""
    old_mode = None
    if path.exists():
        stat = path.stat()
        if not path.is_file() or stat.st_nlink != 1:
            raise ProfileError("profile must be a regular file with one link")
        existing = path.read_bytes()
        old_mode = stat.st_mode
    try:
        existing.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ProfileError("profile is not UTF-8; refusing to modify it") from error
    newline = b"\r\n" if b"\r\n" in existing else b"\n"
    begin = b"# dev-environment begin"
    end = b"# dev-environment end"
    block = newline.join((begin, line.encode("utf-8"), end)) + newline
    if begin in existing or end in existing:
        if existing.count(begin) == 1 and existing.count(end) == 1 and block in existing:
            return
        raise ProfileError("existing managed profile block differs or is malformed")
    separator = b"" if not existing or existing.endswith(b"\n") else newline
    content = existing + separator + block
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp_name = stream.name
            stream.write(content)
        if old_mode is not None:
            os.chmod(temp_name, old_mode)
        if sys.platform == "win32" and old_mode is not None:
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
