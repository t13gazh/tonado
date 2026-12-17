#!/bin/bash
# Tonado — put the checkout back on the version that last ran, after the
# service failed to start over and over.
#
# The case this covers (PO 2026-12-17): an update installs cleanly, the
# service restarts, and the new code cannot start. Two neighbouring cases are
# deliberately NOT handled here:
#   - an update that fails while it is being applied → rolled back inside the
#     app (SystemService._rollback), no system file involved
#   - a box that does not boot at all → a watchdog problem, out of scope
#
# Who calls it: systemd, via tonado.service's OnFailure=. Nothing else. There
# is no sudoers grant for it, so the service user cannot trigger it.
#
# Why OnFailure fires at the right moment: systemd suppresses OnFailure while
# an auto-restart is still pending (src/core/unit.c, UNIT_NOTIFY_WILL_AUTO_RESTART).
# It therefore runs exactly once — when the restart logic has given up, which
# is when the start rate limit in tonado.service is reached.
#
# The marker /opt/tonado/.update-pending holds the commit that ran before the
# update. SystemService writes it right before the restart and deletes it once
# the new version has served for a while. So a marker present at failure time
# means the update is the prime suspect; no marker means the failure has
# another cause and there is nothing to undo.
#
# Deployed to /usr/local/lib/tonado/rollback.sh (root:root 0755) by
# install.sh, the pi-gen finalize stage and update-system.sh.
#
# Reference: docs/fuer-entwickler/pi-image-architecture.md

set -euo pipefail

INSTALL_DIR="/opt/tonado"
MARKER="$INSTALL_DIR/.update-pending"
UNIT="tonado.service"

log() { echo "rollback: $*"; }

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: rollback.sh must run as root." >&2
    exit 1
fi

if [ "$#" -ne 0 ]; then
    echo "ERROR: rollback.sh takes no arguments (got: $*)." >&2
    exit 1
fi

# Bring the service back up and clear the start counter, whatever we decide
# below. Without this, a box that tripped the limit for an unrelated reason
# (five manual restarts in five minutes also count) would stay dead until
# someone pulls the plug — worse than the endless retrying it replaces.
rearm() {
    systemctl reset-failed "$UNIT" 2>/dev/null || true
    # --no-block: never wait for a job from inside a unit systemd started.
    systemctl --no-block start "$UNIT" 2>/dev/null || true
}

if [ ! -f "$MARKER" ]; then
    log "no pending update — the failed start has another cause, nothing to undo."
    rearm
    exit 0
fi

# The marker sits in the checkout, which belongs to the service user, so its
# content is untrusted input. Anything but a bare commit id is refused.
TARGET="$(tr -d '[:space:]' < "$MARKER" | head -c 64)"
if ! printf '%s' "$TARGET" | grep -qE '^[0-9a-f]{40}$'; then
    log "marker does not contain a commit id — refusing to touch the checkout."
    rm -f "$MARKER"
    rearm
    exit 0
fi

# git runs as the owner of the checkout, never as root: root must not write
# into a directory the service user controls.
OWNER="$(stat -c '%U' "$INSTALL_DIR")"
as_owner() { runuser -u "$OWNER" -- "$@"; }

if ! as_owner git -C "$INSTALL_DIR" cat-file -e "${TARGET}^{commit}" 2>/dev/null; then
    log "commit $TARGET is unknown here — refusing."
    rm -f "$MARKER"
    rearm
    exit 0
fi

HEAD_HASH="$(as_owner git -C "$INSTALL_DIR" rev-parse HEAD)"
if [ "$HEAD_HASH" = "$TARGET" ]; then
    log "already on $TARGET — the update is not what broke the start."
    rm -f "$MARKER"
    rearm
    exit 0
fi

# Only ever move backwards along history that is already checked out. This is
# what keeps the marker from being a way to run arbitrary other code.
if ! as_owner git -C "$INSTALL_DIR" merge-base --is-ancestor "$TARGET" HEAD; then
    log "$TARGET is not an ancestor of HEAD — refusing."
    rm -f "$MARKER"
    rearm
    exit 0
fi

# Dependencies only need repairing when the update changed them.
# Herestring instead of a pipe into grep -q: under `set -o pipefail` a grep
# that leaves at the first match can make the whole pipeline fail through
# SIGPIPE. With git's short output that does not happen in practice (measured),
# but the form below cannot run into it at all.
NEEDS_PIP=0
CHANGED="$(as_owner git -C "$INSTALL_DIR" diff --name-only "$TARGET" HEAD)"
if grep -qx 'pyproject.toml' <<< "$CHANGED"; then
    NEEDS_PIP=1
fi

log "service failed to start after an update — returning to $TARGET (was $HEAD_HASH)"
if ! as_owner git -C "$INSTALL_DIR" reset --hard "$TARGET"; then
    log "ERROR: git reset failed — the checkout is neither old nor new."
    rearm
    exit 1
fi
rm -f "$MARKER"

# -f, not -x: SystemService checks for presence the same way, and a pip that
# exists but cannot be executed should produce an error in the journal rather
# than be skipped in silence.
if [ "$NEEDS_PIP" -eq 1 ] && [ -f "$INSTALL_DIR/.venv/bin/pip" ]; then
    log "dependencies changed with the update — reinstalling them for $TARGET"
    if ! as_owner "$INSTALL_DIR/.venv/bin/pip" install -e "${INSTALL_DIR}[pi]" --quiet; then
        log "WARNING: pip reinstall failed — dependencies may not match $TARGET."
    fi
fi

log "rolled back to $TARGET — starting the service again."
rearm
