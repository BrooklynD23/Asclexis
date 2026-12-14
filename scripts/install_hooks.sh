#!/bin/sh
# Install the repo's pre-commit hook for THIS clone. Run it once per clone: scripts/install_hooks.sh. Safe to run again.
# It writes a one-line shim into <git common dir>/hc-hooks/ (never versioned, so a branch cannot add hooks to it) and
# points core.hooksPath there. The shim runs the work tree's scripts/hooks/pre-commit if the branch has one. Pointing
# core.hooksPath at scripts/hooks itself would make git run any hook a PR branch puts in that folder (post-checkout...).
set -eu

here=$(cd "$(dirname -- "$0")" && pwd) # the clone that holds this script, whatever the current folder is
top=$(git -C "$here" rev-parse --show-toplevel)
common=$(cd "$top" && cd "$(git rev-parse --git-common-dir)" && pwd -P) # the shared .git, also from a linked worktree
dir=$common/hc-hooks
old=$(git -C "$top" config --local --get core.hooksPath || true)

if [ ! -f "$top/scripts/hooks/pre-commit" ]; then
  echo "install_hooks: $top/scripts/hooks/pre-commit is missing; nothing changed." >&2
  exit 1
fi
[ -x "$top/scripts/hooks/pre-commit" ] || chmod +x "$top/scripts/hooks/pre-commit"

mkdir -p "$dir"
cat >"$dir/pre-commit" <<'SHIM'
#!/bin/sh
h="$(git rev-parse --show-toplevel)/scripts/hooks/pre-commit"
[ -x "$h" ] || exit 0
exec "$h" "$@"
SHIM
chmod +x "$dir/pre-commit"

if [ -z "$old" ]; then
  # git ignores .git/hooks once core.hooksPath is set: say which of the user's own hooks stop running.
  mine=$(find "$common/hooks" -maxdepth 1 -type f ! -name '*.sample' 2>/dev/null | sed 's|.*/||' | sort | tr '\n' ' ')
  if [ -n "$mine" ]; then
    echo "install_hooks: WARNING: these hooks in $common/hooks will no longer run (git ignores that folder once core.hooksPath is set): $mine" >&2
  fi
fi

git -C "$top" config --local core.hooksPath "$dir"

if [ -z "$old" ]; then
  echo "install_hooks: core.hooksPath set to $dir in $top (it was not set). Hooks: $(ls "$dir" | tr '\n' ' ')"
elif [ "$old" = "$dir" ]; then
  echo "install_hooks: core.hooksPath was already $dir in $top; shim refreshed."
else
  echo "install_hooks: core.hooksPath set to $dir in $top (replaced '$old')."
fi
