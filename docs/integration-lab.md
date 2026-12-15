# Optional Integration Lab Adoption (`DE-13` Preparation)

`integration-lab` (`git@github.com:MaxCarlson/integration-lab.git`) is prepared as an **optional** development-only submodule under `tools/integration-lab/`. Adoption (`git submodule add`) and host scheduler/storage relocation (`DE-18`) remain approval-gated.

## Qualified Upstream Revision

- **Remote**: `git@github.com:MaxCarlson/integration-lab.git`
- **Branch**: `feat/initial-integration-lab-20261215-0115`
- **Qualified commit**: `222ce98`
- **Established scope**: WSL2 Ubuntu (`live-wsl-devenv-lite-626bcc3-v1`), Android x86_64 Termux emulator (`live-termux-lite-archive-626bcc3-v2`), and foreground Termux:API clipboard probe (`live-termux-clip-probe-v1`). Windows Hyper-V (`IL-07`/`IL-09`) and physical ARM64 Termux remain pending.

## Lifecycle & Exclusions

- Excluded from `lite`, `full`, and `custom` component selections (`tools/selection.py`).
- Excluded from default `--no-recurse-submodules` clone workflows and `dist/termux-lite.zip` (`tools/release.py`).
- Large VM images, AVD snapshots, caches, credentials, and run reports remain external to tracked Git (configured via IntLab runtime settings).

## Planned Developer Initialization & Invocation (Post-Approval)

```sh
git submodule update --init -- tools/integration-lab
```

Candidate manifests live in [manifests/](../manifests/) (`preview.toml`, `termux-preview.toml`, `termux-lite.toml`, `wsl-lite.toml`, `wsl-full.toml`, `windows-lite.toml`, `windows-full.toml`).
