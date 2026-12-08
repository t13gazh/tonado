# Tonado pi-gen Stage

Dieser Ordner enthält die pi-gen Stage `stage-tonado`, die nach `stage2` (Pi OS
Lite Bookworm) ausgeführt wird und ein flashbares Tonado-Image erzeugt.
Architektur-Referenz: [`docs/fuer-entwickler/pi-image-architecture.md`](../../../docs/fuer-entwickler/pi-image-architecture.md).

> Zielgruppe dieser README: Maintainer, die lokal ein Image bauen wollen. Eltern
> sehen nur das fertige `.img.xz` auf der GitHub-Releases-Seite.

> Im Normalfall **muss niemand mehr lokal bauen**: GitHub Actions
> (`.github/workflows/pi-image.yml`) baut beide Architekturen aus jedem
> `v*`-Tag, signiert sie via Cosign keyless und hängt sie an das Release.
> Die lokalen Schritte unten sind Backup für Debugging und Bring-up.

## Voraussetzungen

- Ubuntu 24.04 LTS **oder** WSL2 mit Ubuntu 24.04
- Docker Engine (`sudo apt install docker.io && sudo usermod -aG docker $USER`, danach neu einloggen)
- `git`, `xz-utils`, `coreutils`
- ~10 GB freier Plattenplatz
- Die erwartete Build-Zeit liegt bei ca. **35 min** pro Variante

## Setup

```bash
# Neben dem Tonado-Checkout auschecken (damit die Stage hineingeklont werden kann)
cd ~/Repos
git clone https://github.com/RPi-Distro/pi-gen.git
cd pi-gen

# WICHTIG: pi-gen auf einen konkreten Commit-SHA pinnen, nicht auf den Branch.
# Branch-HEADs können jederzeit ändern -- das bricht die Reproduzierbarkeit
# unserer Image-Builds. Für die armhf-Variante (Pi Zero W) entsprechend den
# master-HEAD pinnen.
#
# Aktueller bookworm-arm64-Pin (Stand 2026-06-02, wie im Workflow):
git checkout 67262a4ad0959aab2a9d84a6392b1967999e8f50
# Refresh vor jedem Release-Build:
#   git fetch origin && git ls-remote https://github.com/RPi-Distro/pi-gen arm64
# Dann den README-Eintrag hier aktualisieren und committen.

# Tonado-Stage in pi-gen reinkopieren
cp -r ~/Repos/tonado/scripts/pi-gen-stage/stage-tonado ./stage-tonado
```

> Warum gepinnt? pi-gen zieht Debian-Pakete und Scripte aus seinem Tree. Ein
> ungepinnter Branch-Checkout bedeutet: heute gebautes Image != morgen gebautes
> Image, selbst bei gleichem Tonado-Tag. Supply-Chain-Risiko F6 aus dem
> Security-Review. Vor dem v0.4.0-beta-Release sollte dieses Pinning zusätzlich
> in einen GitHub-Actions-Workflow wandern (actions/checkout@<sha> +
> pi-gen checkout <sha>).

## Konfiguration

Im pi-gen-Root eine Datei `config` anlegen (wird von `build-docker.sh` gelesen):

```bash
# ~/Repos/pi-gen/config
IMG_NAME='tonado-0.3.1-beta-arm64'
RELEASE='bookworm'
STAGE_LIST="stage0 stage1 stage2 stage-tonado"
TARGET_HOSTNAME='tonado'
ENABLE_SSH=1

# Tonado-spezifisch: Git-Tag, der im Image ausgecheckt wird.
# Reproduzierbarkeit: immer ein Tag, niemals 'main'.
TONADO_VERSION='v0.4.1-beta'

# Commit-SHA-Pin für Supply-Chain-Integrität (Security-Review F7).
# Ermittlung:
#   git -C ~/Repos/tonado rev-parse v0.4.1-beta
# Solange Release-Tags nicht GPG-signiert sind, ist dieser Pin die einzige
# Absicherung gegen ein nachträglich force-gepushtes Tag. Wenn leer gelassen,
# läuft der Build mit Warning durch (Übergangszeit).
TONADO_EXPECTED_SHA='7659797988...'   # volle 40-Zeichen-SHA eintragen

# Optional: eigenen Repo-Fork verwenden.
# TONADO_REPO='https://github.com/deinuser/tonado.git'

# Wie im Workflow: =1 ist Pflicht für headless Boot (mit =0 hängt der
# Konsolen-Prompt zur User-Umbenennung). pi-gen verlangt dann ein
# FIRST_USER_PASS -- der Workflow setzt ein zufälliges, verworfenes Passwort.
# Der Raspberry Pi Imager zeigt seinen Customization-Dialog bei einem eigenen
# .img.xz nicht; Eltern kommen über den Setup-AP rein, nie über eine Shell.
DISABLE_FIRST_BOOT_USER_RENAME=1
FIRST_USER_PASS='<zufälliges-Passwort>'
# Benutzerdefinierte Variablen müssen exportiert werden (siehe Workflow).
export TONADO_VERSION TONADO_EXPECTED_SHA
```

