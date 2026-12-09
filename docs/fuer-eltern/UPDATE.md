# Updates

Tonado bekommt regelmäßig neue Funktionen und Fehlerbehebungen. Ein Tipp in der App reicht.

## In 2 Minuten aktualisieren

1. In der App die **Einstellungen** öffnen. Nach Updates suchen darfst du mit der Eltern-PIN; das Installieren braucht die Experten-PIN.
2. **System → Update → Nach Updates suchen** antippen.
3. Wenn ein Update da ist: die Änderungsübersicht kurz anschauen und **Update installieren** tippen.
4. Die Box startet sich am Ende selbst neu. Kurz warten, dann läuft sie wieder.

**Wichtig:** Während das Update läuft, die Box nicht vom Strom trennen.

## Was passiert beim Update

Die Box holt sich die neue Version, installiert sie und startet sich frisch. Deine Musik, die Figuren-Zuordnungen und alle Einstellungen bleiben dabei unangetastet — die liegen getrennt von der Programm-Version.

Schlägt die Installation selbst fehl, stellt die Box die alte Version wieder her. Eine automatische Rückkehr gibt es **noch nicht**, wenn die Box nach einem gelungenen Update nicht mehr richtig startet. Bleibt die Box nach einem Update stumm oder unerreichbar, hilft dir die [Update-Anleitung für Bastler](../fuer-bastler/update-details.md) weiter. Deshalb der Rat: nicht updaten, wenn du die Box in der nächsten Stunde brauchst.

Der Audio-Ausgang ist während des Neustarts kurz weg (ein paar Sekunden). Danach spielt deine Musik weiter, deine Figuren-Zuordnungen und Einstellungen bleiben erhalten.

## Wann solltest du updaten?

Updates sind empfohlen, aber nicht verpflichtend. Wenn etwas wunderbar läuft, musst du nichts ändern. Wenn du neue Funktionen oder Fehlerbehebungen willst, ist das Update der schnellste Weg dahin.

Die Box prüft **nicht** von selbst im Hintergrund auf Updates. Du entscheidest, wann gesucht wird. Gesucht und geladen wird direkt beim Quellcode-Archiv des Projekts auf GitHub, die Box lädt dabei den jeweils aktuellen Stand.

## Wenn etwas nicht klappt

Starte die Box einmal neu (Stecker ziehen, kurz warten, wieder einstecken — oder wenn du den Ein-/Ausschalter hast, darüber). Startet sie wieder, läuft in der Regel auch dein Update-Versuch beim nächsten Mal. Hilft das nicht, melde dich bitte auf [GitHub](https://github.com/t13gazh/tonado/issues) — wir helfen gern.

## Für Technik-Profis

Tonado ist seit `v0.3.0-beta` in der Beta-Phase. Eine Update-Suche zieht aktuell den letzten Stand vom `main`-Branch. Eine Umstellung auf getaggte GitHub-Releases mit Freigabe pro Update ist für eine kommende Beta-Iteration geplant.

Für das manuelle Update via SSH, Rollback auf einen bestimmten Commit und Fehlersuche im Log: siehe **[Update-Details für Bastler](../fuer-bastler/update-details.md)**.
