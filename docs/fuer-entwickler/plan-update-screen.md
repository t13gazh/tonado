# Plan: Update-Vollbild-Ansicht

Branch: `feat/update-screen` (nur lokale Commits, kein Push ohne OK des PO).
Auslöser: Backlog „Update als eigene Vollbild-Ansicht mit echtem Fortschritt“, Gerätetests 2026-12-15 und 2026-12-16.

## Ziel

Beim Update sieht man eine eigene Vollbild-Ansicht. Man kann währenddessen nichts anderes anklicken, sieht ein ruhiges Fortschrittsgefühl und bekommt am Ende „fertig“ oder einen klaren nächsten Schritt. Ein Dienst-Neustart erscheint nie als Fehler.

## Entscheidungen (PO 2026-12-16)

- **Kein echter Status-Kanal.** Ein Status-Endpoint mit Datei wäre viel Aufwand für wenig Vertrauensgewinn. Der Fortschritt darf gefühlt sein.
- **Grenzen für den Scheinfortschritt:** läuft nie rückwärts, erreicht 100 % erst, wenn die Box mit der Zielversion zurück ist. Der Wechsel „Einspielen“ → „Neustart“ ist ein echtes Signal und setzt eine Untergrenze.
- **Stromverlust mitten im Update:** keine eigene Erkennung. Man startet das Update einfach noch einmal.
- **Doppelstart** (zweites Gerät): der zweite Start wird sofort abgewiesen („Ein Update läuft bereits“).
- **Kein allgemeiner Wartezustands-Baustein** für andere Aktionen, bevor ein zweiter Fall ihn braucht.
- **Reviews:** Code-Review und UI-Review. Kein Architekt- und kein Security-Review, weil es keine neue Architektur gibt und der 409/Fehlerweg nur einen geschützten Endpoint betrifft.

## Schon vorhanden (nicht neu bauen)

- Warten auf den Neustart mit Zeitgrenze und Versionsabgleich (`pollForRestart`, seit `c93b027`).
- Wiederholen mit Vorabprüfung (`retryUpdate`).
- `_update_lock` serialisiert Prüfen und Einspielen.

## Schritte und Stand

| # | Schritt | Stand |
|---|---------|-------|
| 1 | Branch `feat/update-screen` | erledigt |
| 2 | Backend: zweiter Start wird abgewiesen (`_applying`), Tests | erledigt (27 Tests grün) |
| 3 | Frontend: Vollbild-Komponente `UpdateOverlay.svelte` mit Scheinfortschritt | erledigt |
| 4 | Seite einbinden, Einstellungen währenddessen sperren (`inert`) | erledigt |
| 5 | Nach Erfolg frisch neu laden (Service Worker liefert sonst die alte Oberfläche) | erledigt, im Browser nicht eigens belegt |
| 6 | Texte de/en, Abschnitt in `UI-GUIDELINES.md` | erledigt |
| 7 | Frontend-Check/Build, E2E (Playwright, gemockt) | erledigt (Build in den Scratchpad, nicht ins Repo) |
| 8 | Code-Review, UI-Review, Fixes | erledigt. Funde: Overlay war durch `inert` auf `<main>` selbst bedienungslos; der Versuch, es nach `<body>` zu verschieben, ließ es nach dem Update stehen. Jetzt `inert` auf allen Geschwistern der Vorfahrenkette. Zweitstart zeigt nur einen Hinweis. Bewusst nicht: Sperre über den Neustart hinaus (Sekundenfenster, könnte bei missglücktem Neustart jedes Update sperren) |
| 9 | `CHANGELOG.md`, Backlog-Text anpassen | CHANGELOG erledigt; Backlog-Eintrag bleibt offen, bis die Box ihn bestätigt |
| 10 | Test auf der Testbox (Box eine Version zurück, Oberfläche per tar, Tab offen lassen, Update auslösen) | blockiert: SSH-Schlüssel der Box passt nicht zum bekannten (zwei Boxen als `tonado.local`?), Experten-PIN und Ansage des Dienst-Neustarts nötig |
| 11 | Abschlussprüfung am Endstand | Backend-Tests, svelte-check, Browsertests (3 Szenarien), Umlaut-Prüfung am Endstand durchgelaufen; voller Backend-Lauf siehe Bericht |

## Bekannte Grenzen

- Der echte Release-Weg (altes Frontend wendet Update an) ist nur über den Testbox-Ablauf in Schritt 10 prüfbar, nicht über einen Release. Der Bericht trennt „simuliert“ von „auf der Box“.
- Ein Update, das auf einem zweiten Gerät läuft, zeigt auf dem ersten Gerät keine Vollbild-Ansicht. Es gibt nur die Meldung „läuft bereits“.

## Wo wir hinwollen (danach, nicht Teil dieses Plans)

Sicherung einspielen, Einrichtung neu starten und Herunterfahren zeigen heute dasselbe Problem. Wenn der zweite Fall drankommt, wird aus `UpdateOverlay` ein gemeinsamer Baustein.
