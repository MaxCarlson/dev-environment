"""Bounded component execution for Full and Custom installation profiles."""

import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import venv

try:
    from . import windows_install, wsl_install
except ImportError:
    import windows_install
    import wsl_install

COMPONENT_ORDER = (
    "shared-python-modules",
    "dotfiles",
    "W11-powershell",
    "scripts",
    "llm-agent-toolkit",
)
SHARED_PACKAGES = (
    "packages/cross-platform",
    "packages/script-logging",
    "packages/repo-bootstrap",
)
SHARED_PACKAGE_NAMES = (
    "mxc-platform-utils",
    "mxc-script-logging",
    "mxc-repo-bootstrap",
)
SUBMODULE_MARKERS = {
    "upstream/scripts": "pyscripts/zip_for_llms.py",
    "upstream/W11-powershell": "Modules/SessionTools.psm1",
    "upstream/shared-python-modules": "packages/cross-platform/pyproject.toml",
    "upstream/llm-agent-toolkit": "setup.py",
}


def ensure_submodule(root, submodule_path, run=None):
    """Initialize a single pinned submodule if its marker file is absent."""
    marker = root / submodule_path / SUBMODULE_MARKERS[submodule_path]
    if marker.is_file():
        return 0
    runner = run or subprocess.run
    result = runner(
        ["git", "-C", str(root), "submodule", "update", "--init", "--", submodule_path],
        check=False,
    )
    return result.returncode


def _venv_python(venv_dir):
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _is_termux():
    return os.environ.get("PREFIX") == "/data/data/com.termux/files/usr"


def _venv_has_system_site_packages(venv_dir):
    cfg = venv_dir / "pyvenv.cfg"
    if not cfg.is_file():
        return False
    return any(
        line.strip().lower() == "include-system-site-packages = true"
        for line in cfg.read_text(encoding="utf-8", errors="replace").splitlines()
    )


def install_shared_python_modules(root, home, *, wheelhouse=None, run=None):
    """Install shared Python packages into an isolated venv and run pip check."""
    if wheelhouse is not None:
        wheelhouse_path = Path(wheelhouse)
        if not wheelhouse_path.is_dir():
            raise ValueError(f"wheelhouse directory does not exist: {wheelhouse_path}")
        if not any(wheelhouse_path.glob("*.whl")) and not any(wheelhouse_path.glob("*.tar.gz")):
            raise ValueError(f"wheelhouse directory contains no distributions: {wheelhouse_path}")
    else:
        rc = ensure_submodule(root, "upstream/shared-python-modules", run=run)
        if rc:
            return rc
    venv_dir = Path(home) / ".local" / "share" / "dev-environment" / "venvs" / "shared-python-modules"
    vpy = _venv_python(venv_dir)
    is_termux = _is_termux()
    if vpy.is_file() and is_termux and not _venv_has_system_site_packages(venv_dir):
        shutil.rmtree(venv_dir)
    if not vpy.is_file():
        venv_dir.parent.mkdir(parents=True, exist_ok=True)
        if is_termux:
            venv.create(venv_dir, with_pip=True, system_site_packages=True)
        else:
            venv.create(venv_dir, with_pip=True)
    runner = run or subprocess.run
    if wheelhouse is not None:
        # Exclusive wheelhouse mode: install/upgrade qualified wheel distributions by name
        # with --no-index so pip cannot fall back to PyPI or keep older PyPI versions.
        install_cmd = [
            str(vpy),
            "-m",
            "pip",
            "install",
            "--no-index",
            "--find-links",
            str(wheelhouse),
            "--upgrade",
            *SHARED_PACKAGE_NAMES,
        ]
    else:
        repo = Path(root) / "upstream" / "shared-python-modules"
        install_cmd = [str(vpy), "-m", "pip", "install", *(str(repo / pkg) for pkg in SHARED_PACKAGES)]
    result = runner(install_cmd, check=False)
    if result.returncode:
        return result.returncode
    return runner([str(vpy), "-m", "pip", "check"], check=False).returncode


