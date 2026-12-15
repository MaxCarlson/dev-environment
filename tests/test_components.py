from pathlib import Path
import subprocess

from tools import components, install

ROOT = Path(__file__).resolve().parents[1]


def test_windows_full_executes_bounded_components_without_personal_setup(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    calls = []

    monkeypatch.setattr(components.sys, "platform", "win32")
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


def test_custom_shared_python_modules_supports_explicit_wheelhouse(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    wheelhouse.mkdir()
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")
    calls = []

    monkeypatch.setattr(components.sys, "platform", "win32")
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
    assert str(wheelhouse) in calls[0]
    assert all(name in calls[0] for name in components.SHARED_PACKAGE_NAMES)
    assert not any("packages" in arg for arg in calls[0])
    assert calls[1][-2:] == ["pip", "check"]
    assert any("--find-links" in cmd and str(wheelhouse) in cmd and "--execute" in cmd for cmd in calls)


def test_missing_wheelhouse_directory_fails_closed(tmp_path, monkeypatch):
    import pytest

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(components.sys, "platform", "win32")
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
    wheelhouse.mkdir()
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")
    venv_calls = []

    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    monkeypatch.setattr(components.sys, "platform", "linux")

    def fake_create(path, with_pip=True, system_site_packages=False):
        venv_calls.append((path, with_pip, system_site_packages))
        (path / "bin").mkdir(parents=True, exist_ok=True)
        (path / "bin" / "python").write_text("", encoding="utf-8")

    monkeypatch.setattr(components.venv, "create", fake_create)
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")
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


def test_wheelhouse_upgrades_existing_venv_and_rejects_empty_or_scripts(tmp_path, monkeypatch):
    import pytest

    home = tmp_path / "home"
    home.mkdir()
    empty_wh = tmp_path / "empty-wheels"
    empty_wh.mkdir()
    monkeypatch.setattr(components.sys, "platform", "win32")

    with pytest.raises(ValueError, match="contains no distributions"):
        components.execute_selection("windows", "custom", {"shared-python-modules"}, ROOT, home, wheelhouse=empty_wh)

    wheelhouse = tmp_path / "wheels"
    wheelhouse.mkdir()
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")
    with pytest.raises(ValueError, match="does not support --wheelhouse"):
        components.execute_selection("windows", "custom", {"scripts"}, ROOT, home, wheelhouse=wheelhouse)

    venv_py = home / ".local" / "share" / "dev-environment" / "venvs" / "shared-python-modules" / "Scripts" / "python.exe"
    venv_py.parent.mkdir(parents=True)
    venv_py.write_text("", encoding="utf-8")
    calls = []
    rc = components.execute_selection(
        "windows",
        "custom",
        {"shared-python-modules"},
        ROOT,
        home,
        wheelhouse=wheelhouse,
        run=lambda cmd, check=False: calls.append(list(cmd)) or subprocess.CompletedProcess(cmd, 0),
    )
    assert rc == 0
    assert "--upgrade" in calls[0]
    assert "--no-index" in calls[0]


def test_termux_reconciles_existing_venv_missing_system_site_packages(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    wheelhouse = tmp_path / "wheels"
    wheelhouse.mkdir()
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")
    (wheelhouse / "mxc_platform_utils-0.9.1-py3-none-any.whl").write_bytes(b"")

    venv_dir = home / ".local" / "share" / "dev-environment" / "venvs" / "shared-python-modules"
    (venv_dir / "bin").mkdir(parents=True)
    (venv_dir / "bin" / "python").write_text("", encoding="utf-8")
    (venv_dir / "pyvenv.cfg").write_text("include-system-site-packages = false\n", encoding="utf-8")

    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    monkeypatch.setattr(components.sys, "platform", "linux")
    recreated = []

    def fake_create(path, with_pip=True, system_site_packages=False):
        recreated.append((path, system_site_packages))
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
    assert recreated == [(venv_dir, True)]
