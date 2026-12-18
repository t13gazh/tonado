#!/bin/bash
# Tonado installation script for Raspberry Pi
# Usage: curl -sSL https://raw.githubusercontent.com/t13gazh/tonado/main/system/install.sh | sudo bash
#
# Re-running the script on an already-installed box is safe but short-circuits
# by default. Pass --force (or --reinstall) to run every step again.
# Override HifiBerry overlay variant:
#   sudo HIFIBERRY_OVERLAY=hifiberry-dacplus bash install.sh

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

TONADO_DIR="/opt/tonado"
TONADO_USER="${SUDO_USER:-pi}"
MEDIA_DIR="/home/${TONADO_USER}/tonado/media"
# Next to the program, not in the home directory: the image puts it here, the
# systemd units look for /opt/tonado/config/.setup-complete by absolute path,
# and wifi_service.py writes that marker to the same absolute path. With the
# old value a box installed by script kept its database in the home directory
# while the marker landed in /opt/tonado/config — one thing in two places, for
# no reason anyone could name.
CONFIG_DIR="${TONADO_DIR}/config"
INSTALL_MARKER="/var/lib/tonado/install.done"

# Which HifiBerry overlay to write into config.txt. Default covers the
# common MiniAmp / plain DAC. Set HIFIBERRY_OVERLAY=hifiberry-dacplus (or
# hifiberry-amp, hifiberry-digi etc.) to match Amp2/DAC+ boards.
HIFIBERRY_OVERLAY="${HIFIBERRY_OVERLAY:-hifiberry-dac}"

FORCE_REINSTALL=false
for arg in "$@"; do
    case "$arg" in
        --force|--reinstall)
            FORCE_REINSTALL=true
            ;;
    esac
done

echo "=== Tonado Installation ==="
echo "User: $TONADO_USER"
echo ""

# Check if running as root
if [ "$(id -u)" -ne 0 ]; then
    echo "Bitte als root ausführen: sudo bash install.sh"
    exit 1
fi

# Check if user exists
if ! id "$TONADO_USER" &>/dev/null; then
    echo "FEHLER: Benutzer '$TONADO_USER' existiert nicht."
    echo "Bitte im Raspberry Pi Imager den Benutzernamen 'pi' setzen."
    exit 1
fi

# Short-circuit re-runs unless the user explicitly asked for them.
# The marker is written at the very end, so partial installs never
# create it — they retry automatically on the next run.
if [ -f "$INSTALL_MARKER" ] && [ "$FORCE_REINSTALL" = false ]; then
    echo "Tonado ist bereits installiert ($(cat "$INSTALL_MARKER"))."
    echo "Für eine erneute Installation: sudo bash install.sh --force"
    echo "Für ein Update: über die App (Einstellungen → System) oder git pull."
    exit 0
fi

# Retry wrapper for apt steps. A shaky WLAN during first-boot on the
# captive-portal path easily breaks a single apt-get update; retrying
# with a short pause is enough for almost every real-world case.
apt_retry() {
    local tries=3
    local attempt=1
    while [ "$attempt" -le "$tries" ]; do
        if "$@"; then
            return 0
        fi
        echo "  Versuch $attempt/$tries fehlgeschlagen — warte 5 s..."
        sleep 5
        attempt=$((attempt + 1))
    done
    echo "  FEHLER: '$*' nach $tries Versuchen nicht erfolgreich."
    return 1
}

# Detect Pi model (warn if not a Pi, but continue)
PI_MODEL="unbekannt"
if [ -f /proc/device-tree/model ]; then
    PI_MODEL=$(tr -d '\0' < /proc/device-tree/model)
    echo "Pi-Modell: $PI_MODEL"
else
    echo "HINWEIS: Kein Raspberry Pi erkannt — Installation wird fortgesetzt (Test-Modus)."
fi

NEEDS_REBOOT=false

echo "[1/11] System-Pakete installieren..."
apt_retry apt-get update -qq
apt_retry apt-get install -y -qq \
    python3 python3-venv python3-pip \
    mpd mpc \
    hostapd dnsmasq \
    nginx \
    git \
    i2c-tools spi-tools \
    avahi-daemon

