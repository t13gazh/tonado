# Farbvarianten „warmes Dunkel" — Entscheidung offen

**Stand 2026-12-16.** Der Product Owner hat die Richtung festgelegt: **warmes Dunkel**, weil die App zur
Box passen soll (Naturholz, unlackiert; die 3D-Druck-Box hat noch keine Farbentscheidung) und weil
Eltern sie abends im halbdunklen Kinderzimmer bedienen. Welche der drei Varianten es wird, ist **noch
nicht entschieden** — der PO will sie in Ruhe ansehen, am besten abends am Handy.

## Was hier liegt

16 Aufnahmen der **echten laufenden App** in Handy-Breite (390 px, @2x): vier Ansichten (Player,
Bibliothek, Figuren, Einstellungen) in vier Farbwelten (heutiger Stand plus drei Entwürfe).
Dateiname: `<variante>--<ansicht>.png`.

Die Aufnahmen entstanden, indem die Design-Tokens zur Laufzeit im Browser überschrieben wurden. Die
Repo-Dateien wurden dabei **nicht** verändert. Die tatsächlich gerenderte Hintergrundfarbe wurde je
Bild ausgelesen und stimmt mit der Vorgabe überein — die Bilder zeigen also wirklich die jeweilige
Palette, keine Attrappe.

## Die drei Entwürfe

| Token | A Lagerfeuer | B Dämmerung | C Waldnacht |
|---|---|---|---|
| `--color-primary` | `#b4571d` | `#b54a3c` | `#8a6a1f` |
| `--color-primary-light` | `#d1762f` | `#d06552` | `#a8842f` |
| `--color-primary-dark` | `#8f4414` | `#8f3a2e` | `#6b5116` |
| `--color-surface` | `#1a1512` | `#1d1619` | `#171a14` |
| `--color-surface-light` | `#261f19` | `#2b2126` | `#222619` |
| `--color-surface-lighter` | `#3a3025` | `#3e3036` | `#333a28` |
| `--color-text` | `#f2e9df` | `#f3e8ea` | `#ece9df` |
| `--color-text-muted` | `#b3a496` | `#b5a1a7` | `#a3a894` |
| `--color-accent` | `#e8b04b` | `#e0a054` | `#9fc45f` |

## Gemessene Kontraste

Berechnet nach WCAG-Formel, nicht geschätzt. Schwellen: 4,5 für normalen Text, 3,0 für große Schrift
und Bedienelemente.

| Palette | weiße Schrift auf Primärfarbe | Text auf Hintergrund | gedämpfter Text auf Hintergrund |
|---|---|---|---|
| Heute (Indigo `#6366f1`) | **4,47** | 12,79 | 6,42 |
| A Lagerfeuer | 4,86 | 15,08 | 7,47 |
| B Dämmerung | 5,24 | 14,85 | 7,30 |
| C Waldnacht | 5,05 | 14,48 | 7,19 |

**Befund nebenbei:** Der heutige Hauptknopf liegt mit 4,47 knapp **unter** der Schwelle von 4,5. Alle
drei Entwürfe sind besser.

## Empfehlung

**A Lagerfeuer**, aus drei Gründen:

1. Trifft die Naturholz-Box am direktesten — warmes Braun bei Lampenlicht.
2. Die Hauptfarbe ist klar vom Fehlerrot unterscheidbar. **Bei B ist sie es nicht:** Hauptaktion und
   Alarmmeldung sprechen dieselbe Farbe, das ist ein sachliches Problem, keine Geschmacksfrage.
3. Bei C liegen Primärfarbe und Akzent zu dicht beieinander, und der Gesamteindruck kippt ins
   Senffarbene.

## Was unabhängig von der Wahl zu tun ist

Beides ist in den Aufnahmen sichtbar:

- **Die automatisch erzeugten Cover-Farben folgen keinem Thema.** Der Farbverlauf wird aus dem Titel
  berechnet (`CoverArt.svelte`) und bleibt in jeder Variante knallig magenta. Er muss auf eine Palette
  aus dem Thema umgestellt werden.
- **Der grüne Verbindungspunkt** oben rechts gehört zu keiner Palette und sitzt zusätzlich auf der
  abgerundeten Ecke des Fehlerbanners (`routes/+layout.svelte:128-133`).

## Noch nicht beurteilt

Schrift (überall noch Inter), Gefühl in Bewegung, und das Wichtigste: **alle Bilder sind Browser am
Rechner, nicht Handy im dunklen Kinderzimmer.** Die Entscheidung gehört an das echte Gerät, abends.

## Wie die Bilder neu entstehen

Backend mit Wegwerf-Datenbank und Vite-Dev-Server starten (Weg siehe
[`ux-audit-2026-12-16.md`](../../fuer-entwickler/ux-audit-2026-12-16.md), Abschnitt „Wie geprüft
wurde"), dann das Vorschau-Skript laufen lassen. Es überschreibt die Tokens nur im Browser und fasst
keine Repo-Datei an. Weitere Varianten brauchen nur einen neuen Eintrag in seiner Themen-Tabelle.
