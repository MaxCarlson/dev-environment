# Optional Integration Lab Adoption (`DE-13` & Non-Production `DE-18`)

`integration-lab` (`git@github.com:MaxCarlson/integration-lab.git`) is integrated as an **optional** development-only Git submodule under `tools/integration-lab/`. Production host scheduler activation, permanent storage relocation, and legacy controller archival remain gated.

## Pinned Submodule Revision

- **Remote**: `git@github.com:MaxCarlson/integration-lab.git`
- **Branch**: `feat/initial-integration-lab-20261215-0115`
- **Pinned commit**: `681bc67320f354be6f4cf433649cb62b41c1c250` (validated code `b7e9769`, docs-only diff to `681bc673`; includes WSL `--exec` transport fix `38d4f73`, teardown hardening `7ec2a06`, controller contract `7401f17`, and ownership-safety / registry serialization `b7e9769`).
- **Established scope**: Termux preview (`live-termux-preview-d6e5549-v1`, `live-termux-preview-d6e5549-alt-7401f17`), Termux Lite checkout (`live-termux-lite-d6e5549-reinstall-v1`), Termux Lite standalone ZIP (`live-termux-lite-archive-d6e5549-v1`), WSL Lite (`live-wsl-lite-d6e5549-v1`, `live-wsl-lite-d6e5549-v3`, parent-pinned `sched-devenv-wsl-lite-d6e5549c-20261215172627`), and WSL Full (`live-wsl-full-d6e5549-v2`). Windows Hyper-V (`IL-07`/`IL-09`) and physical ARM64 Termux remain pending.

## Pinned revision versus the controller used for Windows qualification

The gitlink (`681bc67`) is intentionally not the newest IntLab commit. It is the revision whose validated code (`b7e9769`) produced the WSL, Termux and non-production `DE-18` scheduler receipts above. IntLab's Windows live qualification (`DE-09`/`DE-12` notes, IntLab pin `ae92167`, code `e1870d3`) was produced by a later controller: `681bc67` is an ancestor of `ae92167` (`git merge-base --is-ancestor 681bc67 ae92167`), and the 47 files between them add the Windows Hyper-V backend, guest provisioning and Windows CLI tests. IntLab has since checkpointed `e24db92`, which a replacement IntLab agent is still qualifying. The DevEnv gitlink is therefore a documented lag, not a conflict: it must not be moved before final controller qualification and the coordinator's approval, and Windows manifests must be run with a controller at or after `ae92167` (the controller checkout the IntLab workstream owns), not with `tools/integration-lab` at `681bc67`.

## Lifecycle & Exclusions

- Excluded from `lite`, `full`, and `custom` component selections (`tools/selection.py`).
- Excluded from default `--no-recurse-submodules` clone workflows and `dist/termux-lite.zip` (`tools/release.py`).
- Large VM images, AVD snapshots, caches, credentials, and run reports remain external to tracked Git (`%LOCALAPPDATA%\integration-lab` or `ILAB_HOME`).

## Developer Initialization & Parent-Pinned Controller Verification

Initialize only the optional lab submodule (never recursive into unrelated nested repos):

```sh
git submodule update --init -- tools/integration-lab
```

Run non-production controller verification against external runtime state without modifying host Task Scheduler or legacy `C:\Users\mcarls\src\integration-lab`:

```powershell
# Example isolated parent-pinned controller setup (keep runtime data external)
python -m venv tools\integration-lab\.venv
tools\integration-lab\.venv\Scripts\python.exe -m pip install -e tools\integration-lab
tools\integration-lab\.venv\Scripts\ilab.exe run -c manifests\wsl-lite.toml -t wsl --source . --commit HEAD --clean --submodules none
```

Candidate manifests live in [manifests/](../manifests/) (`preview.toml`, `termux-preview.toml`, `termux-lite.toml`, `wsl-lite.toml`, `wsl-full.toml`, `windows-lite.toml`, `windows-full.toml`).