echo "[2/11] Verzeichnisse erstellen..."
mkdir -p "$TONADO_DIR"
mkdir -p "$MEDIA_DIR" "$MEDIA_DIR/.playlists"
chown -R "$TONADO_USER:$TONADO_USER" "/home/${TONADO_USER}/tonado"
# $CONFIG_DIR is NOT created here: it lives inside $TONADO_DIR, and git clone
# refuses a destination that is not empty. It is created after the clone.

echo "[3/11] Tonado installieren..."
if [ -d "${TONADO_DIR}/.git" ]; then
    cd "$TONADO_DIR"
    git fetch origin main
    git reset --hard origin/main
else
    git clone https://github.com/t13gazh/tonado.git "$TONADO_DIR"
fi

# Only now, with the checkout in place: see the note in step 2.
#
# Everything below treats these paths as untrusted, because they are: the
# checkout belongs to the service user, and so does the old home directory. On
# a re-run (--force is a documented path) that user decides what is there. A
# symbolic link would turn the next two commands into root handing one of its
# own files to that user — /usr/local/lib/tonado, for instance, which exists
# root-owned precisely so a sudo-granted helper cannot be rewritten.
if [ -L "$CONFIG_DIR" ]; then
    echo "FEHLER: $CONFIG_DIR ist eine Verknüpfung. Bitte entfernen und erneut ausführen." >&2
    exit 1
fi
# install -d does directory, owner and mode in one step. The owner matters at
# once, not only at the recursive chown at the end of this script: the service
# is restarted long before that and cannot create its database in a root-owned
# directory. 700, because this directory holds the parent PIN, the WiFi
# password and this box's token secret, and the mpd user is a member of the
# service user's group.
install -d -o "$TONADO_USER" -g "$TONADO_USER" -m 700 "$CONFIG_DIR"

# A box installed by an older version of this script kept its database in the
# home directory. Nobody is known to have one, but this repository is public,
# so move it instead of silently starting from an empty database. Only when
# there is nothing at the new place — never overwrite.
OLD_CONFIG_DIR="/home/${TONADO_USER}/tonado/config"
OLD_DB="$OLD_CONFIG_DIR/tonado.db"
if [ -f "$OLD_DB" ] && [ ! -L "$OLD_DB" ] \
   && [ ! -e "$CONFIG_DIR/tonado.db" ] && [ ! -L "$CONFIG_DIR/tonado.db" ]; then
    echo "  Datenbank aus $OLD_CONFIG_DIR nach $CONFIG_DIR verschoben."
    mv "$OLD_DB" "$CONFIG_DIR/tonado.db"
    # The write-ahead log and its index belong to that database.
    # An if, not `[ -f x ] && mv`: as the last command in the loop body a
    # false test returns 1, and `set -e` would end the installation here.
    for suffix in -wal -shm; do
        if [ -f "$OLD_CONFIG_DIR/tonado.db$suffix" ] \
           && [ ! -L "$OLD_CONFIG_DIR/tonado.db$suffix" ]; then
            mv "$OLD_CONFIG_DIR/tonado.db$suffix" "$CONFIG_DIR/tonado.db$suffix"
        fi
    done
    # Named files, not a glob, and -h so no link is ever followed: a glob here
    # takes whatever the service user put in the directory in the meantime.
    for name in tonado.db tonado.db-wal tonado.db-shm; do
        if [ -f "$CONFIG_DIR/$name" ] && [ ! -L "$CONFIG_DIR/$name" ]; then
            chown -h "$TONADO_USER:$TONADO_USER" "$CONFIG_DIR/$name"
            chmod 600 "$CONFIG_DIR/$name"
        fi
    done
fi

cd "$TONADO_DIR"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -e ".[pi]" -q

# Add user to hardware groups
usermod -aG audio,spi,i2c,gpio "$TONADO_USER" 2>/dev/null || true

echo "[4/11] Audio konfigurieren..."
BOOT_CONFIG="/boot/firmware/config.txt"
[ ! -f "$BOOT_CONFIG" ] && BOOT_CONFIG="/boot/config.txt"

# Detect HifiBerry MiniAmp via I2S device tree
HIFIBERRY_DETECTED=false
if grep -q "hifiberry" /proc/device-tree/soc/sound/compatible 2>/dev/null; then
    HIFIBERRY_DETECTED=true
