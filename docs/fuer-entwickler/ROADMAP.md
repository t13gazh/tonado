# Tonado — Roadmap

## Meilenstein 1: Funktionsfähige Musikbox ✓

**Ziel:** Karte auflegen → Musik spielt. Eltern steuern vom Smartphone. Hardware-Wizard konfiguriert alles.

**Status:** Alle 8 Phasen implementiert (2026-03-28). Erste Läufe auf einem Pi mit RC522 RFID und HifiBerry MiniAmp; Hardware-Referenz heute ist der Pi 3B/3B+.

### Phase 1: Kern-Backend ✓
> Nach dieser Phase: Tonado-Service läuft auf dem Pi, spielt Musik via MPD, erkennt RFID-Karten, reagiert auf Gyro-Gesten.

- Player Service (MPD direkt via python-mpd2 async)
- Card Service (RFID-Reader Auto-Detection: RC522/PN532/USB)
- Gyro Service (MPU6050 integriert)
- Config Service (SQLite WAL)
- Event Bus (asyncio, in-process)
- FastAPI Grundgerüst mit WebSocket Hub

### Phase 2: Hardware-Wizard & Setup ✓
> Nach dieser Phase: Pi bootet, öffnet Captive Portal, Wizard erkennt Hardware, WiFi verbunden, System bereit.

- Captive Portal (hostapd + dnsmasq)
- Hardware Auto-Detection (Pi-Modell, RFID, Audio, Gyro, GPIO)
- WiFi-Konfiguration via Browser
- Erster-Boot-Erlebnis mit geführter Karten-Zuweisung
- systemd Service-Integration

### Phase 3: Web-App (Player & Bibliothek) ✓
> Nach dieser Phase: Eltern öffnen App am Smartphone, sehen Player mit Cover Art, browsen Bibliothek, spielen Musik ab.

- Svelte 5 + SvelteKit Projekt (adapter-static)
- Player-Ansicht (Now Playing, Controls, Volume, Progress, Cover Art)
- Bibliothek (Cover-Grid, Liste, Suche, Filter)
- WebSocket-Integration (Echtzeit Player-State)
- i18n (Deutsch default, Englisch vorbereitet)
- Bundle-Budget: < 150 KB gzipped

### Phase 4: Karten-Management ✓
> Nach dieser Phase: Eltern scannen Karte, wählen Inhalt, Karte ist sofort nutzbar. Card Wall zeigt alle Zuweisungen.

- Karten-Wizard (Scan → Auswahl → Fertig)
- Card Wall (alle Karten als Grid mit Covers)
- Karte bearbeiten / löschen
- Karte → Ordner, Stream-URL, oder System-Kommando

### Phase 5: Content & Streams ✓
> Nach dieser Phase: Musik-Upload via Browser, Podcast-Feeds und Internetradio nutzbar.

- File-Upload (mit Fortschritt; Resume bei Abbruch steht aus)
- Ordner-/Playlist-Verwaltung
- Cover-Art Zuweisung
- Stream Service (Internetradio URLs)
- Podcast-Feeds (RSS) — Folgen werden gelistet und gestreamt. **Automatischer Download ist noch nicht gebaut:** es gibt keinen Download-Code, `podcast_episodes.downloaded`/`local_path` werden nur gelesen. Das Feature ist derzeit nicht geplant.
- Vorkonfigurierter Katalog (deutsche Kindersender)

### Phase 6: Eltern-Einstellungen & Sicherheit ✓
> Nach dieser Phase: PIN-geschützte Bereiche, Lautstärke-Limit, Einschlaftimer, Zugriffssteuerung aktiv.

- PIN-basierte Authentifizierung (Offen/Eltern/Experte)
- Maximale Lautstärke
- Einschlaftimer
- Startup-Volume
- Idle-Shutdown
- Hörbuch-Fortschritt pro Karte (Resume)

### Phase 7: System & Stabilität ✓
> Nach dieser Phase: Updates via Web-App, Backup/Restore, Read-Only Filesystem, stabil im Dauerbetrieb.

- Update-Mechanismus (via Web-App, kein SSH)
- Backup/Export (Config + Karten-Zuweisungen)
- Restore/Import
- OverlayFS (Read-Only Root) — opt-in hinter Config-Flag
- System-Info, Restart, Shutdown im Experten-Bereich

