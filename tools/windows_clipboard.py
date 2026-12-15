"""Native Windows Win32 clipboard backend for the shared clipboard commands."""

import ctypes
from ctypes import wintypes
import sys

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


def _win32_apis():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    return user32, kernel32


def read_clipboard():
    """Return the current Windows clipboard text as UTF-8 str."""
    if sys.platform != "win32":
        raise RuntimeError("Windows clipboard backend requires win32")
    user32, kernel32 = _win32_apis()
    if not user32.OpenClipboard(None):
        raise RuntimeError("failed to open Windows clipboard")
    try:
        if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return ""
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            raise RuntimeError("failed to lock Windows clipboard data")
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def write_clipboard(value):
    """Write UTF-8 str to the Windows clipboard."""
    if sys.platform != "win32":
        raise RuntimeError("Windows clipboard backend requires win32")
    user32, kernel32 = _win32_apis()
    encoded = (value + "\0").encode("utf-16-le")
    hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
    if not hmem:
        raise RuntimeError("failed to allocate clipboard memory")
    ptr = kernel32.GlobalLock(hmem)
    if not ptr:
        kernel32.GlobalFree(hmem)
        raise RuntimeError("failed to lock clipboard memory")
    ctypes.memmove(ptr, encoded, len(encoded))
    kernel32.GlobalUnlock(hmem)

    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(hmem)
        raise RuntimeError("failed to open Windows clipboard")
    try:
        if not user32.EmptyClipboard():
            kernel32.GlobalFree(hmem)
            raise RuntimeError("failed to empty Windows clipboard")
        if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
            kernel32.GlobalFree(hmem)
            raise RuntimeError("failed to set Windows clipboard data")
        hmem = None
    finally:
        user32.CloseClipboard()


def main(argv=None):
    """Dispatch clipboard subcommand using the Windows Win32 backend."""
    try:
        from . import termux_clipboard as commands
    except ImportError:
        import termux_clipboard as commands
    old_read, old_write = commands.read_clipboard, commands.write_clipboard
    commands.read_clipboard, commands.write_clipboard = read_clipboard, write_clipboard
    try:
        return commands.main(argv)
    finally:
        commands.read_clipboard, commands.write_clipboard = old_read, old_write


if __name__ == "__main__":
    sys.exit(main())
