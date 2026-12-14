#!/bin/sh
# Install the repo's versioned git hooks for THIS clone: point core.hooksPath at scripts/hooks.
# Run it once per clone: scripts/install_hooks.sh. Safe to run again. It does not touch .git/hooks.
set -eu

here=$(cd "$(dirname -- "$0")" && pwd) # the clone that holds this script, whatever the current folder is
top=$(git -C "$here" rev-parse --show-toplevel)
old=$(git -C "$top" config --local --get core.hooksPath || true)

if [ ! -f "$top/scripts/hooks/pre-commit" ]; then
  echo "install_hooks: $top/scripts/hooks/pre-commit is missing; nothing changed." >&2
  exit 1
fi
[ -x "$top/scripts/hooks/pre-commit" ] || chmod +x "$top/scripts/hooks/pre-commit"

git -C "$top" config --local core.hooksPath scripts/hooks

if [ -z "$old" ]; then
  echo "install_hooks: core.hooksPath set to scripts/hooks in $top (it was not set). Hooks: $(ls "$top/scripts/hooks" | tr '\n' ' ')"
elif [ "$old" = "scripts/hooks" ]; then
  echo "install_hooks: core.hooksPath was already scripts/hooks in $top; nothing changed."
else
  echo "install_hooks: core.hooksPath set to scripts/hooks in $top (replaced '$old')."
fi
