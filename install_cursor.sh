#!/usr/bin/env bash
set -e errexit

# Cursor has no CLI for plugins: symlink local plugins into ~/.cursor/plugins/local
# and reload the window (Developer: Reload Window).
DEST="$HOME/.cursor/plugins/local"
mkdir -p "$DEST"

echo "Linking plugins on Cursor"
for plugin in programming-skills java python node frontend devops docs architecture workflow; do
  ln -sfn "$PWD/plugins/$plugin" "$DEST/$plugin"
done
