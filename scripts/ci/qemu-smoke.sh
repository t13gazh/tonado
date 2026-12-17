#!/usr/bin/env bash
# Smoke-test a built Tonado pi-gen image.
#
# Two layers, by design:
#   1. Offline rootfs inspection (HARD asserts). Deterministic, no emulation.
#      Catches the regressions that actually happen when the stage breaks:
#      missing committed frontend, missing venv, units not enabled, no install
#      marker. This is the part that must stay green.
#   2. QEMU boot + HTTP /api/health (BEST EFFORT, never fatal). raspi3b
#      networking in QEMU is historically flaky; a boot failure here only logs
#      a warning. Harden this incrementally — the CI job is continue-on-error.
#
# Usage: qemu-smoke.sh <image.img.xz>
# Reference: docs/fuer-entwickler/pi-image-ci.md section 6.

set -euo pipefail

IMG_XZ="${1:?usage: qemu-smoke.sh <image.img.xz>}"
WORK="$(mktemp -d)"
LOOP=""

cleanup() {
  sudo umount "$WORK/root" 2>/dev/null || true
  sudo umount "$WORK/boot" 2>/dev/null || true
  [ -n "$LOOP" ] && sudo losetup -d "$LOOP" 2>/dev/null || true
  rm -rf "$WORK"
}
trap cleanup EXIT

echo "::group::Decompress image"
cp "$IMG_XZ" "$WORK/"
XZ_BASE="$(basename "$IMG_XZ")"
xz -dk "$WORK/$XZ_BASE"
IMG="$WORK/${XZ_BASE%.xz}"
ls -la "$WORK"
echo "::endgroup::"

echo "::group::Map partitions"
LOOP="$(sudo losetup --show -fP "$IMG")"
echo "loop device: $LOOP"
sudo partprobe "$LOOP" 2>/dev/null || true
ls -la "${LOOP}"* || true
echo "::endgroup::"

echo "::group::Offline rootfs checks"
mkdir -p "$WORK/root"
# pi-gen layout: p1 = boot (FAT), p2 = root (ext4).
sudo mount "${LOOP}p2" "$WORK/root"
R="$WORK/root"
fail=0
check() {
  if eval "$2"; then
    echo "  OK   $1"
  else
    echo "  FAIL $1" >&2
    fail=1
  fi
}

check "frontend committed (web/build/index.html)" \
  "[ -f '$R/opt/tonado/web/build/index.html' ]"
check "python venv present" \
  "[ -x '$R/opt/tonado/.venv/bin/python' ] || [ -x '$R/opt/tonado/.venv/bin/python3' ]"
check "pyproject.toml present" \
  "[ -f '$R/opt/tonado/pyproject.toml' ]"
check "install marker (source=pi-gen)" \
  "grep -q 'source=pi-gen' '$R/var/lib/tonado/install.done' 2>/dev/null"

# The units are root-owned COPIES, not symlinks into /opt/tonado: the
# checkout belongs to the service user, and a symlinked unit would be
# editable by whoever owns the target (the K-6 integrity boundary). A
# symlink here is therefore a regression, not an alternative.
for unit in tonado tonado-ap firstrun imager-wifi-probe; do
  check "unit is a regular file: $unit.service" \
    "[ -f '$R/etc/systemd/system/$unit.service' ] && [ ! -L '$R/etc/systemd/system/$unit.service' ]"
  check "unit owned by root: $unit.service" \
    "[ \"\$(stat -c '%u:%g' '$R/etc/systemd/system/$unit.service' 2>/dev/null)\" = '0:0' ]"
  check "unit enabled: $unit.service" \
    "ls $R/etc/systemd/system/*.wants/$unit.service >/dev/null 2>&1"
done

# --- K-6 integrity boundary -------------------------------------------------
# Everything root executes lives in root-owned /usr/local/lib/tonado, outside
# the service-user-owned checkout. /opt itself must stay root-owned too, or
# the whole checkout could be swapped out from under those paths.
check "/opt owned by root" \
  "[ \"\$(stat -c '%u:%g' '$R/opt' 2>/dev/null)\" = '0:0' ]"
for s in setup-ap apply-audio-overlay firstrun imager-wifi-probe update-system audio-keepalive; do
  check "system helper installed root-owned: $s.sh" \
    "[ -x '$R/usr/local/lib/tonado/$s.sh' ] && [ \"\$(stat -c '%u:%g' '$R/usr/local/lib/tonado/$s.sh' 2>/dev/null)\" = '0:0' ]"
done
check "sudoers grants point outside the checkout" \
  "! grep -q '/opt/tonado/system/' '$R/etc/sudoers.d/tonado' 2>/dev/null"
