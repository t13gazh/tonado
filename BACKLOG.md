# Backlog

> **UX-Leitlinie:** So einfach wie möglich. Kein überladenes UI. Besser als alle anderen Apps. Layouts testen, ausprobieren, verwerfen, umbauen — bis Nutzer sagen: "Das ist durchdacht, das sieht geil aus."

> Der Pre-Beta-Audit (April 2026) ist abgearbeitet. Findings-Historie: [`docs/archive/pre-beta-audit-findings.md`](docs/archive/pre-beta-audit-findings.md). Offene Punkte sind unten in die aktiven Listen überführt.

## Beta-Blocker (aus Pre-Beta-Audit, erledigt)

Scope für `v0.3.0-beta` (ausgeliefert 2026-04-22): die physisch vorhandene Hardware — Pi 3B+ und Pi Zero W. Pi 4 / Pi 5 werden in einer kommenden Beta-Iteration nachgezogen, sobald ein Gerät verfügbar ist.

- [x] Install-Script End-to-End auf echter SD-Karte (2026-04-22 auf Zero W mit 4 GB Bookworm-Lite durchgespielt, Service startet sauber).
- [x] Pi-Kompatibilitätsmatrix Live-Tests auf Pi 3B+ und Zero W (H8) — Zero W 0.2.1-alpha: Install sauber, CPU 40 °C idle, RAM 160/427 MB, keine Errors in 10 min. 3B+ ebenfalls live.
- [x] Performance-Optimierung Pi Zero W — Idle-Werte entspannt, keine Optimierung für Beta nötig (siehe Zahlen oben).
- [x] Hardcoded UI-Strings → i18n (umgesetzt — Stand Audit 2026-04-19: 559 `t()`-Aufrufe, 0 hardcoded Strings in 29 Svelte-Komponenten).

**Captive-Portal-First-Boot E2E** ist an das Pi-Image gebunden und rückt daher mit in Post-Beta: mit dem heutigen Install-Script muss der Pi ohnehin vorher per WLAN oder LAN erreichbar sein, weil das Script via `curl | sudo bash` über SSH läuft. Erst das Pi-Image zum Flashen (Prio-3 unten) macht das AP-First-Boot-Szenario realistisch — siehe [`docs/fuer-entwickler/install-strategy.md`](docs/fuer-entwickler/install-strategy.md).

## Setup-Wizard (offen)

- [ ] Status-LED Steuerung via ButtonService (GPIO 23, Blinkmuster für Boot/Play/Error).
- [ ] Hilfe/Troubleshooting als Popup aus Git-Docs laden.

## Update-Mechanismus (Folgearbeit)

Die 0.3.0-beta-Live-Test-Findings sind in der Welle „Update-Pfad hardenen" (2026-04-23) abgearbeitet: Apply-Bug mit pip-Timeout behoben, Progress-UI inline, `Cache-Control: no-store` auf `/api/system/update/*` + `/info` + `/health`, Rate-Limit-Bucket für Update-Check, sudoers-Minimalregel statt Pauschal-NOPASSWD, Uvicorn auf Localhost. Details im CHANGELOG unter `[0.3.1-beta]`. Offene Punkte für künftige Wellen:

- [ ] **Frontend-Asset-Hash-Konsistenz bei Rebuilds.** Rebuild-Commits pro Source-Welle decken das im normalen Workflow ab; fragil bleibt der Fall „manueller `git reset --hard` + `git clean -fdx`". Entweder `prestart`-Hook im Service, der `index.html`-Assets gegen `_app/immutable/` prüft und bei Diskrepanz einen `npm run build` triggert — oder Build-Strategie so, dass das gar nicht passieren kann.
- [ ] **Restart-Success-Check serverseitig (F6 aus Audit).** Aktuell: `_fire_and_forget` feuert `systemctl restart`, Response geht raus bevor Restart greift. Frontend pollt `/info` und verifiziert die neue Version — reicht für Welle 1. Langfristig: Server-seitiger Post-Start-Healthcheck, der „success"-Response erst liefert, wenn der neue Stand läuft.
- [ ] **`core/settings.py:30` Host-Default auf 127.0.0.1.** systemd-Unit überschreibt zwar via `--host 127.0.0.1`, aber der Default-Wert ist noch `0.0.0.0`. Kein aktiver Impact, Hygiene-Fix.
- [ ] **install.sh Sudo-Hinweis bei Direkt-Root-Aufruf.** Wenn Script ohne `sudo` als root gestartet wird (z. B. via `sudo su -`), ist `$SUDO_USER` evtl. leer → Fallback `pi`. Auf Bookworm-Installationen ohne `pi`-User: sudoers-Regel matcht nie, Restart-Feature silent broken. Abort-Pfad bereits vorhanden, aber unklar formuliert — Hint einbauen „Bitte `sudo bash install.sh` nutzen".
- [ ] **install.sh mktemp-Trap.** `trap 'rm -f "$SUDOERS_TMP"' EXIT` robuster als doppelte manuelle `rm -f`. Derzeit kein globaler Trap, risikofrei nachziehbar.
- [ ] **Update-Dialog Dismiss + Versions-Delta (UX-Follow-up aus Review).** Success-Auto-Dismiss 3 s ist knapp für Eltern, die während der 2-min-Installation anderes tun. Entweder Auto-Dismiss auf 30 s, oder explizites „Fertig"-Bestätigen. Zusätzlich: `{alt} → {neu}`-Versionsanzeige plus zugänglicher Link „Was ist neu?" mit Changelog. `no_changes`-Wording freundlicher („Alles erledigt — du bist auf vX" statt „Box ist bereits aktuell").

## Update-System-Härtung (Post-Beta, aus Security-Audit)

Die Welle 1 schließt die HIGH-Findings F1 (Rate-Limit), F2 (sudoers), F5 (Localhost-Binding), F7 (Cache-Control). Diese Findings bleiben offen:

