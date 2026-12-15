"""Safety boundary for the selected upstream project packager."""

import os
from pathlib import Path
import sys

SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", ".pytest_cache", ".mypy_cache", ".tox", "node_modules", "dist", "build", "target", "out", ".ssh", ".aws", ".gnupg"}
EXCLUDE_FILES = {".env", ".netrc", ".pypirc", "credentials.json", "id_rsa", "id_ed25519", "id_ecdsa"}
REMOVE_PATTERNS = {"*.pem", "*.key", "*.p12", "*.pfx", ".env.*", "*/.env.*"}
ALLOWED_LONG = {"--help", "--output", "--file-mode", "--zip-mode", "--dry-run", "--preview", "--list-files", "--list-excluded", "--json", "--exclude-dir", "--exclude-ext", "--exclude-file", "--remove-pattern", "--max-size", "--preferences", "--verbose", "--preset", "--size-tree", "--auto-size-tree"}
ALLOWED_SHORT = {"-h", "-o", "-O", "-f", "-z", "-d", "-l", "-E", "-j", "-x", "-e", "-X", "-R", "-m", "-p", "-v", "-P", "-T", "-A"}


def _check_tree(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("source must be a real directory, not a symlink")
    def onerror(error):
        raise error
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False, onerror=onerror):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        if Path(current) == root and any(name.casefold() == "folder_structure.txt" for name in files):
            raise ValueError("source contains reserved folder_structure.txt")
        for name in dirs + files:
            path = Path(current) / name
            if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
                raise ValueError(f"refusing project with link: {path}")


def _check_output(root, args):
    if any(arg in {"-d", "--dry-run", "--preview"} for arg in args):
        return
    output = None
    for index, arg in enumerate(args):
        if arg in {"-o", "-O", "--output"}:
            if index + 1 >= len(args):
                raise ValueError("--output requires a path")
            output = args[index + 1]
        elif arg.startswith("--output="):
            output = arg.partition("=")[2]
    if not output:
        raise ValueError("provide --output outside the source directory")
    path = Path(output)
    if output.endswith(("/", "\\")) or path.is_dir():
        path = path / root.name
    parent = path.parent.resolve()
    base = path.stem or path.name
    modes = []
    if "-f" in args or "--file-mode" in args:
        modes.append(".txt")
    if "-z" in args or "--zip-mode" in args or not modes:
        modes.append(".zip")
    for extension in modes:
        target = parent / (base + extension)
        if target == root or root in target.parents:
            raise ValueError("output must be outside the source directory")
        if target.exists() or target.is_symlink():
            raise ValueError(f"refusing to overwrite output: {target}")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in {"-h", "--help"}:
        print("Usage: zip-for-llms SOURCE [upstream options]; use -o OUTPUT outside SOURCE.")
        print("Use -z for ZIP, -f for text, --preview to inspect, -x to exclude a directory, -X to exclude a filename, and -R to remove a pattern.")
        print("Symlinks, overwrite, flattening, agent invocation and include/keep overrides are refused.")
        return 0
    try:
        if not args or args[0].startswith("-"):
            raise ValueError("provide SOURCE as the first argument")
        for arg in args[1:]:
            if (arg.startswith("--") and arg.partition("=")[0] not in ALLOWED_LONG) or (
                arg.startswith("-") and not arg.startswith("--") and arg not in ALLOWED_SHORT
            ):
                raise ValueError(f"unsupported option: {arg}")
        source = Path(args[0]).absolute()
        _check_tree(source)
        root = source.resolve()
        _check_output(root, args[1:])
        extra = []
        for name in sorted(SKIP_DIRS):
            extra.extend(["-x", name])
        for name in sorted(EXCLUDE_FILES):
            extra.extend(["-X", name])
        for pattern in sorted(REMOVE_PATTERNS):
            extra.extend(["-R", pattern])
        from zip_for_llms import main as upstream_main
        return upstream_main(args + extra)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
