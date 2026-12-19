#!/bin/bash -e
# Stage 03: post-install cleanup and wiring
# - Purge build-only apt packages to shrink image
# - Chown repo to pi:pi
# - Symlink repo-shipped systemd units into /etc/systemd/system and enable them
# - Create install marker so system/install.sh short-circuits if a tinkerer runs
#   it later on an image-installed device
#
# Reference: docs/fuer-entwickler/pi-image-architecture.md section 2.6

set -euo pipefail

: "${TONADO_VERSION:?TONADO_VERSION must be set (exported in pi-gen config)}"

on_chroot << EOF
set -euo pipefail

# --- Shrink: drop build-only packages ---
apt-get purge -y python3-dev build-essential libffi-dev
apt-get autoremove -y
apt-get clean
rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb

# --- Ownership ---
# The checkout belongs to pi because the app updates itself with 'git pull'
# as that user. /opt itself stays root-owned, so pi cannot swap the whole
# directory for one of its own.
chown root:root /opt
chmod 755 /opt
chown -R pi:pi /opt/tonado
# web/build is served by nginx and must be world-readable.
chmod -R a+rX /opt/tonado/web/build

# --- Integrity boundary: everything root executes leaves the checkout ---
# The four helpers below run as root (two via sudoers grants, two via
# oneshot units). Kept inside the pi-owned checkout, one appended line in
# any of them would be a root shell for the service user, which is what
# made the sudoers hardening ineffective. update-system.sh refreshes these
# copies after an app update from its own clone of the remote.
install -d -o root -g root -m 755 /usr/local/lib/tonado
for helper in setup-ap.sh apply-audio-overlay.sh firstrun.sh imager-wifi-probe.sh update-system.sh audio-keepalive.sh rollback.sh; do
    if [ ! -f "/opt/tonado/system/\${helper}" ]; then
        echo "ERROR: Expected helper /opt/tonado/system/\${helper} missing from repo." >&2
        exit 1
    fi
    install -o root -g root -m 755 "/opt/tonado/system/\${helper}" "/usr/local/lib/tonado/\${helper}"
done

# --- Systemd units (root-owned copies, never symlinks into the checkout) ---
# A symlinked unit is editable by whoever owns the target, so the units are
# copied. The repo stays the single source of truth; update-system.sh keeps
# the copies in sync.
# Order matters: firstrun runs first, imager-wifi-probe decides AP vs. STA,
# tonado-ap + tonado are the primary services.
for unit in firstrun.service imager-wifi-probe.service tonado.service tonado-ap.service tonado-audio.service tonado-rollback.service; do
    if [ ! -f "/opt/tonado/system/\${unit}" ]; then
        echo "ERROR: Expected unit /opt/tonado/system/\${unit} missing from repo." >&2
        exit 1
    fi
    rm -f "/etc/systemd/system/\${unit}"
    # tonado.service names the service user as %TONADO_USER%; on an image that
    # user is always pi (the flashing guide says "Einstellungen: Nein"). A unit
    # that still held the placeholder would leave the box without a service, so
    # the copy is checked before it counts as installed.
    sed 's/%TONADO_USER%/pi/g' "/opt/tonado/system/\${unit}" \
        > "/etc/systemd/system/.\${unit}.new"
    if grep -q '%TONADO_USER%' "/etc/systemd/system/.\${unit}.new"; then
        echo "ERROR: \${unit} still contains %TONADO_USER% after substitution." >&2
        exit 1
    fi
    chown root:root "/etc/systemd/system/.\${unit}.new"
    chmod 644 "/etc/systemd/system/.\${unit}.new"
    mv -f "/etc/systemd/system/.\${unit}.new" "/etc/systemd/system/\${unit}"
done

# Enable Tonado units. firstrun + imager-wifi-probe are gated by
# ConditionPathExists / Wants so enabling them at image-bake time is safe.
systemctl enable firstrun.service
systemctl enable imager-wifi-probe.service
systemctl enable tonado.service
systemctl enable tonado-ap.service
systemctl enable tonado-audio.service

# --- Hardware group membership for the pi user ---
# The spi/gpio/i2c groups are normally created by raspberrypi-sys-mods udev
# provisioning, but a stage that runs before that (or a minimal base) may not
# have them yet. usermod -aG fails hard on a missing group, which would abort
# this substage under 'set -e'. Create any missing group by name first (udev
# rules reference these groups by name, so a freshly created one still gets the
# device-node ownership), then add pi. tonado.service's SupplementaryGroups
# relies on all four existing.
for grp in audio spi i2c gpio; do
    getent group "\$grp" >/dev/null 2>&1 || groupadd -r "\$grp"
done
usermod -aG audio,spi,i2c,gpio pi
# MPD needs access to pi-owned media dir.
usermod -aG pi mpd || true

# --- Runtime directories ---
# 700: the database here holds the parent PIN, the WiFi password and this
# box's token secret, and mpd is a member of the pi group (above). Only the
# app (as pi) and systemd (as root, for .setup-complete) read this directory.
install -d -o pi -g pi -m 700 /opt/tonado/config
# The parent too: created implicitly it stays root-owned, and the service
# cannot create its podcast folder next to media/.
install -d -o pi -g pi -m 755 /home/pi/tonado
install -d -o pi -g pi -m 755 /home/pi/tonado/media
install -d -o pi -g pi -m 755 /home/pi/tonado/media/.playlists

# --- Install marker ---
# system/install.sh checks /var/lib/tonado/install.done and short-circuits. For
# image-installed devices we want the same guarantee, plus a source tag so we
# can distinguish them in support.
install -d -o root -g root -m 755 /var/lib/tonado
cat > /var/lib/tonado/install.done <<MARKER
Tonado image-installed \$(date -Iseconds)
source=pi-gen
tonado_version=${TONADO_VERSION}
MARKER
chmod 644 /var/lib/tonado/install.done
EOF