- [ ] **F3 — Release-Signatur / Checksum-Verifikation.** `git pull` zieht aktuell unsigniert. Bei Kompromittierung des Upstream-Repos keine Gegenwehr. Minimal: signierte Git-Tags + `git verify-tag` vor Apply. Komplett: SHA-256-Manifest pro Release, im UI sichtbar. Sinnvoll parallel zur Umstellung auf GitHub-Releases-API (siehe „Prio 2.5 — Update-System ausbauen").
- [ ] **F4 — Atomic Update via Staging-Dir + Symlink-Swap.** Aktuell: In-place `git pull` hinterlässt bei Fehlschlag inkonsistenten Tree. Zielbild: Download + pip install in `releases/<version>/`, atomarer Symlink-Swap `current -> releases/<version>`, Boot-Failure-Rollback via systemd `OnFailure=`. Überschneidet sich mit Prio 2.5 und sollte dort gebündelt bearbeitet werden.
- [ ] **F8 — Git-Arg-Hardening.** `_git(*args)` nimmt Variadic; derzeit alle Aufrufe mit Literalen, keine Injection. Bei künftiger Erweiterung (Custom-Branch-Update o.ä.) Allowlist für Top-Level-Kommandos, Argumente explizit whitelisten.

## Pi-Image Folge-Items (aus Pi-Image-Welle 2026-04-23)

Die erste Image-Welle (`scripts/pi-gen-stage/stage-tonado/` + First-Boot-Logik + Wizard-Abschluss) ist bewusst auf „lokal baubar" beschnitten. Diese Items ziehen das Bild zum automatisierten, signierten Release-Image:

- [x] **GitHub Action für Image-Build (`.github/workflows/pi-image.yml`).** Umgesetzt mit v0.4.0-beta. x86-Runner + QEMU, Matrix arm64 + armhf, Trigger auf `v*`-Tags und `workflow_dispatch`. Caching für pi-gen-Stages und apt. Upload als Release-Asset via `gh release upload --clobber`. Struktur und YAML-Skeleton in [`docs/fuer-entwickler/pi-image-ci.md`](docs/fuer-entwickler/pi-image-ci.md).
- [x] **QEMU-Smoke-Test in CI** (`scripts/ci/qemu-smoke.sh`). Umgesetzt: primär Offline-Inspektion des Rootfs mit harten Asserts, der QEMU-Boot-Teil ist best-effort (`continue-on-error`).
- [x] **Cosign keyless Signing + `actions/attest-build-provenance`.** Umgesetzt. Null-Aufwand-Signatur via GitHub OIDC, User kann mit `cosign verify-blob` prüfen. SHA256 bleibt zusätzlich. GPG-Schlüsselverwaltung vermeiden.
- [x] **Eltern-Doku `docs/fuer-eltern/flashen.md`.** Geschrieben (v0.4.0-beta). Offen bleibt nur, Screenshots des Raspberry Pi Imager zu ergänzen.
- [ ] **Release-Tag GPG-Signieren.** Aktuell ist der Tonado-Image-Build auf Commit-SHA-Pinning (`TONADO_EXPECTED_SHA`) angewiesen, weil Tags unsigniert sind. Sobald der Release-Prozess signierte Tags produziert, im pi-gen Chroot-Script `git verify-tag "${TONADO_TAG}"` aktivieren und den SHA-Pin optional machen.
- [ ] **Custom-Repository-Eintrag im Raspberry Pi Imager (post-Beta).** Schema V4-JSON (siehe Research-Report), Eltern wählen Tonado direkt im Imager-OS-Picker. Erst lohnend, wenn Antrag auf Upstream-Aufnahme in `raspberrypi/rpi-imager` läuft.
- [ ] **SSH-Hardening: Default Key-Only (Security F10).** Heute ist SSH an und akzeptiert sowohl Passwort (wenn vom Imager gesetzt) als auch Key. Nach Pre-Beta-Audit empfohlen: `PasswordAuthentication no` als Toggle im Setup-Wizard (nach Heim-WLAN-Connect). Bastler können es an lassen, Standard-Eltern sind Key-Only.
- [ ] **Reset-Taster Hardware-Weg.** Im Alltag: Heim-WLAN wechselt, Box hängt im Nirgendwo. Heutiger Fallback ist die WLAN-Rettung (Box spannt automatisch AP auf nach Timeout). Ergänzung: physischer Reset-Knopf (GPIO) zwingt in Setup-Modus — für den Fall, dass die Rettung nicht automatisch greift.
- [ ] **Demo-Content — leer lassen ist die Entscheidung, aber dokumentieren.** Erste Box zeigt keine Musik. Radio/Podcast-Katalog (Prio 3) füllt das in späterer Welle. Eltern-Doku soll den Erwartungshorizont setzen: „Lade deine Musik hoch oder stöber im Radio-Katalog."

## Pi-Image Härtung (aus AP-Konsolidierungs-Welle 2026-06-10)

Findings aus dem Review der Boot-Fix-Welle, bewusst auf Post-Beta verschoben (kein Release-Blocker; die Welle macht das Image boot- und setup-fähig):

- [ ] **Inaktivitäts-Timeout für den offenen Setup-AP.** Der Setup-AP ist offen (Henne-Ei: Eltern haben noch keine Creds) und systemd-owned ohne Zeitlimit — er bleibt offen, bis `.setup-complete` geschrieben ist. Bei nie abgeschlossenem Setup bleibt das Funk-Fenster dauerhaft offen; ein Nachbar in Reichweite könnte den Wizard bedienen (Heim-PSK-Bruteforce ist via `PROBE_FAIL_LOCKOUT=10` gedeckelt, das Hijack-Fenster aber nicht). Lösungsidee: Watchdog/`RuntimeMaxSec`, der nach N Stunden ohne Setup-Fortschritt rebootet. Security-Review-MEDIUM.
- [ ] **PSK-Übergabe an setup-ap.sh härten (argv → stdin).** `captive_portal.py` ruft `sudo -n setup-ap.sh start secured <ssid> <psk>` — das Recovery-AP-PSK ist kurz in `/proc/*/cmdline` + `auth.log` sichtbar (nur root/pi lokal). Akzeptabel für einen LAN-Recovery-AP, aber sauberer wäre PSK über stdin/Datei in `/run` statt argv. Security-Review-LOW.
- [ ] **WLAN-Regdomain-Persistenz auf Bookworm/NetworkManager verifizieren.** Der Setup-AP selbst kommt hoch (hostapd `country_code=DE` + rfkill-unblock in firstrun). Offen: ob der `wpa_supplicant.conf`-`country=`-Fallback in `03-tonado-config` auf einem NetworkManager-System überhaupt greift (NM konsumiert die Datei evtl. nicht) — dann wäre der STA-Modus (Heim-WLAN, 5-GHz-Kanäle) regdomain-eingeschränkt. Auf echter HW prüfen, ob `raspi-config nonint do_wifi_country DE` reboot-persistent wirkt; ggf. NM-natives Setzen ergänzen oder den toten Fallback ehrlich kommentieren. Network-Review-MEDIUM.

## Pi-Image Headless-UAT (v0.4.0-beta, 2026-06-11)

Erste echte Headless-UAT des geflashten arm64-Images auf Pi 3B+ (kein Monitor/Tastatur — getestet wird das Image so, wie es ausgeliefert wird). Zwei Boot-Blocker gefunden **und gefixt** (Code committet und mit v0.4.1-beta ausgeliefert: `7bfdbea` Release-vor-Upload, `a6b6aca` Exec-Bit, `32e38b2` Deadlock). Danach drei nachgelagerte Wizard-Befunde (schichtweise aufgetaucht — ein Blocker hatte die dahinterliegenden Fehler maskiert).

### Gefixt (Boot — auf echter HW validiert)

- [x] **Exec-Bit auf `system/*.sh`** (`a6b6aca`). Windows-Git committete die Runtime-Skripte `100644` → systemd `ExecStart` scheiterte `203/EXEC`, firstrun + Setup-AP starteten nie, Box headless-unerreichbar. Fix 3-schichtig (git +x, Stage-02-`chmod`, qemu-Smoke-Assert).
- [x] **systemd-Deadlock in `firstrun.sh`** (`32e38b2`). `Before=ssh.service`, rief aber synchron `systemctl start ssh.service` von innen → zirkulärer Deadlock, wedgte die ganze systemd-Job-Queue, `multi-user.target` nie erreicht. War hinter dem Exec-Bit-Bug maskiert. Fix: firstrun fasst `ssh*` nicht mehr per systemctl an; `Before=` (jetzt inkl. `ssh.socket`) regelt die Reihenfolge ohnehin.
- **Folge:** Tag `v0.4.0-beta` (@ `c05fef1`) enthielt diese Fixes **nicht**; sie sind mit `v0.4.1-beta` ausgeliefert. Headless-Boot bis zum „Tonado-Setup"-AP ist auf Pi 3B+ bewiesen (UAT 2026-10-29, Schritte 1-3). Das automatische Öffnen der Setup-Seite **nicht**: Android zeigt die Seite nicht von selbst, `http://192.168.4.1` muss von Hand aufgerufen werden (offener Punkt, siehe unten).

### Umgesetzt (Wizard-Rework, 2026-06-11 — mit v0.4.1-beta ausgeliefert, echte-HW-Re-UAT offen)

Produktentscheidung 2026-06-11: **Offline-First-Fork.** Tests grün, Frontend baut. Querverweis: Der Wizard-Pfad „Ohne Internet nutzen" deckt den Kern des Prio-2-Items „Offline-Modus" ab; der App-Schalter (Streaming-Features sichtbar deaktivieren) und die „WLAN-Verwaltung in Einstellungen" bleiben offen. Der Review deckte zusätzlich einen **latenten Online-Abschluss-Blocker** auf (Online-Pfad rief nie `complete_setup()` → Box nie „fertig", Monitor nie gearmt, PIN-Gate umgangen — mitgefixt).

