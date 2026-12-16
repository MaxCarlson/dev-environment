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


def _path_install(tmp_path, preexisting=None):
    from tools import user_path

    home = tmp_path / "user"
    home.mkdir()
    store = user_path.FileStore(tmp_path / "env.json")
    if preexisting:
        store.set(preexisting)
    profile_path = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    return home, store, profile_path


def test_install_persists_launcher_dir_once_and_uninstall_restores_everything(tmp_path):
    home, store, profile_path = _path_install(tmp_path, r"C:\keep1;C:\keep2")
    profile_path.parent.mkdir(parents=True)
    profile_path.write_text("# mine\n", encoding="utf-8")
    entry = str(home / ".local" / "bin")
    for _ in range(2):
        assert windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                       user_path_store=store) == 0
    value, _ = store.get()
    assert value == rf"C:\keep1;C:\keep2;{entry}"
    assert value.lower().count(entry.lower()) == 1

    assert windows_install.uninstall(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                     user_path_store=store) == 0
    assert store.get()[0] == r"C:\keep1;C:\keep2"
    assert profile_path.read_text(encoding="utf-8") == "# mine\n"
    assert not list((home / ".local").rglob("*.cmd"))
    assert windows_install.uninstall(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                     user_path_store=store) == 0  # repeatable


def test_uninstall_preserves_preexisting_path_entry_and_modified_files(tmp_path):
    home, store, profile_path = _path_install(tmp_path)
    entry = str(home / ".local" / "bin")
    store.set(rf"C:\a;{entry}")
    windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe", user_path_store=store)
    (home / ".local" / "bin" / "c2c.cmd").write_bytes(b"@echo user edit\r\n")
    with pytest.raises(ValueError, match="left modified"):
        windows_install.uninstall(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                  user_path_store=store)
    assert store.get()[0] == rf"C:\a;{entry}"  # not ours: untouched
    assert (home / ".local" / "bin" / "c2c.cmd").read_bytes() == b"@echo user edit\r\n"
    assert not (home / ".local" / "bin" / "rwc.cmd").exists()


def test_plan_is_read_only_and_reports_path_action(tmp_path):
    home, store, profile_path = _path_install(tmp_path, r"C:\a")
    result = windows_install.plan(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                  user_path_store=store)
    assert result["user_path"]["action"] == "append"
    assert store.get()[0] == r"C:\a"
    assert not (tmp_path / "user" / ".local").exists() and not profile_path.exists()


def test_profile_failure_rolls_back_user_path_and_files(tmp_path, monkeypatch):
    home, store, profile_path = _path_install(tmp_path, r"C:\a")

    def fail_update(path, line):
        raise OSError("simulated profile write failure")

    monkeypatch.setattr(windows_install, "update_profile", fail_update)
    with pytest.raises(OSError):
        windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                user_path_store=store)
    assert store.get()[0] == r"C:\a"
    assert not (home / ".local" / "bin" / "c2c.cmd").exists()


def test_fixture_home_without_store_never_touches_user_path(tmp_path, monkeypatch):
    from tools import user_path

    monkeypatch.delenv(user_path.TEST_STORE_ENV, raising=False)
    home, _, profile_path = _path_install(tmp_path)
    monkeypatch.setattr(user_path, "RegistryStore", lambda: (_ for _ in ()).throw(AssertionError("registry used")))
    assert windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe") == 0


def test_w11_modules_copied_by_the_installer_are_hash_pinned():
    from tools.release import UPSTREAM_HASHES

    assert "upstream/W11-powershell/Modules/SessionTools.psm1" in UPSTREAM_HASHES
    assert "upstream/W11-powershell/Modules/ArgumentHelper.psm1" in UPSTREAM_HASHES


def test_windows_installer_owns_no_agent_configuration_paths(tmp_path):
    """dotfiles/llm-agent-toolkit own agent links; DevEnv's Windows writers must stay out of them."""
    home, _, profile_path = _path_install(tmp_path)
    files = windows_install._managed_files(ROOT, home, python_exe="python.exe")
    for path in list(files) + [profile_path]:
        assert not {".codex", ".claude", ".gemini"} & set(path.relative_to(tmp_path).parts)


def _installed_profile_ps1(home):
    return home / ".local" / "share" / "dev-environment" / "windows-lite" / "config" / "profile.ps1"


