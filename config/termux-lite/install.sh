#!/usr/bin/env bash
set -eu
case "${PREFIX:-}" in /data/data/com.termux/files/usr) ;; *) echo 'This installer requires native Termux.' >&2; exit 1;; esac
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
target="$HOME/.local/share/dev-environment/termux-lite"
bin="$HOME/.local/bin"
for path in "$target" "$target/tools" "$target/config" "$target/oh-my-zsh" "$target/plugins" "$target/plugins/zsh-autosuggestions" "$target/plugins/zsh-syntax-highlighting" "$bin" "$HOME/.zshrc"; do
    if [ -L "$path" ]; then echo "Refusing symlink: $path" >&2; exit 1; fi
done
for item in tools/termux_clipboard.py tools/safe_zip_for_llms.py tools/zip_for_llms.py config/zshrc config/tmux.conf AI_INSTRUCTIONS.md; do
    if [ -L "$target/$item" ]; then echo "Refusing symlink: $target/$item" >&2; exit 1; fi
    if [ -e "$target/$item" ] && ! cmp -s "$root/$item" "$target/$item"; then
        echo "Refusing to overwrite changed file: $target/$item" >&2; exit 1
    fi
done
for name in c2c rwc gcb scb otc tmuxcp zip-for-llms; do
    if [ -L "$bin/$name" ]; then echo "Refusing symlink: $bin/$name" >&2; exit 1; fi
    if [ -e "$bin/$name" ] && ! grep -Fqx '# dev-environment termux-lite wrapper' "$bin/$name"; then
        echo "Refusing to overwrite unmanaged command: $bin/$name" >&2; exit 1
    fi
done
pkg install -y zsh git python tmux termux-api fzf zoxide fd ripgrep eza bat tree curl wget openssh unzip zip tar gzip bzip2 xz-utils make clang
mkdir -p "$target/tools" "$target/config" "$bin"
for item in tools/termux_clipboard.py tools/safe_zip_for_llms.py tools/zip_for_llms.py config/zshrc config/tmux.conf AI_INSTRUCTIONS.md; do
    cp "$root/$item" "$target/$item"
done
omz="$target/oh-my-zsh"
if [ ! -d "$omz/.git" ]; then git clone --depth 1 https://github.com/ohmyzsh/ohmyzsh.git "$omz"; fi
for plugin in zsh-autosuggestions zsh-syntax-highlighting; do
    path="$target/plugins/$plugin"
    if [ ! -d "$path/.git" ]; then git clone --depth 1 "https://github.com/zsh-users/$plugin.git" "$path"; fi
done
for name in c2c rwc gcb scb otc tmuxcp; do
    cat > "$bin/$name" <<EOF
#!/usr/bin/env sh
# dev-environment termux-lite wrapper
exec python3 "\$HOME/.local/share/dev-environment/termux-lite/tools/termux_clipboard.py" $name "\$@"
EOF
    chmod +x "$bin/$name"
done
cat > "$bin/zip-for-llms" <<'EOF'
#!/usr/bin/env sh
# dev-environment termux-lite wrapper
exec python3 "$HOME/.local/share/dev-environment/termux-lite/tools/safe_zip_for_llms.py" "$@"
EOF
chmod +x "$bin/zip-for-llms"
line='[ -r "$HOME/.local/share/dev-environment/termux-lite/config/zshrc" ] && source "$HOME/.local/share/dev-environment/termux-lite/config/zshrc"'
touch "$HOME/.zshrc"
if ! grep -Fqx "$line" "$HOME/.zshrc"; then printf '\n%s\n' "$line" >> "$HOME/.zshrc"; fi
echo 'Installed. Start zsh to use Lite; run chsh -s zsh if you want it as your login shell.'
echo 'Install and grant access to the matching Termux:API Android app for clipboard commands.'
