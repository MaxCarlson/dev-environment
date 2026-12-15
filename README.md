# Development Environment

Cross-platform development environment for Termux, WSL, and Windows. The initial implementation is in progress.

The current entry points produce a read-only component selection preview:

```sh
bash install-termux.sh -p lite
bash install-wsl.sh -p custom -i dotfiles,scripts
```

```powershell
.\Install-Windows.ps1 -Profile Full -Exclude llm-agent-toolkit
```

Python 3 is required to run the planner. `-l` / `-List` lists known components. An excluded required dependency or an explicit selection not supported by the planner is an error; unqualified components are not assumed to be incompatible. `bash install-termux.sh -p lite -x`, `bash install-wsl.sh -p lite -x`, `.\Install-Windows.ps1 -Profile Lite -Execute`, and bounded `full`/`custom` profiles are implemented; pass `--wheelhouse` / `-Wheelhouse` to opt into a local wheel directory instead of PyPI for `shared-python-modules`. All targets require live guest qualification before production use.

The submodules point to pinned revisions and are not initialized recursively; see [upstream initialization](docs/upstreams.md). Build a local standalone candidate with `python build-release.py`. Native Termux qualification, other platform installers, and migration procedures remain under development. Do not use this repository to migrate an existing installation yet.
