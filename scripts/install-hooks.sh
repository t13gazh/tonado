#!/usr/bin/env bash
# Install Tonado's git hooks into the local repo clone.
#
# Git hooks live under .git/hooks/, which is not tracked. We ship the
# actual hook scripts under scripts/hooks/ and point git at them by
# either symlinking or copying into place.
#
# Run once per fresh clone, and again after a hook changes if your clone
# ended up with copies instead of symlinks:
#   bash scripts/install-hooks.sh

set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

mkdir -p .git/hooks

for hook in pre-commit commit-msg; do
  src="scripts/hooks/$hook"
  dst=".git/hooks/$hook"

  if [[ ! -f "$src" ]]; then
    echo "error: $src not found" >&2
    exit 1
  fi

  # Prefer a symlink so updates in scripts/hooks/ propagate automatically.
  # On Windows without symlink support, fall back to a copy -- that copy then
  # goes stale silently, which is why the message says so.
  if ln -sf "../../$src" "$dst" 2>/dev/null; then
    echo "installed: symlink $dst -> $src"
  else
    cp -f "$src" "$dst"
    echo "installed: copy    $dst (from $src) — re-run this script after hook changes"
  fi

  chmod +x "$dst" 2>/dev/null || true
done

echo
echo "Tonado hooks installed:"
echo "  pre-commit  junk files, internal repo name, documentation against code,"
echo "              no new hand-built buttons beside the shared one"
echo "  commit-msg  CHANGELOG entry for feat/fix, internal repo name"
echo
echo "Bypass (rare, with a reason):"
echo "  SKIP_DOC_CHECK=1 / SKIP_JUNK_CHECK=1 / SKIP_PRIVATE_CHECK=1 /"
echo "  SKIP_BUTTON_CHECK=1 git commit ..."