def install_scripts(root, *, wheelhouse=None, run=None, python_exe=None):
    """Run scripts setup in repository-only mode so user config and agents stay untouched."""
    if wheelhouse is not None:
        raise ValueError("scripts upstream setup.py does not support --wheelhouse")
    rc = ensure_submodule(root, "upstream/scripts", run=run)
    if rc:
        return rc
    runner = run or subprocess.run
    interpreter = python_exe or sys.executable
    return runner(
        [interpreter, str(Path(root) / "upstream" / "scripts" / "setup.py"), "--repository-only"],
        check=False,
    ).returncode


def install_toolkit(root, *, wheelhouse=None, run=None, python_exe=None):
    """Install the bounded core profile of llm-agent-toolkit without mutating user PATH."""
    rc = ensure_submodule(root, "upstream/llm-agent-toolkit", run=run)
    if rc:
        return rc
    runner = run or subprocess.run
    interpreter = python_exe or sys.executable
    cmd = [
        interpreter,
        str(Path(root) / "upstream" / "llm-agent-toolkit" / "setup.py"),
        "--profile",
        "core",
        "--no-path",
        "--execute",
    ]
    if wheelhouse is not None:
        cmd.extend(["--find-links", str(wheelhouse)])
    return runner(cmd, check=False).returncode


def _check_platform_environment(platform_name, root, home):
    if platform_name == "windows":
        if sys.platform != "win32":
            raise ValueError("Windows is required")
    elif platform_name == "wsl":
        if (
            sys.platform != "linux"
            or not os.environ.get("WSL_DISTRO_NAME")
            or "wsl2" not in platform.release().lower()
        ):
            raise ValueError("WSL2 Ubuntu is required")
        os_release = Path("/etc/os-release").read_text(encoding="utf-8")
        if not any(line.strip() in {"ID=ubuntu", 'ID="ubuntu"'} for line in os_release.splitlines()):
            raise ValueError("WSL currently requires Ubuntu")
        if any(path == Path("/mnt") or Path("/mnt") in path.parents for path in (root.resolve(), home.resolve())):
            raise ValueError("repository and home must be on the native WSL filesystem, not /mnt")
        if os.geteuid() == 0:
            raise ValueError("run as the normal WSL user; sudo is used only for packages")
    elif platform_name == "termux":
        if os.environ.get("PREFIX") != "/data/data/com.termux/files/usr":
            raise ValueError("native Termux is required")
    else:
        raise ValueError(f"unsupported platform: {platform_name}")


def execute_selection(
    platform_name,
    profile,
    selected,
    root,
    home,
    *,
    wheelhouse=None,
    run=None,
    python_exe=None,
    termux_lite_runner=None,
):
    """Execute selected compatible components in dependency order."""
    root, home = Path(root), Path(home)
    _check_platform_environment(platform_name, root, home)
    shell_adapter_done = False

    for component in COMPONENT_ORDER:
        if component not in selected:
            continue
        if component == "shared-python-modules":
            rc = install_shared_python_modules(root, home, wheelhouse=wheelhouse, run=run)
            if rc:
                return rc
        elif component in {"dotfiles", "W11-powershell"}:
            if shell_adapter_done:
                continue
            if platform_name == "windows":
                for sub in ("upstream/scripts", "upstream/W11-powershell"):
                    rc = ensure_submodule(root, sub, run=run)
                    if rc:
                        return rc
                rc = windows_install.install(root, home)
            elif platform_name == "wsl":
                rc = ensure_submodule(root, "upstream/scripts", run=run)
                if rc:
                    return rc
                rc = wsl_install.install(root, home, run=run)
            else:
                if termux_lite_runner is None:
                    raise ValueError("Termux Lite runner is required")
                rc = termux_lite_runner()
            if rc:
                return rc
            shell_adapter_done = True
        elif component == "scripts":
            if profile == "lite" and platform_name in {"termux", "wsl"}:
                continue
            rc = install_scripts(root, wheelhouse=wheelhouse, run=run, python_exe=python_exe)
            if rc:
                return rc
        elif component == "llm-agent-toolkit":
            if platform_name == "termux":
                raise ValueError("llm-agent-toolkit is not supported on termux")
            rc = install_toolkit(root, wheelhouse=wheelhouse, run=run, python_exe=python_exe)
            if rc:
                return rc
    return 0