elif aplay -l 2>/dev/null | grep -qi "hifiberry"; then
    HIFIBERRY_DETECTED=true
elif grep -q "dtoverlay=hifiberry-dac" "$BOOT_CONFIG" 2>/dev/null; then
    HIFIBERRY_DETECTED=true
fi

if [ "$HIFIBERRY_DETECTED" = true ]; then
    echo "  HifiBerry erkannt — I2S-Audio wird konfiguriert (Overlay: ${HIFIBERRY_OVERLAY})."
    # Idempotent: match any hifiberry-* overlay, not only the exact
    # overlay we're about to write. Prevents duplicate lines if the
    # user re-ran the script with a different HIFIBERRY_OVERLAY.
    if ! grep -qE "^dtoverlay=hifiberry-" "$BOOT_CONFIG"; then
        sed -i 's/^dtparam=audio=on/#dtparam=audio=on/' "$BOOT_CONFIG"
        echo "" >> "$BOOT_CONFIG"
        echo "# Tonado: HifiBerry (${HIFIBERRY_OVERLAY})" >> "$BOOT_CONFIG"
        echo "dtoverlay=${HIFIBERRY_OVERLAY}" >> "$BOOT_CONFIG"
        echo "gpio=25=op,dh" >> "$BOOT_CONFIG"
        NEEDS_REBOOT=true
    else
        echo "  HifiBerry-Overlay bereits in $BOOT_CONFIG eingetragen — keine Änderung."
    fi
else
    echo "  Kein HifiBerry erkannt — Onboard-Audio wird verwendet."
    echo "  (HifiBerry kann später über die Einstellungen aktiviert werden.)"
    # Ensure onboard audio is enabled
    if grep -q "^#dtparam=audio=on" "$BOOT_CONFIG"; then
        sed -i 's/^#dtparam=audio=on/dtparam=audio=on/' "$BOOT_CONFIG"
        NEEDS_REBOOT=true
    fi
fi

echo "[5/11] MPD konfigurieren..."
cat > /etc/mpd.conf <<MPD
music_directory     "$MEDIA_DIR"
playlist_directory  "$MEDIA_DIR/.playlists"
db_file             "/var/lib/mpd/database"
log_file            "syslog"
pid_file            "/run/mpd/pid"
state_file          "/var/lib/mpd/state"
restore_paused      "yes"
sticker_file        "/var/lib/mpd/sticker.sql"

bind_to_address     "localhost"
port                "6600"

auto_update         "yes"

audio_output {
    type            "alsa"
    name            "Tonado Audio"
    device          "default"
    mixer_type      "software"
}

audio_output {
    type            "httpd"
    name            "Browser"
    encoder         "lame"
    port            "8090"
    bitrate         "128"
    format          "44100:16:2"
    # always_on keeps the encoder running across track/codec transitions,
    # so the browser-side proxy connection stays valid when tracks change
    # or when the codec (e.g. OGG podcast → MP3 file) switches.
    always_on       "yes"
    tags            "yes"
}
MPD

chown -R mpd:audio /var/lib/mpd
# Allow MPD to read media files
usermod -aG "$TONADO_USER" mpd 2>/dev/null || true
chmod 750 "$MEDIA_DIR"
systemctl enable mpd
systemctl restart mpd || true

echo "[6/11] Hardware-Interfaces prüfen..."

# OnOff SHIM support (GPIO 17 = button, GPIO 4 = power-off)
# gpio-shutdown: kernel watches GPIO 17 for button press → triggers shutdown
# gpio-poweroff: kernel pulls GPIO 4 LOW after halt → SHIM cuts power
if ! grep -q "dtoverlay=gpio-shutdown" "$BOOT_CONFIG"; then
    echo "" >> "$BOOT_CONFIG"
    echo "# Tonado: OnOff SHIM (GPIO 17 = button, GPIO 4 = power-off)" >> "$BOOT_CONFIG"
    echo "dtoverlay=gpio-shutdown,gpio_pin=17,active_low=1" >> "$BOOT_CONFIG"
    echo "dtoverlay=gpio-poweroff,gpiopin=4,active_low=1" >> "$BOOT_CONFIG"
    echo "  OnOff SHIM: gpio-shutdown (GPIO 17) + gpio-poweroff (GPIO 4) aktiviert."
    NEEDS_REBOOT=true
