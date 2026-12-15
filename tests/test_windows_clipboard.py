import pytest

from tools import windows_clipboard


def test_windows_clipboard_dispatch_roundtrip(tmp_path, monkeypatch, capsys):
    clipboard = {"text": ""}
    monkeypatch.setattr(windows_clipboard, "read_clipboard", lambda: clipboard["text"])
    monkeypatch.setattr(windows_clipboard, "write_clipboard", lambda value: clipboard.__setitem__("text", value))

    sample = tmp_path / "note.txt"
    sample.write_text("hello windows\n", encoding="utf-8")

    assert windows_clipboard.main(["c2c", str(sample)]) == 0
    assert clipboard["text"] == "hello windows\n"

    assert windows_clipboard.main(["gcb"]) == 0
    assert capsys.readouterr().out == "hello windows\n"

    assert windows_clipboard.main(["scb", "updated"]) == 0
    assert windows_clipboard.main(["rwc", str(sample)]) == 0
    assert sample.read_text(encoding="utf-8") == "updated"


def test_windows_clipboard_fails_on_non_win32(monkeypatch):
    monkeypatch.setattr(windows_clipboard.sys, "platform", "linux")
    with pytest.raises(RuntimeError, match="win32"):
        windows_clipboard.read_clipboard()
    with pytest.raises(RuntimeError, match="win32"):
        windows_clipboard.write_clipboard("x")
