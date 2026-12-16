# Plan: Design-System in Code (Nachtlauf 2026-12-16/17)

Grundlage: [`ux-audit-2026-12-16.md`](ux-audit-2026-12-16.md). Branch `feat/design-system`, lokal.
Zeitfenster bis 06:00.

> **Nach der Advokaten-Prüfung geändert (2026-12-16, 23:35).** Drei Korrekturen, jede mit Grund:
>
> 1. **Reihenfolge umgedreht.** Erst die fünf Fehlfunktionen, dann die Bausteine. Die ursprüngliche
>    Begründung „ohne Bausteine doppelte Arbeit“ stimmt nur für einen der fünf Fälle
>    (Wartezustände). `userMessage` und `saveSetting` sind reine Logik und berühren kein Markup.
> 2. **Erst das Prüfnetz, dann der Umbau.** Gemessen: von 183 Bedienelementen sind in allen
>    bisherigen Aufnahmen zusammen nur **45 sichtbar (25 %)**. Der Rest steckt in aufgeklappten
>    Detailbereichen, Modals, Assistenten-Unterschritten und angemeldeten Bereichen. Ein Bildvergleich
>    auf dieser Grundlage ist keine Regressionsbremse. Die Abdeckung muss vor der ersten Migration
>    über 80 % liegen.
> 3. **Migration nur datei-vollständig.** Halb migriert ist schlimmer als gar nicht, weil dann zwei
>    Knopf-Systeme nebeneinander leben — genau das Muster, das dieses Projekt schon einmal eingeholt
>    hat (zwei Pfade für eine Verantwortung, einer gepflegt, einer nicht).
>
> Zusätzliche Leitplanke: Geändert wird nur, was ein **belegter Regelverstoß** ist — nie, was mir
> besser gefällt. Alles Geschmackliche wartet auf den PO.

## Was dieser Plan nicht tut

- **Keine Farbentscheidung.** Die drei Entwürfe warten auf den PO. Alle Bausteine nehmen Tokens
  entgegen; welche Werte drinstehen, ist davon unabhängig.
- **Kein Push.** Öffentliches Repo, Freigabe fehlt.
- **Keine neuen Funktionen.** Nur Struktur, Fehlerbehebung und Regelverstöße.
- **Keine Schriftumstellung.** Typografie gehört zur Optik-Entscheidung.

## Reihenfolge und Begründung

Die Reihenfolge folgt dem Rat des Advokaten: zuerst das, was unabhängig von jeder Design-
Entscheidung objektiv kaputt ist, dann das Prüfnetz, dann der Umbau.

### Welle A — Die fünf Fehlfunktionen (zuerst)

Objektiv kaputt, unabhängig von jeder Design-Entscheidung, einzeln prüfbar, je ein Commit.
Reihenfolge innerhalb der Welle: reine Logik vor Markup.

| Schritt | Inhalt | Art |
|---|---|---|
| A.1 | `userMessage` statt `message` an 8 Stellen | reine Logik |
| A.2 | `saveSetting` rollt bei Fehlschlag zurück und meldet am Bedienelement | reine Logik |
| A.3 | Offline-Zustand statt falschem Leerzustand; Zustandsabfrage nach Fehlschlag auf kurzen Takt; „Erneut versuchen“ im Banner | Logik + wenig Markup |
| A.4 | Figuren-Assistent ohne Lesegerät: eigener Zustand statt endlosem Scan | Logik + wenig Markup |
| A.5 | Wartezustand für WLAN-Wechsel, Neustart, Herunterfahren — braucht `BusyOverlay`, also **nach** Welle C |

### Welle B — Prüfnetz

Abdeckung der Aufnahmen von 25 % auf über 80 % heben: Testdaten anlegen, Detailbereiche aufklappen,
Modals öffnen, angemeldet aufnehmen, Assistenten-Unterschritte durchlaufen. Erst danach darf eine
Aufrufstelle migriert werden.

### Welle C — Fundament und Bausteine