else
    echo "  OnOff SHIM: bereits konfiguriert."
fi

# Status LED on GPIO 23, lit while the box has power
if ! grep -q "^gpio=23=" "$BOOT_CONFIG"; then
    echo "" >> "$BOOT_CONFIG"
    echo "# Tonado: status LED on GPIO 23, lit while the box has power" >> "$BOOT_CONFIG"
    echo "gpio=23=op,dh" >> "$BOOT_CONFIG"
    echo "  Status-LED: GPIO 23 eingeschaltet."
    NEEDS_REBOOT=true
fi

# Check for USB RFID reader (works without SPI/I2C)
USB_RFID=false
for hidraw in /dev/hidraw*; do
    [ -e "$hidraw" ] && USB_RFID=true && break
done

if [ "$USB_RFID" = true ]; then
    echo "  USB RFID-Reader erkannt — SPI/I2C für RFID nicht nötig."
else
    echo "  Kein USB RFID-Reader erkannt — SPI + I2C werden aktiviert."
fi

# Enable SPI (for RC522 RFID) — always enable, costs nothing
if grep -q "^dtparam=spi=on" "$BOOT_CONFIG"; then
    echo "  SPI: bereits aktiviert."
elif grep -q "^#dtparam=spi=on" "$BOOT_CONFIG"; then
    sed -i 's/^#dtparam=spi=on/dtparam=spi=on/' "$BOOT_CONFIG"
    echo "  SPI: aktiviert (war auskommentiert)."
    NEEDS_REBOOT=true
else
    echo "dtparam=spi=on" >> "$BOOT_CONFIG"
    echo "  SPI: aktiviert (hinzugefügt)."
    NEEDS_REBOOT=true
fi

# Enable I2C (for PN532 RFID, MPU6050 gyro)
if grep -q "^dtparam=i2c_arm=on" "$BOOT_CONFIG"; then
    echo "  I2C: bereits aktiviert."
elif grep -q "^#dtparam=i2c_arm=on" "$BOOT_CONFIG"; then
    sed -i 's/^#dtparam=i2c_arm=on/dtparam=i2c_arm=on/' "$BOOT_CONFIG"
    echo "  I2C: aktiviert (war auskommentiert)."
    NEEDS_REBOOT=true
else
    echo "dtparam=i2c_arm=on" >> "$BOOT_CONFIG"
    echo "  I2C: aktiviert (hinzugefügt)."
    NEEDS_REBOOT=true
fi

# Verify kernel modules can be loaded (if no reboot needed)
if [ "$NEEDS_REBOOT" = false ]; then
    modprobe spidev 2>/dev/null && echo "  SPI-Modul: geladen." || true
    modprobe i2c-dev 2>/dev/null && echo "  I2C-Modul: geladen." || true
fi

echo "[7/11] systemd-Service installieren..."
cat > /etc/systemd/system/tonado.service <<SERVICE
[Unit]
Description=Tonado Music Box
After=network.target mpd.service
Wants=mpd.service

[Service]
Type=simple
User=$TONADO_USER
Group=$TONADO_USER
WorkingDirectory=$TONADO_DIR
ExecStart=$TONADO_DIR/.venv/bin/uvicorn core.main:app --host 127.0.0.1 --port 8080
Restart=always
RestartSec=5
Environment=TONADO_DB_PATH=$CONFIG_DIR/tonado.db
Environment=TONADO_MEDIA_DIR=$MEDIA_DIR
Environment=TONADO_HARDWARE_MODE=auto

[Install]
WantedBy=multi-user.target
SERVICE

# Integrity boundary: copy every root-executed helper out of the checkout.
# The checkout belongs to $TONADO_USER (the app pulls its own updates), so a
# helper left in there and executed as root via sudoers would hand that user
# a root shell — one appended line would do. /usr/local/lib/tonado is
# root-owned; update-system.sh refreshes it after an app update.
install -d -o root -g root -m 755 /usr/local/lib/tonado
for helper in setup-ap.sh apply-audio-overlay.sh firstrun.sh imager-wifi-probe.sh update-system.sh audio-keepalive.sh; do
    if [ ! -f "$TONADO_DIR/system/$helper" ]; then
        echo "FEHLER: $TONADO_DIR/system/$helper fehlt, Installation abgebrochen." >&2
        exit 1
    fi
    install -o root -g root -m 755 "$TONADO_DIR/system/$helper" "/usr/local/lib/tonado/$helper"
