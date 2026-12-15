from tools.install import main


def test_preview_lists_components_without_changing_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["--platform", "termux", "--profile", "lite"]) == 0
    assert "scripts" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_unsupported_execution_fails_closed(capsys):
    assert main(["--platform", "wsl", "--profile", "full", "--execute"]) != 0
    assert "not implemented" in capsys.readouterr().err


def test_termux_lite_execution_dispatches_only_supported_selection(monkeypatch):
    from tools import install

    calls = []
    monkeypatch.setattr(install, "execute_termux_lite", lambda: calls.append(True) or 0, raising=False)
    assert main(["--platform", "termux", "--profile", "lite", "--execute"]) == 0
    assert calls == [True]
