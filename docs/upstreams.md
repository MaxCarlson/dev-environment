# Upstream sources and initialization

The integration repository is public by the owner's explicit instruction. Some upstream repositories and nested submodules require separate private access; access to this repository does not grant access to them. The standalone Lite archive contains only its allowlisted sources and requires no private Git access to install.

`dotfiles` and `W11-powershell` are pinned to exact commits on their unmerged `feat/installer-modernization-20261215` branches (coordinator-accepted integration candidates; reported suites: 132 passed and 10 passed). These branches have not been merged; request upstream merges only after final integrated qualification, and re-pin to the merge commits (content-identical for the files DevEnv consumes) afterwards. Neither is reachable from its default branch until then, so a clone must be able to fetch those branches. `Modules/SessionTools.psm1` and `Modules/ArgumentHelper.psm1` are byte-identical between the previous and new W11-powershell pins and are now hash-pinned in `tools/release.py` like `zip_for_llms.py`.

The five gitlinks are pinned as follows. The physical ARM64 Termux closeout (scripts report `ff90481c`) covers the upstream `scripts` and `llm-agent-toolkit` bootstrap only; it does not cover the DevEnv Termux Lite archive (`866c4bc6…`), which remains qualified only on the x86_64 emulator. The `llm-agent-toolkit` pin follows updated `main` (`84361b6ce35ad6a7add826210149cec370b37b94`, operational on Windows and including WSL-qualified `1f59ed7`; Termux remains excluded/unqualified due to upstream `maturin` Rust-wheel gaps). In `scripts`, `d43b95fd3ea9768aca1daf4fb1b1744705d31732` is selected over `main` tip `ff90481c` (which only adds the closeout report doc). `pyscripts/zip_for_llms.py` is unchanged from `632eedb1`.

| Repository | Branch | Pinned commit |
| --- | --- | --- |
| dotfiles | main | `0c1fe1744159f6e375dfa35f04c969da2f24624e` |
| scripts | main | `d43b95fd3ea9768aca1daf4fb1b1744705d31732` |
| W11-powershell | `claude/zen-lamport-0ys7k8` (unmerged candidate) | `32be208e981dd0e37c6aa5d7ea585803fab116ff` |
| llm-agent-toolkit | main | `84361b6ce35ad6a7add826210149cec370b37b94` |
| shared-python-modules | main | `4db96795f7b74d8080e12955c5062d274b70a455` |

Clone without recursion, then explicitly initialize only sources required for your work. Until this feature branch is integrated, specify it when cloning:

```sh
git clone --no-recurse-submodules --branch feature/termux-lite git@github.com:MaxCarlson/dev-environment.git
cd dev-environment
git submodule update --init -- upstream/scripts
```

The current Termux Lite builder needs the selected packaging script in `upstream/scripts`; execution initializes that submodule if its source is absent. It does not initialize nested submodules. Other sources can be initialized individually, for example `git submodule update --init -- upstream/dotfiles`; access to private upstreams is required where applicable. The broad scripts bootstrap separately attempts to initialize the private nested `pscripts` repository and is not invoked by Lite. Dotfiles and the toolkit also have independent nested repositories; do not initialize them recursively unless a selected, verified component requires them.

Pins, ownership and compatibility are independent: packages transferred from scripts remain owned by their respective toolkit or shared-package upstream. The optional integration lab is not currently a submodule and is excluded from normal installation and the Lite archive.
