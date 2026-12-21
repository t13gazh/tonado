# Tonado — Gestaltung

Diese Datei sagt, **woran** eine Entscheidung gemessen wird, **welchen Baustein** man nimmt und
**was geprüft wird**. Sie beschreibt bewusst keine Klassenketten mehr zum Abschreiben.

> **Warum die Umstellung.** Die vorige Fassung war eine 548 Zeilen lange Sammlung von Klassenketten.
> Gemessen am 2026-12-16: von 171 Knöpfen folgten **25** einer dieser Ketten, **146** bauten eine
> eigene Variante, in **99** verschiedenen Fassungen. Für die drei meistgebrauchten Ketten gab es
> **null** wortgetreue Treffer, während vier beschriebene Muster gar keinen Nutzer mehr hatten. Ein
> Dokument kann eine Linie nicht halten — deshalb steht die Linie jetzt im Code und in Prüfungen, und
> hier steht, warum es sie gibt. Vollständiger Befund:
> [`ux-audit-2026-12-16.md`](ux-audit-2026-12-16.md).

---

## 1. Woran wir messen

Sechs Sätze. Wenn eine Entscheidung mit einem davon kollidiert, ist die Entscheidung falsch — nicht
der Satz.

### 1.1 Würde eine nicht-technische Mutter das hinbekommen?

Der Maßstab des Projekts, wörtlich aus der Vision. Kein Tutorial, kein Overlay-Guide: Die Oberfläche
muss sich selbst erklären. Jedes Fachwort, das sie nicht kennt, ist ein Fehler — auch wenn es
technisch korrekt ist. „Kartenleser" statt RFID, „Adresse" statt URL, „Sicherung" statt Backup.

**Verboten im sichtbaren Text:** RFID, GPIO, Markennamen kommerzieller Kinder-Musikboxen.

### 1.2 Abends, einhändig, im halbdunklen Kinderzimmer

Die Nutzungssituation der Eltern. Daraus folgt: große Klickziele, ruhige Farben, keine Bewegung, die
aufschreckt, und nichts, was volle Aufmerksamkeit verlangt. Wer gerade ein müdes Kind auf dem Arm
hat, liest keine zweizeilige Erklärung in einem Hinweis, der nach 2,5 Sekunden verschwindet.

### 1.3 Nie behaupten, was man nicht weiß

Die Oberfläche darf nicht lügen, auch nicht aus Höflichkeit.

- Eine leere Liste, weil die Box nicht antwortet, ist **nicht** „du hast noch nichts".
- Ein Fortschrittsbalken ohne messbaren Fortschritt darf keine Prozente erfinden. Ein *gefühlter*
  Balken ist erlaubt, wenn er nur vorwärts läuft und 100 % erst bei einem echten Signal erreicht —
  dann ist er eine Beschäftigung des Auges, keine Messung. Gibt es ein echtes Signal (die Box
  antwortet wieder), ist ein Balken die schlechtere Wahl als ein ehrliches „wird gewartet".
- Eine Animation, die läuft, muss bedeuten, dass etwas läuft. Pulsierendes „Warte auf Figur", während
  gar nichts scannt, ist eine Lüge.

### 1.4 Den nächsten Schritt nennen, nicht nur den Fehler

„Fehlgeschlagen" ist keine Meldung, sondern eine Sackgasse. Jede Fehlermeldung sagt, was zu tun ist —
und sitzt dort, wo das Problem entstanden ist, nicht nur in einem Hinweis, der wegläuft. Blockierende
Meldungen bleiben stehen, bis die Ursache weg ist.

### 1.5 Das Kind bedient die Box ohne Handy

