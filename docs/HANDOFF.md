# Continuation handoff

The user requested a pause and continuation by another agent service because the available allowance is nearly exhausted. This is a checkpoint, not completion of the dev-environment assignment. The user reports 11% of the five-hour allowance remains; no independent allowance meter was inspected.

## Current candidate

- Repository: `MaxCarlson/dev-environment`, branch `feature/termux-lite`, code candidate `ad115f572e8717165e4a4d6021b160ff5e25fd97`.
- The candidate worktree was clean and synchronized with `origin/feature/termux-lite` before this handoff file was added. Commit this handoff and preserve the feature branch.
- The five upstream gitlinks remain pinned as recorded in `docs/upstreams.md`; no upstream worktree was edited.
- No local model inference is authorized. Do not modify the five upstream repositories or the integration-lab checkout.
- The shared `plans` checkout at `C:\Users\mcarls\src\plans` is the canonical progress store. Read its root `AGENTS.md`; make all checklist updates only through `tools/plan.py`, identity `dev-env-1`, with `PLAN_NO_PUSH=1` unless publication is authorized. The user's final required move of this checkout (DE-19) is last.

## Completed candidate work and evidence

- Profile planner and preview default are implemented. Termux Lite and WSL Lite have explicit execute paths; Windows, Full and Custom execution remain unavailable and fail closed.
- Termux Lite includes managed Zsh/Tmux setup, clipboard commands, safe packaging wrapper, AI instructions and an allowlisted local ZIP builder. Host tests simulate Android/clipboard/package-manager behavior; native Termux installation, reinstall and device qualification remain outstanding.
- Focused Windows-host suite at the candidate: `76 passed, 2 skipped`, through Toolkit's qualified windowless subprocess boundary. Skips were POSIX-only filesystem checks unavailable on Windows. The scripts packaging tests passed `42`, with `5` AI/analysis tests deselected. These are host tests, not native Termux evidence.
- Standalone artifact (local and ignored): `dist/termux-lite.zip`; SHA-256 `535b45ef20c0069ed1a1e525c1ac9fd679e4371c9c32a3af2a508f219c4761d9`. The artifact has not been published or approved for redistribution. Rebuild and re-record its digest after any included-source change.
- WSL Lite execute candidate is `bash install-wsl.sh -p lite -x`; it requires a non-root Ubuntu WSL2 guest, native Linux paths, sudo for apt, and WSLg Wayland for clipboard. It has not passed an actual install/reinstall run. Agent B's earlier 64-pass/1-skip integration-lab run executed preview only.

## Next executable work

1. Coordinate a disposable WSL live install and reinstall with Agent B; the integration-lab checkout is currently dirty under Agent B ownership. Do not edit, reset, or run against that changing controller without coordination. Intended lab invocation:

   ```powershell
   & 'C:\Users\mcarls\src\integration-lab\.venv\Scripts\ilab.exe' run -c 'C:\Users\mcarls\src\dev-environment\manifests\wsl-lite.toml' -t wsl --source 'C:\Users\mcarls\src\dev-environment' --commit ad115f572e8717165e4a4d6021b160ff5e25fd97 --reinstall
   ```

   Agent B owns lab host provisioning and should provide the report path, exact result, and any controller revision needed. Equivalent guest command sequence: run `bash install-wsl.sh -p lite -x` twice in a disposable non-root Ubuntu WSL2 environment.

2. Evaluate the shared-package wheelhouse request. The parent submodule is pinned at `9c44fba7bad98f6ab252832b506b3ca9112b6d10`. Fetch of source commit `fdc93f32d92a5e11c3da321d363f4073ef0af8bb` succeeded (exit 0) into the local submodule object store, without changing the pinned checkout. That source contains the reported Termux fixes, including `mxc-platform-utils` 0.9.1 and `mxc-script-logging` 0.1.2. No wheel has been built or qualified yet. Inspect the exact source, build only into an isolated temporary wheelhouse, verify wheel metadata and hashes, dependency closure, install/check behavior, and actual Termux compatibility before proposing any use. Prior direct PyPI probes for those versions returned 404, while current indexed pages still surfaced 0.9.0/0.1.1; recheck the exact project JSON endpoints. Preserve PyPI-default behavior; do not publish packages or change upstream policy.

3. Continue DE-09 Windows Lite, then DE-11 Full/Custom only after verifying upstream installer contracts. Preserve the existing PowerShell profile mechanism and avoid toolkit services/tasks/personal settings. Run focused tests through the qualified headless boundary.

4. Update plan status at implementation commit boundaries, flush pending state with the CLI, and provide new exact candidate SHA/archive checksum to Agent B. Never claim live qualification from preview or host tests.

## Remaining gates

- DE-01, DE-03 through DE-20 remain open except DE-02 as already recorded in plan state. Do not mark Termux delivery complete before native evidence and licensing review.
- DE-13/18: integrate and adopt the qualified lab as optional tooling only after Agent B's stable revision and rollback details are reviewed.
- DE-14 through DE-16 and DE-20: production migration, archive and permanent cleanup remain approval-gated. Preserve worktrees, data, active integrations and rollback.
- DE-19: relocate the single canonical writable plans checkout last, only after all other qualification and approved migration/retention decisions.
- Exact current production migration findings and approval gates are in `docs/migration-local.md` (local ignored document; do not commit or publish it).
