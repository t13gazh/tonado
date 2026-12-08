# Tonado

> Die Musikbox, die dir gehört.

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.4.1--beta-blue.svg)](CHANGELOG.md)
[![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi-c51a4a.svg)](docs/fuer-bastler/hardware.md)
[![Made with Svelte](https://img.shields.io/badge/made%20with-Svelte%205-ff3e00.svg)](https://svelte.dev)
[![Made with Python](https://img.shields.io/badge/backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

Open-Source Kinder-Musikbox mit Figuren und Karten, gesteuert vom Smartphone. Raspberry Pi basiert, kein Abo, keine Cloud, keine Limits.

Jede Figur oder Karte enthält einen kleinen RFID-Chip (13.56 MHz), den die Box beim Auflegen erkennt. Ab hier im Text nur noch „Figur".

![Tonado — Die Musikbox, die dir gehört](docs/screenshots/social-preview.png)

## Features

- **Figur auflegen, Musik spielt** — Kinder legen eine Figur oder Karte auf, der Rest passiert von allein
- **Smartphone als Fernbedienung** — Musik verwalten, Figuren zuweisen, Lautstärke begrenzen, Einschlaftimer setzen
- **Eigene Musik, eigene Regeln** — MP3s hochladen, Internetradio, Podcasts — alles auf deinem Pi, nichts in der Cloud
- **Kindersicher** — PIN-geschützte Eltern-Einstellungen, maximale Lautstärke, automatischer Einschlaftimer
- **Gesten-Steuerung** — Box kippen zum Skippen, schütteln für Shuffle (optional, mit Gyro-Sensor)
- **Physische Tasten** — Lautstärke, Play/Pause, Skip per Knopfdruck — automatisch erkannt, kein Pin-Wissen nötig
- **Open Source** — GPL-3.0, vollständig anpassbar, keine versteckten Kosten. Wer Tonado weitergibt, gibt den Quellcode mit — und darf niemandem verbieten, eine eigene Version aufzuspielen

## So sieht es aus

Die App läuft im Browser auf deinem Smartphone, Tablet oder Laptop — kein App-Store, keine Installation.

| Bibliothek | Figur einrichten | Eltern-Einstellungen |
|:---:|:---:|:---:|
| ![Bibliothek mit Ordnern, Radio, Podcasts, Playlisten](docs/screenshots/02-library.webp) | ![Figur einrichten: Inhalt zuweisen](docs/screenshots/03-figure-setup.webp) | ![Eltern-Einstellungen: Sleep-Timer, Lautstärke, WLAN-Rettung](docs/screenshots/04-parents.webp) |

**Setup-Wizard — kein Terminal, keine Config-Datei:**

| Hardware erkennen | Audio-Ausgang | Tasten einlernen |
|:---:|:---:|:---:|
| ![Wizard: Hardware-Erkennung mit Pi-Modell, DAC, RFID-Reader, Gyro](docs/screenshots/05-wizard-hardware.webp) | ![Wizard: Audio-Ausgang auswählen mit Testton](docs/screenshots/06-wizard-audio.webp) | ![Wizard: Tasten durch Drücken einlernen](docs/screenshots/07-wizard-buttons.webp) |

## Was du brauchst

| Komponente | Beispiel | ca. Preis |
|---|---|---|
| Raspberry Pi | Zero W, 3B+, 4 oder 5 | 15–50 € |
| microSD-Karte | mind. 8 GB (16 GB empfohlen), Class 10 | 8 € |
| Lautsprecher | HifiBerry MiniAmp + kleiner Lautsprecher | 15–25 € |
| RFID-Reader | RC522 (SPI) oder USB-RFID-Reader | 5–10 € |
| Figuren oder Karten | 13.56 MHz RFID-Chips (MIFARE Classic o.ä.) | 5 € / 10 Stk |
| USB-Netzteil | 5V, passend zum Pi-Modell | 10 € |
| **Optional:** Gyro-Sensor | MPU6050 — für Gesten-Steuerung | 3 € |
| **Optional:** Tasten | Arcade Buttons o.ä. — für Lautstärke, Skip | 5 € |
| **Optional:** Ein/Aus-Taster | OnOff SHIM — sauberes Hoch-/Herunterfahren | 8 € |
| **Optional:** Gehäuse | 3D-Druck, Holzbox, Brotdose, ... | variabel |

**Gesamtkosten: ca. 70–100 €** — eigene Musik, kein Abo, keine laufenden Kosten.

Alle Details zu Modellen, Optionen und Verkabelung: **[Hardware-Anleitung](docs/fuer-bastler/hardware.md)**

## Schnellstart

> **Ohne SSH und Terminal:** Es gibt ein fertiges Image zum Flashen — siehe [Tonado auf eine SD-Karte spielen](docs/fuer-eltern/flashen.md). Die folgenden Schritte beschreiben den SSH-Weg für Bastler.

### 1. SD-Karte vorbereiten

1. [Raspberry Pi Imager](https://www.raspberrypi.com/software/) installieren
2. **Raspberry Pi OS Lite** auswählen (64-bit, oder 32-bit für Pi Zero W)
3. In den Einstellungen: Hostname, SSH, WLAN, Benutzername `pi` konfigurieren
4. Image auf SD-Karte schreiben

### 2. Tonado installieren

Per SSH auf dem Pi einloggen und einen Befehl ausführen:

```bash
ssh pi@<hostname>.local
curl -sSL https://raw.githubusercontent.com/t13gazh/tonado/main/system/install.sh | sudo bash
```

Das Script erledigt alles automatisch — Pakete, Audio, RFID, Webserver. Dauert 5–30 Minuten je nach Pi-Modell (Pi Zero W am längsten). Falls ein Neustart nötig ist: `sudo reboot`

### 3. Loslegen

Browser öffnen, `http://<hostname>.local` aufrufen, Musik hochladen, Figuren zuweisen — fertig.

Ausführliche Anleitung mit Troubleshooting: **[Installationsanleitung](docs/fuer-bastler/installation.md)**

## Aktualisierung

Über die App: **Einstellungen > System > Nach Updates suchen**

Oder per SSH:

```bash
cd /opt/tonado && sudo -u pi git pull --ff-only origin main && sudo -u pi .venv/bin/pip install -e ".[pi]" -q && sudo systemctl restart tonado
```

## Für Entwickler

Tonado ist gebaut mit **Svelte 5**, **FastAPI**, **MPD** und **SQLite**. Hardware-Services laufen auf Windows/Mac im Mock-Modus.

Entwicklungsumgebung, Tests, Deployment: **[Entwickler-Anleitung](docs/fuer-entwickler/entwicklung.md)**

## Status

> **Beta (v0.4.1)** — Installierbar und funktionsfähig auf Pi 3B+ und Pi Zero W. Das **flashbare Pi-Image** samt [Eltern-Anleitung](docs/fuer-eltern/flashen.md) — SD-Karte flashen, Box starten, im Browser einrichten, kein SSH nötig. v0.4.1-beta bringt den headless-Boot-Fix und den überarbeiteten Setup-Wizard (Wahl zwischen Heim-WLAN und reinem Offline-Betrieb, funktionierende WLAN-Liste, echte Audio-Aktivierung). Dieser headless-Image-Pfad ist bisher nur von den Entwicklern auf echter Hardware geprüft (Pi 3B+, und auch dort nur teilweise — siehe Known Issues); der Durchlauf mit nicht-technischen Eltern steht noch aus. Bis dahin bleibt der bewährte SSH-Pfad (`curl | sudo bash`) die erprobte Route. [Changelog](CHANGELOG.md) · [Install-Strategie](docs/fuer-entwickler/install-strategy.md)

**Implementiert:** Player, Bibliothek mit Ordnern/Radio/Podcasts/Playlisten, Figuren-Wizard, Eltern-Einstellungen (PIN, Lautstärkelimit, Sleep-Timer mit Fade-Out), PIN-geschützter Bibliothek-Zugriff, Hardware-Erkennung (RC522/PN532/USB), Gesten-Steuerung, interaktive GPIO-Button-Erkennung, Setup-Wizard (7 Schritte, Re-Run-sicher), Error-Boundaries mit globalem Toast-System, Audio-Testton im Wizard, Hardware Graceful Degradation, Browser-Audio, Update über die App (auf Knopfdruck — die Box sucht nicht von selbst nach Updates), Backup/Restore.

**Pi-Kompatibilitätsmatrix (Stand v0.4.1-beta):**

| Modell | Status | Hinweise |
|--------|--------|----------|
| Raspberry Pi 3B+ | ✅ Beta-getestet | Referenz-Plattform. HifiBerry MiniAmp + RC522 + MPU6050 + GPIO-Buttons verifiziert. |
| Raspberry Pi Zero W | ✅ Beta-getestet | Install-Script End-to-End auf 4 GB Bookworm-Lite SD verifiziert (2026-04-22). Backend-Idle: CPU 40 °C, RAM 160/427 MB. Erster Build 20-30 min wegen aiosqlite-Kompilierung auf ARMv6. |
| Raspberry Pi Zero 2 W | ⚠️ Experimentell | Nicht getestet, sollte aber ähnlich Pi 3B+ laufen (ARM64). |
| Raspberry Pi 4 | ❓ Ungetestet | Sollte funktionieren — Rückmeldungen willkommen. |
| Raspberry Pi 5 | ❓ Ungetestet | Neuer GPIO-Controller (RP1); gpiod v2 sollte abstrahieren, nicht verifiziert. |

**Performance (Pi 3B+):** API-Responses 15–25 ms, 50 MB RAM, 10s Startup, Frontend ca. 1,1 MB (ca. 146 KB gzipped, gemessen am Build zu `51caf10`).

**Known Issues:**
- **Erstinbetriebnahme aus dem Image teilweise auf echter Hardware geprüft (Pi 3B+, 29.10.2026).** Bewiesen: flashen, Boot bis zum Setup-WLAN, Wizard erreichbar, Wechsel ins Heim-WLAN mit richtigem und mit falschem Passwort. Offen: der Weg „ohne Internet", Kartenleser, Audio, Gyro, Update und Stromausfall. Bis zum vollständigen Durchlauf bleibt der SSH-Install-Pfad die erprobte Route.
- **Die Setup-Seite öffnet sich nicht von selbst.** Nach dem Verbinden mit dem Netz „Tonado-Setup" muss `http://192.168.4.1` im Browser aufgerufen werden; auf Android greift die automatische Weiterleitung nicht.
- **Radio und Podcasts im Image noch nicht nutzbar.** Der zuständige Dienst startet auf der Image-Installation wegen fehlender Schreibrechte am Podcast-Verzeichnis nicht (gemessen am 29.10.2026). Eigene Dateien und Figuren sind nicht betroffen.

**Was noch fehlt:** Feld-Validierung des Image-Erstboots mit echten Eltern, PN532- und USB-RFID-Reader-Tests, Performance-Optimierung (Health-Endpoint, CPU-Idle-Last), Mehrsprachigkeit (Englisch vorbereitet).

## Dokumentation

Die Doku ist nach Zielgruppe sortiert:

- **Für Eltern** — [Tonado flashen](docs/fuer-eltern/flashen.md) · [Erste Schritte](docs/fuer-eltern/ERSTE-SCHRITTE.md) · [Vision](docs/VISION.md) · [Was Tonado kann](docs/fuer-eltern/features.md) · [Häufige Fragen](docs/fuer-eltern/FAQ.md) · [Updates](docs/fuer-eltern/UPDATE.md) · [Backup](docs/fuer-eltern/BACKUP.md)
- **Für Bastler** — [Installation](docs/fuer-bastler/installation.md) · [Hardware](docs/fuer-bastler/hardware.md)
- **Für Entwickler** — [Mitmachen](CONTRIBUTING.md) · [Architektur](docs/fuer-entwickler/ARCHITEKTUR.md) · [Entwicklung](docs/fuer-entwickler/entwicklung.md) · [Roadmap](docs/fuer-entwickler/ROADMAP.md) · [Install-Strategie](docs/fuer-entwickler/install-strategy.md)

## Mitmachen

- **Testen:** Probier Tonado aus und melde Probleme als [Issue](https://github.com/t13gazh/tonado/issues)
- **Hardware testen:** Wir suchen Tester mit Pi 4/5, PN532 (I2C) und USB-RFID-Readern
- **Übersetzen:** Tonado ist auf Deutsch — Hilfe bei weiteren Sprachen willkommen (`web/src/lib/i18n/`)

## Inspiration

*Inspiriert von großartigen Open-Source-Projekten wie [Phoniebox](https://github.com/MiczFlor/RPi-Jukebox-RFID) und [TonUINO](https://www.voss.earth/tonuino/) — und der Idee, dass Kinderzimmer keine Cloud-Anbindung brauchen.*

## Lizenz

Copyright (C) 2026 t13gazh

Tonado ist freie Software: Du darfst es weitergeben und/oder verändern unter den Bedingungen der
**GNU General Public License, Version 3** oder (nach deiner Wahl) jeder späteren Version, wie von
der Free Software Foundation veröffentlicht. Den vollständigen Text findest du in
[LICENSE](LICENSE) und unter <https://www.gnu.org/licenses/>.

Die Weitergabe erfolgt in der Hoffnung, dass es nützlich ist, aber **ohne jede Gewährleistung** —
sogar ohne die implizite Gewährleistung der Marktreife oder der Verwendbarkeit für einen
bestimmten Zweck.

**Was das praktisch heißt:** Benutzen, anpassen, nachbauen und verschenken ist frei — auch
gewerblich. Wer Tonado jedoch weitergibt, verändert oder in ein Gerät einbaut, muss den
Quellcode mitliefern (oder darauf verweisen) und darf technisch nicht verhindern, dass die
Empfänger eine eigene Version aufspielen. Deine Musik und deine Daten sind davon nicht betroffen —
die Lizenz gilt für die Software, nicht für deine Inhalte.

**Verwendete Bibliotheken** stehen unter eigenen Lizenzen, darunter
[mutagen](https://github.com/quodlibet/mutagen) (GPL-2.0-or-later) und
[python-mpd2](https://github.com/Mic92/python-mpd2) (LGPL-3.0); Frontend und FastAPI-Umfeld sind
MIT/BSD.
