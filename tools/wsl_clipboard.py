"""WSLg Wayland clipboard backend for the shared clipboard commands."""

import subprocess
import sys


def read_clipboard():
    try:
        result = subprocess.run(["wl-paste", "--no-newline"], capture_output=True, text=True, encoding="utf-8", timeout=15)
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("Wayland clipboard unavailable; check WSLg and wl-clipboard") from error
    if result.returncode:
        raise RuntimeError("Wayland clipboard unavailable; check WSLg and wl-clipboard")
    return result.stdout


def write_clipboard(value):
    try:
        # wl-copy serves selections in a background process; inherited pipes can
        # stay open after its parent exits. Do not capture either output stream.
        result = subprocess.run(["wl-copy"], input=value, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", timeout=15)
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("Wayland clipboard unavailable; check WSLg and wl-clipboard") from error
    if result.returncode:
        raise RuntimeError("Wayland clipboard unavailable; check WSLg and wl-clipboard")


def main(argv=None):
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