def _install_with_superseded(tmp_path, monkeypatch, old_text=b"# older shipped profile\r\n"):
    import hashlib

    home, store, profile_path = _path_install(tmp_path, r"C:\a")
    windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe", user_path_store=store)
    monkeypatch.setitem(
        windows_install.SUPERSEDED_SHA256, "config/profile.ps1",
        frozenset({hashlib.sha256(old_text.replace(b"\r\n", b"\n")).hexdigest()}),
    )
    current = _installed_profile_ps1(home).read_bytes()
    _installed_profile_ps1(home).write_bytes(old_text)
    return home, store, profile_path, current


def test_exactly_recognized_older_managed_file_is_upgraded_in_place(tmp_path, monkeypatch):
    home, store, profile_path, current = _install_with_superseded(tmp_path, monkeypatch)
    kwargs = dict(profile_path=profile_path, python_exe="python.exe", user_path_store=store)
    assert windows_install.plan(ROOT, home, **kwargs)["upgrades"] == [str(_installed_profile_ps1(home))]
    assert _installed_profile_ps1(home).read_bytes() == b"# older shipped profile\r\n"  # preview wrote nothing
    assert windows_install.install(ROOT, home, **kwargs) == 0
    assert _installed_profile_ps1(home).read_bytes() == current
    assert windows_install.install(ROOT, home, **kwargs) == 0  # idempotent afterwards
    assert windows_install.plan(ROOT, home, **kwargs)["upgrades"] == []


def test_user_edited_older_managed_file_is_refused_without_any_write(tmp_path, monkeypatch):
    home, store, profile_path, _ = _install_with_superseded(tmp_path, monkeypatch)
    edited = b"# older shipped profile\r\n# user addition\r\n"
    _installed_profile_ps1(home).write_bytes(edited)
    before = {p: p.read_bytes() for p in (tmp_path / "user").rglob("*") if p.is_file()}
    path_before = store.get()[0]
    with pytest.raises(ValueError, match="changed or unmanaged"):
        windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe", user_path_store=store)
    assert {p: p.read_bytes() for p in (tmp_path / "user").rglob("*") if p.is_file()} == before
    assert store.get()[0] == path_before


def test_upgrade_is_reverted_when_a_later_step_fails(tmp_path, monkeypatch):
    home, store, profile_path, _ = _install_with_superseded(tmp_path, monkeypatch)

    def fail_update(path, line):
        raise OSError("simulated profile write failure")

    monkeypatch.setattr(windows_install, "update_profile", fail_update)
    path_before = store.get()[0]
    with pytest.raises(OSError):
        windows_install.install(ROOT, home, profile_path=profile_path, python_exe="python.exe", user_path_store=store)
    assert _installed_profile_ps1(home).read_bytes() == b"# older shipped profile\r\n"
    assert store.get()[0] == path_before


def test_uninstall_removes_recognized_older_managed_file(tmp_path, monkeypatch):
    home, store, profile_path, _ = _install_with_superseded(tmp_path, monkeypatch)
    assert windows_install.uninstall(ROOT, home, profile_path=profile_path, python_exe="python.exe",
                                     user_path_store=store) == 0
    assert not _installed_profile_ps1(home).exists()


def test_superseded_hashes_are_real_shipped_versions_from_history():
    import hashlib
    import shutil
    import subprocess

    sources = {"config/profile.ps1": "config/windows-lite/profile.ps1",
               "tools/safe_zip_for_llms.py": "tools/safe_zip_for_llms.py"}
    if shutil.which("git") is None:
        pytest.skip("git required")
    for dest, hashes in windows_install.SUPERSEDED_SHA256.items():
        log = subprocess.run(["git", "log", "--format=%H", "--", sources[dest]], cwd=ROOT,
                             capture_output=True, text=True, check=False)
        if log.returncode or not log.stdout.split():
            pytest.skip("git history unavailable")
        seen = set()
        for rev in log.stdout.split():
            blob = subprocess.run(["git", "show", f"{rev}:{sources[dest]}"], cwd=ROOT, capture_output=True, check=False)
            if blob.returncode == 0:
                seen.add(hashlib.sha256(blob.stdout.replace(b"\r\n", b"\n")).hexdigest())
        current = hashlib.sha256((ROOT / sources[dest]).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        assert hashes <= seen, f"{dest}: hash not found in history"
        assert current not in hashes
