# Development Environment

Cross-platform development environment for Termux, WSL, and Windows. The initial implementation is in progress; installation execution is not available yet.

The current entry points produce a read-only component selection preview:

```sh
bash install-termux.sh -p lite
bash install-wsl.sh -p custom -i dotfiles,scripts
```

```powershell
.\Install-Windows.ps1 -Profile Full -Exclude llm-agent-toolkit
```

Python 3 is required to run the planner. `-l` / `-List` lists known components. An excluded required dependency or incompatible explicit selection is an error. `-x` / `-Execute` currently fails without making installation changes.

The submodules point to pinned revisions and are not initialized recursively. The standalone Termux release, platform installers, and migration procedures remain under development. Do not use this repository to migrate an existing installation yet.