Alle Sätze oben reden über den Bildschirm. Die Hauptbedienung ist aber eine Figur auf Holz, und das
Kind, das sie auflegt, hat kein Handy in der Hand. Jede Aktion an der Box braucht eine Antwort, die
man **hören oder sehen** kann: ein Ton, ein Blinken. Heute kann die Box drei Dinge (dauerhaftes
Licht, langsames Blinken bei schwachem Akku, schnelles beim Herunterfahren) und vier Töne: Akku
schwach, Figur erkannt, Figur unbekannt, Box bereit. Die drei neuen sind die Antwort auf das alte
Problem, dass eine unbekannte Figur gar nichts auslöste — das Kind konnte nicht unterscheiden
zwischen „Figur ist nicht eingerichtet" und „Box ist kaputt" (PO 2026-12-16). Gebaut in
`core/services/sounds.py`, gespielt von `core/services/sound_service.py`. Es gibt bewusst keinen
Schalter dafür (PO 2026-12-18). Weiterhin stumm bleiben: WLAN weg, Update läuft, allgemeine Fehler —
die gehören ins Handy.

### 1.5a Was `Button` bewusst nicht abdeckt

Vier Arten von Bedienelementen bleiben von Hand geschrieben, und zwar immer mit einem Kommentar an
der Stelle, der auf diesen Abschnitt verweist:

- **Zeilen**, die sich wie Text lesen (ein Ordner, ein Sender, eine Episode). Ein 44-px-Rechteck
  mit Rahmen in jeder Listenzeile wäre eine andere Oberfläche.
- **Pillen mit Auswahlzustand** — die gehören zu `Segmented`.
- **Reine Symbolflächen in Zeilen** (Abspiel-Kreis, Chevron, Kreuz). `Button` gibt ihnen eine
  Innenabstands-Breite, die ihre heutige Trefferfläche verkleinern würde.
- **Symbolflächen *im* Eingabefeld** (Auge zum Aufdecken, Kopieren beim Notfall-Passwort). Sie
  liegen absolut im Feld und richten sich an dessen Innenkante aus; ein Baustein mit eigener
  Breite und eigenem Abstand kann das nicht. 44 px und Fokusring werden hier von Hand gesetzt,
  und das Feld bekommt so viel `pr-`, dass der Text nicht unter die Symbole läuft.
- **Knöpfe, die eine Referenz auf ihr eigenes DOM-Element brauchen** (Fokus im Sitzungs-Dialog).
  Ein Baustein kann keine herausgeben.

Alles andere geht durch `Button`. Stand 2026-12-19: 83 handgebaute Flächen in 26 Dateien, gemessen
mit `node tools/check-button-usage.mjs` — die Zahl darf nur fallen, der Wächter meldet jeden
Anstieg.

### 1.6 Nichts verstecken

Funktionen bleiben sichtbar, auch wenn sie eine PIN brauchen. Die Anmeldung kommt bei der Interaktion,
nicht vorher. Wer nicht sieht, dass es etwas gibt, sucht es nicht.

---

## 2. Welchen Baustein nehme ich?

Die Bausteine liegen unter `web/src/lib/components/`. `ui/` enthält die, die überall gelten.

> **Diese Tabelle ist das Ziel, nicht der Ist-Zustand.** Stand 2026-12-17 sind zwei Seiten
> vollständig migriert (Einstellungen, Figuren), dazu die vier Bibliotheks-Reiter bei der
> Sortierleiste. `tools/button-usage-baseline.json` friert **151 Stellen in 28 Dateien** ein, an
> denen ein Knopf von Hand gebaut wird: Sie dürfen bleiben, aber nicht mehr werden.
>
> „Stellen“, nicht „Knöpfe“: Gezählt wird der Quelltext. Eine Schleife mit einem `<button>` darin
> ist **eine** Stelle und malt trotzdem vier Knöpfe auf den Bildschirm. Die Zahl ist deshalb kein
> Maß dafür, wie viel Oberfläche noch unmigriert ist.
>
> Diese Zahl stand zwischenzeitlich bei 37 und dann bei 94. Beides waren Fehler des Wächters, nicht
> bessere Stände. Erst endete sein Suchmuster am ersten `>` und übersah jeden Knopf mit einer
> Pfeilfunktion vor der Klassenangabe (57 von 94). Dann zählte er nur Knöpfe, die eine *Farbfläche*
> malen — und ließ damit ausgerechnet die reinen Textknöpfe durch, bei denen die zu kleinen
> Klickziele sitzen. Zwei davon standen in einer Datei, die dieses Dokument als „vollständig
> migriert" führte. Wer eine Datei anfasst, migriert sie
> ganz oder gar nicht — halb migriert ist schlechter als unangetastet, weil dann zwei Systeme
> nebeneinander leben.
>
> Die größten offenen Posten: `routes/setup/+page.svelte` (Einrichtungs-Assistent),
> `routes/+page.svelte` (Player), `lib/components/GyroCalibration.svelte`, `ContentPicker.svelte`.

