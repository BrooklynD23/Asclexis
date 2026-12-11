#!/usr/bin/env bash
# win_check_batch.sh - build the weekly owner Windows-check branch (queue row WIN-CHECK-WEEKLY).
#
#   scripts/win_check_batch.sh <yyyy-ww> <pr>:<head-sha> [<pr>:<head-sha> ...]
#
# Run by L0 on WSL from the repository. It creates wincheck/<yyyy-ww> from origin/main, merges each
# PR head with --no-ff in the order given, and pushes the branch. It works in a throwaway worktree,
# so the checkout it is run from is never switched or edited, and it writes no file in the repo:
# the checklist goes to stdout only.
#
# It refuses, before anything is created:
#   - a PR that is not OPEN (asked of `gh`);
#   - a PR whose head is not the full 40-hex SHA L0 pinned (the head moved);
#   - a PR that changes anything under .github/workflows/;
#   - a week whose branch already exists locally or on origin (never overwritten or re-pushed).
# On the first merge conflict it stops with "CONFLICT PR #<n>", resolves nothing and pushes nothing.
#
# Exit codes: 0 pushed, 1 refused or conflict, 2 usage.
set -euo pipefail

usage() {
    echo "usage: win_check_batch.sh <yyyy-ww> <pr>:<40-hex head sha> [<pr>:<40-hex head sha> ...]" >&2
    [ $# -eq 0 ] || echo "  $*" >&2
    exit 2
}
refuse() { echo "REFUSED $*" >&2; exit 1; }

[ $# -ge 2 ] || usage
week=$1; shift
[[ $week =~ ^[0-9]{4}-(0[1-9]|[1-4][0-9]|5[0-3])$ ]] || usage "week must be <yyyy-ww>, for example 2026-50; got '$week'"
prs=(); shas=()
for arg in "$@"; do
    [[ $arg =~ ^([1-9][0-9]*):([0-9a-f]{40})$ ]] || usage "each PR needs its pinned full head SHA; got '$arg'"
    prs+=("${BASH_REMATCH[1]}"); shas+=("${BASH_REMATCH[2]}")
done

branch="wincheck/$week"
root=$(git rev-parse --show-toplevel)
cd "$root"
command -v gh >/dev/null || refuse "batch: gh is not on PATH, so PR state cannot be read"

tmp=""; pushed=0
cleanup() {
    for pr in "${prs[@]}"; do git update-ref -d "refs/wincheck-tmp/pr-$pr" 2>/dev/null || true; done
    if [ -n "$tmp" ]; then
        rm -rf "$tmp"
        git worktree prune
        git branch -q -D "$branch" 2>/dev/null || true   # local copy only; origin keeps a pushed branch
    fi
}
trap cleanup EXIT

git fetch -q --no-tags origin main
if git show-ref --verify -q "refs/heads/$branch" || git ls-remote --exit-code --heads origin "$branch" >/dev/null; then
    refuse "batch: $branch already exists; it is never overwritten. Use a new week or ask the owner."
fi

# Every PR is checked before the branch exists.
for i in "${!prs[@]}"; do
    pr=${prs[$i]}; want=${shas[$i]}
    state=$(gh pr view "$pr" --json state -q .state) || refuse "PR #$pr: gh could not read its state"
    [ "$state" = OPEN ] || refuse "PR #$pr: state is $state, not OPEN"
    git fetch -q --no-tags origin "+refs/pull/$pr/head:refs/wincheck-tmp/pr-$pr" \
        || refuse "PR #$pr: could not fetch refs/pull/$pr/head"
    got=$(git rev-parse "refs/wincheck-tmp/pr-$pr")
    [ "$got" = "$want" ] || refuse "PR #$pr: head moved; pinned $want, now $got. Re-review and re-pin."
    changed=$(git diff --name-only "origin/main...$got" -- .github/workflows/)
    [ -z "$changed" ] || refuse "PR #$pr: changes .github/workflows/ ($(echo "$changed" | tr '\n' ' '))"
done

base=$(git rev-parse origin/main)
tmp=$(mktemp -d)
git worktree add -q --no-track -b "$branch" "$tmp/wt" "$base"
for i in "${!prs[@]}"; do
    pr=${prs[$i]}; sha=${shas[$i]}
    if ! git -C "$tmp/wt" merge -q --no-ff --no-edit -m "wincheck $week: merge PR #$pr ($sha)" "$sha" >&2; then
        if [ -n "$(git -C "$tmp/wt" diff --name-only --diff-filter=U)" ]; then
            echo "CONFLICT PR #$pr: does not merge onto $branch after the PRs before it. Nothing pushed; the PR goes back to its row." >&2
            exit 1
        fi
        refuse "PR #$pr: git merge failed without a conflict (see above). Nothing pushed."
    fi
done
git -C "$tmp/wt" push -q origin "$branch:refs/heads/$branch"
head=$(git -C "$tmp/wt" rev-parse HEAD)

echo "# Windows check batch $week"
echo
echo "- branch: \`$branch\` at \`$head\` (pushed to origin)"
echo "- base: origin/main \`$base\`"
for i in "${!prs[@]}"; do echo "- merged PR #${prs[$i]} at \`${shas[$i]}\`"; done
echo
echo "Owner, on Windows, from the run folder (dry run first):"
echo
echo "    powershell -ExecutionPolicy Bypass -File scripts\\win_check_batch.ps1 -Week $week -Rows <queue row ids, comma separated> -WhatIf"
echo "    powershell -ExecutionPolicy Bypass -File scripts\\win_check_batch.ps1 -Week $week -Rows <queue row ids, comma separated>"
