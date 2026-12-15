import subprocess

import pytest

from tools import termux_clipboard as clip


def test_file_formatting_preserves_single_file_raw(tmp_path):
    a = tmp_path / "a.py"
    a.write_text("print(1)\n", encoding="utf-8")
    assert clip.format_files([a]) == "print(1)\n"
    assert "a.py" in clip.format_files([a], wrap=True)


def test_multiple_files_are_individually_wrapped(tmp_path):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text("A", encoding="utf-8")
    b.write_text("B", encoding="utf-8")
    formatted = clip.format_files([a, b])
    assert "a.txt" in formatted and "b.txt" in formatted
    assert formatted.count("```") == 4


def test_wrapping_does_not_strip_trailing_spaces(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("keep spaces  \n\n", encoding="utf-8")
    assert "keep spaces  \n\n```" in clip.format_files([path], wrap=True)


def test_failed_or_empty_clipboard_never_replaces_file(tmp_path, monkeypatch):
    path = tmp_path / "target"
    path.write_text("keep", encoding="utf-8")
    for value in ("", None):
        monkeypatch.setattr(clip, "read_clipboard", lambda: value)
        with pytest.raises(ValueError):
            clip.replace_file(path)
        assert path.read_text(encoding="utf-8") == "keep"


def test_output_captures_both_streams_and_returns_command_status(monkeypatch):
    saved = []
    monkeypatch.setattr(clip.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 7, stdout="out", stderr="err"))
    monkeypatch.setattr(clip, "write_clipboard", saved.append)
    assert clip.capture_command(["fake"]) == 7
    assert "out" in saved[0] and "err" in saved[0]


def test_capture_runs_real_command_and_returns_nonzero(monkeypatch):
    import sys

    saved = []
    monkeypatch.setattr(clip, "write_clipboard", saved.append)
    status = clip.capture_command([
        sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(7)"
    ])
    assert status == 7
    assert "out" in saved[0] and "err" in saved[0]


def test_literal_and_stdin_clipboard_commands(monkeypatch):
    from io import StringIO

    saved = []
    monkeypatch.setattr(clip, "write_clipboard", saved.append)
    assert clip.main(["c2c", "-t", "hello", "world"]) == 0
    monkeypatch.setattr(clip.sys, "stdin", StringIO("stdin text"))
    assert clip.main(["c2c", "-I"]) == 0
    assert saved == ["hello world", "stdin text"]


def test_failed_clipboard_read_returns_error_and_preserves_file(tmp_path, monkeypatch):
    path = tmp_path / "target"
    path.write_text("original", encoding="utf-8")
    def fail():
        raise RuntimeError("failed clipboard")
    monkeypatch.setattr(clip, "read_clipboard", fail)
    assert clip.main(["rwc", str(path)]) != 0
    assert path.read_text(encoding="utf-8") == "original"


def test_gcb_scb_tmuxcp_and_spaced_filenames(tmp_path, monkeypatch, capsys):
    from io import StringIO

    clipboard_state = {"text": ""}

    def fake_read():
        return clipboard_state["text"]

    def fake_write(value):
        clipboard_state["text"] = value

    monkeypatch.setattr(clip, "read_clipboard", fake_read)
    monkeypatch.setattr(clip, "write_clipboard", fake_write)

    assert clip.main(["scb", "hello", "termux"]) == 0
    assert clipboard_state["text"] == "hello termux"
    assert clip.main(["gcb"]) == 0
    assert capsys.readouterr().out == "hello termux"

    monkeypatch.setattr(clip.sys, "stdin", StringIO("from stdin\n"))
    assert clip.main(["scb"]) == 0
    assert clipboard_state["text"] == "from stdin\n"

    spaced = tmp_path / "my notes.txt"
    spaced.write_text("spaced content\n", encoding="utf-8")
    assert clip.main(["c2c", str(spaced)]) == 0
    assert clipboard_state["text"] == "spaced content\n"

    monkeypatch.setattr(
        clip.subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 0, stdout="pane history\n", stderr=""),
    )
    assert clip.main(["tmuxcp"]) == 0
    assert clipboard_state["text"] == "pane history\n"
