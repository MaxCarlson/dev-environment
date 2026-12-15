"""Small Termux clipboard compatibility commands."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def format_files(paths, wrap=False, raw=False):
    paths = [Path(path) for path in paths]
    pieces = []
    for path in paths:
        content = path.read_text(encoding="utf-8")
        if (wrap or len(paths) > 1) and not raw:
            separator = "" if content.endswith("\n") else "\n"
            content = f"{path.name}\n```\n{content}{separator}```\n"
        pieces.append(content)
    return "\n".join(pieces) if len(pieces) > 1 and not raw else "".join(pieces)


def read_clipboard():
    result = subprocess.run(["termux-clipboard-get"], capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise RuntimeError("clipboard read failed; check Termux:API")
    return result.stdout


def write_clipboard(value):
    result = subprocess.run(["termux-clipboard-set"], input=value, capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise RuntimeError("clipboard write failed; check Termux:API")


def replace_file(path):
    content = read_clipboard()
    if not content:
        raise ValueError("clipboard is empty or unavailable; file unchanged")
    path = Path(path)
    if path.is_symlink():
        raise ValueError("refusing to replace a symlink")
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as stream:
            temp_name = stream.name
            stream.write(content)
        if path.exists():
            os.chmod(temp_name, path.stat().st_mode)
        os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name is not None:
            os.unlink(temp_name)


def capture_command(command):
    result = subprocess.run(command, capture_output=True, text=True)
    output = result.stdout + result.stderr
    write_clipboard(output)
    sys.stdout.write(output)
    return result.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    copy = sub.add_parser("c2c", help="copy files or literal text")
    copy.add_argument("-t", "--text", action="store_true")
    copy.add_argument("-I", "--stdin", action="store_true")
    modes = copy.add_mutually_exclusive_group()
    modes.add_argument("-w", "--wrap", action="store_true")
    modes.add_argument("-r", "--raw-copy", action="store_true")
    copy.add_argument("inputs", nargs="*")
    replace = sub.add_parser("rwc", help="write clipboard to a file")
    replace.add_argument("path")
    sub.add_parser("gcb", help="print clipboard")
    setter = sub.add_parser("scb", help="set clipboard from text or stdin")
    setter.add_argument("text", nargs="*")
    capture = sub.add_parser("otc", help="capture command stdout and stderr")
    capture.add_argument("args", nargs=argparse.REMAINDER)
    sub.add_parser("tmuxcp", help="copy current pane and scrollback")
    args = parser.parse_args(argv)
    try:
        if args.command == "c2c":
            if args.stdin:
                if args.inputs or args.text:
                    raise ValueError("--stdin cannot be combined with inputs or --text")
                value = sys.stdin.read()
            elif args.text:
                value = " ".join(args.inputs)
            elif args.inputs:
                value = format_files(args.inputs, args.wrap, args.raw_copy)
            else:
                raise ValueError("provide files, --text, or --stdin")
            write_clipboard(value)
        elif args.command == "rwc":
            replace_file(args.path)
        elif args.command == "gcb":
            sys.stdout.write(read_clipboard())
        elif args.command == "scb":
            write_clipboard(" ".join(args.text) if args.text else sys.stdin.read())
        elif args.command == "otc":
            command = args.args
            if command and command[0] == "--":
                command = command[1:]
            if not command:
                raise ValueError("provide a command after otc")
            return capture_command(command)
        elif args.command == "tmuxcp":
            result = subprocess.run(["tmux", "capture-pane", "-p", "-S", "-"], capture_output=True, text=True, check=True)
            write_clipboard(result.stdout)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