| Schritt | Inhalt | Deckt ab |
|---|---|---|
| 1.1 | Tokens in `app.css`: semantische Farben (`danger`, `success`, `warning`, `info`), `on-primary`, Dauern (`fast`/`base`), globaler `prefers-reduced-motion`-Block | 145 rohe Paletten-Klassen, 5 von 9 Bewegungs-Befunden |
| 1.2 | `lib/components/ui/Button.svelte` — `variant` (primary/secondary/danger/ghost), `size`, Tap-Ziel 44 px, Hover, `disabled` mit Cursor, Fokusring, `touch-active` | 146 abweichende Knöpfe, 49 ohne Hover, 15 ohne Cursor |
| 1.3 | `Card.svelte`, `Callout.svelte`, `EmptyState.svelte` | 24+10 Karten, 6 Hinweiskästen, 10 Leerzustände |
| 1.4 | `BusyOverlay.svelte` — `UpdateOverlay` verallgemeinert, Phasentexte als Eingabe | Wartezustände, Grundlage für 2.5 |
| 1.5 | `Sheet.svelte` — Bottom-Sheet mit Fokusfalle, Escape, `inert`, Fokus-Rückgabe (Muster aus `HelpSheet`) | 5 handgebaute Overlays, Fokus-Fehler in `LoginSheet` |
| 1.6 | `WizardFooter.svelte`, `SortBar.svelte` | 23 Knopf-Kopien, 4 Sortierleisten |

### Welle D — Regelverstöße

Nur belegte Verstöße aus dem Bericht, Teil 2: Klickziele unter 24 px, Label- und ARIA-Verknüpfung,
Toast-Pause bei Hover und verstecktem Tab, `tabular-nums` an tickenden Zahlen, Navigations-Überlauf,
`CoverArt`-Radius nach Größe, `prefers-reduced-motion` an den verbliebenen Stellen (der Lauftext
braucht JavaScript, nicht CSS — ein Inline-Style gewinnt gegen jede `@media`-Regel).

### Welle E — Regeln festschreiben

`UI-GUIDELINES.md` neu: verweist auf Bausteine statt auf Klassenketten zum Abschreiben, ergänzt die
fehlenden Muster, streicht die mit 0 Treffern. Dazu Design-Prinzipien (woran Entscheidungen gemessen
werden) und eine Prüfung, die beim Commit meckert, wenn rohe Klassen an einem Baustein vorbei
geschrieben werden.

## Sicherung gegen Regressionen

Das Frontend hat **keine Komponententests** — der größte Risikopunkt dieses Plans. Gegenmaßnahmen:

1. **Bildvergleich vorher/nachher — erst nach Welle B belastbar.** Heute deckt er 45 von 183
   Bedienelementen ab (25 %, gemessen). Nach Welle B muss er über 80 % abdecken; dann ist er die
   Regressionsbremse, vorher nicht.
2. **`svelte-check` muss 0 Fehler bleiben**, Build muss durchlaufen.
3. **Backend-Tests** (733) nach Welle A, weil dort Verhalten berührt wird.
4. **Klickwege per Playwright** für die geänderten Abläufe: Anmelden, Einstellung speichern,
   Figuren-Assistent ohne Leser, Offline-Zustand (Netz im Browser blockieren).
5. **Ein Commit je Schritt**, nie gesammelt — so ist jeder Schritt einzeln zurücknehmbar.

## Abbruchkriterien

- Erreicht das Prüfnetz bis 00:30 keine 80 % Abdeckung, entfällt die Migration vollständig; dann nur
  Logikfehler und neue Bausteine ohne Umbau bestehender Aufrufstellen.
- Ist eine Datei nach 45 Minuten nicht vollständig migriert, wird sie zurückgerollt und übersprungen.
- Die Migration der Aufrufstellen wird abgebrochen, sobald der Bildvergleich eine Abweichung zeigt,
  die ich nicht erklären kann.
- Um 05:00 beginnt in jedem Fall die Schlussprüfung, auch wenn Wellen offen sind. Offenes wird im
  Handover benannt, nicht halb fertig gelassen.

## Schlussprüfung (ab 05:00)

1. Design-Experten-Panel auf Konzept und Umsetzung
2. Architekten-Review auf die Code-Struktur der Bausteine
3. Advokat auf das Gesamtergebnis
4. Befunde verifizieren (nicht blind fixen), beheben, erneut prüfen — bis die Prüfer nichts
   Wesentliches mehr finden oder das Zeitfenster endet

## Offene Produktfragen, die ich nicht selbst entscheide

Aus dem Bericht, Teil 5: Einstellungen im abgemeldeten Zustand, Vollbild beim Neustart, Wortwahl
(„Player", „Backup" gegen „Sicherung"). Diese bleiben unangetastet; ich baue nur, was davon unabhängig
ist.