done
echo "  -> Systemskripte installiert (/usr/local/lib/tonado/)"

# Install sudoers drop-in (minimal NOPASSWD for systemctl/shutdown/reboot).
# Validated via `visudo -cf` on a temp copy first — a malformed grant
# would otherwise brick sudo entirely.
SUDOERS_SRC="$TONADO_DIR/system/sudoers.d/tonado"
SUDOERS_TMP="$(mktemp)"
sed "s/%TONADO_USER%/$TONADO_USER/g" "$SUDOERS_SRC" > "$SUDOERS_TMP"
if visudo -cf "$SUDOERS_TMP" >/dev/null; then
    install -o root -g root -m 0440 "$SUDOERS_TMP" /etc/sudoers.d/tonado
    echo "  -> sudoers-Regel installiert (/etc/sudoers.d/tonado)"
else
    rm -f "$SUDOERS_TMP"
    echo "FEHLER: sudoers-Datei ungültig, Installation abgebrochen." >&2
    exit 1
fi
rm -f "$SUDOERS_TMP"

# polkit rule: lets the tonado service (group netdev) add WiFi profiles via
# nmcli. Prefix 40 sorts before the pkla-compat rule (49) that would deny it.
install -o root -g root -m 0644 "$TONADO_DIR/system/polkit.d/40-tonado-networkmanager.rules" \
    /etc/polkit-1/rules.d/40-tonado-networkmanager.rules
echo "  -> polkit-Regel installiert (/etc/polkit-1/rules.d/)"

# The Raspberry Pi Imager provisions /etc/sudoers.d/010_pi-nopasswd which
# grants the configured user unrestricted NOPASSWD:ALL. With our minimal
# drop-in above, that pauschal rule bypasses every hardening we just did.
# Only remove it AFTER our drop-in installed successfully, so the user is
# never left without sudo access.
if [ -f /etc/sudoers.d/010_pi-nopasswd ]; then
    echo "  Entferne /etc/sudoers.d/010_pi-nopasswd (Imager-Pauschalrechte, durch minimalen Drop-in ersetzt)."
    rm -f /etc/sudoers.d/010_pi-nopasswd
fi

systemctl daemon-reload
systemctl enable tonado.service
install -o root -g root -m 644 "$TONADO_DIR/system/tonado-audio.service" /etc/systemd/system/tonado-audio.service
systemctl daemon-reload
systemctl enable tonado-audio.service
# MPD was restarted above, before the mixer existed: once more after it.
systemctl restart tonado-audio.service || true
systemctl restart mpd || true
# restart, not start: when the script runs against an already-installed
# box (upgrade path), `start` is a no-op and the old Python process
# keeps running with the stale code and stale systemd-unit options.
systemctl restart tonado.service

echo "[8/11] Frontend prüfen..."
# Frontend is pre-built and committed to the repository.
# Node.js is NOT installed on the Pi to save disk space (~500 MB).
if [ -d "$TONADO_DIR/web/build" ] && [ -f "$TONADO_DIR/web/build/index.html" ]; then
    echo "  Frontend-Build gefunden."
else
    echo "  HINWEIS: Kein Frontend-Build gefunden!"
    echo "  Möglicherweise ist das Repository nicht vollständig geklont."
    echo "  Versuche: cd $TONADO_DIR && git checkout main -- web/build/"
fi

# Prepare dnsmasq lease file for captive portal
touch /var/lib/misc/dnsmasq.leases 2>/dev/null || true
chown dnsmasq:nogroup /var/lib/misc/dnsmasq.leases 2>/dev/null || true

echo "[9/11] Nginx Reverse Proxy konfigurieren..."
cat > /etc/nginx/sites-available/tonado <<'NGINX'
server {
    listen 80 default_server;
    server_name _;

    # Static frontend (built files)
    root /opt/tonado/web/build;
    index index.html;

    # Upload limit (default 1 MB is too small for audio files)
    client_max_body_size 500M;

    # Security headers — FastAPI middleware covers /api and /ws, but SPA
    # assets served directly by nginx would otherwise ship without them.
    # "always" keeps them on 4xx/5xx responses too.
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: http:; connect-src 'self' ws: wss:; media-src 'self' blob: http: https:; font-src 'self'" always;

    # API and WebSocket proxy
    location /api/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /ws {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }
}
NGINX

