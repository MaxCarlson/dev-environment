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
    assert not termux_preview["targets"]["termux"]["install"]

    termux_lite = tomllib.loads((root / "manifests/termux-lite.toml").read_text(encoding="utf-8"))
    assert termux_lite["targets"]["termux"]["install"] == [["bash", "install-termux.sh", "-p", "lite", "-x"]]
    termux_tests = "\n".join(" ".join(cmd) for cmd in termux_lite["targets"]["termux"]["test"])
    assert "/tmp" not in termux_tests
    assert "show-options -g history-limit" in termux_tests
    assert "otc " in termux_tests and "gcb" in termux_tests
    assert "mktemp -d" in termux_tests and "$work/src" in termux_tests and "zip-for-llms" in termux_tests

    wsl_full = tomllib.loads((root / "manifests/wsl-full.toml").read_text(encoding="utf-8"))
    assert "upstream/llm-agent-toolkit" in wsl_full["project"]["required_submodules"]
    assert wsl_full["targets"]["wsl"]["install"] == [["bash", "install-wsl.sh", "-p", "full", "-x"]]

    win_full = tomllib.loads((root / "manifests/windows-full.toml").read_text(encoding="utf-8"))
    assert "upstream/W11-powershell" in win_full["project"]["required_submodules"]
    assert win_full["targets"]["windows"]["install"] == [["pwsh", "-NoProfile", "-File", "Install-Windows.ps1", "-Profile", "Full", "-Execute"]]