| Wofür | Baustein | Nicht dafür |
|---|---|---|
| Jeder Knopf und jeder knopfförmige Link | `ui/Button.svelte` | Umschalter, anklickbare Listenzeilen |
| Eine Reihe sich ausschließender Wahlmöglichkeiten | `ui/Segmented.svelte` | An/Aus — dafür `ui/Toggle.svelte` |
| Reiter, die den Seiteninhalt wechseln | `ui/Segmented.svelte` mit `variant="tabs"` und `icon` | Werte wählen |
| Sortierreihenfolge | `ui/SortSelect.svelte` | Eine zweite Segmentleiste unter Reitern |
| An oder aus | `ui/Toggle.svelte` | Mehr als zwei Zustände |
| Ein Abschnitt auf einer Seite | `ui/Card.svelte` | Anklickbare Navigationszeilen |
| Fehler am Feld | `InlineError.svelte` | Allgemeine Hinweise ohne Feldbezug |
| Hinweis über der Seite, auch mit Aktion | `HealthBanner.svelte` | Feldfehler |
| Kurze Rückmeldung nach einer Aktion | `addToast` aus `stores/toast.svelte.ts` | Alles Blockierende |
| Ladezustand | `Spinner.svelte` | Wartezeiten, bei denen die Box verschwindet |
| Box ist weg, Aktion läuft über ihr Ende hinaus | `BusyOverlay.svelte` | Kurzes Laden |
| Update läuft | `UpdateOverlay.svelte` | Alles andere |
| Liste leer, weil die Box nicht antwortet | `OfflineState.svelte` | Echte Leerzustände |
| Titelbild oder Platzhalter | `CoverArt.svelte` | — |

### Button

```svelte
<Button variant="danger" onclick={loeschen}>Figur löschen</Button>
<Button href="/cards/wizard" disabled={!leserDa}>Neue Figur</Button>
```

`variant`: `primary` (Standard), `secondary`, `danger`, `danger-soft`, `ghost`, `ghost-danger`,
`link`. `size`: `sm`, `md` (Standard), `lg`. `full` für volle Breite.

Immer dabei und nicht abschaltbar: 44 px Mindesthöhe, Hover, `cursor-not-allowed` im gesperrten
Zustand, sichtbarer Tastatur-Fokus. **Es gibt kein `class`-Prop.** Platzierung macht der Aufrufer mit
einem `<div>` drumherum — sonst kommen die 99 Klassenketten durch die Hintertür zurück.

Ein gesperrter Link wird als gesperrter Knopf gerendert: Es gibt nichts zu navigieren.

### Segmented

```svelte
<Segmented
  label="Empfindlichkeit"
  value={profile}
  onChange={setProfile}
  options={[{ id: 'gentle', label: 'Sanft' }, { id: 'normal', label: 'Normal' }]}
/>
```

Bringt Radiogroup-Semantik, Pfeiltasten-Bedienung und 44-px-Ziele mit.

---

## 3. Feste Werte

Alles andere ergibt sich aus den Bausteinen.

### Farb-Tokens

Definiert in `web/src/app.css` unter `@theme`. **Immer über das Token ansprechen**, nie als Hexwert.

| Token | Verwendung |
|---|---|
| `primary`, `primary-light` | Hauptaktion, aktive Zustände |
| `surface`, `surface-light`, `surface-lighter` | Hintergrund, Karten, Ränder |
| `text`, `text-muted` | Text, Nebentext |
| `accent` | Warnhinweise, Update-Hinweise |

