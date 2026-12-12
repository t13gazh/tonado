#!/bin/bash
# Tonado — refresh the root-owned side of an installation.
#
# Why this exists:
#   The repo checkout (/opt/tonado) belongs to the service user, because the
#   app updates itself with `git pull` as that user. Everything that root
#   executes — the four helper scripts behind the sudoers grants and the four
#   systemd units — must therefore NOT be read from that checkout: a single
#   writable line in setup-ap.sh would otherwise be a free root shell.
#   The installer copies those files to root-owned locations instead, and this
#   script is what keeps those copies current after an app update.
#
#   It deliberately does not read /opt/tonado. It fetches its own shallow
#   clone from the official remote, so the content it installs as root never
#   passes through a service-user-writable path.
#
# Deployed to /usr/local/lib/tonado/update-system.sh (root:root 0755) and
# invoked by SystemService after a successful app update via:
#   sudo /usr/local/lib/tonado/update-system.sh    (fixed argv, no arguments)
#
# Reference: docs/fuer-entwickler/pi-image-architecture.md

set -euo pipefail

REMOTE="https://github.com/t13gazh/tonado.git"
# Alpha update model: the app pulls the default branch, so the root-owned side
# tracks the same branch. Switch this to a tag once releases drive updates.
REF="main"

LIB_DIR="/usr/local/lib/tonado"
UNIT_DIR="/etc/systemd/system"
HELPERS=(setup-ap.sh apply-audio-overlay.sh firstrun.sh imager-wifi-probe.sh update-system.sh audio-keepalive.sh)
UNITS=(firstrun.service imager-wifi-probe.service tonado.service tonado-ap.service tonado-audio.service)

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: update-system.sh must run as root." >&2
    exit 1
fi

if [ "$#" -ne 0 ]; then
    echo "ERROR: update-system.sh takes no arguments (got: $*)." >&2
    exit 1
fi

WORK_DIR="$(mktemp -d /tmp/tonado-system-update.XXXXXX)"
chmod 700 "$WORK_DIR"
cleanup() { rm -rf "$WORK_DIR"; }
trap cleanup EXIT

echo "Fetching ${REF} from ${REMOTE} ..."
if ! git clone --quiet --depth 1 --branch "$REF" "$REMOTE" "$WORK_DIR/tonado"; then
    echo "ERROR: clone failed — root-owned files left untouched." >&2
    exit 1
fi
SRC="$WORK_DIR/tonado/system"

# Fail before changing anything if the clone is incomplete.
for f in "${HELPERS[@]}" "${UNITS[@]}" sudoers.d/tonado \
         polkit.d/40-tonado-networkmanager.rules; do
    if [ ! -f "$SRC/$f" ]; then
        echo "ERROR: $f missing from ${REF} — aborting, nothing changed." >&2
        exit 1
    fi
done

# sudoers first: an invalid drop-in locks the service user out of sudo, so
# validate the candidate file before it goes live. %TONADO_USER% is replaced
# with the owner of the existing installation, not with a passed-in name.
TONADO_USER="$(stat -c '%U' /opt/tonado 2>/dev/null || echo pi)"
SUDOERS_TMP="$WORK_DIR/sudoers-tonado"
sed "s/%TONADO_USER%/${TONADO_USER}/g" "$SRC/sudoers.d/tonado" > "$SUDOERS_TMP"
if ! visudo -cf "$SUDOERS_TMP" >/dev/null; then
    echo "ERROR: new sudoers drop-in is invalid — aborting, nothing changed." >&2
    exit 1
fi

install -d -o root -g root -m 755 "$LIB_DIR"
for f in "${HELPERS[@]}"; do
    install -o root -g root -m 755 "$SRC/$f" "$LIB_DIR/$f"
done

for u in "${UNITS[@]}"; do
    # Real copies, never symlinks into the checkout: a symlinked unit is
    # editable by whoever owns the target.
    rm -f "$UNIT_DIR/$u"
    install -o root -g root -m 644 "$SRC/$u" "$UNIT_DIR/$u"
done

install -o root -g root -m 0440 "$SUDOERS_TMP" /etc/sudoers.d/tonado
install -o root -g root -m 0644 "$SRC/polkit.d/40-tonado-networkmanager.rules" \
    /etc/polkit-1/rules.d/40-tonado-networkmanager.rules

systemctl daemon-reload
# A unit that is new with this update is not enabled yet. Active after reboot.
systemctl enable tonado-audio.service
echo "OK: root-owned files refreshed from ${REF}."
