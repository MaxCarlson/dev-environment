"""Preview installation selections and execute supported Lite candidates."""

import argparse
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

try:
    from .selection import COMPATIBLE, SelectionError, select
except ImportError:
    from selection import COMPATIBLE, SelectionError, select


def _components(value):
    return {item.strip() for item in value.split(",") if item.strip()}


def execute_termux_lite():
    if os.environ.get("PREFIX") != "/data/data/com.termux/files/usr":
        print("error: native Termux is required", file=sys.stderr)
        return 1
    try:
        try:
            from .release import ROOT, build
        except ImportError:
            from release import ROOT, build
        if not (ROOT / "upstream/scripts/pyscripts/zip_for_llms.py").is_file():
            result = subprocess.run(
                ["git", "-C", str(ROOT), "submodule", "update", "--init", "--", "upstream/scripts"],
                check=False,
            )
            if result.returncode:
                return result.returncode
        with tempfile.TemporaryDirectory(prefix="dev-environment-") as directory:
            archive = build(Path(directory) / "dist")
            with zipfile.ZipFile(archive) as bundle:
                bundle.extractall(Path(directory) / "extract")
            script = Path(directory) / "extract" / "termux-lite" / "install.sh"
            return subprocess.run(["bash", str(script)], check=False).returncode
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def execute_wsl_lite():
    if (sys.platform != "linux" or not os.environ.get("WSL_DISTRO_NAME")
            or "wsl2" not in platform.release().lower()):
        print("error: WSL2 Ubuntu is required", file=sys.stderr)
        return 1
    try:
        os_release = Path("/etc/os-release").read_text(encoding="utf-8")
        if not any(line.strip() in {"ID=ubuntu", 'ID="ubuntu"'} for line in os_release.splitlines()):
            raise ValueError("WSL Lite currently requires Ubuntu")
        root = Path(__file__).resolve().parents[1]
        home = Path.home().resolve()
        if any(path == Path("/mnt") or Path("/mnt") in path.parents for path in (root, home)):
            raise ValueError("repository and home must be on the native WSL filesystem, not /mnt")
        if os.geteuid() == 0:
            raise ValueError("run as the normal WSL user; sudo is used only for packages")
        if not (root / "upstream/scripts/pyscripts/zip_for_llms.py").is_file():
            result = subprocess.run(["git", "-C", str(root), "submodule", "update", "--init", "--", "upstream/scripts"], check=False)
            if result.returncode:
                return result.returncode
        try:
            from .wsl_install import install
        except ImportError:
            from wsl_install import install
        return install(root, home)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def execute_windows_lite():
    if sys.platform != "win32":
        print("error: Windows is required", file=sys.stderr)
        return 1
    try:
        root = Path(__file__).resolve().parents[1]
        for sub in ("upstream/scripts", "upstream/W11-powershell"):
            marker = (
                root / "upstream/scripts/pyscripts/zip_for_llms.py"
                if sub == "upstream/scripts"
                else root / "upstream/W11-powershell/Modules/SessionTools.psm1"
            )
            if not marker.is_file():
                result = subprocess.run(
                    ["git", "-C", str(root), "submodule", "update", "--init", "--", sub],
                    check=False,
                )
                if result.returncode:
                    return result.returncode
        try:
            from .windows_install import install
        except ImportError:
            from windows_install import install
        return install(root, Path.home())
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def _print_windows_user_path_plan():
    """Read-only preview of the persistent launcher PATH change (never writes)."""
    try:
        try:
            from .windows_install import plan
        except ImportError:
            from windows_install import plan
        result = plan(Path(__file__).resolve().parents[1], Path.home())["user_path"]
        print(f"Launcher User PATH: {result['action']} ({result['reason']}) {result['entry']}")
    except (OSError, ValueError, ImportError) as error:
        print(f"Launcher User PATH: not evaluated ({error})")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=("termux", "wsl", "windows"))
    parser.add_argument("-p", "--profile", default="lite", type=str.lower, choices=("lite", "full", "custom"))
    parser.add_argument("-i", "--include", type=_components, default=set())
    parser.add_argument("-e", "--exclude", type=_components, default=set())
    parser.add_argument("-x", "--execute", action="store_true")
    parser.add_argument("-l", "--list", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--wheelhouse", type=Path, default=None, help="Optional local wheel directory (default: PyPI)")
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
        if args.platform == "termux" and args.profile == "lite" and not args.include and not args.exclude:
            return execute_termux_lite()
        if args.platform == "wsl" and args.profile == "lite" and not args.include and not args.exclude:
            return execute_wsl_lite()
        if args.platform == "windows" and args.profile == "lite" and not args.include and not args.exclude:
            return execute_windows_lite()
        try:
            try:
                from .components import execute_selection
            except ImportError:
                from components import execute_selection
            root = Path(__file__).resolve().parents[1]
            return execute_selection(
                args.platform,
                args.profile,
                selected,
                root,
                Path.home(),
                wheelhouse=args.wheelhouse,
                termux_lite_runner=execute_termux_lite,
            )
        except (OSError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
    print(f"Preview: {args.platform} / {args.profile}")
    for name in sorted(selected):
        print(f"  {name}")
    if args.profile == "full":
        unavailable = sorted(name for name, platforms in COMPATIBLE.items() if args.platform not in platforms)
        if unavailable:
            print(f"Omitted (not supported or not qualified for {args.platform}): {', '.join(unavailable)}")
    if args.platform == "windows":
        _print_windows_user_path_plan()
    print("No changes made. Use --execute for supported profiles.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
