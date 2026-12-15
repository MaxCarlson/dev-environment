# Termux Lite

Install in native Termux with `bash install.sh`. Installation uses `pkg` and downloads Oh My Zsh and two public shell plugins. It adds a source line to `.zshrc` and places commands in `~/.local/bin`. Existing conflicting command wrappers and changed managed files cause installation to stop.

Start `zsh`; optionally run `chsh -s zsh`. `tn`, `tl`, and `ta NAME` create, list, and attach tmux sessions. Termux:API and its matching Android app are needed for clipboard commands. Android storage access may require `termux-setup-storage`; the installer does not request it automatically.

Clipboard: `c2c file`, `c2c -w file`, `c2c a b`, `c2c -t literal text`, `c2c -I`, `gcb`, `scb text`, `rwc path`, `otc command arg`, and `tmuxcp`. `rwc` rejects empty clipboard data. `otc` runs an executable with arguments and captures both streams. Use `otc sh -c 'command | other'` for shell syntax. Run `zip-for-llms --help` for filtered ZIP and text modes.

This candidate requires native Termux qualification before being treated as a supported release.
