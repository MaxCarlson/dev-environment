from pathlib import Path
import tomllib


def test_preview_manifest_never_initializes_sources_or_executes_install():
    manifest = tomllib.loads((Path(__file__).parents[1] / "manifests/preview.toml").read_text(encoding="utf-8"))
    assert manifest["project"]["submodules"] == "none"
    target = manifest["targets"]["wsl"]
    assert not target.get("install")
    assert target["test"]
    assert all("-x" not in command and "--execute" not in command for command in target["test"])


def test_wsl_lite_manifest_stages_only_required_scripts_source():
    manifest = tomllib.loads((Path(__file__).parents[1] / "manifests/wsl-lite.toml").read_text(encoding="utf-8"))
    assert manifest["project"]["submodules"] == "none"
    assert manifest["project"]["required_submodules"] == ["upstream/scripts"]
    assert manifest["project"]["git_metadata"] is False
    assert manifest["targets"]["wsl"]["install"] == [["bash", "install-wsl.sh", "-p", "lite", "-x"]]
    assert manifest["targets"]["wsl"]["test"]


def test_termux_and_full_manifests_declare_required_submodules_and_safe_paths():
    root = Path(__file__).parents[1]

    termux_preview = tomllib.loads((root / "manifests/termux-preview.toml").read_text(encoding="utf-8"))
    assert termux_preview["project"]["required_submodules"] == ["upstream/scripts", "upstream/W11-powershell"]
    assert termux_preview["targets"]["termux"]["install"] == [
        ["python3", "-m", "venv", ".venv"],
        [".venv/bin/python", "-m", "pip", "install", "-q", "pytest"],
    ]
    assert termux_preview["targets"]["termux"]["test"] == [
        ["bash", "install-termux.sh", "-p", "lite"],
        [".venv/bin/python", "-m", "pytest", "-q", "tests"],
    ]

    termux_lite = tomllib.loads((root / "manifests/termux-lite.toml").read_text(encoding="utf-8"))
    assert termux_lite["targets"]["termux"]["install"] == [["bash", "install-termux.sh", "-p", "lite", "-x"]]
    termux_tests = "\n".join(" ".join(cmd) for cmd in termux_lite["targets"]["termux"]["test"])
    assert "/tmp" not in termux_tests
    assert "command -v" not in termux_tests
    assert "whence -w" in termux_tests
    for tool_name in ("c2c", "rwc", "gcb", "scb", "otc", "tmuxcp", "zip-for-llms", "tmux", "fzf", "zoxide", "fd", "rg", "eza", "bat", "tree"):
        assert tool_name in termux_tests
    assert "show-options -g history-limit" in termux_tests
    assert "otc " in termux_tests and "gcb" in termux_tests
    assert "mktemp -d" in termux_tests and "$work/src" in termux_tests and "zip-for-llms" in termux_tests

    wsl_lite = tomllib.loads((root / "manifests/wsl-lite.toml").read_text(encoding="utf-8"))
    wsl_lite_tests = "\n".join(" ".join(cmd) for cmd in wsl_lite["targets"]["wsl"]["test"])
    assert "command -v" not in wsl_lite_tests and "whence -w" in wsl_lite_tests

    wsl_full = tomllib.loads((root / "manifests/wsl-full.toml").read_text(encoding="utf-8"))
    assert "upstream/llm-agent-toolkit" in wsl_full["project"]["required_submodules"]
    assert wsl_full["targets"]["wsl"]["install"] == [["bash", "install-wsl.sh", "-p", "full", "-x"]]

    win_lite = tomllib.loads((root / "manifests/windows-lite.toml").read_text(encoding="utf-8"))
    win_lite_tests = win_lite["targets"]["windows"]["test"]
    assert any(cmd[0] == "pwsh" and cmd[1] == "-Command" and "CommandType -ne 'Application'" in cmd[2] for cmd in win_lite_tests)
    assert any("SessionTools" in " ".join(cmd) and "ArgumentHelper" in " ".join(cmd) for cmd in win_lite_tests)

    win_full = tomllib.loads((root / "manifests/windows-full.toml").read_text(encoding="utf-8"))
    assert "upstream/W11-powershell" in win_full["project"]["required_submodules"]
    assert win_full["targets"]["windows"]["install"] == [["pwsh", "-NoProfile", "-File", "Install-Windows.ps1", "-Profile", "Full", "-Execute"]]
    win_full_tests = win_full["targets"]["windows"]["test"]
    assert any(cmd[0] == "pwsh" and cmd[1] == "-Command" and "CommandType -ne 'Application'" in cmd[2] for cmd in win_full_tests)


def test_windows_profile_removes_gcb_scb_aliases_only_when_launchers_resolve():
    ps_profile = (Path(__file__).parents[1] / "config/windows-lite/profile.ps1").read_text(encoding="utf-8")
    assert "Remove-Item -Path Alias:gcb, Alias:scb" not in ps_profile  # no unconditional removal
    assert "Get-Command -Name $__clip.Key -CommandType Application, ExternalScript" in ps_profile
    assert "Get-Clipboard" in ps_profile and "Set-Clipboard" in ps_profile  # only built-in targets
    assert "Join-Path $HOME '.local\\bin'" in ps_profile
    assert "Join-Path $HOME '.local\\share\\dev-environment\\windows-lite\\modules'" in ps_profile


def test_windows_manifests_assert_persistent_discovery_reinstall_and_rollback():
    root = Path(__file__).parents[1]
    for name in ("windows-lite", "windows-full"):
        manifest = tomllib.loads((root / f"manifests/{name}.toml").read_text(encoding="utf-8"))
        tests = [" ".join(cmd) for cmd in manifest["targets"]["windows"]["test"]]
        text = "\n".join(tests)
        for check in ("Persisted", "NoProfile", "Functional", "Rollback"):
            assert f"windows_acceptance.ps1 -Check {check}" in text
        assert "Install-Windows.ps1" in text  # repeated installation inside the test sequence
        assert tests[-1].endswith("-Check Rollback")
        assert manifest["project"]["submodules"] == "none"
    assert (root / "tools/windows_acceptance.ps1").is_file()


def test_termux_zshrc_preserves_git_plugin_and_unaliases_gcb():
    zshrc = (Path(__file__).parents[1] / "config/termux-lite/zshrc").read_text(encoding="utf-8")
    lines = [line.strip() for line in zshrc.splitlines()]
    assert "plugins=(git)" in lines
    source_idx = lines.index('source "$ZSH/oh-my-zsh.sh"')
    unalias_idx = next(i for i, line in enumerate(lines) if line.startswith("unalias gcb"))
    assert unalias_idx > source_idx
