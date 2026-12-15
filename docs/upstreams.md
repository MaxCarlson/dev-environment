# Upstream sources and initialization

The integration repository is public by the owner's explicit instruction. Some upstream repositories and nested submodules require separate private access; access to this repository does not grant access to them. The standalone Lite archive contains only its allowlisted sources and requires no private Git access to install.

The five gitlinks are pinned as follows. On 2026-12-15 the four `main` branch tips had advanced beyond these pins; each pin was verified as an ancestor of the fetched upstream tip. The `W11-powershell` pin matched the remote `master` tip. These pins intentionally remain unchanged until an update is separately reviewed and tested.

| Repository | Branch | Pinned commit |
| --- | --- | --- |
| dotfiles | main | `82f6ad4ef068ac4262c2a1e3408171a9ce814247` |
| scripts | main | `632eedb17ec628d3083c8d867febfd9e01a90684` |
| W11-powershell | master | `78ac9fce4b136837a411cc1ac8e94578972bf606` |
| llm-agent-toolkit | main | `ecc05bb8a3b81d9f167f30a6854b9bd95e1c62c5` |
| shared-python-modules | main | `9c44fba7bad98f6ab252832b506b3ca9112b6d10` |

Clone without recursion, then explicitly initialize only sources required for your work. Until this feature branch is integrated, specify it when cloning:

```sh
git clone --no-recurse-submodules --branch feature/termux-lite git@github.com:MaxCarlson/dev-environment.git
cd dev-environment
git submodule update --init -- upstream/scripts
```

The current Termux Lite builder needs the selected packaging script in `upstream/scripts`; execution initializes that submodule if its source is absent. It does not initialize nested submodules. Other sources can be initialized individually, for example `git submodule update --init -- upstream/dotfiles`; access to private upstreams is required where applicable. The broad scripts bootstrap separately attempts to initialize the private nested `pscripts` repository and is not invoked by Lite. Dotfiles and the toolkit also have independent nested repositories; do not initialize them recursively unless a selected, verified component requires them.

Pins, ownership and compatibility are independent: packages transferred from scripts remain owned by their respective toolkit or shared-package upstream. The optional integration lab is not currently a submodule and is excluded from normal installation and the Lite archive.