check "units exec outside the checkout" \
  "! grep -hq 'ExecStart=/opt/tonado/system/' $R/etc/systemd/system/tonado*.service $R/etc/systemd/system/firstrun.service $R/etc/systemd/system/imager-wifi-probe.service 2>/dev/null"
for unit in mpd nginx avahi-daemon tonado-audio; do
  check "distro unit enabled: $unit" \
    "ls $R/etc/systemd/system/multi-user.target.wants/$unit.service >/dev/null 2>&1"
done

# The systemd-exec'd runtime scripts MUST carry the exec bit. systemd ExecStart
# (and the sudo'd captive-portal path) invoke these by absolute path; a 0644
# script fails 203/EXEC, so firstrun (rfkill unblock) and the tonado-ap setup AP
# never start and the box is headless-unreachable. Git-on-Windows commits 100644
# by default — this assert is the regression guard for that exact failure.
for s in setup-ap firstrun imager-wifi-probe; do
  check "runtime script executable: system/$s.sh" \
    "[ -x '$R/opt/tonado/system/$s.sh' ]"
done

# Build-only packages must be gone (04-tonado-finalize purges them). Match a
# real gcc binary with `find -type f` (NOT `[ -e gcc ]`): /usr/bin/gcc is a
# symlink whose target may resolve onto the CI host, giving a false FAIL.
check "build-essential purged (no real gcc binary)" \
  "! find '$R/usr/bin' -maxdepth 1 -type f -name 'gcc*' 2>/dev/null | grep -q ."

# --- 03-tonado-config outputs (network-free config baked at image time) ---
# nginx site is written + enabled, and the stock default site removed, so the
# captive portal / SPA front the box on :80 from first boot.
check "nginx site available (sites-available/tonado)" \
  "[ -f '$R/etc/nginx/sites-available/tonado' ]"
check "nginx site enabled (sites-enabled/tonado symlink)" \
  "[ -L '$R/etc/nginx/sites-enabled/tonado' ]"
check "nginx default site removed" \
  "[ ! -e '$R/etc/nginx/sites-enabled/default' ]"
# The one rule that keeps a browser from parsing the start page as a script
# when a build asset is gone — which happens on every box during an update.
# Checked on the baked image, not only in the repo: this file reaches the
# image by being copied, and a copy that silently did not happen looks exactly
# like a working one.
check "nginx answers a missing build asset with 404" \
  "grep -q 'location /_app/' '$R/etc/nginx/sites-available/tonado'"
# The probes an operating system makes to decide whether it shows "sign in".
check "nginx answers the connectivity probes" \
  "grep -q 'location = /generate_204' '$R/etc/nginx/sites-available/tonado'"

# The distro dnsmasq.service must be MASKED — it would otherwise grab :53 on
# boot and starve setup-ap.sh's own dnsmasq instance (no DHCP on the setup AP).
# Masking yields a symlink to /dev/null in /etc/systemd/system. A leftover
# *.wants/dnsmasq.service from the package's default enable is harmless — a
# masked unit never starts regardless — so we assert the mask, not the absence
# of a wants symlink (that earlier "not enabled" check was a false positive).
check "distro dnsmasq.service masked" \
  "[ \"\$(readlink '$R/etc/systemd/system/dnsmasq.service' 2>/dev/null)\" = '/dev/null' ]"

# i2c-dev must be auto-loaded on boot (Bookworm does not by default) or the
# MPU6050 gyro + PN532 RFID are dead. modules-load.d entry wires it up.
check "i2c-dev module-load entry present" \
  "grep -rqx 'i2c-dev' $R/etc/modules-load.d/ 2>/dev/null"

# Minimal sudoers drop-in, installed 0440 root:root by visudo-validated copy.
check "sudoers drop-in present (/etc/sudoers.d/tonado)" \
  "[ -f '$R/etc/sudoers.d/tonado' ]"
check "sudoers drop-in mode 0440" \
  "[ \"\$(stat -c '%a' '$R/etc/sudoers.d/tonado' 2>/dev/null)\" = '440' ]"

# MPD config is baked so audio works without anyone running install.sh.
check "mpd.conf present" \
  "[ -f '$R/etc/mpd.conf' ]"

# machine-id blanked at bake time -> systemd regenerates a unique one per
# device on first boot. A non-empty machine-id means all devices share one.
check "machine-id blanked (0 bytes)" \
  "[ -f '$R/etc/machine-id' ] && [ ! -s '$R/etc/machine-id' ]"

