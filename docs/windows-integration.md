# Windows integration contracts (DevEnv-owned)

Pins: `W11-powershell@32be208e981dd0e37c6aa5d7ea585803fab116ff`, `dotfiles@31e08eb2163dc7b0e4cbcdf74aea94ac447b9614` (both on `claude/zen-lamport-0ys7k8`, unmerged); they supersede `9d77455` / `362dd1f`, which failed the Windows installer suites on test defects (see `docs/upstreams.md`). Source for the cross-repository requirements: `upstream/dotfiles/docs/installer-audit-20261215.md`, section 13.

## A. Launcher discovery and persistent User PATH

Launchers (`c2c`, `rwc`, `gcb`, `scb`, `otc`, `zip-for-llms`) are `.cmd` wrappers in `~/.local/bin`. The installer now persists that directory in the User PATH through `tools/user_path.py`:

- Append only (never prepend; precedence in profile sessions is still handled by `profile.ps1`). No duplicate entries (case-, trailing-slash- and `%VAR%`-insensitive). Existing entries and their order are untouched; `REG_EXPAND_SZ` is preserved.
- Ownership is recorded in `~/.local/state/dev-environment/user-path-state.json` (`addedPathEntries`, the same schema as dotfiles' `setup.ps1`). An entry that was already present is never claimed and never removed. Uninstall removes only an owned entry.
- Ownership is recorded before the registry write and reverted if the write fails; an installation failure after the PATH step removes the entry again.
- `windows_install.plan()` and the `tools/install.py` preview read the store but never write. Live registry access happens only for the real user home on Windows (`user_path.resolve_store`). Fixture homes and tests use `DEVENV_TEST_USER_ENV_STORE` (JSON file, dotfiles' test-store shape) or an explicit `FileStore`; no test or development run touched `HKCU`.
- Reuse decision: dotfiles' `Add-UserPathEntry` and scripts' `ResolveRepoPaths.ps1` live inside PowerShell scripts that cannot be imported, and dotfiles does not manage `~/.local/bin`. DevEnv therefore implements the same small contract in Python rather than invoking `dotfiles/setup.ps1` (which also links configuration) or adding a third schema.
- External discovery versus alias precedence: `pwsh -NoProfile` resolves all six launchers as `Application` through the persisted PATH (`windows_acceptance.ps1 -Check NoProfile`). Built-in `gcb`/`scb` aliases still win over the launchers in a bare session; that precedence is removed by the profile (below) and is intentionally not asserted for `-NoProfile`.
- A long-lived process (a service, an IntLab guest agent) keeps the environment it started with. Acceptance checks therefore rebuild PATH from the persisted Machine and User values to model a fresh logon.
- Uninstall: `windows_install.uninstall()` removes managed files whose bytes still match, the managed profile block and the owned PATH entry; modified files are left and reported.

### Upgrading an installed older revision

Existing installs record no manifest, so ownership of a managed file is decided by content. `windows_install.SUPERSEDED_SHA256` lists the LF-normalized SHA-256 of every earlier shipped version of the DevEnv-owned files that have changed (`config/profile.ps1`, `tools/safe_zip_for_llms.py`); `tests/test_windows_install.py::test_superseded_hashes_are_real_shipped_versions_from_history` ties each entry to a real commit.

- **Reinstall (`Install-Windows.ps1 -Execute`)**: a managed file whose content *exactly* matches a listed older version is replaced atomically with the current one, and restored if a later step fails. Preview (`plan()['upgrades']`) lists them without writing. Any other difference (user edit, partial edit, unknown version) is refused before anything is written, and the file is left untouched.
- **Uninstall** removes a managed file that matches the current or a listed older version; a modified file is left in place and reported.
- Upstream-sourced files (`zip_for_llms.py`, the two W11 modules) are never upgraded in place: they are hash-pinned to the current revision, so a different copy is treated as modified.
- Limits: launcher `.cmd` wrappers embed the interpreter path and are not content-recognizable across interpreters. If the Python interpreter changed, run `uninstall` with the original `python_exe` (or delete the six wrappers after confirming they are DevEnv's), then reinstall. A refused file means: inspect it, move your edits elsewhere, delete the file, reinstall. Maintainers must append the previous hash to `SUPERSEDED_SHA256` whenever a DevEnv-owned shipped file changes.

## B. Clipboard command ownership

`config/windows-lite/profile.ps1` follows the W11-powershell rule: remove `Alias:gcb`/`Alias:scb` only while the alias still points at `Get-Clipboard`/`Set-Clipboard` and an `Application`/`ExternalScript` launcher resolves. User-defined aliases and the native fallback without launchers are preserved. Because the rule is idempotent and condition-based, either managed block can load first. The logic is duplicated deliberately (about ten lines) because the two profiles cannot import each other; the shared contract is the rule, covered by tests on both sides.

## C. Managed profile coexistence

`tests/test_windows_coexistence.py` runs the real DevEnv installer and the real `W11-powershell/Profiles/Install-ProfileBootstrap.ps1` in fixture homes: both orders, repeated installs (byte-identical), independent uninstall, preservation of user content, malformed-block refusal on both sides, unmarked legacy bootstrap migration, ambiguous legacy refusal, and a redirected Documents path. Default profile resolution is identical for both installers in a fixture home (`USERPROFILE\Documents`); DevEnv no longer consults the live known folder for a non-real home.

Observed upstream hazard (W11-powershell, not changed): the W11 bootstrap block ends with `return` when no W11 checkout is found. A DevEnv block installed after the W11 block would then not run in that failure state. DevEnv-after-W11 is a supported order, so this matters only on hosts where W11-powershell cannot be located (`PWSH_REPO` unset and no checkout in the searched locations).

## D. Legacy `scripts` profile snippet (upstream-owned, no DevEnv path)

`upstream/scripts/scripts_setup/setup_pwsh_profile.py` writes `dotfiles/dynamic/setup_pwsh_profile.generated.ps1` containing an absolute `scripts` path and `Import-Module ...\pwsh\ClipboardModule.psm1`. DevEnv never reaches it: Full/Custom run `scripts/setup.py --repository-only` (`tools/components.py:install_scripts`), and in that mode `_run_environment_integrations` returns before `run_setup(setup_pwsh_profile.py)` (`upstream/scripts/setup.py`, covered by `scripts_setup/tests/repository_only_setup_test.py`). Lite stages only `zip_for_llms.py`. Reproduction (outside DevEnv): `python upstream/scripts/scripts_setup/setup_pwsh_profile.py --scripts-dir <scripts> --dotfiles-dir <dotfiles>`. Smallest upstream correction: stop emitting the `ClipboardModule.psm1` import and the baked-in path (or retire the generator); the snippet is dot-sourced by `W11-powershell/Profiles/CustomProfile.ps1`. No DevEnv workaround added; `scripts` not modified.

## E. Nested `pscripts`

`upstream/scripts/pscripts` is a private nested submodule. Repository-only setup lists `pscripts/modules/setup.py` as an optional sub-setup and the launcher generator scans `pscripts/pyscripts` only if present. None of the advertised Windows launchers or modules comes from it (Lite stages `zip_for_llms.py` plus two W11 modules; Full's bounded core uses `scripts --repository-only`). W11-powershell now degrades to the default prompt theme without `pscripts`. Contract: keep `submodules = "none"`; `pscripts` stays unstaged and its absence warning is harmless. If a future profile advertises private `pscripts` launchers or the custom oh-my-posh theme, it must opt in explicitly in its manifest (`required_submodules` cannot name a nested path today; that would need an IntLab/staging change).

## F. Agent configuration ownership

Unchanged and tested: DevEnv's Windows writers touch only `~/.local/bin`, `~/.local/share/dev-environment`, `~/.local/state/dev-environment`, the PowerShell profile block and the User PATH entry (`test_windows_installer_owns_no_agent_configuration_paths`). It does not invoke `dotfiles/setup.ps1`, W11 `Setup*.ps1` or `Ensure-AgentLinks.ps1`; `llm-agent-toolkit` is installed with `--profile core --no-path --execute`. dotfiles links configuration, the toolkit owns local-agent-managed files, W11 agent links remain opt-in.
