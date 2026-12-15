from pathlib import Path
import subprocess

from tools import components, install

ROOT = Path(__file__).resolve().parents[1]


def _mock_windows_host(monkeypatch):
    monkeypatch.delenv("PREFIX", raising=False)
    monkeypatch.setattr(components.sys, "platform", "win32")


def test_windows_full_executes_bounded_components_without_personal_setup(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    calls = []

    _mock_windows_host(monkeypatch)
    monkeypatch.setattr(components.venv, "create", lambda path, with_pip=True: (path / "Scripts").mkdir(parents=True, exist_ok=True) or (path / "Scripts" / "python.exe").write_text("", encoding="utf-8"))
    monkeypatch.setattr(components.windows_install, "install", lambda root, h: calls.append(("windows_install", h)) or 0)

    def fake_run(cmd, check=False):
        calls.append(("run", list(cmd)))
        return subprocess.CompletedProcess(cmd, 0)

    rc = components.execute_selection(
        "windows",
        "full",
        {"shared-python-modules", "dotfiles", "W11-powershell", "scripts", "llm-agent-toolkit"},
        ROOT,
        home,
        run=fake_run,
        python_exe="python.exe",
    )
    assert rc == 0
    win_calls = [c for c in calls if c[0] == "windows_install"]
    assert len(win_calls) == 1

    run_cmds = [c[1] for c in calls if c[0] == "run"]
    assert any("pip" in cmd and "install" in cmd and "--find-links" not in cmd for cmd in run_cmds)
    assert any("pip" in cmd and "check" in cmd for cmd in run_cmds)
    assert any(cmd[-2].endswith("setup.py") and cmd[-1] == "--repository-only" for cmd in run_cmds)
    assert any(cmd[-4:] == ["--profile", "core", "--no-path", "--execute"] for cmd in run_cmds)


def _write_mock_wheelhouse(path):
    path.mkdir(parents=True, exist_ok=True)
    for filename in (
        "mxc_platform_utils-0.9.1-py3-none-any.whl",
        "mxc_script_logging-0.1.2-py3-none-any.whl",
        "mxc_repo_bootstrap-0.1.0-py3-none-any.whl",
    ):
        (path / filename).write_bytes(b"")


def test_custom_shared_python_modules_supports_explicit_wheelhouse(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    _write_mock_wheelhouse(wheelhouse)
    calls = []

    _mock_windows_host(monkeypatch)
    monkeypatch.setattr(components.venv, "create", lambda path, with_pip=True: (path / "Scripts").mkdir(parents=True, exist_ok=True) or (path / "Scripts" / "python.exe").write_text("", encoding="utf-8"))

    def fake_run(cmd, check=False):
        calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    rc = components.execute_selection(
        "windows",
        "custom",
        {"shared-python-modules", "llm-agent-toolkit"},
        ROOT,
        home,
        wheelhouse=wheelhouse,
        run=fake_run,
    )
    assert rc == 0
    assert "--no-index" in calls[0]
    assert "--find-links" in calls[0]
    assert "--force-reinstall" in calls[0]
    assert "mxc-platform-utils==0.9.1" in calls[0]
    assert "mxc-script-logging==0.1.2" in calls[0]
    assert not any("packages" in arg for arg in calls[0])
    assert calls[1][-2:] == ["pip", "check"]
    assert "importlib.metadata" in calls[2][-1]
    assert any("--find-links" in cmd and str(wheelhouse) in cmd and "--execute" in cmd for cmd in calls)


def test_missing_wheelhouse_directory_fails_closed(tmp_path, monkeypatch):
    import pytest

    home = tmp_path / "home"
    home.mkdir()
    _mock_windows_host(monkeypatch)
    with pytest.raises(ValueError, match="wheelhouse directory does not exist"):
        components.execute_selection(
            "windows",
            "custom",
            {"shared-python-modules"},
            ROOT,
            home,
            wheelhouse=tmp_path / "missing-wheels",
        )


def test_install_cli_dispatches_windows_lite(monkeypatch):
    calls = []
    monkeypatch.setattr(install, "execute_windows_lite", lambda: calls.append(True) or 0)
    assert install.main(["--platform", "windows", "--profile", "lite", "--execute"]) == 0
    assert calls == [True]


def test_termux_shared_python_modules_enables_system_site_packages(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    _write_mock_wheelhouse(wheelhouse)
    venv_calls = []

    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    monkeypatch.setattr(components.sys, "platform", "linux")

    def fake_create(path, with_pip=True, system_site_packages=False):
        venv_calls.append((path, with_pip, system_site_packages))
        (path / "bin").mkdir(parents=True, exist_ok=True)
        (path / "bin" / "python").write_text("", encoding="utf-8")

    monkeypatch.setattr(components.venv, "create", fake_create)
    rc = components.execute_selection(
        "termux",
        "custom",
        {"shared-python-modules"},
        ROOT,
        home,
        wheelhouse=wheelhouse,
        run=lambda cmd, check=False: subprocess.CompletedProcess(cmd, 0),
    )
    assert rc == 0
    assert len(venv_calls) == 1
    assert venv_calls[0][1:] == (True, True)


def test_wheelhouse_preflight_blocks_incompatible_selection_before_mutation(tmp_path, monkeypatch):
    import pytest

    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    _write_mock_wheelhouse(wheelhouse)
    _mock_windows_host(monkeypatch)

    with pytest.raises(ValueError, match="does not support --wheelhouse"):
        components.execute_selection(
            "windows",
            "custom",
            {"shared-python-modules", "scripts"},
            ROOT,
            home,
            wheelhouse=wheelhouse,
        )
    assert not (home / ".local" / "share" / "dev-environment" / "venvs").exists()

    (wheelhouse / "mxc_script_logging-0.1.2-py3-none-any.whl").unlink()
    with pytest.raises(ValueError, match="missing required distributions"):
        components.execute_selection("windows", "custom", {"shared-python-modules"}, ROOT, home, wheelhouse=wheelhouse)


def test_termux_recoverable_and_ownership_aware_venv_reconciliation(tmp_path, monkeypatch):
    import pytest

    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    _write_mock_wheelhouse(wheelhouse)

    venv_dir = home / ".local" / "share" / "dev-environment" / "venvs" / "shared-python-modules"
    (venv_dir / "bin").mkdir(parents=True)
    (venv_dir / "bin" / "python").write_text("", encoding="utf-8")
    (venv_dir / "pyvenv.cfg").write_text("include-system-site-packages = false\n", encoding="utf-8")
    sentinel = venv_dir / "keep-marker.txt"
    sentinel.write_text("old", encoding="utf-8")

    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    monkeypatch.setattr(components.sys, "platform", "linux")

    with pytest.raises(ValueError, match="unmanaged venv"):
        components.execute_selection("termux", "custom", {"shared-python-modules"}, ROOT, home, wheelhouse=wheelhouse)
    assert sentinel.read_text(encoding="utf-8") == "old"

    (venv_dir / ".dev-environment-managed").write_text("dev-environment shared-python-modules\n", encoding="utf-8")

    def fake_create(path, with_pip=True, system_site_packages=False):
        (path / "bin").mkdir(parents=True, exist_ok=True)
        (path / "bin" / "python").write_text("", encoding="utf-8")
        (path / "pyvenv.cfg").write_text(
            f"include-system-site-packages = {'true' if system_site_packages else 'false'}\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(components.venv, "create", fake_create)
    rc_fail = components.execute_selection(
        "termux",
        "custom",
        {"shared-python-modules"},
        ROOT,
        home,
        wheelhouse=wheelhouse,
        run=lambda cmd, check=False: subprocess.CompletedProcess(cmd, 1),
    )
    assert rc_fail == 1
    assert sentinel.read_text(encoding="utf-8") == "old"

    rc_ok = components.execute_selection(
        "termux",
        "custom",
        {"shared-python-modules"},
        ROOT,
        home,
        wheelhouse=wheelhouse,
        run=lambda cmd, check=False: subprocess.CompletedProcess(cmd, 0),
    )
    assert rc_ok == 0
    assert not sentinel.exists()
    assert (venv_dir / ".dev-environment-managed").is_file()
    assert not list(venv_dir.parent.glob("*.bak-*"))


def test_wheelhouse_metadata_verification_code_executes_real_python(tmp_path, monkeypatch):
    import os
    import sys

    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    _write_mock_wheelhouse(wheelhouse)

    site_dir = tmp_path / "site"
    for dist, version in (
        ("mxc_platform_utils", "0.9.1"),
        ("mxc_script_logging", "0.1.2"),
        ("mxc_repo_bootstrap", "0.1.0"),
    ):
        dist_info = site_dir / f"{dist}-{version}.dist-info"
        dist_info.mkdir(parents=True)
        (dist_info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {dist.replace('_', '-')}\nVersion: {version}\n",
            encoding="utf-8",
        )

    venv_py = home / ".local" / "share" / "dev-environment" / "venvs" / "shared-python-modules" / "Scripts" / "python.exe"
    venv_py.parent.mkdir(parents=True)
    venv_py.write_text("", encoding="utf-8")

    _mock_windows_host(monkeypatch)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(site_dir)

    def run_real_verify(cmd, check=False):
        if len(cmd) == 3 and cmd[1] == "-c" and "importlib.metadata" in cmd[2]:
            return subprocess.run([sys.executable, "-c", cmd[2]], env=env, capture_output=True, text=True, check=False)
        return subprocess.CompletedProcess(cmd, 0)

    assert components.execute_selection(
        "windows", "custom", {"shared-python-modules"}, ROOT, home, wheelhouse=wheelhouse, run=run_real_verify
    ) == 0

    (site_dir / "mxc_platform_utils-0.9.1.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: mxc-platform-utils\nVersion: 0.9.0\n",
        encoding="utf-8",
    )
    assert components.execute_selection(
        "windows", "custom", {"shared-python-modules"}, ROOT, home, wheelhouse=wheelhouse, run=run_real_verify
    ) == 1