- [x] **Offline-Modus als erstklassiger Wizard-Pfad.** Umgesetzt: Fork „Mit Heim-WLAN" / „Ohne Internet", `/api/setup/complete {mode}`, Offline-Box self-hostet das gesicherte „Tonado"-Netz nach jedem Boot (`captive_portal` owner=`offline`, kein Timeout), Auto-Fallback-Monitor deaktiviert.
- [x] **WLAN-Scan Boot-Scan-Cache + manuelle Eingabe.** Umgesetzt: `imager-wifi-probe.sh` cacht den Boot-Scan nach `/run/tonado/wifi-scan.json`, Wizard zeigt Liste + immer sichtbare manuelle SSID-Eingabe. (Review-Fix: Colon-SSID-Parsing korrigiert, sonst hätte eine `:`-SSID die ganze Liste gekillt.)
- [x] **Connect auf einem Funkmodul: Umschalten mit Rückfall.** Die frühere Annahme „AP bleibt während der Probe oben“ war auf einem Radio falsch (UAT 2026-10-29, Pi 3B+). Seitdem: Test erst am Ende, Setup-WLAN stoppt, Verbindung wird versucht, bei Fehler kommt das Setup-WLAN zurück (`POST /api/setup/wifi/switch`). **Offen:** Echt-Hardware-UAT für Erfolg, falsches Passwort, Stromausfall und Prozess-Kill mitten im Wechsel.
- [x] **Audio-Testton-Aktivierung.** Umgesetzt: `apply-audio-overlay.sh` schreibt das `dtoverlay` (+ `dtparam=audio=on`-Konflikt), Auto-Reboot am Setup-Ende, Hinweis am Testton.
- [x] **Wizard-Endschritt Endlossuche.** Aufgelöst durch den Offline-Fork (echter Ausweg ohne Heim-WLAN); Online-Pfad behält harten Timeout + Fehlerausgang.

**Offen nach dem Rework (kein Beta-Blocker):**

- [x] **QEMU-Smoke-Test (`scripts/ci/qemu-smoke.sh`) Check-Bugs gefixt — CI-Validierung beim nächsten Build ausstehend.** Der Job ist `continue-on-error: true` und war bei JEDEM Build rot (auch dem ersten grünen), lieferte also kein echtes Gate — alle FAILs waren Check-Fehler, nicht Image-Fehler. Gefixt: (a) **Unit-Check** `[ -e … ]` → `[ -L … ]` (die Stage legt ABSOLUTE Symlinks, denen `-e` vom Mount auf den CI-Host folgt). (b) **cmdline.txt-Checks** lesen jetzt von der gemounteten Boot-Partition `p1` (vorher leerer `/boot`-Mountpoint im Rootfs). (c) **dnsmasq „not enabled"**-Check entfernt (redundant — `mask` überstimmt einen `*.wants`-Überrest, war False-Positive; der „masked"-Check bleibt). (d) **build-essential**-Check auf `find -type f -name 'gcc*'` umgestellt (folgt keinen Symlinks auf den Host mehr; fängt aber ein echtes gcc-Binary). **Offen:** beim nächsten Image-Build prüfen, ob der Smoke-Test grün wird; falls `build-essential purged` dann noch failt, ist gcc real im Image (autoremove unvollständig) — echtes Finding, separat behandeln. `bash -n` clean, lokal nicht ausführbar (braucht Linux+root+losetup).
- [ ] **DAC-Overlay-Aktivierung von der Wizard-UI aus unerreichbar (MEDIUM).** `setup_audio` kann ein noch-inaktives I2S-Overlay aktivieren, aber die UI sendet immer `hw:N` aus den **erkannten** (= bereits aktiven) Outputs, nie einen logischen DAC-Token. Das Image bäckt **kein** `dtoverlay=hifiberry-dac` vor (in `scripts/pi-gen-stage/` nicht vorhanden) — Auswirkung für Boxen mit HifiBerry neu bewerten. Sauber wäre: Frontend bietet eine synthetische „HifiBerry DAC"-Option, die `"i2s"` postet, wenn keine I2S-Karte erkannt ist — ODER den toten Heuristik-Zweig entfernen.

## Pi-Image Re-UAT (Pi 3B+, 2026-10-29) — offene Befunde

Quelle: Gerätetest am 29.10.2026, Image aus dem Dry-Run zum Stand `0701d2c`. Schritte 1-4 durchlaufen, Schritt 5 (Weg ohne Internet) und alles danach offen.

- [ ] **Radio und Podcasts im Image nicht nutzbar (HOCH).** `Service 'stream' failed to start: Permission denied: /home/pi/tonado/podcasts`. Der Dienst läuft als `pi`, das Verzeichnis gehört nicht ihm bzw. existiert nicht. Betrifft nur die Image-Installation, nicht den SSH-Install-Pfad. Fix gehört ins pi-gen-Stage-Skript (Verzeichnis anlegen + `chown`), nicht in den Laufzeit-Code. Wirkung am Pi noch unbelegt.
- [ ] **Setup-Seite öffnet sich auf Android nicht von selbst (MITTEL).** Captive-Portal-Weiterleitung ist eingerichtet, greift aber nicht; `http://192.168.4.1` muss manuell aufgerufen werden. In der Eltern-Doku jetzt ehrlich beschrieben, technisch offen. Nächster Schritt: prüfen, ob dnsmasq/nginx die von Android erwarteten Prüf-Adressen überhaupt beantworten (`connectivitycheck.gstatic.com/generate_204`).
- [ ] **Hinweisseite nach dem WLAN-Wechsel am Handy ungeprüft (MITTEL).** Nach 45 s erscheint „Handy wieder verbinden" mit QR-Code. Code ist da, am Android-Gerät nie gesehen. Gehört in den Re-UAT.
- [ ] **Stromausfall mitten im WLAN-Wechsel nur per Test abgedeckt (MITTEL).** `_recover_interrupted_switch` ist durch Tests gedeckt, am Gerät nie ausgelöst. Prüfen: Stecker ziehen und Prozess abschießen, je während des Wechsels — die Box muss mit Setup-WLAN wiederkommen.
- [ ] **`userconf.txt` wirkt im Image nicht (NIEDRIG).** Bei `DISABLE_FIRST_BOOT_USER_RENAME=1` wird die Datei nicht verarbeitet, der Benutzer `pi` behält ein Zufallspasswort — SSH-Login per Passwort scheitert. Der Kommentar im Workflow behauptet das Gegenteil und muss berichtigt werden. Für Eltern ohne Belang, für Bastler-Diagnose relevant.
- [ ] **Harmlose Warnung `ignored null byte` in `imager-wifi-probe.sh:79` (NIEDRIG).** `json_escape` liefert Rückgabewert 0, die Warnung stört nur im Journal.

## Audit 2026-12-01 (Sicherheit, Korrektheit, Überbau)

Vollständige Berichte: [`docs/archive/audit-2026-12-01.md`](docs/archive/audit-2026-12-01.md), [`docs/archive/ux-review-2026-12-01.md`](docs/archive/ux-review-2026-12-01.md), [`docs/archive/doku-review-2026-12-01.md`](docs/archive/doku-review-2026-12-01.md). Jeder Fund dort mit Datei:Zeile und Fehlerweg. Erledigt und im CHANGELOG: K-1 (Reset ohne Auth), K-2 (gefälschte Absender-Adresse), K-3/K-4 (Rückfall aufs Setup-WLAN), K-5 (Startschleife durch alte Playlist-Namen).

### Braucht eine Entscheidung, bevor jemand anfängt

