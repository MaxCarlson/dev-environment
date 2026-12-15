from pathlib import Path
import subprocess

import pytest

from tools import wsl_install

ROOT = Path(__file__).resolve().parents[1]


def test_clean_install_and_reinstall_preserve_profile(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    profile = home / ".zshrc"
    original = b"# existing setting\nexport EXAMPLE=1\n"
    profile.write_bytes(original)
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)
    assert wsl_install.install(ROOT, home, run=run) == 0
    first = profile.read_bytes()
    assert first.startswith(original)
    assert (home / ".local/bin/c2c").is_file()
    assert (home / ".local/share/dev-environment/wsl-lite/tools/wsl_clipboard.py").is_file()
    assert wsl_install.install(ROOT, home, run=run) == 0
    assert profile.read_bytes() == first
    assert calls


def test_existing_command_conflict_fails_before_package_changes(tmp_path):
    home = tmp_path / "home"
    binary = home / ".local/bin/c2c"
    binary.parent.mkdir(parents=True)
    binary.write_text("user command", encoding="utf-8")
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)
    with pytest.raises(ValueError, match="c2c"):
        wsl_install.install(ROOT, home, run=run)
    assert binary.read_text(encoding="utf-8") == "user command"
    assert not calls


def test_profile_conflict_fails_before_package_changes(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    profile = home / ".zshrc"
    profile.write_text("# dev-environment begin\nmodified\n# dev-environment end\n", encoding="utf-8")
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)
    with pytest.raises(ValueError, match="profile"):
        wsl_install.install(ROOT, home, run=run)
    assert not calls


def test_package_failure_returns_status_without_writing_user_files(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    def run(command, **kwargs):
        return subprocess.CompletedProcess(command, 42)
    assert wsl_install.install(ROOT, home, run=run) == 42
    assert list(home.iterdir()) == []


def test_modified_packaging_source_fails_before_package_changes(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(wsl_install, "UPSTREAM_HASHES", {"upstream/scripts/pyscripts/zip_for_llms.py": "0" * 64})
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)
    with pytest.raises(ValueError, match="pinned revision"):
        wsl_install.install(ROOT, home, run=run)
    assert not calls
    assert list(home.iterdir()) == []
