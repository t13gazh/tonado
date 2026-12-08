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
# unserer Image-Builds.
#
# pi-gen hat je Debian-Release einen eigenen Zweig:
#   master         -> Trixie (Debian 13) -- NICHT unsere Grundlage
#   bookworm       -> armhf  (Debian 12 / Pi OS 12)
#   bookworm-arm64 -> arm64  (Debian 12 / Pi OS 12)
# Tonado baut auf Bookworm. 'master' auszuchecken liefert ein Trixie-Image
# und weicht damit vom CI-Build ab.
#
# Dieselben Pins wie im Workflow (.github/workflows/pi-image.yml, PI_GEN_REF_*,
# Stand 2026-06-02):
#   arm64 (Pi 3B+/4/5):
git checkout 67262a4ad0959aab2a9d84a6392b1967999e8f50
#   armhf (Pi Zero W):
#   git checkout de9df5623109331cebf990578f342583d9138376
# Refresh vor jedem Release-Build:
#   git ls-remote --heads https://github.com/RPi-Distro/pi-gen
# Dann die Pins im Workflow UND den README-Eintrag hier aktualisieren.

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
# Achtung: stage-tonado/EXPORT_IMAGE setzt IMG_NAME='tonado' und
# IMG_SUFFIX='-tonado' und überschreibt diesen Wert beim Export. Der Dateiname
# in deploy/ wird also von pi-gen gebildet, nicht von dieser Zeile -- siehe
# Abschnitt "Build".
IMG_NAME='tonado'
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

Für die 32-bit-Variante (Pi Zero W Original) `ARCH='armhf'` ergänzen und den
armhf-Pin aus dem Setup-Block verwenden. Details siehe pi-gen-README.

## Build

```bash
cd ~/Repos/pi-gen
# DOCKER_BUILDKIT=0 ist Pflicht: pi-gens Dockerfile beginnt mit
# 'FROM i386/debian:bookworm'. BuildKit (Default auf aktuellen Docker-Versionen)
# bricht am Plattform-Check ab ("InvalidBaseImagePlatform: ... pulled with
# platform linux/386, expected linux/amd64"). Der klassische Builder prüft das
# nicht. Der Workflow setzt dieselbe Variable.
DEBIAN_FRONTEND=noninteractive DOCKER_BUILDKIT=0 sudo --preserve-env=DEBIAN_FRONTEND,DOCKER_BUILDKIT ./build-docker.sh
```

Ergebnis: Der Dateiname in `deploy/` kommt von pi-gen (Build-Datum +
`IMG_NAME` + `IMG_SUFFIX` aus `stage-tonado/EXPORT_IMAGE`) und enthält
**keine** Tonado-Version. Nicht raten -- nachsehen und umbenennen, genau wie
der Workflow-Schritt „Locate + rename image" es tut:

```bash
cd ~/Repos/pi-gen/deploy
ls -la *.img.xz                      # tatsächlichen Namen ablesen
mv <gefundener-name>.img.xz tonado-v0.4.1-beta-pi-3plus-4-5.img.xz
```

Neben dem Image legt pi-gen eine `*.info` mit der Paketliste des Builds ab.
Eine `.sha256`-Datei erzeugt pi-gen **nicht** -- siehe nächster Abschnitt.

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
│                                       #   (überschreibt IMG_NAME aus 'config')
├── 01-sys-tweaks/
│   ├── 00-packages                     # apt Runtime + Build-Deps (pi-gen liest
│   │                                   #   00-packages je Substage, nicht im
│   │                                   #   Stage-Wurzelverzeichnis)
│   ├── 00-run.sh                       # config.txt.append (explizit kopiert,
│   │                                   #   fail-loud), enable distro-units
│   └── files/
│       └── boot/firmware/config.txt.append   # SPI/I2C/OnOff-SHIM overlays
├── 02-tonado-code/
│   └── 00-run.sh                       # git clone + SHA-Pin + pip install (chroot)
├── 03-tonado-config/
│   └── 00-run.sh                       # mpd.conf, nginx-Site (+Captive-Portal-
│                                       #   Probes), sudoers, polkit-Regel für
│                                       #   NetworkManager, WLAN-Land DE, i2c-dev,
│                                       #   journald, Dienste deaktivieren/maskieren,
│                                       #   ipv6, machine-id/ssh
├── 04-tonado-finalize/
│   └── 00-run.sh                       # apt purge, Eigentumsrechte, Units nach
│                                       #   /etc/systemd/system + enable
└── README.md                           # diese Datei

# pi-gen kopiert files/ NICHT automatisch: nur 00-packages, *-patches, *-debconf
# und die run.sh/run-chroot.sh-Hooks werden von pi-gens Standardlogik behandelt.
# Alles unter files/ muss im run.sh explizit nach ${ROOTFS_DIR} kopiert werden
# (siehe 01-sys-tweaks/00-run.sh).

# Systemd-Unit-Files sind NICHT im Stage-Tree. Sie leben im Tonado-Repo unter
# /opt/tonado/system/*.service und werden in Stage 04 (finalize) nach
# /etc/systemd/system gebracht. Single source of truth = Tonado-Repo.
# Wie genau (Symlink vs. root-eigene Kopie) hängt am Umbau zur
# Integritätsgrenze -- maßgeblich ist 04-tonado-finalize/00-run.sh selbst,
# Hintergrund in pi-image-architecture.md Abschnitt 7.5.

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
