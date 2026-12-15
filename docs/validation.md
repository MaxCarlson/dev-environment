# Installer validation contract

Candidate revision: obtain the exact checkout SHA with `git rev-parse HEAD`. The Termux archive is local-only; obtain its checksum from `dist/termux-lite.zip.sha256` and retain both the archive and checksum with the tested revision. Do not publish the archive without authorization.

The general entry points default to preview. Success is exit 0, invalid arguments or selection conflicts exit 2, and unsupported execution and operational failures return nonzero. The only implemented execution route is `bash install-termux.sh -p lite -x`. Other profiles and platforms are previews, not supported installations. No normal profile includes integration-lab.

Build with `python build-release.py`. In a disposable native Termux guest, unpack the archive into an empty directory and run `bash termux-lite/install.sh`. Run the same command again for reinstall qualification. The installer installs native packages and modifies that guest's `.zshrc` and user-local files. Do not run it against production without separate approval. A matching Termux:API Android app and permission are required to test clipboard behavior. Record command output and exit status; installation and clipboard tests are not yet qualified.

After installation, start a new zsh and check `command -v c2c rwc gcb scb otc tmuxcp zip-for-llms tmux fzf zoxide fd rg eza bat tree`. Test clipboard round trips and failed or empty reads with disposable files. Verify `otc sh -c 'echo stdout; echo stderr >&2; exit 7'` captures both streams and returns 7. Verify project packaging with `zip-for-llms --help` and a disposable sample project; do not include private files. Inspect `.zshrc`, local commands, and managed files before and after reinstall for unwanted changes.

For source-level tests on a non-Windows test host, run `python -m pytest -q tests`. On Windows, run the selection through Toolkit's qualified headless managed validation boundary, including its scoped subprocess hook. The upstream packaging tests are `upstream/scripts/pyscripts/tests/zip_for_llms_test.py`; their dependencies and platform applicability must be checked before execution. Desktop Python tests do not prove native Android behavior.

At scripts revision `632eedb17ec628d3083c8d867febfd9e01a90684`, the Windows-hosted non-analysis upstream selection (`-k 'not gemini and not analysis'`) passed 42 tests with five deselected. `test_zip_with_flatten_and_name_by_path` emitted a duplicate `folder_structure.txt` ZIP-entry warning; inspect flattened archives and avoid relying on that mode until the upstream behavior is resolved. This observation does not qualify native Termux.

The Windows profile-preservation helper is not yet connected to an installer. Its focused temporary-file tests cover idempotence, conflicting markers, UTF-8, CRLF, hardlinks, and an explicitly configured Windows DACL. These tests do not establish an installed or interactive PowerShell profile.