- [ ] **K-6 — Es gibt keine Integritätsgrenze zwischen Dienst-Code und root-Code (HOCH).** `chown -R pi:pi /opt/tonado` (`system/install.sh:440`, `scripts/pi-gen-stage/stage-tonado/04-tonado-finalize/00-run.sh:25`) macht genau die Skripte dem Dienst-Benutzer schreibbar, die `sudoers` passwortlos **als root** ausführt (`setup-ap.sh`, `apply-audio-overlay.sh`) — und die systemd-Units zeigen ins Repo statt nach `/etc`. Wer irgendwo eine Datei als `pi` schreiben kann, hängt eine Zeile an `setup-ap.sh` und ist root; die sorgfältige sudoers-Härtung ist damit wirkungslos.
  **Der Haken, der die Entscheidung erzwingt:** Das Selbst-Update macht `git pull` als `pi` im Installationsverzeichnis (`core/services/system_service.py:136`). Setzt man die Skripte einfach auf `root:root`, scheitert jedes Update, das sie anfasst — ein halber Fix bricht also den Update-Pfad. Mögliche Wege: (a) privilegierte Skripte beim Installieren nach `/usr/local/lib/tonado/` kopieren (root:root), sudoers auf diesen Pfad zeigen lassen, und im Update einen privilegierten Nachinstallations-Schritt ergänzen; (b) Update insgesamt auf das geplante Release-Archiv-Verfahren umstellen (siehe „Prio 2.5") und dort gleich richtig trennen; (c) bewusst so lassen, mit der Begründung, dass die Box im Heimnetz steht. Betrifft Installer, Image-Stage und Update-Pfad — mit Hardware-Durchlauf, nicht nebenbei.

  **Stand 2026-12-08 nach Architektur-Review** ([`docs/archive/doku-und-k6-review-2026-12-08.md`](docs/archive/doku-und-k6-review-2026-12-08.md), Abschnitt C): Der Befund ist **breiter** als hier notiert — die systemd-Units werden per `ln -sf` ins Repo symlinkt (`04-tonado-finalize/00-run.sh:34-40`), also ist eine `pi`-schreibbare Unit-Datei ein **zweiter Weg zu root**, ganz ohne sudo. Weg (a) ist gewählt, aber in präzisierter Form: nicht den Baum umdrehen, sondern die 8 root-ausgeführten Dateien herausnehmen (4 `.sh` nach `/usr/local/lib/tonado/`, 4 Units als echte Kopien nach `/etc/systemd/system/`), plus `/opt` selbst auf `root:root 755` (`02-tonado-code/00-run.sh:33` gibt es heute an uid 1000 = `pi`, was jede Umkehr des Unterbaums aushebelt), plus **ein** root-`update.sh`, das die root-Artefakte aus einem frischen, von `pi` nie berührten Shallow-Clone installiert. Verworfen: `/opt/tonado` komplett root-eigen machen — ein `chown` auf ein vorher `pi`-schreibbares `.git` ist Vertrauens-Wäsche, weil `git`s `safe.directory` nur den Eigentümer prüft und `git pull` danach `.git/hooks/*`, `core.hooksPath` und `filter.*` als root honoriert.
  **Geklärt 2026-12-08 — es gibt keine anderen Boxen.** GitHub-Zahlen: 0 Sterne, 0 Abspaltungen, 0 Beobachter, 0 Seitenbesucher in 14 Tagen; Image-Downloads seit Juni 2× Pi 3B+ / 1× Pi Zero W, deckungsgleich mit dem eigenen UAT vom 2026-10-29 („Release-Image statt Artifact"). Die 9 Klone bei 0 Besuchern sind Scanner. **Damit ist die Migration „neu flashen"** — der riskante Teil (ein Lauf, der die Lücke selbst benutzt, um sie zu schließen) entfällt vollständig. Vor dem ersten echten Fremdnutzer erneut prüfen.

### Korrektheit (aus dem Audit, verifiziert, noch offen)

- [ ] **M-1 — Die Box friert bei jeder PIN-Eingabe kurz ein.** Die Passwort-Prüfung (100 000 Runden) läuft im Ereignis-Schleifen-Thread; auf dem Pi Zero W steht in der Zeit alles, auch die Wiedergabe. In einen Arbeits-Thread verlagern.
- [ ] **M-2 — Nach einem Neustart von MPD ist die Wiedergabe tot.** Kein Wiederverbinden, dazu eine Protokollzeile pro Sekunde (SD-Karten-Verschleiß). Wiederverbinden mit wachsender Wartezeit.
- [ ] **M-3 — Sicherung einspielen schreibt jeden Konfigurationsschlüssel.** Eine manipulierte oder alte Datei kann Eltern aussperren. Nur freigegebene Schlüssel übernehmen (passt zum geplanten zentralen Schlüssel-Verzeichnis).
- [ ] **M-4 — Zwei gleichzeitige WLAN-Wechsel möglich.** Der Riegel ist nicht atomar; zwei Anfragen starten zwei Wechsel, die sich gegenseitig sabotieren.
- [ ] **M-5 — „Fehlgeschlagen" auf einer fertig eingerichteten Box.** Scheitert ein Schritt nach dem Schreiben der Abschluss-Markierung, meldet die Box Fehler, und der zweite Versuch läuft in eine Sackgasse (409).
- [ ] **M-6 — Kein Zeitbudget für den WLAN-Wechsel**, und die Hilfsfunktion für Systembefehle hat keine Zeitgrenze — ein hängender Befehl hängt den Wechsel.
- [ ] **M-7 — Netzname mit Doppelpunkt zerlegt die WLAN-Liste.** Die Entschärfung in `imager-wifi-probe.sh` ist wirkungslos (in echtem bash nachgestellt).
- [ ] **M-8 — `health.buttons` wird gesendet und im Frontend verworfen** — Tasten-Zustand ist nirgends sichtbar.
- [ ] **M-9 — `POST /api/player/play-urls` mit leerer Liste antwortet 500**, ohne Anmeldung erreichbar.
- [ ] **M-10 — Abgebrochene Gyro-Kalibrierung tötet die Gesten dauerhaft** und lässt eine Abfrage mit 5 Hz stehen.
- [ ] **M-11 — Geteilte Datenbank-Verbindung plus ausdrückliches `rollback()`:** ein gleichzeitiger Kartenscan kann ein halb umbenanntes Verzeichnis festschreiben.

### UX (aus dem UX-Review, von mir an der Codestelle bestätigt)

- [ ] **Notch-Abstand doppelt im Einrichtungs-Assistenten** (`web/src/routes/setup/+page.svelte:278` setzt `h-dvh` innerhalb des Layouts, das schon `h-dvh` + Notch-Abstand hat) — auf Geräten mit Aussparung rutscht „Weiter" aus dem Bild. Einzeiler.
- [ ] **Sicherung einspielen ohne Rückfrage und ohne Fehlerbehandlung** (`web/src/routes/settings/system/+page.svelte:293`) — überschreibt Figuren und Einstellungen sofort; schlägt es fehl, passiert sichtbar nichts.
- [ ] **Notfall-Passwort nicht kopierbar** (`web/src/app.css:34` setzt `user-select: none` global) — ausgerechnet dort, wo es abgeschrieben werden muss.
- [ ] **Auge-Symbol im Notfall-WLAN-Schritt schließt die Tastatur** (`RecoveryWifiStep.svelte:156`) — im WLAN-Schritt längst behoben, die Geschwister-Stelle vergessen.
- [ ] **Herunterfahren ohne Abbrechen am selben Ort** (`settings/system/+page.svelte:636`), **doppeltes rotes Band** auf der Systemseite, **neun Fingerziele unter 44 px**, **iOS-Link zu den WLAN-Einstellungen wird auch auf Android gezeigt** (`CompleteStep.svelte:574`) und tut dort nichts.
- [ ] **Fokus-Ring-Falle nur halb gelöst** (`app.css:90-104` nimmt nur Eingabefelder aus; Knöpfe in scrollenden Bereichen werden weiter abgeschnitten, 7 Stellen).
- [ ] **Konsistenz-Ist-Stand** für das geplante Komponenten-Set: noch 8 Auswahl-Sprachen, 2 Schalter-Varianten, 3 Knopfhöhen, 5 Fehlerdarstellungen (13 rohe rote Zeilen), 4 Einstellungszeilen-Layouts. Der Review enthält 10 Bausteine mit vorhandener Blaupause im Repo und eine Reihenfolge, deren erste Stufe 14 risikolose Einzeiler sind.

## Betriebssystem-Grundlage: Wechsel auf Raspberry Pi OS Trixie (eigener Meilenstein)

- [ ] **Unser Image baut auf der Legacy-Grundlage.** Faktenlage vom 2026-12-08, recherchiert: Raspberry Pi OS auf Debian 13 („Trixie") ist seit **6. Oktober 2026 die Standardversion**, Bookworm wird nur noch als Legacy-Image angeboten. Der **reguläre** Sicherheitssupport für Debian 12 endete am **12. Juli 2026**; wir hängen seitdem an Debian-LTS (bis 30. Juni 2028, arm64 und armhf eingeschlossen). Raspberry Pi selbst liefert für Bookworm **nur noch Kernel-Fixes für kritische Lücken mit bekannten Angriffen, keine allgemeinen Paket-Updates** mehr.
  **Was dafür spricht, es jetzt zu planen:** Eine Kinderbox im Heimnetz, die als Open Source verteilt wird, sollte nicht auf einer Grundlage stehen, die nur noch Notfall-Patches bekommt. Je später der Wechsel, desto größer der Rückstand.
  **Was den Umbau billiger macht als befürchtet:** Raspberry Pi empfiehlt ausdrücklich **kein** In-Place-Upgrade von Bookworm auf Trixie, sondern ein sauberes Neuflashen — genau unser Modell, wir bauen Images. Und es gibt keine Bestandsboxen (siehe K-6), also kein Migrationspfad für Fremdgeräte.
  **Was es kostet:** Neuer pi-gen-Zweig (`master`, im Workflow schon als Option kommentiert), danach kompletter Hardware-UAT: HifiBerry-Overlay, i2c-dev, gpiod/GPIO, RC522, MPU6050, First-Boot, Captive Portal. Nach den Erfahrungen aus der Image-Welle ist mit einer eigenen Fix-Welle zu rechnen.
  **Plan steht:** [`docs/fuer-entwickler/trixie-migration-plan.md`](docs/fuer-entwickler/trixie-migration-plan.md) — Paket 0 (Original-Image booten, blockiert alles), CI-Umstellung am Dry-Run, Image-Stage, Abhängigkeiten, Hardware-UAT, Doku-Nachzug, Abbruchbedingung, Rückweg.
  **PO-Entscheidung 2026-12-08: der Pi Zero W fällt, Minimum ist der Pi 3B.** Begründung und Folgen im Plan. Kurz: Leistung war schon knapp, die ungeklärte ARMv6-Frage kam als nächste Hürde dazu, und der Ersatz in gleicher Bauform (Zero 2 W) ist laut über einjähriger Marktbeobachtung des PO nicht zu bekommen und teurer als ein 3B/3B+. Damit entfallen der gesamte armhf-Build (halbe CI-Matrix), die ARMv6-Frage und die 32-Bit-ABI-Falle. Das Gehäuse (`tonado-case`) war ohnehin auf 85 × 56 mm mit dem Lochraster des 3B+ ausgelegt. 1 GB statt 512 MB entspannt das `/tmp`-Problem und M-1, löst aber keines von beiden. Wichtigste Entwarnung: **PipeWire kommt im Lite-Image nicht mit**, MPD behält den direkten ALSA-Zugriff. Wichtigster neuer Fund: **`/tmp` ist in Trixie ein tmpfs**, und Starlette puffert Uploads ab 1 MB dorthin, bevor unser Größenlimit greift → Speicherüberlauf auf dem Zero W statt SD-Schreibvorgang (unter Bookworm schreibt es heute jeden Upload doppelt auf die SD-Karte, zahlt also aufs SD-Problem ein).
  **Zusammenhang mit Spotify:** Keiner in der Richtung, die der Spotify-Plan annimmt. Der Trixie-Wechsel steht aus Sicherheitsgründen **ohnehin** an — er ist also kein Preis, den ein optionales Spotify-Feature verursacht. Umgekehrt wird Spotify nach dem Wechsel technisch möglich; die nicht-technischen Hürden (90-Tage-Verfall, Entwicklerportal) bleiben davon unberührt.

## Doku-Faktencheck 2026-12-08 (gegen den Code geprüft, jeder Fund von mir gegengeprüft)

Vollständiger Bericht mit Datei:Zeile und Code-Beleg: [`docs/archive/doku-und-k6-review-2026-12-08.md`](docs/archive/doku-und-k6-review-2026-12-08.md). Kennungen unten = Abschnitte dort.

### Vor dem nächsten Push (öffentliches Repo, falsche Aussage nach außen)

- [x] **D — Beispiel-SSID anonymisiert.** `docs/archive/audit-2026-12-01.md` nutzte den Nachnamen des Entwicklers als Beispiel-SSID; wäre dauerhaft im öffentlichen Git-Verlauf gelandet. Ersetzt durch `Mein Netz: Gast`.
- [ ] **A3 — `SECURITY.md:48` kennt das Dezember-Audit nicht.** Führt nur das April-Audit und liest sich so, als gäbe es außer K4/K5 keine offenen Sicherheitsbefunde. Fehlen: Audit 2026-12-01, das **offene K-6**, und die zwei geschlossenen Löcher (Werksreset ohne Auth, umgehbare PIN-Sperre).
- [ ] **B3 — `stage-tonado/README.md:33` schickt Nachbauer in Trixie.** Sagt „master-HEAD pinnen" für armhf; bei pi-gen ist `master` = Trixie, der Workflow pinnt bewusst Bookworm. Dazu `:96-99`: der dokumentierte lokale Docker-Build schlägt ohne `DOCKER_BUILDKIT=0` fehl.
- [ ] **B4 — `pi-image-architecture.md:21` + Abschnitt 7 stellen die sudoers-Härtung als abgeschlossen dar**, während K-6 sie wirkungslos macht. Lücke in keinem Entwickler-Dokument erwähnt.
- [ ] **`web/build` neu bauen.** Im Repo liegt der Build vom 2026-10-29, ohne die fünf UX-Fixes. Wer nach dem Push klont und deployt, bekommt Backend-Fixes mit altem Frontend.

### Anleitungen, denen man nicht folgen kann

- [ ] **A1 — Der Upload-Weg existiert nicht.** „Bibliothek → Plus-Symbol → Dateien hochladen" (`ERSTE-SCHRITTE.md:30`, `FAQ.md:23`): Es gibt kein Plus-Symbol, nur „+ Neuer Ordner"; „Hochladen" erscheint erst im aufgeklappten Ordner, und ohne Ordner ist kein Upload möglich.
- [ ] **A2 — Die Einrichtung hat 8 Schritte, die Anleitung beschreibt 2.** `ERSTE-SCHRITTE.md:11-22` und `flashen.md:61-66` lassen Hardware, Audio, Tasten und erste Figur weg; nach der PIN kommt noch das Notfall-WLAN.
- [ ] **A4 — Figuren-Wizard-Reihenfolge verdreht:** Code macht auflegen → benennen, Doku umgekehrt.
- [ ] **B1 — `backup-details.md` beschreibt ein Backup-Format, das es nicht gibt.** Playlisten als enthalten geführt, kommen im Code aber null mal vor; Feld heißt `created_at` statt `exported_at`; der `streams`-Wrapper existiert nicht (zwei flache Keys); Backups neuerer Versionen werden **abgelehnt**, nicht „mit Warnung importiert". **Entscheidung nötig:** Doku auf den Ist-Stand ziehen oder Playlisten in den Export aufnehmen.
- [ ] **B5 — `installation.md:101`** nennt Schritt 10/11 für die OnOff-SHIM-Overlays; die schreibt Schritt 6/11.
- [ ] **B17/B16/B15/B14 — `stage-tonado/README.md`:** `IMG_NAME` wird von `EXPORT_IMAGE` überschrieben (dokumentierter Dateiname entsteht nie), Versionen 0.3.1/0.4.1 gemischt, `00-packages` am falschen Ort gelistet, ein toter Link mit echtem Umlaut (`docs/für-entwickler/`).

### Status-Aussagen, die zu gut klingen

- [ ] **B2 — Podcast-Auto-Download ist als fertig geführt** (`ARCHITEKTUR.md:107`, `ROADMAP.md:53` „✓"), es existiert **kein Download-Code**: `downloaded` und `local_path` werden nur gelesen, nie gesetzt. Entweder Status korrigieren oder das Feature bauen.
- [ ] **A7 — `README.md:107` widerspricht sich selbst:** Eltern-Feldtest „läuft gerade" vs. zwei Abschnitte später als offen geführt.
- [ ] **B19 — `ROADMAP.md:86-95`** führt „Security-Härtung Phase 1 ✅ erledigt" und endet bei v0.4.0-beta; Stand ist v0.4.1-beta plus die ungetaggte Dezember-Welle, offen K-6 und M-1…M-11.
- [ ] **A8 — Die eltern-relevante Sicherheitswarnung erreicht niemanden.** „Notfall-WLAN-Passwort als verraten behandeln" steht nur im CHANGELOG; der Update-Dialog zieht primär `WAS-IST-NEU.md`, und dort fehlt ein Unreleased-Abschnitt.

### Zu absolute Zusagen

- [ ] **A5** — „Einrichtungs-WLAN kommt von selbst zurück" ohne Vorbehalt (`ERSTE-SCHRITTE.md:22`, `flashen.md:68`); der Code kennt den Fall „Eltern müssen die Box aus- und einschalten".
- [ ] **A6** — „dafür gebaut, dass Kinder sie vom Strom reißen" (`FAQ.md:47`); der Schutz dafür (OverlayFS) ist hinter einem Opt-in deaktiviert, aktiv ist nur SQLite-WAL.
- [ ] **A9** — `README.md:109` führt „automatische Updates" als implementiert; die Box sucht nicht selbst.

### Zahlen- und Detaildrift (Kleinkram, in einem Durchgang)

- [ ] **B6** LOC-Tabelle teils um Faktor 3 veraltet (`wifi_service` 360 → 1131) · **B7** Testzahl 498 → 503 · **B8** `DatabaseManager` und die DI-Schicht fehlen in der „kompletten Liste" · **B9** SQL-Schema: vier existierende Tabellen fehlen, drei Spaltentypen falsch · **B10** `/opt/tonado/logs/` existiert nicht (journald) · **B11** polkit-Regel in keiner Stage-Beschreibung, und die Gruppe `netdev` wird nirgends gesetzt · **B12/B13** `pi-image-ci.md` beschreibt den PR-Trigger falsch und widerspricht sich selbst · **B18** RC522-Reset-Begründung falsch (Soft-Reset über SPI, GPIO 25 wird nie angefasst) · **B20-B26** acht statt neun Services, `gpio_service` existiert nicht, „ARD Audiothek" ohne Code-Bezug, `scripts/`+`.github/` fehlen in der Repo-Struktur, `git pull` ohne Remote-Angabe, `userconf.txt`-Widerspruch (UAT belegt: wirkt nicht), Attest-Action `@v2` statt `@v4`.
- [ ] **A10-A12** Jargon in Eltern-Doku („Card Wall", „Gyro-Sensor", „RSS-Feed") · WLAN-Sperre nach 10 Fehlversuchen nicht erwähnt · Button heißt „Neue Figur".

### Eigener Fund, nicht Teil des Doku-Audits

- [ ] **C3 — Pfaddivergenz der Datenbank.** Image-Boxen: `/opt/tonado/config/tonado.db` (`core/settings.py:12`). install.sh-Boxen: `/home/pi/tonado/config/` (`install.sh:16`, `:280`). Zwei Pfade für denselben Zustand; ein `git clean -fdx` im Update würde die Datenbank im Image-Layout löschen — dass es nicht passiert, liegt nur an der Beschränkung auf `web/build/`.
- [ ] **C5 — `uninstall.sh:39` entfernt nur `tonado.service`** aus `/etc/systemd/system`; die anderen drei Units bleiben als hängende Verweise zurück.

### Verworfener Fund (nicht korrigieren)

`UPDATE.md:18` („keine automatische Rückkehr zur alten Version") widerspricht dem Rollback-Code **nicht**: der Rollback greift nur bei fehlgeschlagener Abhängigkeits-Installation. Bleibt die Box stumm, rollt nichts zurück. Aussage im Kern richtig, nur absolut formuliert.

## UX-Polish (Post-Beta)

- [ ] **UI-Konsistenz-Welle: gemeinsames Komponenten-Set bauen.** Der Audit am 2026-04-22 ([`docs/archive/ui-consistency-audit-2026-04-22.md`](docs/archive/ui-consistency-audit-2026-04-22.md)) fand 9 visuelle Sprachen für „Auswahl aus N", 3 Toggle-Varianten, 6 Fehlerdarstellungen, 3 Primary-Button-Höhen, 4 Settings-Row-Layouts. Für Beta sind die vier sichtbarsten Punkte lokal gefixt; systemisch bleibt das offen. Vorgeschlagene Kern-Komponenten: `<Button variant size>`, `<SettingRow>`, `<ToggleRow>`, `<SegmentSelect>`, `<PinEntry>`. Blueprints existieren bereits im Code (iOS-Switch in WLAN-Rettung, Segmented-Control in Library-Sort, OTP-Cells in PinStep). Aufwand: 2-3 Tage inkl. Migration aller Call-Sites. Zuerst die Komponenten bauen, dann in separaten Commits jede Einstellungen-Seite umstellen.
- [ ] **ContentPicker „Belegte Figur"-Hinweis visuell polieren.** Heute steht eine dezente Zeile „Figur: Name" unter jedem belegten Eintrag. Funktional gut, optisch fad. Emil-Review: evtl. farbiges Chip/Badge mit Figuren-Icon + Name, oder Name links im Hauptblock statt untendrunter; das gesamte Row-Rhythmus-Gefühl mit echten Karten einmal durchspielen. Priorisiert nach Beta.
- [ ] **OnOff SHIM: Hold-Delay + Power-LED-Patterns.** Aktuell triggert ein kurzer Tastendruck sofort den Shutdown. Gewünscht: (a) erst nach 3 s Drücken-und-Halten triggert Shutdown, während der Haltezeit blinkt die Power-LED als Feedback („ich höre dich, weiter halten = Ja"); (b) nach dem Start blinkt die Power-LED so lange, bis alle Services ready sind, danach Dauerleuchten. Technisch: `gpiomon`/Userspace-Listener mit Zeitmessung, LED via GPIO (SHIM nutzt üblicherweise GPIO 17 Button + GPIO 4 PowerOff; LED-Pin aus SHIM-Spec verifizieren). Braucht Hardware-Test am OnOff-SHIM-Pi.

## Doku-Pflege

- [ ] **Hardware-Claims breit prüfen.** Punktuelle Reviews wurden gemacht (HifiBerry-Ausrichtung, GPIO-25-Doppelnutzung, PN532-I2C-Adresse). Rest von `docs/fuer-bastler/hardware.md` noch durch einen Bastler mit echtem Pi/HAT gegenlesen lassen.

## Prio 2 — Differenzierung

- [ ] **Sprachaufnahme in der Web-App:** Figur/Karte auflegen → App erkennt sie → direkt besprechen (MediaRecorder API). Physische Geste + Aufnahme verknüpft = einprägsamer als nachträgliches Zuordnen.
- [ ] **Offline-Modus:** Box trennt Internet-WLAN, spannt eigenes AP auf. App zeigt Offline-Status, Streaming-Features (Radio, Podcasts) werden visuell deaktiviert. Lokale Musik + Figuren funktionieren weiter. Datenschutz-Feature für bewusste Eltern — kein Datenverkehr nach außen.
- [ ] **WLAN-Verwaltung in Einstellungen:** Verfügbare Netze scannen, neues WLAN hinzufügen, zwischen gespeicherten Netzen wechseln. Unabhängig vom Offline-Modus — normales Netzwerk-Management über die App.
- [ ] **Dateien/Ordner von der Box herunterladen** (Use Case: Musik vom Handy hochgeladen, lokal gelöscht, am Laptop wieder holen).
- [ ] **Figur verloren = kein Problem:** Content ist an ID gebunden, einfach neue Karte beschreiben und gleichen Inhalt zuordnen. In App klar kommunizieren.

## Prio 2.5 — Update-System ausbauen

- [ ] **Update via GitHub Releases API:** Statt git pull — Release-Archiv herunterladen, Semver-Vergleich mit lokaler Version. Kein Git auf Endnutzer-Pi nötig. Aktuell: git-basiertes Update in system_service.py (check_update/apply_update).
- [ ] **Changelog in der App anzeigen:** Release Notes aus GitHub vor Installation zeigen.
- [ ] **Update-Fortschrittsanzeige:** Download + Installation mit visuellem Feedback.
- [ ] **Update-Rollback:** Alte Version als Fallback behalten, bei Boot-Failure automatisch zurück.
- [ ] **Checksum-Validierung:** SHA256 aus Release prüfen vor Installation.
- [ ] **USB-Stick-Update:** Release-Archiv auf Stick → Box erkennt beim Einstecken, Offline-Update möglich.

## Prio 3 — Wertvolle Erweiterungen

- [x] **Pi-Image zum Flashen** (pi-gen): Ausgeliefert ab v0.4.0-beta (Feld-Validierung mit echten Eltern offen). Details in [`docs/fuer-entwickler/install-strategy.md`](docs/fuer-entwickler/install-strategy.md).
- [ ] **Box-Name:** Im Setup Wizard festlegen, in Einstellungen nachträglich änderbar. Default "Tonado". Ändert mDNS-Hostname (z.B. `meinebox.local`) und Netzwerk-Discovery-Name.
- [ ] **Farbschema:** Farbthema der Web-App in den Einstellungen änderbar. Personalisierung der Box-Oberfläche (z.B. Lieblingsfarbe des Kindes).
- [ ] **Radio/Podcast-Katalog:** Durchsuchbarer Katalog öffentlich-rechtlicher Sender und Podcasts (ARD Audiothek, Deutschlandfunk etc.). Direkt in der App browsen und hinzufügen statt URLs manuell recherchieren und einfügen.
- [ ] **Stream-Gesundheitscheck:** Mitgelieferte Kinder-Radiosender/Podcasts regelmäßig auf Erreichbarkeit prüfen. URLs können sich ändern — automatisch updaten (via curated Liste aus Repo/Release) oder zum Löschen markieren und Nutzer hinweisen. Gilt auch für manuell hinzugefügte Streams.
- [ ] **Kategorien/Tags für Bibliothek:** Inhalte mit Stimmungen/Anlässen taggen (z.B. Einschlafen, Lieblingshörbuch, Weihnachten, Geburtstag). Schnellzugriff statt durch lange Ordnerlisten scrollen. Muss einfach bleiben — Konzept recherchieren, was für Eltern praktisch ist ohne zu überladen.
- [ ] **Figur direkt aus Bibliothek verknüpfen:** Beim Browsen in der Bibliothek direkt eine Figur/Karte zuordnen können, ohne den Umweg über den Figuren-Wizard.
- [ ] **Content an mehrere Figuren binden:** Gleiches Hörbuch auf zwei oder mehr Karten — z.B. eine fürs Kinderzimmer, eine fürs Auto.
- [ ] **Vollbackup inkl. Content:** Optional alle Audiodateien ins Backup einschließen (nicht nur Config + Kartenzuordnung). Restore muss alles wiederherstellen können. Offene Frage: Merge-Strategie bei Konflikten (bestehende Daten vs. Backup-Daten).
- [ ] **Mehrsprachigkeit der Web-App:** i18n aktivieren (Grundstruktur ist vorbereitet), Sprachwahl bei Ersteinrichtung und später in Einstellungen änderbar. Deutsch als Default, Englisch als erste Zweitsprache.
- [ ] **Klopf-Modus als Alternative zu Kipp-Gesten:** Accelerometer des MPU6050 für Klopf-Erkennung nutzen (1x, 2x, 3x klopfen = verschiedene Aktionen, ggf. Richtung unterscheidbar). In Einstellungen umschaltbar zwischen Kipp-Modus und Klopf-Modus.
- [ ] **Gyro-Gesten individuell zuweisbar:** Jede der 5 Gesten (Kippen L/R/V/Z, Schütteln) frei mit einer Aktion (Skip, Volume, Play/Pause, Stop, Shuffle, keine) belegbar. Defaults folgen weiter der K8-Kopplung an `card.remove_pauses`. UI als "Erweitert"-Sektion unter Gyro-Einstellungen, damit der Standard-Nutzer nicht überfordert wird.
- [ ] **Startup/Shutdown-Sound:** Konfigurierbarer Sound beim Hoch- und Herunterfahren, aktivierbar/deaktivierbar in Einstellungen. Eigene Sounds hochladbar. Standard-Sounds mitliefern (lizenzfrei, z.B. von freesound.org/CC0).
- [ ] **Kindersicherung für physische Tasten:** Lautstärke-Tasten / Skip-Tasten deaktivierbar über App.
- [ ] **Lautstärke-Schritte:** Konfigurierbare Schrittgröße für physische Lautstärke-Knöpfe. Idealerweise intelligent berechnet basierend auf aktuellem Level (unten feinere Schritte, oben gröbere) statt linear.
- [ ] **Eltern-Dashboard:** Übersicht was heute/diese Woche gehört wurde, wie lange. Nutzungsstatistik pro Kind/Figur.
- [ ] **DRM-freier Import:** Klar kommunizieren welche Formate unterstützt werden (MP3, FLAC, OGG, WAV). Hinweis bei DRM-geschützten Dateien.
- [ ] **Bibliothek sortieren:** Drag & Drop für eigene Sortierung + Umschalten zwischen Sortieroptionen (alphabetisch, zuletzt hinzugefügt, Spieldauer).
- [ ] **Bibliothek verwalten:** Titel innerhalb von Ordnern/Playlists löschen, zwischen Ordnern verschieben, Reihenfolge per Drag & Drop ändern.
- [ ] **Filter:** Nach Typ (Musik, Hörbuch, Podcast), nach Figur-Zuordnung (zugeordnet/frei).
- [ ] **Playlist aus mehreren Ordnern zusammenstellen:** Quick-Add — durch Bibliothek browsen, Titel antippen = hinzugefügt. So einfach wie möglich.
- [ ] **Warteschlange / "Als nächstes":** Spontan einen Titel einschieben ohne Playlist zu ändern.
- [ ] **Verknüpfungen über IDs statt Pfade:** Ordner-Rename (bereits UI-seitig möglich) zerstört Zuordnungen, wenn Backend weiter mit Pfaden arbeitet. Umstellung auf IDs als Aufräum-Arbeit.
- [ ] **Metadaten bearbeiten:** Titel/Album/Interpret in der App korrigieren.
- [ ] **Ordner hochladen:** Ganzes Album auf einmal, Ordnerstruktur beibehalten (`webkitdirectory`).
- [ ] **SD-Karten-Portabilität:** SD-Karte zwischen verschiedenen Pi-Modellen wechselbar (z.B. auf Pi Zero W vorbereiten, in Pi 3B+ stecken). Hardware-Wizard erkennt neue Hardware beim Boot und rekonfiguriert automatisch (Audio-Output, RFID-Interface etc.).

## Architektur-Refactorings (aus Senior-Review 2026-04-17, Post-Beta)

- [ ] **Hardware-Watchdog mit systemd-notify-Integration** (ehemals Audit-Punkt K7). Der Watchdog ist deaktiviert, bis ein systemd-Ticker im Service existiert (`system_service.py`); bei Hängern startet der Dienst heute nicht von selbst neu.
- [ ] **InputRouter extrahieren** — GyroService kennt aktuell `card.remove_pauses` (K8-Kopplung) und mappt Gesten auf Playback-Actions selbst. Sobald Buttons, Doppeltipp-RFID oder zukünftige Eingaben dieselbe Kontext-Logik brauchen, duplizierts sich. Sauberer: Gyro emittiert neutrale Gesten (`tilt_forward`, `shake`), ein `InputRouter`/`PlaybackDispatcher` konsumiert alle Input-Quellen und entscheidet kontextabhängig. Macht außerdem das Prio-3-Item "Gyro-Gesten individuell zuweisbar" trivial — nur Dispatcher-Config.
- [ ] **ConfigKeyRegistry als Single Source of Truth** — Heute gibt es drei Orte, die über Config-Keys entscheiden: `config_whitelist.py` (public writable), `backup_service._RESTORE_CONFIG_SKIP_PREFIXES` (backup-ignore), `gyro_service._on_config_changed` (watcher). Keine Stelle kennt die anderen. Vorschlag: Ein zentrales Registry pro Key mit Metadaten (public-writable, backup-policy, watchers, type, range). Whitelist/Skip/Subscription leiten sich daraus ab, Compiler hilft beim Hinzufügen neuer Keys.
- [ ] **Response-Schema-Policy statt Feld-Blanking** — M5 maskiert LAN-Metadaten heute händisch (`d["hostname"] = ""`). Skaliert nicht. Sauberer: Zwei Pydantic-Modelle (`SystemInfoPublic` vs. `SystemInfoFull`), Router wählt Modell per Tier. Grenze dokumentiert sich im Schema statt im Handler. Gilt auch für `/system/hardware` und künftige Diagnose-Endpoints.
- [ ] **JWT-Rotation: Token-in-Response bei PIN-Change** — Aktuell evictet `set_pin()` alle Sessions inklusive der gerade aktiven Wizard-Session. Heute durch Bootstrap-Pass mitigiert, aber fragil. Besser: `set_pin()` gibt optional ein frisches Token zurück; Router reicht es in der Response durch. Client-seitige Session-Recovery wird trivial, Invariante „PIN-Change evictet alles" bleibt explizit.

## Migrations-Wizard (Post-Beta)

- [ ] Phoniebox v2/v3 Daten und Karten-Zuordnungen zu Tonado migrieren.
- [ ] Audio-Dateien (Symlinks), Karten-Mapping, Hardware-Config, Playlisten.
- [ ] Erkennung: /home/pi/RPi-Jukebox-RFID/ vorhanden? Version?
- [ ] Zeitpunkt: offen (nach `v0.4.x`).

## Prio 4 — Zukunft / Hardware-abhängig

- [ ] **Aufnahme über Mikrofon am Pi:** USB-Mikro oder I2S MEMS-Mikro (INMP441/SPH0645) anschließen, direkt an der Box aufnehmen statt über Handy-Browser. Karte auflegen + Knopf drücken = aufnehmen.
- [ ] **Spotify-Integration (Musik/Hörbücher abspielen):** Vollständige Recherche und Umsetzungsplan liegen in [`docs/fuer-entwickler/spotify-plan.md`](docs/fuer-entwickler/spotify-plan.md) (Stand 2026-12-01). PO-Wunsch ist „Figur auflegen → Spotify-Inhalt spielt", strikt optional. Kurzfassung des Befunds: Der offizielle Weg heißt **Spotify Soloist** (headless Client von Spotify selbst, seit 08/2026) und kann per lokaler Schnittstelle gezielt eine URI starten — technisch also genau passend. Zwei belegte Blocker: (1) Soloist verlangt glibc 2.38, unser Bookworm-Image hat 2.36 → startet auf der ausgelieferten Box nicht ([spotify/soloist#27](https://github.com/spotify/soloist/issues/27), offen seit 02.11.2026); (2) Soloist braucht PipeWire/PulseAudio, unser Lite-Image hat keins und MPD greift direkt auf ALSA zu. Dazu: Programmdatei verfällt nach 90 Tagen und darf nicht mitgeliefert werden, Einrichtung erfordert das Spotify-Entwicklerportal → **kein Eltern-Feature, höchstens gekennzeichnetes Bastler-Experiment**. Der alte Bastelweg (`go-librespot`) ist tot (eSDK-v1-Abschaltung, [#279](https://github.com/devgianlu/go-librespot/issues/279)). Nächster Schritt ist Paket 0: halber Tag Handprobe am Test-Pi, kein Tonado-Code. **Offen und ungeklärt: ob Soloist Hörbücher abspielen kann** — die Doku nennt Track/Album/Playlist/Episode, Hörbücher nicht; das ist ausgerechnet der Hauptwunsch.
  **Empfehlung 2026-12-08 (Tech Lead), abweichend vom Plan:** Paket 0 **nicht** als erstes. Die Handprobe kostet einen halben Tag Hardware und kann nur bestätigen, was der glibc-Report schon belegt. Und selbst wenn sie gelingt, bleiben drei Dinge, die ein Eltern-Feature ausschließen: Einrichtung übers Entwicklerportal, 90-Tage-Verfall (für Eltern wirkt die Box danach defekt, und eine automatische Erneuerung ist wegen des Weitergabeverbots nicht baubar), und der Ausweg Trixie wäre ein kompletter Image- plus Hardware-UAT, also ein eigener Meilenstein. Zuerst die eine Frage klären, die alles entscheidet und keinen Pi braucht: **kann Soloist Hörbücher?** Lautet die Antwort nein, ist das Thema am Schreibtisch beendet. Bis dahin: Plan liegen lassen, Vision-Satz (`docs/VISION.md:80`) unverändert.
- [ ] **Bluetooth-Speaker-Modus:** Box als normaler BT-Lautsprecher vom Handy nutzen. ⚠️ Vision-Konflikt: In [VISION](docs/VISION.md#was-tonado-nicht-ist) steht „kein Bluetooth-Speaker", weil Tonado eine Kinder-Musikbox ist, kein allgemeiner Lautsprecher. Nur weiter verfolgen, wenn ein klarer Kinder-Use-Case erkennbar ist (z.B. Handy als temporäre Hörbuch-Quelle, wenn Figur fehlt). ⚠️ Technisch: BT und WiFi teilen sich den Chip (Pi Zero W, 3B+), BT-Audio (A2DP) + WiFi gleichzeitig = Interferenzen/Stottern. Evtl. nur auf Pi 4/5 sinnvoll oder mit USB-BT-Dongle.
- [ ] **BT-Kopfhörer-Unterstützung:** Kabellose Kopfhörer mit der Box koppeln. Separate Kopfhörer-Lautstärkegrenze (Gehörschutz). ⚠️ Gleiche HW-Einschränkung wie BT-Speaker. Braucht PulseAudio/PipeWire zwischen MPD und ALSA — verkompliziert Audio-Pipeline.
- [ ] **NFC-Smartphone-Interaktion:** RFID-Reader erkennt Smartphone (NFC/HCE auf 13,56 MHz). Use Cases: (a) Ersteinrichtung ohne PIN — Handy auflegen = vertraut, physische Nähe als Auth, (b) Gastmodus — Besucherkind legt Handy auf → eingeschränkter Zugriff, (c) BT-Speaker/Streaming aktivieren — Handy auflegen schaltet Box in BT-Modus, (d) Handsfree-Steuerung durch physische Geste statt App. ⚠️ iPhone-HCE stark eingeschränkt, Android braucht native App (kein reines PWA).
- [ ] **Multiroom / Sync-Play:** Mehrere Boxen über LAN koppeln, gleichen Content synchron abspielen.
- [ ] **Nachtlicht-Steuerung:** Falls LED angeschlossen (GPIO), Farbe/Helligkeit über App steuerbar.
- [ ] **Mehrere Boxen in einer App verwalten:** Haushaltsmodus — eine App steuert mehrere Tonado-Boxen (z.B. Kinderzimmer + Wohnzimmer).
