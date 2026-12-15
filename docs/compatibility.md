# Platform, Profile, and Component Compatibility Matrix

This matrix documents `dev-environment` profile behavior, component dependencies, exclusions, and current live-qualification status across supported targets.

## Target x Profile x Component Matrix

| Component | Termux Lite | Termux Full | WSL Lite | WSL Full | Windows Lite | Windows Full |
| --- | --- | --- | --- | --- | --- | --- |
| `dotfiles` (bounded shell/tmux adapter) | Included | Included | Included | Included | Included (via `windows-lite` adapter) | Included |
| `W11-powershell` (SessionTools/ArgumentHelper + `$PROFILE` loader) | Unsupported | Unsupported | Unsupported | Unsupported | Included | Included |
| `scripts` (`zip_for_llms.py` in Lite; `--repository-only` in Full/Custom) | Adapter only | Bounded (`setup.py --repository-only`; `maturin`/`psutil` source-build gap) | Adapter only | Included (`setup.py --repository-only`) | Adapter only | Included (`setup.py --repository-only`) |
| `shared-python-modules` (isolated venv + `pip check`) | Excluded | Included (`system_site_packages=True` for `pkg` `python-psutil`) | Excluded | Included | Included | Included |
| `llm-agent-toolkit` (`--profile core --no-path --execute`) | Unsupported | Unsupported | Excluded | Included | Excluded | Included |
| `integration-lab` (optional dev tool) | Excluded | Excluded | Excluded | Excluded | Excluded | Excluded |

## Custom Profile Dependency Closure

- Selecting `scripts` in `full` or `custom` automatically adds `shared-python-modules` (unless `lite` on Unix, which uses the standalone `safe_zip_for_llms.py` + `zip_for_llms.py` adapter).
- Explicitly excluding `shared-python-modules` when `scripts` is included fails before mutation with exit code `2`.
- Selecting `W11-powershell` on `termux`/`wsl`, or `llm-agent-toolkit` on `termux`, fails before mutation with exit code `2`.

## Wheelhouse & Existing-Venv Reconciliation Contract

- **Default (PyPI)**: `install_shared_python_modules` installs from pinned `upstream/shared-python-modules` and resolves dependencies from PyPI (`0.9.0` / `0.1.1` currently on PyPI).
- **Explicit `--wheelhouse <dir>`**: Validates `<dir>` exists and contains wheelhouse distributions for all required `shared-python-modules` packages (`mxc-platform-utils`, `mxc-script-logging`, `mxc-repo-bootstrap`), pins exact `==version` requirements with `pip install --no-index --find-links <dir> --force-reinstall`, runs `pip check`, and verifies installed versions via `importlib.metadata`. Note: this enforces offline `--no-index` resolution and exact version matching, **not** cryptographic artifact-hash provenance (verify wheel SHA-256 checksums separately before passing `--wheelhouse` if artifact provenance is required).
- **Recoverable existing-venv reconciliation**: On Termux (`PREFIX=/data/data/com.termux/files/usr`), any pre-existing managed venv (`.dev-environment-managed` marker) lacking `include-system-site-packages = true` is moved to a backup, recreated with `system_site_packages=True`, and the backup is removed only after install/check/provenance pass (or restored on failure). Unmanaged venvs without `.dev-environment-managed` are refused rather than overwritten.
- **Fail-closed preflight**: Incompatible combinations (such as `scripts` with `--wheelhouse`, or `llm-agent-toolkit` on `termux`) are rejected before any submodule initialization, venv creation, or file mutation.