> **Verschoben auf Post-Beta:** Hardware-Watchdog mit systemd-notify-Integration (siehe [Backlog](../../BACKLOG.md), Abschnitt „Technische Schulden").

### Phase 8: PWA & Polish ✓
> Nach dieser Phase: App zum Homescreen hinzufügen, Offline-fähig, Performance optimiert.

- Service Worker (Offline-Cache für App-Shell)
- PWA Manifest + Icons
- Performance-Optimierung (Ziel: schwache Hardware wie der Pi 3B)
- Accessibility-Audit (Basis-A11y: ARIA, Focus, Kontrast — "Leichte Sprache" bleibt im Backlog für Post-Beta)
- Dokumentation für Endanwender

## Meilenstein 1.5: Beta-Readiness (vor v0.3.0-beta)
> Pre-Beta-Härtung. Kein neues Feature, nur Qualität.

- **Security-Härtung** (Phase 1): Auth-Lockdown nach Setup, X-Real-IP hinter nginx, Path-Traversal auf `/play-folder`, Captive-Portal WPA2 + Timeout, Watchdog entschärft, Tier-Checks, globales Rate-Limit, sanitized Error-Responses. ✅ umgesetzt — die zunächst offene Lücke in der sudoers-Härtung (root-ausgeführter Code lag im beschreibbaren Dienst-Verzeichnis) ist inzwischen geschlossen (siehe „Aktueller Stand")
- **Update-Härtung** (Phase 2): `asyncio.Lock` + pip-Rollback + Tests für `/update/apply`, `/update/check` PARENT-gated. ✅ erledigt
- **Test-Coverage** (Phase 3): playlist/button/websocket/gyro_service Service-Tests, parametrisierter Auth-Matrix-Test, 2s-Cooldown-Test. ✅ erledigt
- **Captive-Portal + Install E2E** (Phase 4): First-Boot-Flow auf SD-Image (Pi 3B/3B+), Install-Script Idempotenz, nginx-Limits für schwache Hardware. Pi 4 / Pi 5 Verifikation: Post-Beta. ⏳ braucht Hardware
- **Doku + Aufräumen** (Phase 5): CONTRIBUTING, SECURITY, UPDATE, BACKUP, Audit-Archiv, Pi-Kompatibilitätsmatrix. ✅ erledigt
- **Product-Decisions** (Phase 6): Gyro Tilt-forward/back (Volume vs. play_pause). ✅ erledigt (K8-Kopplung an `card.remove_pauses`)
- **WLAN-Rettung** (Post-Audit): `ConnectivityMonitor` startet das bestehende Captive Portal automatisch, wenn das Heim-WLAN anhaltend nicht erreichbar ist. Eltern-UI mit AP-Credentials + druckbarem QR-Code. ✅ erledigt (Live-Test auf Pi offen)

## Meilenstein 1.6: Flashbares Pi-Image (v0.4.0-beta) ✓
> Erstes flashbares Tonado-Image für nicht-technische Eltern. Referenz: [`pi-image-architecture.md`](pi-image-architecture.md).

- **Flashbares Pi-Image (pi-gen)**: `tonado-*.img.xz` für arm64 (Pi 3B/3B+/4/5), per Raspberry Pi Imager flashbar, kein SSH/Terminal nötig. CI-Build aus `v*`-Tag, signiert (SHA256 + cosign keyless). ✅ erledigt (headless-Boot auf echter Hardware noch im Field-Test, bis dahin bleibt der SSH-Install-Pfad die erprobte Route)
- **Setup-Wizard-Umbau (Single-Radio / Offline-first)**: Boot-Scan-Cache statt Live-Scan + manuelles SSID-Feld (CYW43455 kann nicht zugleich AP halten und scannen); Online-Abschluss schaltet um statt zu überlappen: der Setup-AP wird gestoppt, die Heim-WLAN-Verbindung versucht und bei Fehlschlag der Setup-AP wieder aufgespannt (`POST /api/setup/wifi/switch`) — ein Radio kann nicht gleichzeitig AP halten und sich verbinden (am Pi 3B+ gemessen, UAT 2026-10-29). Nach Erfolg findet das Handy die Box nicht von selbst wieder; der Wizard zeigt nach 45 s eine Hinweisseite mit QR-Code und `tonado.local`; neue Gabelung „Mit Heim-WLAN verbinden" vs. „Ohne Internet nutzen" mit permanentem Recovery-AP; Audio-Overlay schreibt `config.txt` + Auto-Reboot am Setup-Ende. ✅ erledigt

## Meilenstein 1.7: Veröffentlichungsreife Beta (Reihenfolge festgelegt 2026-12-17)

> Ziel ist ein Image, das man guten Gewissens veröffentlichen kann. Weiterentwickelt wird danach über den Zweig `release`, ohne neues Image — der Weg dafür steht (siehe [`release-prozess.md`](release-prozess.md)).

Begründung der Reihenfolge: zuerst, was einen fremden Nutzer am Reinkommen hindert, dann, was ihn nach einem misslungenen Update rettet, und zum Schluss der teure Hardware-Durchlauf — als Abnahme auf genau dem Stand, der ins Image geht. Wer früher prüft, prüft einen Stand, den es danach nicht mehr gibt. Einzelheiten und Befunde je Punkt im [Backlog](../../BACKLOG.md).

1. **Android-Einstieg ins Einrichtungs-WLAN** — erst messen (nginx-Zugriffsprotokoll), dann entscheiden. Die Standard-Antworten auf die Verbindungsprüfungen von Android, Windows und Apple sind bereits gebaut und greifen bei Android trotzdem nicht.
2. **Webserver liefert fehlende Dateien unter `/_app/` als 404** statt der Startseite. An drei Stellen: `install.sh`, pi-gen-Stufe `03-tonado-config`, Update-Weg für Systemdateien.
3. **Rollback, wenn der Dienst nach einem Update nicht mehr startet.** Abgegrenzt vom Fall „Box bootet gar nicht mehr" (Watchdog, Technische Schulden).
4. **Eine Datenbank an einem Ort** — Beifang von Punkt 3, eine Zeile in `install.sh` plus `core/settings.py` geradeziehen.
5. **Kompletter Durchlauf auf echter Hardware** als Abnahme: Weg „ohne Internet", Kartenleser, Audio, Gyro, Update, Stromausfall, Radio und Podcasts auf frisch bespielter Karte.

## Aktueller Stand (Dezember 2026)

Letzte Version: **`v0.5.0-beta`** (2026-12-17). Seit `v0.4.1-beta` (2026-06-11) sind der Lizenzwechsel auf GPL-3.0, zwei geschlossene Sicherheitslücken (Werksreset ohne Auth, umgehbare PIN-Sperre), die WLAN-/Setup-AP-Fixes, der optionale Akku-Betrieb (PiSugar 3, am Pi 3B+ teilweise erprobt), die Gesten-Kalibrierung, der eigene Update-Zweig samt Vollbild-Ansicht und die erste Hälfte des Design-System-Umbaus dazugekommen; nachzulesen im [CHANGELOG](../../CHANGELOG.md). Flashen, Ersteinrichtung und Update sind am Gerät mehrfach durchlaufen.

Die Häkchen in den Meilensteinen 1 bis 1.6 beziehen sich darauf, dass die jeweilige Funktion **gebaut** ist, nicht darauf, dass alles daran erledigt wäre. Offen und im [Backlog](../../BACKLOG.md) geführt:

- **Trennung von Dienst-Code und root-Code:** behoben. Die root-ausgeführten Helfer und Units liegen root-eigen außerhalb des Dienst-Verzeichnisses. Gilt erst für frisch aufgespielte Abbilder; auf dem Gerät noch nicht geprüft.
- **Korrektheits-Befunde aus dem Audit vom Dezember 2026** (PIN-Prüfung blockiert die Event-Loop, kein MPD-Reconnect, Restore ohne Schlüssel-Whitelist, WLAN-Riegel, fehlende Zeitbudgets u. a.): behoben, Gerätetest steht aus.
- **Headless-Erstboot mit nicht-technischen Eltern** — noch nicht durchlaufen; die Entwickler-Prüfung am Pi 3B+ (29.10.2026) deckt nur einen Teil des Wegs ab.
- **Mindest-Hardware:** Der Pi Zero W wird nicht mehr unterstützt und nicht mehr gebaut. Minimum ist der Pi 3B (64-Bit, 1 GB RAM, WLAN), empfohlen sind 3B+ sowie 4/5. Es gibt nur noch ein Image (arm64). Ein Wechsel der Betriebssystem-Grundlage ist geplant.

## Meilenstein 2: Erweiterungen (Zukunft)

> **Leitplanke:** Tonado bleibt eine Kinder-Musikbox, kein Smart-Home-Hub (siehe [VISION](../VISION.md#was-tonado-nicht-ist)). Erweiterungen, die das Kernerlebnis „Figur auflegen → Musik spielt" erweitern, nicht ersetzen.

- Spotify Connect — **nur als Receiver** (Box erscheint in der Spotify-App als Abspielziel). Keine Spotify-Player-Logik in Tonado selbst.
- AirPlay / Chromecast — ebenfalls Receiver-Modus
- TeddyCloud / TAF-Kompatibilität (Import fremder Figur-Zuordnungen)
- BLE-Provisioning (WiFi-Setup via App statt Captive Portal)
- 3D-Druck-Gehäuse-Vorlagen
- LED-Ring Integration
- Display-Support (E-Ink oder kleines LCD)
- Community-Plugin-System
- Englische Dokumentation

## Prinzipien für die Umsetzung

1. **Jede Phase ist eigenständig testbar.** Nach Phase 1+2 funktioniert die Box über die Kommandozeile. Nach Phase 3 über den Browser.
2. **Schwache Hardware ist der Performance-Test.** Der Pi 3B ist die Referenz: Wenn es dort flüssig läuft, läuft es überall.
3. **Keine Phase ohne Hardware-Validierung.** Code wird auf dem echten Pi getestet, nicht nur im Unit-Test.
4. **UX vor Features.** Lieber weniger Features die perfekt funktionieren als viele halbgare.
