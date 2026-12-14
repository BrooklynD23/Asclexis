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
# The value git is using NOW, from any scope (system, global, local, worktree, command line), as "<scope><TAB><value>".
eff=$(git -C "$top" config --show-scope --type=path --get core.hooksPath 2>/dev/null || true)
old_scope=${eff%%"$(printf '\t')"*}
old=${eff#*"$(printf '\t')"}
[ -n "$eff" ] || { old_scope=; old=; }

if [ ! -f "$top/scripts/hooks/pre-commit" ]; then
  echo "install_hooks: $top/scripts/hooks/pre-commit is missing; nothing changed." >&2
  exit 1
fi
[ -x "$top/scripts/hooks/pre-commit" ] || chmod +x "$top/scripts/hooks/pre-commit"

mkdir -p "$dir"
cat >"$dir/pre-commit" <<'SHIM'
#!/bin/sh
top=$(git rev-parse --show-toplevel) || { echo "pre-commit: cannot find the work tree; evidence NOT checked, commit refused." >&2; exit 1; }
h=$top/scripts/hooks/pre-commit
[ -e "$h" ] || exit 0 # a branch from before the hook existed: nothing to run
exec sh "$h" "$@" # sh, not the file mode: a hook that lost its execute bit must still run, not be skipped in silence
SHIM
chmod +x "$dir/pre-commit"

if [ -z "$old" ]; then
  where=$common/hooks # git reads .git/hooks only while no hooksPath is set
elif [ "$old" != "$dir" ]; then
  case $old in /*) where=$old ;; *) where=$top/$old ;; esac # a relative value is relative to the work tree
else
  where=
fi
if [ -n "$where" ]; then
  # Setting core.hooksPath here makes git stop reading the folder it read until now: say which hooks go quiet.
  mine=$(find "$where" -maxdepth 1 -type f ! -name '*.sample' 2>/dev/null | sed 's|.*/||' | sort | tr '\n' ' ')
  if [ -n "$mine" ]; then
    echo "install_hooks: WARNING: these hooks in $where (${old_scope:-no hooksPath set} scope) will no longer run in $top: $mine" >&2
  fi
fi

git -C "$top" config --local core.hooksPath "$dir"

if [ -z "$old" ]; then
  echo "install_hooks: core.hooksPath set to $dir in $top (it was not set). Hooks: $(ls "$dir" | tr '\n' ' ')"
elif [ "$old" = "$dir" ]; then
  echo "install_hooks: core.hooksPath was already $dir in $top; shim refreshed."
elif [ "$old_scope" = local ]; then
  echo "install_hooks: core.hooksPath set to $dir in $top (replaced '$old')."
else
  echo "install_hooks: core.hooksPath set to $dir in $top (this clone now overrides the $old_scope value '$old')."
fi
