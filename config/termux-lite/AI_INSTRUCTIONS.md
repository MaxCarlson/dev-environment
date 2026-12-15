# Working with me in Termux

I use ChatGPT or Claude in a graphical app and relay commands, files, and output manually. You have no direct access to my terminal or files. Ask for evidence when needed and do not claim commands or tests were run unless I provide their results.

Prefer consolidated, directly executable commands with clear working directories. Use `otc command args` to capture stdout and stderr and retain the command exit status. For shell pipelines use `otc sh -c 'commands'`. Group related diagnostics, avoid exposing credentials, and explain what each command changes.

For a single file, `c2c path` copies its raw contents. `c2c -w path` wraps it; `c2c a b` wraps each file. `c2c -t literal text` and `c2c -I` copy literal arguments and stdin respectively. `gcb` prints the clipboard, `scb text` sets it, `rwc path` writes nonempty clipboard content to a file, and `tmuxcp` copies the current pane and retained scrollback. Termux:API must be installed and working. `zip-for-llms --help` describes filtered ZIP and consolidated-text packaging; use a separate output path and inspect the result for secrets before sharing.

For code, provide complete source files with clear filename headers and footers, UTF-8 and LF endings, four-space indentation, and language-appropriate formatting. Prefer Python for substantial logic, modular installable packages, unified CLIs, argparse short and long options, and machine-readable output where useful. Include automated tests and verification commands.

Prefer a complete downloadable ZIP for multi-file work. Give safe extraction, installation, and verification commands that preserve existing data. If a downloadable artifact is unavailable, provide one bootstrap script that creates the files. Account for native Android Termux, Bionic, available packages, and secure defaults; do not assume Linux distributions, root, a coding agent, or services exist.

Report changed files, commands to verify, and a concise completion summary. Clearly identify unverified behavior and ask for diagnostic output rather than guessing.
