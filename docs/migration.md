# Migration and Rollback Procedure (DE-14 Preparation)

No production installation is modified, archived, or deleted without explicit operator approval (`DE-15`, `DE-16`, `DE-20`).

## 1. Read-Only Inventory

Run the non-mutating inventory tool before any migration decision:

```bash
python tools/migration.py --json
```

`tools/migration.py` inspects existing checkouts, `.venv` directories, remotes, managed profile markers (`# dev-environment begin` / `# dev-environment end`), and `PATH` entries via `build_migration_preview(root, home)` and `plan_rollback(home)`:
- Any checkout with uncommitted changes, unpushed commits (`ahead_count > 0`), multiple worktrees, nested submodules, or failed Git inspection (`action = "blocked-unknown-git-state"`) is preserved (`preserve-active-dev` / blocked) and must not be archived or removed.
- `build_migration_preview` loads authoritative per-platform `acceptance_checks` directly from the qualified candidate manifests (`manifests/termux-lite.toml`, `manifests/wsl-lite.toml`, `manifests/wsl-full.toml`, `manifests/windows-lite.toml`, `manifests/windows-full.toml`).
- Local-only inventory records belong in `docs/migration-local.md` (gitignored; never commit or publish).

## 2. Staged Replacement & Validation

Before migrating an approved target:
1. Qualify the target profile in an isolated guest (`integration-lab`) or a disposable user-scoped directory.
2. Verify existing unmanaged `.zshrc` / PowerShell `$PROFILE` / `.venv` ownership: installers refuse symlinks and unmanaged `.venv`s or wrappers rather than overwriting user state.
3. Keep legacy checkouts and scheduled tasks intact until the replacement is validated on the target.

## 3. Rollback Procedure

- **Dry-run rollback plan**: `tools.migration.plan_rollback(home, profile_path=..., path_entries=...)` sets `inventory_authorizes_removal = False` and distinguishes general `discovered_dirs` / `unowned_discovered_dirs` (inventory-only; never eligible for removal) from positively owned `owned_rollback_dirs` (`.dev-environment-managed` or known staged clipboard markers), `managed_wrappers` (`# dev-environment ...` in `~/.local/bin`), `managed_profiles` (`# dev-environment begin/end`), and matching `PATH` entries without mutating disk state.
- **Profile block removal**: `tools.profile.remove_profile(path)` removes only the managed `# dev-environment begin/end` block while preserving UTF-8 encoding, CRLF/LF line endings, and Windows DACLs.
- **Installer failure recovery**: `windows_install.py` and `wsl_install.py` automatically unlink newly staged files if a later installation step fails; Termux `shared-python-modules` venv reconciliation backs up managed venvs to `*.bak-<pid>` and restores on failure.

## 4. Remaining Approval Gates

- `DE-15`: Execute approved production migration on authorized targets.
- `DE-16`: Archive redundant installations after verifying no unique data or active worktrees are lost.
- `DE-20`: Permanently delete exact redundant paths (separate explicit approval).
- `DE-19`: Relocate the canonical writable `plans` checkout last, after all other work and retention decisions are settled.