ln -sf /etc/nginx/sites-available/tonado /etc/nginx/sites-enabled/tonado
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx

echo "[10/11] System optimieren..."

# Disable unnecessary services to save RAM and CPU
systemctl disable --now bluetooth 2>/dev/null || true
systemctl disable --now triggerhappy 2>/dev/null || true
systemctl disable --now ModemManager 2>/dev/null || true

# Limit journal size (saves SD card writes)
if [ -d /etc/systemd/journald.conf.d ]; then
    true
else
    mkdir -p /etc/systemd/journald.conf.d
fi
cat > /etc/systemd/journald.conf.d/tonado.conf <<JOURNAL
[Journal]
SystemMaxUse=30M
MaxRetentionSec=7day
JOURNAL
systemctl restart systemd-journald 2>/dev/null || true

# Disable IPv6 (saves RAM on low-end Pis).
# cmdline.txt MUST stay single-line or the kernel refuses to boot. The
# previous `sed s/$/ .../` would append to *every* line if the file
# somehow had more than one — only touch line 1.
CMDLINE="/boot/firmware/cmdline.txt"
[ ! -f "$CMDLINE" ] && CMDLINE="/boot/cmdline.txt"
if [ -f "$CMDLINE" ] && ! grep -q "ipv6.disable=1" "$CMDLINE"; then
    sed -i '1 s/$/ ipv6.disable=1/' "$CMDLINE"
    NEEDS_REBOOT=true
fi

echo "  Bluetooth, Triggerhappy, ModemManager deaktiviert."
echo "  Journal-Limit: 30 MB / 7 Tage."
echo "  IPv6 deaktiviert."

echo "[11/11] Hardware-Erkennung..."

# Keep user-chosen hostname from Raspberry Pi Imager
CURRENT_HOSTNAME=$(cat /etc/hostname 2>/dev/null || echo "raspberrypi")
echo "  Hostname: ${CURRENT_HOSTNAME} (erreichbar als ${CURRENT_HOSTNAME}.local)"

# Run hardware detection
if [ -f "$TONADO_DIR/core/hardware/detect.py" ]; then
    echo "  Hardware-Erkennung wird ausgeführt..."
    sudo -u "$TONADO_USER" "$TONADO_DIR/.venv/bin/python" -c \
        "from core.hardware.detect import detect_all; r = detect_all(); print(f'  Erkannt: {r}')" \
        2>/dev/null || echo "  Hardware-Erkennung übersprungen (wird beim ersten Start nachgeholt)."
fi

# Final permissions fix — must run LAST, after all files are in place
chown -R "$TONADO_USER:$TONADO_USER" "$TONADO_DIR"
# The parent directory stays root-owned, so the service user cannot replace
# the checkout that root-side paths point into.
if [ "$(dirname "$TONADO_DIR")" = "/opt" ]; then
    chown root:root /opt
    chmod 755 /opt
fi
chmod -R 755 "$TONADO_DIR/web/build" 2>/dev/null || true

# Write the install marker last so a partial failure never makes the
# script skip itself on the next run.
mkdir -p "$(dirname "$INSTALL_MARKER")"
cat > "$INSTALL_MARKER" <<MARKER
Tonado installed $(date -Iseconds)
pi_model=$PI_MODEL
tonado_user=$TONADO_USER
hifiberry_overlay=$HIFIBERRY_OVERLAY
MARKER

IP=$(hostname -I | awk '{print $1}')
echo ""
echo "=== Installation abgeschlossen ==="
echo ""
echo "Tonado läuft auf:"
echo "  http://${IP} (Nginx, Port 80)"
echo "  http://${CURRENT_HOSTNAME}.local"
echo ""

if [ "$NEEDS_REBOOT" = true ]; then
    echo "WICHTIG: Hardware-Konfiguration geändert (SPI/I2C/Audio/Hostname)."
    echo "Neustart erforderlich:"
    echo "  sudo reboot"
fi
echo ""