Rot, Grün, Amber und Blau kommen heute direkt aus der Tailwind-Palette und driften dadurch (gemessen:
4 Rot-, 3 Amber-, 2 Grün-, 2 Blau-Stufen für dieselben Zwecke). Semantische Tokens dafür stehen aus,
siehe Lücken.

Farbe ist nie der einzige Unterschied: Erfolg und Fehler brauchen zusätzlich ein Symbol oder ein
Wort, sonst sind sie bei Rot-Grün-Schwäche dieselbe Meldung.

**Die Farbwelt selbst steht zur Entscheidung an**: Drei Entwürfe für ein warmes Dunkel liegen unter
[`../entwuerfe/farbvarianten/`](../entwuerfe/farbvarianten/).

### Raster und Größen

- Abstände auf **4 oder 8 px**. Halbe Stufen (`py-1.5`, `py-2.5`) sind die Ausnahme, nicht die Regel.
- **Klickziele mindestens 44 px.** WCAG 2.5.8 AA verlangt 24, Apple setzt 44 als Standard; die
  Bausteine bringen 44 mit. Schreibweise: `min-h-11`, nicht `min-h-[44px]`.
- Seiten-Padding `p-4`, Abstand zwischen Abschnitten `gap-4`.

### Schrift

Inter. Benutzt werden 10, 12, 14, 16, 18, 20 und 24 px. Zahlen, die sich laufend ändern (Laufzeit,
Countdown, Lautstärke), brauchen `tabular-nums` — sonst springt der Text beim Zählen seitlich.

### Bewegung

- UI-Animationen 100 bis 300 ms.
- „Bewegung reduzieren" gilt zentral in `app.css` für alle `animate-*`-Klassen. Wer Bewegung per
  **Inline-Stil** setzt, muss selbst `matchMedia` fragen — eine CSS-Regel verliert dagegen.

---

## 4. Was das absichert

| Prüfung | Was sie verhindert | Läuft von selbst? |
|---|---|---|
| `node tools/check-button-usage.mjs` | Neue von Hand gebaute Knöpfe; Klickziel in Pixeln statt als Skalenklasse | **ja**, im pre-commit |
| `npx svelte-check` | Typfehler | nein |
| `node tools/check-reduced-motion.mjs` | Animationen, die „Bewegung reduzieren" ignorieren | nein |
| `node tools/check-field-labels.mjs` | Eingabefelder ohne dauerhafte Beschriftung | nein |
| `node tools/check-error-regions.mjs` | Fehlermeldungen, die stumm bleiben, sich selbst löschen oder wie ein Erfolg aussehen | nein |
| `node tools/check-settings-controls.mjs` | Schalter und Wahlreihen, die zwar aussehen wie vorher, aber nichts mehr speichern | nein |
| `node tools/journeys/*.mjs` | Die Wege, auf denen die behobenen Fehler steckten (siehe [`tools/journeys/README.md`](../../tools/journeys/README.md)) | nein |
| `node tools/ui-inventory.mjs` + `ui-inventory-diff.mjs` | Bedienelemente, die bei einem Umbau verschwinden oder gesperrt werden | nein |

> **Lies die letzte Spalte.** Sieben dieser acht Prüfungen sind Handarbeit. Sie brauchen beide
> Entwicklungsserver, eine Wegwerf-Datenbank, gesetzte PINs und einen Browser (`tools/browser.mjs`
> findet ihn, sonst `TONADO_PLAYWRIGHT` setzen) — und genau deshalb erzwingt sie nichts, weder ein
> Hook noch eine CI. Wer nur committet, hat **ein** Netz, nicht acht. Ob die übrigen sieben in
> eine CI gehören, ist offen; bis dahin gilt: vor einem Umbau an der Oberfläche von Hand laufen
> lassen, und zwar alle.
>
> `svelte-check` läuft hier über einen Hook in `.claude/`, und dieses Verzeichnis ist gitignored:
> Für jeden, der das Repo frisch klont, läuft es **nicht**. Wer nur committet, hat genau **ein**
> Netz.

