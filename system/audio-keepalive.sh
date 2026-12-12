#!/bin/bash
# Tonado — keep an I2S amplifier's sound card open.
#
# Such amplifiers (MAX98357A, HifiBerry) pop loudly every time the card is
# opened, even for pure silence. This mixes everything through dmix and feeds
# it silence, so the card is opened once per boot. Boxes without an I2S
# overlay are left alone.
#
#   audio-keepalive.sh configure   # as root: write or remove /etc/asound.conf
#   audio-keepalive.sh play        # as an audio user: feed silence forever

set -euo pipefail

BOOT_CONFIG="/boot/firmware/config.txt"
[ ! -f "$BOOT_CONFIG" ] && BOOT_CONFIG="/boot/config.txt"
ASOUND_CONF="/etc/asound.conf"
MARKER="# Managed by Tonado (audio-keepalive.sh)"

has_amp() { grep -qE "^dtoverlay=hifiberry-" "$BOOT_CONFIG" 2>/dev/null; }
is_ours() { grep -qF "$MARKER" "$ASOUND_CONF" 2>/dev/null; }

case "${1:-}" in
    configure)
        if ! has_amp; then
            if is_ours; then rm -f "$ASOUND_CONF"; fi
        elif [ -e "$ASOUND_CONF" ] && ! is_ours; then
            echo "$ASOUND_CONF is not ours, leaving it alone."
        else
            # Write then rename: the box loses power without warning.
            cat > "$ASOUND_CONF.tmp" <<CONF
$MARKER
pcm.tonado_mix {
    type dmix
    ipc_key 5978293
    ipc_gid audio
    ipc_perm 0660
    slave {
        pcm "hw:CARD=sndrpihifiberry"
        rate 44100
        period_time 0
        period_size 1024
        buffer_size 8192
    }
}
pcm.!default {
    type plug
    slave.pcm "tonado_mix"
}
ctl.!default {
    type hw
    card sndrpihifiberry
}
CONF
            chmod 644 "$ASOUND_CONF.tmp"
            mv "$ASOUND_CONF.tmp" "$ASOUND_CONF"
        fi
        ;;
    play)
        # Without our mixer this would hold the card and silence everyone else.
        if ! has_amp || ! is_ours; then exit 0; fi
        exec aplay -q -D default -t raw -f S16_LE -r 44100 -c 2 /dev/zero
        ;;
    *)
        echo "usage: audio-keepalive.sh {configure|play}" >&2
        exit 2
        ;;
esac
