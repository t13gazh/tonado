# Tonado

> Die Musikbox, die dir gehört.

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.5.0--beta-blue.svg)](CHANGELOG.md)
[![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi-c51a4a.svg)](docs/fuer-bastler/hardware.md)
[![Made with Svelte](https://img.shields.io/badge/made%20with-Svelte%205-ff3e00.svg)](https://svelte.dev)
[![Made with Python](https://img.shields.io/badge/backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

Open-Source Kinder-Musikbox mit Figuren und Karten, gesteuert vom Smartphone. Raspberry Pi basiert, kein Abo, keine Cloud, keine Limits.

Jede Figur oder Karte enthält einen kleinen Funk-Chip (RFID), den die Box beim Auflegen erkennt. Ab hier im Text nur noch „Figur".

![Tonado — Die Musikbox, die dir gehört](docs/screenshots/social-preview.png)

## Schnellstart

Fertiges Image auf die SD-Karte, Box starten, im Browser einrichten — ohne Computerkenntnisse. Plane eine halbe Stunde ein, das meiste davon ist Warten.

1. **Image laden:** Auf der [Release-Seite](https://github.com/t13gazh/tonado/releases) die Datei `tonado-….img.xz` herunterladen (nicht entpacken).
2. **SD-Karte beschreiben:** Mit dem kostenlosen [Raspberry Pi Imager](https://www.raspberrypi.com/software/) **„Eigenes Image wählen"**, Datei und SD-Karte auswählen, schreiben. Fragt der Imager nach Einstellungen: **„Nein"**.
3. **Starten und einrichten:** SD-Karte in den Pi, Strom an, ein bis zwei Minuten warten. Am Handy mit dem WLAN **„Tonado-Setup"** verbinden und `http://192.168.4.1` öffnen. Der Assistent führt dich durch den Rest.

*Beta: Eigene Musik und Figuren laufen auf dem Image. Radio und Podcasts standen bis vor Kurzem still; die Ursache ist behoben, auf einer frisch bespielten Karte aber noch nicht nachgeprüft.*

Mit allen Einzelheiten und Hilfe bei Problemen: **[Tonado auf eine SD-Karte spielen](docs/fuer-eltern/flashen.md)**. Was du an Hardware brauchst, steht direkt darunter.

*Du kennst dich mit Linux aus und hast schon ein laufendes Raspberry Pi OS? Dann geht es auch per Script: [Installationsanleitung für Bastler](docs/fuer-bastler/installation.md).*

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
| Raspberry Pi | 3B+ (Minimum: 3B), 4 oder 5 | 15–50 € |
| microSD-Karte | mind. 8 GB (16 GB empfohlen), Class 10 | 8 € |
| Lautsprecher | HifiBerry MiniAmp + kleiner Lautsprecher | 15–25 € |
| RFID-Reader | RC522 (SPI) oder USB-RFID-Reader | 5–10 € |
| Figuren oder Karten | 13.56 MHz RFID-Chips (MIFARE Classic o.ä.) | 5 € / 10 Stk |
| USB-Netzteil | 5V, passend zum Pi-Modell | 10 € |
| **Optional:** Gyro-Sensor | MPU6050 — für Gesten-Steuerung | 3 € |
| **Optional:** Tasten | Arcade Buttons o.ä. — für Lautstärke, Skip | 5 € |
| **Optional:** Ein/Aus-Taster | OnOff SHIM — sauberes Hoch-/Herunterfahren | 8 € |
| **Optional:** Akku | PiSugar 3 — Betrieb ohne Kabel, ersetzt den Ein/Aus-Taster | variabel |
| **Optional:** Gehäuse | 3D-Druck, Holzbox, Brotdose, ... | variabel |

**Gesamtkosten: ca. 70–100 €** — eigene Musik, kein Abo, keine laufenden Kosten.

Alle Details zu Modellen, Optionen und Verkabelung: **[Hardware-Anleitung](docs/fuer-bastler/hardware.md)**

## Für Entwickler

Tonado ist gebaut mit **Svelte 5**, **FastAPI**, **MPD** und **SQLite**. Hardware-Services laufen auf Windows/Mac im Mock-Modus.

Entwicklungsumgebung, Tests, Deployment: **[Entwickler-Anleitung](docs/fuer-entwickler/entwicklung.md)**

## Status

**Beta (v0.5.0).** Entwickelt und getestet auf dem Raspberry Pi 3B+. Minimum ist der Pi 3B. Flashen, Ersteinrichtung und Update sind auf echter Hardware mehrfach durchlaufen (zuletzt im Dezember 2026); der Durchlauf mit Eltern, die nicht technisch sind, steht noch aus. Modelle, Zahlen und Messwerte: [Hardware-Anleitung](docs/fuer-bastler/hardware.md#kompatibilität). Was als Nächstes kommt: [Backlog](BACKLOG.md). Was sich geändert hat: [Changelog](CHANGELOG.md).

**Bekannte Einschränkungen:**

- Die Setup-Seite öffnet sich auf Android nicht von selbst — dort `http://192.168.4.1` im Browser aufrufen. Die Box sagt ihre Adresse nach dem Einrichten zusätzlich über den Lautsprecher an.
- Radio und Podcasts starteten auf der Image-Installation nicht (gemessen am 29.10.2026, Schreibrechte am Podcast-Verzeichnis). Die Ursache ist behoben; der Nachweis auf einer frisch bespielten Karte fehlt noch. Eigene Musik und Figuren waren nie betroffen.
- Weg „ohne Internet", Kartenleser, Audio, Gyro und Stromausfall sind im Image noch nicht auf echter Hardware geprüft.
- Startet die Box nach einem Update nicht mehr, gibt es noch keinen automatischen Rückweg auf die vorige Version.

## Dokumentation

Die Doku ist nach Zielgruppe sortiert:

- **Für Eltern** — [Tonado flashen](docs/fuer-eltern/flashen.md) · [Erste Schritte](docs/fuer-eltern/ERSTE-SCHRITTE.md) · [Vision](docs/VISION.md) · [Was Tonado kann](docs/fuer-eltern/features.md) · [Häufige Fragen](docs/fuer-eltern/FAQ.md) · [Updates](docs/fuer-eltern/UPDATE.md) · [Backup](docs/fuer-eltern/BACKUP.md) · [Datenschutz](docs/fuer-eltern/datenschutz.md)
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
