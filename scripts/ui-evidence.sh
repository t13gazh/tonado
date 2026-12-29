#!/usr/bin/env bash
# Records the evidence that .claude/hooks/ui-gate-stop.sh asks for.
# usage: bash scripts/ui-evidence.sh "<expert: agent/skill that was asked>" "<screenshot.png>"
set -euo pipefail
expert="${1:-}"; png="${2:-}"
[[ -n "$expert" ]] || { echo "expert missing" >&2; exit 2; }
[[ -f "$png" ]] || { echo "screenshot not found: $png" >&2; exit 2; }
# A PNG starts with 0x89 'PNG'; a renamed text file is not a look at anything.
[[ "$(head -c 4 "$png" | tail -c 3)" == "PNG" ]] || { echo "not a PNG: $png" >&2; exit 2; }
root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
printf 'expert=%s\nscreenshot=%s\n' "$expert" "$png" > "$root/.claude/.ui-evidence"
echo "evidence written"
