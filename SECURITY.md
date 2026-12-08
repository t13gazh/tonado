# Security Policy

Tonado läuft auf Geräten, die Kinder bedienen. Security-Bugs sind uns deshalb wichtig — bitte hilf uns, sie diskret zu melden.

## Unterstützte Versionen

| Version | Status |
|---------|--------|
| `main` (Entwicklungsstand) | ✅ aktive Security-Fixes |
| `v0.4.x` (Beta, aktuell `v0.4.1-beta`) | ✅ aktive Security-Fixes |
| `v0.3.x` (Beta) | ⚠️ bitte auf `v0.4.x` updaten |
| ältere Alpha-Tags (`v0.2.x` und früher) | ⚠️ bitte auf Beta updaten |

## Einen Security-Bug melden

**Nicht im öffentlichen Issue-Tracker.** Bitte über das GitHub-Security-Advisory-Formular melden:

- <https://github.com/t13gazh/tonado/security/advisories/new>

Das Formular ist privat — nur Maintainer sehen den Bericht. GitHub sendet eine Bestätigung, sobald der Bericht eingegangen ist.

Enthalten sein sollte:
- Betroffene Komponente (Backend / Frontend / Install-Script / Hardware-Layer)
- Reproduktions-Schritte oder Minimal-PoC
- Vermutete Auswirkung (lokaler Lesezugriff? Netzwerkzugriff? Code-Execution auf dem Pi?)
- Optional: CVE-Klassifizierung oder Score (CVSS 3.1)

Wir bestätigen den Eingang innerhalb von **72 Stunden** und planen einen Fix innerhalb von **14 Tagen**, je nach Schweregrad schneller.

## Was als Security-Issue zählt

- Unauthentifizierter Zugriff auf schreibende API-Endpoints im lokalen Netz
- Privilege-Escalation zwischen Tiers (`open` → `parent` → `expert`)
- Code-Execution durch manipulierte RSS-Feeds, Karten-IDs, Datei-Uploads
- Path-Traversal durch Library- oder Player-Endpoints
- SSRF / interne IPs aus Nutzer-Input erreichbar
- Captive-Portal-Phase: Kompromittierung der WLAN-Credentials während Setup
- Update-Mechanismus: Unauthentifizierter Update-Trigger, Rollback-Bypass, manipulierte Releases

## Was *nicht* als Security-Issue zählt (aber gerne als Bug)

- Crashes ohne Ausnutzbarkeit
- DoS durch extrem lange Inputs (akzeptieren wir als Bug, nicht als CVE)
- UI-Fehler ohne Daten-Exposition

## Historie

| Datum | Finding | Status |
|-------|---------|--------|
| 2026-04-16 | Pre-Beta-Audit (8 KRITISCH + 12 HOCH + 10 MITTEL) | Alle Findings außer den unten genannten behoben (K1–K3, K5–K8, H1–H12, M1–M10). Offen: K4 (Captive-Portal-First-Boot E2E auf echter Hardware — der Pi-Image-Pfad ist im Feldtest) und die Live-E2E-Prüfung von K5. Bewusst akzeptiert: Das Setup-WLAN „Tonado-Setup" ist offen (die Eltern haben vor der Einrichtung noch keine Zugangsdaten) und schließt sich erst mit dem Ende der Einrichtung; ein Inaktivitäts-Timeout dafür steht im Backlog. |
| 2026-12-01 | Audit (Sicherheit, Korrektheit, Überbau) | Zwei Lücken geschlossen und im [CHANGELOG](CHANGELOG.md) beschrieben: (1) **Werksreset ohne Authentifizierung** — auf einer Box ohne Experten-PIN konnte jedes Gerät im Heimnetz die Box zurücksetzen, womit auch die Zugangsdaten des Notfall-WLANs preisgegeben waren; der Rücksetz-Weg ist jetzt ans Ende der Einrichtung gebunden statt ans Vorhandensein einer PIN. Betroffene Boxen sollten das Notfall-WLAN-Passwort als verraten behandeln und neu setzen. (2) **Umgehbare PIN-Sperre** — die Sperre nach fünf Fehlversuchen hing an einer vom Anfragenden frei wählbaren Angabe und ließ sich dadurch beliebig oft zurücksetzen; gezählt wird jetzt nur die Angabe, die der Webserver der Box selbst setzt. Offen: **K-6 (HOCH)** — zwischen Dienst-Code und root-ausgeführtem Code gibt es keine Integritätsgrenze: der Dienst-Benutzer kann Dateien verändern, die später als root ausgeführt werden, wodurch die sudoers-Härtung ihre Wirkung verliert. Der gewählte Lösungsweg (root-ausgeführte Artefakte aus dem Dienst-Verzeichnis herausnehmen) steht im [BACKLOG](BACKLOG.md); die Behebung läuft und betrifft Installer, Image-Stage und Update-Pfad gemeinsam. Daneben offen: die unter M-1…M-11 im Backlog geführten Korrektheits-Befunde. |

Der ausführliche Befundbericht wird intern geführt; die behobenen Punkte stehen mit ihrer Wirkung im [CHANGELOG](CHANGELOG.md), die offenen im [BACKLOG](BACKLOG.md).

## Responsible Disclosure

Wir nennen Melder gern in den Release-Notes (mit deren Zustimmung). Bounty-Programm gibt es aktuell nicht — Tonado ist unfinanziert.