Das Inventar beweist, dass ein Bedienelement noch da ist und die richtige Größe hat — **nicht**, dass
es noch etwas tut. Ein Schalter, der nicht mehr speichert, sieht genauso aus wie einer, der es tut;
dafür gibt es die Klickwege.

Der Lauf vom 2026-12-17 sieht 313 Bedienelemente in 19 Zuständen, davon 74 unterscheidbare. Nicht
abgedeckt und darum von Hand zu prüfen: Gyro-Kalibrierung, Anmelde-Blatt, Update-Ansicht,
Hardware-Abschluss, Sitzungs-Dialog. Der Stand liegt als
[`tools/inventory-baseline/`](../../tools/inventory-baseline/README.md) im Repo — ohne ihn hätte das
Vergleichswerkzeug nach dem Zusammenführen eines Zweigs nichts mehr, wogegen es prüfen könnte.

---

## 5. Lücken — ehrlich benannt

Diese Dinge sind **nicht** gelöst. Wer sie anfasst, baut sie bitte als Baustein, nicht als
Einzellösung.

- **Karte/Abschnitt** (`bg-surface-light rounded-xl p-4`) steht 24-mal da, plus 10 Abwandlungen.
- **Leerzustand** steht 10-mal da, in drei Höhen.
- **Bottom-Sheet** ist fünfmal von Hand gebaut, in vier Breiten. Nur `HelpSheet` führt den Fokus
  vorbildlich.
- **Icon im getönten Kreis** (Erfolgsbilder im Assistenten) steht 16-mal da, in 8 Größen.
- **Wizard-Fußzeile**: `routes/setup/+page.svelte` enthält 11 Kopien des Zurück-Knopfes und 12
  verschiedene Weiter-Ketten.
- **Regler und Fortschrittsbalken** haben 8 px hohe Trefferflächen. Kein Baustein fasst sie an.
- **`confirm()`** beim Einspielen einer Sicherung ist ein Browserdialog für die folgenschwerste
  Aktion der App.
- **Elf rohe rote Textzeilen** statt `InlineError` — keine neue Komponente nötig, nur Umstellung.
- **Die Cover-Farben folgen keinem Thema**: Der Farbverlauf wird aus dem Titel gerechnet und knallt in
  jeder Farbwelt heraus.
- **Der Verbindungspunkt** oben rechts gehört zu keiner Palette und sitzt auf der Ecke des Banners.
- **Die Meldung bei misslungenem Speichern** steht oben auf der Einstellungsseite, nicht beim
  Bedienelement — wer weit unten etwas umstellt, sieht sie nicht.
- **Die Reiter der Bibliothek** sind eine zweite Reihe sich ausschließender Wahlmöglichkeiten,
  direkt über der Segmentleiste, aber von Hand gebaut und 8 px kleiner.
- **Lange Wartezeiten zeigen keinen Fortschritt.** Die übliche Regel verlangt ab zehn Sekunden
  Prozent und Restzeit. Das Neustart-Vollbild zeigt beides nicht, und zwar mit Absicht: Eine
  Box, die gerade neu startet, kann nichts melden — jeder Balken wäre erfunden. Stattdessen
  steht dort, was passiert und wie lange es ungefähr dauert. Wer später einen echten
  Statuskanal baut, darf die Regel wieder anwenden.

---

## 6. Wenn kein Baustein passt

Zuerst prüfen, ob wirklich keiner passt — die häufigste Ursache für eine neue Klassenkette ist, dass
jemand den vorhandenen Baustein nicht kannte. Wenn danach immer noch keiner passt:

1. **Einen Kommentar hinterlassen**, warum. Beispiel aus `routes/cards/+page.svelte`: ein Symbolknopf
   auf dem Titelbild braucht eine durchscheinende Fläche mit Weichzeichner, die keine Variante
   liefert, und ist der einzige seiner Art.
2. Taucht dasselbe Muster ein zweites Mal auf, ist es ein Baustein. Dann hier eintragen.
3. Nie eine Variante für genau einen Nutzer bauen.
