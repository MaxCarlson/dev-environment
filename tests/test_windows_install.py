from pathlib import Path

import pytest

from tools import profile, windows_install

ROOT = Path(__file__).resolve().parents[1]


def test_windows_lite_install_and_reinstall_preserves_unmanaged_profile(tmp_path):
    home = tmp_path / "user"
    home.mkdir()
    redirected_docs = tmp_path / "OneDrive" / "Documents"
    profile_path = redirected_docs / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    profile_path.parent.mkdir(parents=True)
    profile_path.write_text("# user custom setting\r\nSet-Alias ll Get-ChildItem\r\n", encoding="utf-8")

    assert windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe") == 0
    assert windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe") == 0

    content = profile_path.read_text(encoding="utf-8")
    assert "# user custom setting" in content
    assert content.count("# dev-environment begin") == 1
    assert content.count("# dev-environment end") == 1
    assert "windows-lite\\config\\profile.ps1" in content

    for name in ("c2c", "rwc", "gcb", "scb", "otc", "zip-for-llms"):
        wrapper = home / ".local" / "bin" / f"{name}.cmd"
        assert wrapper.is_file()
        assert "python.exe" in wrapper.read_text(encoding="utf-8")

    base = home / ".local" / "share" / "dev-environment" / "windows-lite"
    assert (base / "tools" / "windows_clipboard.py").is_file()
    assert (base / "tools" / "safe_zip_for_llms.py").is_file()
    assert (base / "tools" / "zip_for_llms.py").is_file()
    assert (base / "modules" / "SessionTools" / "SessionTools.psm1").is_file()
    assert (base / "modules" / "ArgumentHelper" / "ArgumentHelper.psm1").is_file()


def test_windows_lite_preflight_rejects_unmanaged_file_before_writing(tmp_path):
    home = tmp_path / "user"
    home.mkdir()
    profile_path = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    existing = home / ".local" / "bin" / "c2c.cmd"
    existing.parent.mkdir(parents=True)
    existing.write_text("@echo off\r\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unmanaged"):
        windows_install.install(ROOT, home, profile_path=profile_path)
    assert not profile_path.exists()


def test_windows_lite_preflight_rejects_conflicting_profile_block(tmp_path):
    home = tmp_path / "user"
    home.mkdir()
    profile_path = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    profile_path.parent.mkdir(parents=True)
    profile_path.write_text("# dev-environment begin\n# stale\n# dev-environment end\n", encoding="utf-8")

    with pytest.raises(profile.ProfileError, match="differs"):
        windows_install.install(ROOT, home, profile_path=profile_path)
    assert not (home / ".local" / "bin" / "c2c.cmd").exists()


def test_windows_lite_cleans_up_new_files_if_profile_update_fails(tmp_path, monkeypatch):
    home = tmp_path / "user"
    home.mkdir()
    profile_path = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"

    def fail_update(path, line):
        raise OSError("simulated profile write failure")

    monkeypatch.setattr(windows_install, "update_profile", fail_update)
    with pytest.raises(OSError, match="simulated"):
        windows_install.install(ROOT, home, profile_path=profile_path)
    assert not (home / ".local" / "bin" / "c2c.cmd").exists()


def test_windows_profile_resolves_all_launchers_without_alias_shadowing(tmp_path):
    import os
    import shutil
    import subprocess
    import sys

    if sys.platform != "win32" or shutil.which("pwsh") is None:
        pytest.skip("pwsh on Windows required")

    home = tmp_path / "user"
    home.mkdir()
    profile_path = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    assert windows_install.install(ROOT, home, profile_path=profile_path, python_exe=sys.executable) == 0

    env = os.environ.copy()
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)
    script = (
        f". '{profile_path}'; "
        "$bin = Join-Path $HOME '.local\\bin'; "
        "foreach ($c in 'c2c','rwc','gcb','scb','otc','zip-for-llms') { "
        "  $cmd = Get-Command $c -ErrorAction Stop | Select-Object -First 1; "
        "  $expected = Join-Path $bin \"$c.cmd\"; "
        "  if ($cmd.CommandType -ne 'Application' -or $cmd.Source -ne $expected) { "
        "    throw \"bad $c $($cmd.CommandType) $($cmd.Source)\" "
        "  } "
        "}; "
        "foreach ($m in 'SessionTools','ArgumentHelper') { "
        "  if (-not (Get-Module -ListAvailable $m)) { throw \"missing $m\" } "
        "}"
    )
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
