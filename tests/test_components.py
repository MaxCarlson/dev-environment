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
