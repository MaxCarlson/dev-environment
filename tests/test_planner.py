from tools.install import main


def test_preview_lists_components_without_changing_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["--platform", "termux", "--profile", "lite"]) == 0
    assert "scripts" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_execute_fails_closed_until_supported(capsys):
    assert main(["--platform", "termux", "--profile", "lite", "--execute"]) != 0
    assert "not implemented" in capsys.readouterr().err
