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
# The branch boxes update from. SystemService.UPDATE_BRANCH names the same one
# (a test keeps them equal). `main` is the working state and never reaches a
# box; `release` only moves forward, via tools/release.py.
REF="release"

LIB_DIR="/usr/local/lib/tonado"
UNIT_DIR="/etc/systemd/system"
HELPERS=(setup-ap.sh apply-audio-overlay.sh firstrun.sh imager-wifi-probe.sh update-system.sh audio-keepalive.sh rollback.sh)
UNITS=(firstrun.service imager-wifi-probe.service tonado.service tonado-ap.service tonado-audio.service tonado-rollback.service)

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
         polkit.d/40-tonado-networkmanager.rules nginx/tonado.conf; do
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

# This script's own copy decides which helpers and units exist (the arrays
# above), so a release that adds one is only half installed by the old copy.
# Note whether this run replaces the copy, and run the new one afterwards.
SELF_CHANGED=0
cmp -s "$SRC/update-system.sh" "$LIB_DIR/update-system.sh" || SELF_CHANGED=1

for f in "${HELPERS[@]}"; do
    # Temp name + rename: a script bash is still reading is never rewritten.
    install -o root -g root -m 755 "$SRC/$f" "$LIB_DIR/.$f.new"
    mv -f "$LIB_DIR/.$f.new" "$LIB_DIR/$f"
done

for u in "${UNITS[@]}"; do
    # Real copies, never symlinks into the checkout: a symlinked unit is
    # editable by whoever owns the target.
    #
    # tonado.service names the service user as %TONADO_USER%. Before that
    # placeholder existed this file said "pi" outright, so an app update
    # overwrote the unit install.sh had generated for a differently named user
    # and left the box with a service it could not start. The name comes from
    # the owner of the installation, never from an argument, same as sudoers
    # above. A copy that still held the placeholder would be just as dead, so
    # it is checked before it replaces the running unit.
    sed "s/%TONADO_USER%/${TONADO_USER}/g" "$SRC/$u" > "$UNIT_DIR/.$u.new"
    if grep -q '%TONADO_USER%' "$UNIT_DIR/.$u.new"; then
        rm -f "$UNIT_DIR/.$u.new"
        echo "ERROR: $u still contains %TONADO_USER% — aborting, unit untouched." >&2
        exit 1
    fi
    chown root:root "$UNIT_DIR/.$u.new"
    chmod 644 "$UNIT_DIR/.$u.new"
    rm -f "$UNIT_DIR/$u"
    mv -f "$UNIT_DIR/.$u.new" "$UNIT_DIR/$u"
done

install -o root -g root -m 0440 "$SUDOERS_TMP" /etc/sudoers.d/tonado
install -o root -g root -m 0644 "$SRC/polkit.d/40-tonado-networkmanager.rules" \
    /etc/polkit-1/rules.d/40-tonado-networkmanager.rules

# MPD resumes its saved state at boot, with the saved volume, seconds before
# Tonado applies the startup volume. restore_paused keeps the box silent until
# someone starts something. Takes effect at the next MPD start; no restart here,
# that would cut running music.
if [ -f /etc/mpd.conf ] && ! grep -q '^restore_paused' /etc/mpd.conf; then
    sed -i '/^state_file/a restore_paused      "yes"' /etc/mpd.conf
fi

# The nginx site. Until now nothing refreshed it after an installation, so a
# correction to it only ever reached a box through a new image. It is read by
# root, so it comes from this clone and never from the checkout.
NGINX_SITE=/etc/nginx/sites-available/tonado
NGINX_LINK=/etc/nginx/sites-enabled/tonado
if [ ! -d /etc/nginx/sites-available ]; then
    # No nginx on this box. Everything above is already installed, and
    # `set -e` would end the run here, before daemon-reload.
    echo "No nginx here — site skipped."
elif [ -f "$NGINX_SITE" ] && [ -e "$NGINX_LINK" ] \
     && cmp -s "$SRC/nginx/tonado.conf" "$NGINX_SITE"; then
    echo "nginx site unchanged."
else
    NGINX_BACKUP="$WORK_DIR/nginx-site.previous"
    if [ -f "$NGINX_SITE" ]; then
        cp -p "$NGINX_SITE" "$NGINX_BACKUP"
    fi
    install -o root -g root -m 644 "$SRC/nginx/tonado.conf" "$NGINX_SITE"
    # Without the link nginx never reads this file: `nginx -t` would then test
    # a configuration the candidate is not part of, pass, and the new rule
    # would never reach the box while this script reports success. Both
    # install paths create the link; nothing kept it.
    ln -sf "$NGINX_SITE" "$NGINX_LINK"
    # nginx -t reads the whole configuration, so the candidate has to be in
    # place to be testable. Put the previous one back if it does not hold —
    # a box that answers with the old site beats a box with no web server.
    if nginx -t >/dev/null 2>&1; then
        systemctl reload nginx || systemctl restart nginx || true
        echo "OK: nginx site refreshed from ${REF}."
    elif [ -f "$NGINX_BACKUP" ]; then
        cp -p "$NGINX_BACKUP" "$NGINX_SITE"
        echo "ERROR: new nginx site fails nginx -t — previous one restored." >&2
    else
        rm -f "$NGINX_SITE"
        echo "ERROR: new nginx site fails nginx -t — removed again." >&2
    fi
fi

# Boxes installed before the settings directory was created with 700 still
# have it world-readable (755, database 644) — and the mpd user is a member of
# the service user's group, so any other program on the box reads the parent
# PIN hash, the WiFi password and this box's token secret. New installations
# and new images already get 700/600; nothing ever tightened the existing ones.
#
# Links are skipped, never followed: /opt/tonado belongs to the service user,
# and a chmod through a link would be root relaxing a file of that user's
# choosing.
CONFIG_DIR=/opt/tonado/config
if [ -L "$CONFIG_DIR" ]; then
    echo "WARNING: $CONFIG_DIR is a link — permissions left untouched." >&2
elif [ -d "$CONFIG_DIR" ]; then
    chmod 700 "$CONFIG_DIR"
    for name in tonado.db tonado.db-wal tonado.db-shm; do
        if [ -f "$CONFIG_DIR/$name" ] && [ ! -L "$CONFIG_DIR/$name" ]; then
            chmod 600 "$CONFIG_DIR/$name"
        fi
    done
    echo "OK: settings directory is private (700, database 600)."
fi

systemctl daemon-reload
# A unit that is new with this update is not enabled yet. Active after reboot.
systemctl enable tonado-audio.service
echo "OK: root-owned files refreshed from ${REF}."

# Second pass with the new copy. It clones again and finds nothing left to
# replace, so it never loops: it only re-runs while the copy keeps changing.
if [ "$SELF_CHANGED" -eq 1 ]; then
    echo "update-system.sh itself changed - running the new copy."
    cleanup
    trap - EXIT
    exec "$LIB_DIR/update-system.sh"
fi
