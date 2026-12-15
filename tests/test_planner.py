from tools.install import main


def test_default_profile_is_lite(capsys):
    assert main(["--platform", "wsl"]) == 0
    assert "Preview: wsl / lite" in capsys.readouterr().out


def test_preview_lists_components_without_changing_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["--platform", "termux", "--profile", "lite"]) == 0
    assert "scripts" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_unsupported_execution_fails_closed(monkeypatch, capsys):
    monkeypatch.delenv("PREFIX", raising=False)
    assert main(["--platform", "termux", "--profile", "full", "--execute"]) != 0
    assert "native Termux is required" in capsys.readouterr().err


def test_full_preview_explains_unavailable_components(capsys):
    assert main(["--platform", "termux", "--profile", "full"]) == 0
    output = capsys.readouterr().out
    assert "W11-powershell" in output
    assert "not supported or not qualified" in output


def test_invalid_selection_is_rejected_before_execution(monkeypatch, capsys):
    from tools import install

    def fail():
        raise AssertionError("must not execute")
    monkeypatch.setattr(install, "execute_termux_lite", fail)
    result = main(["--platform", "termux", "--profile", "custom", "--include", "scripts", "--exclude", "shared-python-modules", "--execute"])
    assert result == 2
    assert "shared-python-modules" in capsys.readouterr().err


def test_termux_lite_execution_dispatches_only_supported_selection(monkeypatch):
    from tools import install

    calls = []
    monkeypatch.setattr(install, "execute_termux_lite", lambda: calls.append(True) or 0, raising=False)
    assert main(["--platform", "termux", "--profile", "lite", "--execute"]) == 0
    assert calls == [True]


def test_wsl_lite_execution_dispatches_only_supported_selection(monkeypatch):
    from tools import install

    calls = []
    monkeypatch.setattr(install, "execute_wsl_lite", lambda: calls.append(True) or 0, raising=False)
    assert main(["--platform", "wsl", "--profile", "lite", "--execute"]) == 0
    assert calls == [True]


def test_execute_initializes_only_required_submodule(tmp_path, monkeypatch):
    import subprocess
    import zipfile
    from tools import install, release

    commands = []
    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    monkeypatch.setattr(release, "ROOT", tmp_path)
    def build(destination):
        destination.mkdir()
        archive = destination / "termux-lite.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("termux-lite/install.sh", "exit 0\n")
        return archive
    def run(command, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(release, "build", build)
    monkeypatch.setattr(install.subprocess, "run", run)
    assert install.execute_termux_lite() == 0
    assert commands[0][-3:] == ["--init", "--", "upstream/scripts"]
    assert "--recursive" not in commands[0]
    assert commands[1][0] == "bash"
