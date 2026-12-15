# Optional Integration Lab Adoption (`DE-13` & Non-Production `DE-18`)

`integration-lab` (`git@github.com:MaxCarlson/integration-lab.git`) is integrated as an **optional** development-only Git submodule under `tools/integration-lab/`. Production host scheduler activation, permanent storage relocation, and legacy controller archival remain gated.

## Pinned Submodule Revision

- **Remote**: `git@github.com:MaxCarlson/integration-lab.git`
- **Branch**: `feat/initial-integration-lab-20261215-0115`
- **Pinned commit**: `fa148fde1a6c1a7946c69fc639ed4b80bc7eb3f7` (IntLab `bf68853` also established alternate-checkout controller qualification; advance the pin once IntLab's final ownership-safety correction SHA is published).
- **Established scope**: Termux preview (`live-termux-preview-d6e5549-v1`), Termux Lite checkout (`live-termux-lite-d6e5549-reinstall-v1`), Termux Lite standalone ZIP (`live-termux-lite-archive-d6e5549-v1`), WSL Lite (`live-wsl-lite-d6e5549-v1`), and WSL Full (`live-wsl-full-d6e5549-v2`). Windows Hyper-V (`IL-07`/`IL-09`) and physical ARM64 Termux remain pending.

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