# cmdline.txt MUST stay a SINGLE line. ipv6.disable=1 is appended to line 1
# only (sed '1 s/...'); a multi-line cmdline.txt makes the kernel ignore
# every parameter after the first line -> init=/resize/root params lost and
# the box fails to boot. Assert exactly one line AND that ipv6.disable=1 plus
# the resize init hook survived on that single line.
# cmdline.txt lives on the BOOT partition (p1), NOT in the root-fs /boot
# mountpoint (empty while p1 is unmounted). Mount p1, run the checks, then
# unmount so the QEMU layer below can remount it cleanly.
mkdir -p "$WORK/boot"
sudo mount "${LOOP}p1" "$WORK/boot"
CMDLINE=""
for c in "$WORK/boot/cmdline.txt" "$WORK/boot/firmware/cmdline.txt"; do
  [ -f "$c" ] && { CMDLINE="$c"; break; }
done
check "cmdline.txt present" \
  "[ -n '$CMDLINE' ]"
if [ -n "$CMDLINE" ]; then
  check "cmdline.txt is single-line" \
    "[ \"\$(wc -l < '$CMDLINE')\" -le 1 ]"
  check "cmdline.txt has ipv6.disable=1" \
    "grep -q 'ipv6.disable=1' '$CMDLINE'"
  # pi-gen's first-boot resize hook must survive the in-place sed append.
  check "cmdline.txt keeps init= resize hook" \
    "grep -q 'init=' '$CMDLINE'"
fi
sudo umount "$WORK/boot"

# --- Supply-chain: no baked SQLite DB (shared JWT secret guard) ---
# Mirrors the BLOCKING assert-no-baked-db.sh build step; harmless redundancy.
check "no baked tonado.db (config DB seeded on first boot)" \
  "[ ! -e '$R/opt/tonado/config/tonado.db' ]"
echo "::endgroup::"

if [ "$fail" -ne 0 ]; then
  echo "Offline rootfs checks FAILED." >&2
  exit 1
fi
echo "Offline rootfs checks passed."

# --- Layer 2: QEMU boot (best effort, non-fatal) --------------------------
echo "::group::QEMU boot smoke (best effort)"
qemu_smoke() {
  command -v qemu-system-aarch64 >/dev/null || {
    echo "qemu-system-aarch64 not installed — skipping boot test."; return 0; }

  mkdir -p "$WORK/boot"
  sudo mount "${LOOP}p1" "$WORK/boot"
  local kernel dtb
  kernel="$(ls "$WORK/boot"/kernel8.img 2>/dev/null | head -n1 || true)"
  dtb="$(ls "$WORK/boot"/bcm2710-rpi-3-b-plus.dtb "$WORK/boot"/bcm2837-rpi-3-b*.dtb 2>/dev/null | head -n1 || true)"
  if [ -z "$kernel" ] || [ -z "$dtb" ]; then
    echo "kernel8.img or rpi-3 dtb not found in boot partition — skipping boot." >&2
    ls -la "$WORK/boot" || true
    return 0
  fi
  cp "$kernel" "$WORK/kernel8.img"
  cp "$dtb" "$WORK/rpi3.dtb"
  sudo umount "$WORK/boot"

  # nginx fronts the app on port 80 (uvicorn binds 127.0.0.1:8080 only).
  qemu-system-aarch64 \
    -M raspi3b -cpu cortex-a72 -smp 4 -m 1G \
    -kernel "$WORK/kernel8.img" -dtb "$WORK/rpi3.dtb" \
    -drive "file=$IMG,format=raw,if=sd" \
    -append "console=ttyAMA0,115200 root=/dev/mmcblk0p2 rootwait rw" \
    -nographic \
    -netdev user,id=net0,hostfwd=tcp::5080-:80 \
    -device usb-net,netdev=net0 \
    > "$WORK/qemu.log" 2>&1 &
  local qpid=$!

  local ok=0
  for i in $(seq 1 36); do  # ~6 min budget
    if ! kill -0 "$qpid" 2>/dev/null; then
      echo "QEMU exited early." >&2; break
    fi
    if curl -fsS --max-time 5 "http://localhost:5080/api/health" >/dev/null 2>&1; then
      ok=1; break
    fi
    sleep 10
  done

  kill "$qpid" 2>/dev/null || true
  wait "$qpid" 2>/dev/null || true

  if [ "$ok" -eq 1 ]; then
    echo "QEMU boot smoke PASSED: /api/health reachable."
  else
    echo "WARNING: QEMU boot smoke did not reach /api/health (non-fatal)." >&2
    echo "----- last 60 lines of QEMU log -----" >&2
    tail -n 60 "$WORK/qemu.log" 2>/dev/null || true
  fi
}
qemu_smoke || echo "WARNING: QEMU smoke wrapper errored (non-fatal)." >&2
echo "::endgroup::"
