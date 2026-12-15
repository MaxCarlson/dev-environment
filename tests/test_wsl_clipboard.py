import subprocess

import pytest

from tools import wsl_clipboard


def test_wayland_read_preserves_clipboard_text(monkeypatch):
    def run(command, **kwargs):
        assert command == ["wl-paste", "--no-newline"]
        return subprocess.CompletedProcess(command, 0, stdout="hello\n", stderr="")
    monkeypatch.setattr(wsl_clipboard.subprocess, "run", run)
    assert wsl_clipboard.read_clipboard() == "hello\n"


def test_wayland_write_sends_exact_input(monkeypatch):
    saved = []
    def run(command, **kwargs):
        assert kwargs["stdout"] == subprocess.DEVNULL
        assert kwargs["stderr"] == subprocess.DEVNULL
        saved.append((command, kwargs["input"]))
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
    monkeypatch.setattr(wsl_clipboard.subprocess, "run", run)
    wsl_clipboard.write_clipboard("line\n")
    assert saved == [(["wl-copy"], "line\n")]


def test_wayland_failure_reports_prerequisite(monkeypatch):
    monkeypatch.setattr(wsl_clipboard.subprocess, "run", lambda command, **kwargs: subprocess.CompletedProcess(command, 1, stdout="", stderr="failed"))
    with pytest.raises(RuntimeError, match="Wayland"):
        wsl_clipboard.read_clipboard()


def test_shared_commands_use_wayland_backend_and_restore_it(monkeypatch, capsys):
    from tools import termux_clipboard

    old_read = termux_clipboard.read_clipboard
    monkeypatch.setattr(wsl_clipboard, "read_clipboard", lambda: "from WSLg")
    assert wsl_clipboard.main(["gcb"]) == 0
    assert capsys.readouterr().out == "from WSLg"
    assert termux_clipboard.read_clipboard is old_read
