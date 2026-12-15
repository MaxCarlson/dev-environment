"""Read-only installation planning entry point."""

import argparse
import sys

try:
    from .selection import COMPATIBLE, SelectionError, select
except ImportError:
    from selection import COMPATIBLE, SelectionError, select


def _components(value):
    return {item.strip() for item in value.split(",") if item.strip()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=("termux", "wsl", "windows"))
    parser.add_argument("-p", "--profile", default="lite", type=str.lower, choices=("lite", "full", "custom"))
    parser.add_argument("-i", "--include", type=_components, default=set())
    parser.add_argument("-e", "--exclude", type=_components, default=set())
    parser.add_argument("-x", "--execute", action="store_true")
    parser.add_argument("-l", "--list", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.list:
        for name, platforms in sorted(COMPATIBLE.items()):
            print(f"{name}: {', '.join(sorted(platforms))}")
        return 0
    try:
        selected = select(args.platform, args.profile, include=args.include, exclude=args.exclude)
    except SelectionError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.execute:
        print("error: installation execution is not implemented", file=sys.stderr)
        return 1
    print(f"Preview: {args.platform} / {args.profile}")
    for name in sorted(selected):
        print(f"  {name}")
    print("No changes made. Installation execution is not yet available.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