Für die 32-bit-Variante (Pi Zero W Original): `IMG_NAME='tonado-0.3.1-beta-armhf'`
und `ARCH=armhf` ergänzen. Details siehe pi-gen-README.

## Build

```bash
cd ~/Repos/pi-gen
./build-docker.sh
```

Ergebnis:

```
~/Repos/pi-gen/deploy/
├── tonado-0.4.1-beta-arm64.img.xz          # Flashbar (z.B. mit Raspberry Pi Imager)
├── tonado-0.3.1-beta-arm64.info            # Paketliste des Builds
└── tonado-0.4.1-beta-arm64.img.sha256      # Wird NICHT von pi-gen erzeugt -- manuell per 'sha256sum > ...'
```

## Nach dem Build

1. SHA256 erzeugen:
   ```bash
   cd deploy && sha256sum tonado-*.img.xz > SHA256SUMS.txt
   ```
2. Auf Pi Zero W (armhf) UND Pi 3B+ (arm64) flashen, First-Boot testen.
3. Release-Workflow (manuell, Welle-1): GitHub Release anlegen, beide `.img.xz`
   plus `SHA256SUMS.txt` anhängen.

## Stage-Layout

```
stage-tonado/
├── prerun.sh                           # Copy rootfs from stage2
├── EXPORT_IMAGE                        # IMG_NAME + IMG_SUFFIX für pi-gen
├── 00-packages                         # apt Runtime + Build-Deps
├── 01-sys-tweaks/
│   ├── 00-run.sh                       # config.txt.append (explizit kopiert,
│   │                                   #   fail-loud), enable distro-units
│   └── files/
│       └── boot/firmware/config.txt.append   # SPI/I2C/OnOff-SHIM overlays
├── 02-tonado-code/
│   └── 00-run.sh                       # git clone + SHA-Pin + pip install (chroot)
├── 03-tonado-config/
│   └── 00-run.sh                       # mpd.conf, nginx-Site (+Captive-Portal-
│                                       #   Probes), sudoers, i2c-dev, journald,
│                                       #   Dienste deaktivieren, ipv6, machine-id/ssh
├── 04-tonado-finalize/
│   └── 00-run.sh                       # apt purge, chown, unit symlinks+enable
└── README.md                           # diese Datei

# pi-gen kopiert files/ NICHT automatisch: nur 00-packages, *-patches, *-debconf
# und die run.sh/run-chroot.sh-Hooks werden von pi-gens Standardlogik behandelt.
# Alles unter files/ muss im run.sh explizit nach ${ROOTFS_DIR} kopiert werden
# (siehe 01-sys-tweaks/00-run.sh).

# Systemd-Unit-Files sind NICHT im Stage-Tree. Sie leben im Tonado-Repo unter
# /opt/tonado/system/*.service und werden in Stage 04 (finalize) nach
# /etc/systemd/system symlinkt. Single source of truth = Tonado-Repo.

# Es gibt KEINE statische NetworkManager-Unmanaged-Conf mehr (WP1): wlan0 wird
# nur dynamisch von setup-ap.sh unmanaged gesetzt, solange der AP läuft.
```

## Troubleshooting

- **`fatal: could not read from remote`** im Chroot: Docker-Host braucht
  Internet. `docker run --rm -it busybox ping -c1 github.com` zuerst testen.
- **`qemu: uncaught target signal 11`** auf ARM-Chroot: veraltetes
  `qemu-user-static`. `sudo apt install --reinstall qemu-user-static`.
- **Build bricht in `02-tonado-code`**: meistens eine fehlende Systemabhängigkeit
  für `pip install -e ".[pi]"`. Logs in `work/<IMG_NAME>/stage-tonado/`
  prüfen. Fix gehört ggf. in `00-packages`.
- **`web/build/index.html missing`**: Der auscheckte Tag hat kein committetes
  Frontend-Build. Im Repo: `cd web && npm install && npm run build`, committen,
  Tag neu setzen (force-push des Tags wäre destruktiv -- lieber neuen Tag).
