from pathlib import Path
import subprocess

from tools import migration

ROOT = Path(__file__).resolve().parents[1]


def test_migration_preview_is_read_only_and_preserves_dirty_or_multi_worktree_checkouts(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    legacy = tmp_path / "legacy"
    scripts = legacy / "scripts"
    (scripts / ".git").mkdir(parents=True)
    (scripts / ".venv").mkdir()
    zshrc = home / ".zshrc"
    zshrc.write_text("# user zsh\n", encoding="utf-8")

    def fake_run(cmd, capture_output=True, text=True, check=False):
        if "status" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout=" M foo.py\n", stderr="")
        if "worktree" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="worktree a\nworktree b\n", stderr="")
        if "rev-list" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="2\n", stderr="")
        if "remote" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="origin\tgit@github.com:MaxCarlson/scripts.git (fetch)\n", stderr="")
        if "--abbrev-ref" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="main\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="deadbeef\n", stderr="")

    preview = migration.build_migration_preview(
        ROOT,
        home,
        legacy_base=legacy,
        profile_path=home / "Documents/PowerShell/Microsoft.PowerShell_profile.ps1",
        run=fake_run,
    )
    assert preview["dry_run"] is True
    by_name = {c["name"]: c for c in preview["checkouts"]}
    assert by_name["scripts"]["action"] == "preserve-active-dev"
    assert by_name["scripts"]["dirty_count"] == 1
    assert by_name["scripts"]["ahead_count"] == 2
    assert by_name["scripts"]["worktree_count"] == 2
    assert by_name["scripts"]["has_venv"] is True
    assert by_name["scripts"]["remotes"] == ["origin=git@github.com:MaxCarlson/scripts.git"]
    assert by_name["dotfiles"]["action"] == "absent"
    assert "matching_path_entries" in preview
    assert set(preview["acceptance_checks"]) == {"termux", "wsl", "windows"}
    assert "manifests/wsl-lite.toml" in preview["acceptance_checks"]["wsl"]
    assert any("whence -w" in " ".join(cmd) for cmd in preview["acceptance_checks"]["wsl"]["manifests/wsl-lite.toml"])
    assert preview["rollback_plan"]["dry_run"] is True
    assert preview["rollback_plan"]["inventory_authorizes_removal"] is False
    assert "Migration Preview" in migration.format_migration_preview(preview)
    assert zshrc.read_text(encoding="utf-8") == "# user zsh\n"


def test_plan_rollback_distinguishes_discovered_and_positively_owned_artifacts(tmp_path):
    home = tmp_path / "home"
    owned_profile = home / ".local" / "share" / "dev-environment" / "wsl-lite"
    (owned_profile / "tools").mkdir(parents=True)
    (owned_profile / "tools" / "wsl_clipboard.py").write_text("# clip\n", encoding="utf-8")

    owned_venv = home / ".local" / "share" / "dev-environment" / "venvs" / "shared-python-modules"
    owned_venv.mkdir(parents=True)
    (owned_venv / ".dev-environment-managed").write_text("managed\n", encoding="utf-8")

    unowned_dir = home / ".local" / "share" / "dev-environment" / "custom-user-notes"
    unowned_dir.mkdir(parents=True)

    bin_dir = home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "gcb").write_text("#!/usr/bin/env sh\n# dev-environment wsl-lite wrapper\n", encoding="utf-8")
    (bin_dir / "custom").write_text("#!/usr/bin/env sh\n", encoding="utf-8")
    zshrc = home / ".zshrc"
    zshrc.write_text("# user\n# dev-environment begin\nsource x\n# dev-environment end\n", encoding="utf-8")

    plan = migration.plan_rollback(
        home,
        profile_path=home / "Documents/PowerShell/Microsoft.PowerShell_profile.ps1",
        path_entries=[str(bin_dir), "C:/legacy/scripts/bin", "C:/Windows/System32"],
    )
    assert plan["dry_run"] is True
    assert plan["inventory_authorizes_removal"] is False
    assert set(plan["discovered_dirs"]) == {str(owned_profile), str(owned_venv), str(unowned_dir)}
    assert set(plan["owned_rollback_dirs"]) == {str(owned_profile), str(owned_venv)}
    assert plan["unowned_discovered_dirs"] == [str(unowned_dir)]
    assert plan["managed_wrappers"] == [str(bin_dir / "gcb")]
    assert plan["managed_profiles"] == [str(zshrc)]
    assert plan["matching_path_entries"] == ["C:/legacy/scripts/bin"]


def test_migration_preview_flags_failed_git_inspection_as_blocked(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    legacy = tmp_path / "legacy"
    (legacy / "dotfiles" / ".git").mkdir(parents=True)

    def failed_git(cmd, capture_output=True, text=True, check=False):
        return subprocess.CompletedProcess(cmd, 128, stdout="", stderr="fatal: dubious ownership")

    preview = migration.build_migration_preview(
        ROOT,
        home,
        legacy_base=legacy,
        profile_path=home / "Documents/PowerShell/Microsoft.PowerShell_profile.ps1",
        run=failed_git,
    )
    by_name = {c["name"]: c for c in preview["checkouts"]}
    assert by_name["dotfiles"]["action"] == "blocked-unknown-git-state"
    assert by_name["dotfiles"]["dirty_count"] is None
    assert by_name["dotfiles"]["ahead_count"] is None
    assert by_name["dotfiles"]["worktree_count"] is None
    formatted = migration.format_migration_preview(preview)
    assert "blocked-unknown-git-state" in formatted
    assert "dirty=unknown ahead=unknown worktrees=unknown" in formatted
