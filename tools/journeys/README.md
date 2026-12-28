# Klickwege

Jede Datei hier fährt einen Weg durch die App, den ein Elternteil wirklich geht, und prüft, was
dabei auf dem Bildschirm steht. Sie sind der Beleg für die Fehlerbehebungen vom 2026-12-17 — und
die Vorlage, um sie nach einer Änderung noch einmal zu prüfen.

Warum nicht als gewöhnliche Tests: Das Frontend hat keine Testeinrichtung, und die geprüften Fälle
brauchen einen Browser mit echten Klicks. Mehrere der Fehler, die hier gefangen werden, hatten einen
grünen `svelte-check`.

## Starten

Beide Entwicklungsserver müssen laufen, mit einer Wegwerf-Datenbank:

```bash
# Terminal 1 — Backend
TONADO_DB_PATH=/tmp/t.db TONADO_DATA_DIR=/tmp .venv/Scripts/uvicorn core.main:app --host 127.0.0.1 --port 8080

# Terminal 2 — Frontend
cd web && node node_modules/vite/bin/vite.js --port 5199 --strictPort

# Terminal 3
node tools/journeys/offline.mjs
```

Einige Wege brauchen eine Eltern-PIN `4711` und eine abgeschlossene Einrichtung:

```bash
curl -X POST http://127.0.0.1:8080/api/auth/pin -H "Content-Type: application/json" -d '{"tier":"parent","pin":"4711"}'
curl -X POST http://127.0.0.1:8080/api/setup/complete -H "Content-Type: application/json" -d '{}'
```

`busy.mjs` stellt sich diese Vorbedingungen selbst her, inklusive Experten-PIN `9999` — sonst
scheiterte er an einer fehlenden Anmeldung und sah aus wie ein Fehler im Produkt.

`confirm-dialog.mjs` meldet sich selbst an (Eltern-PIN `4711`) und legt sich einen eigenen
Prüfsender an — ohne Anmeldung fängt `requireAuth` den Klick auf „Löschen" ab, und der Weg sieht
aus, als fehle der Dialog.
`slider.mjs` meldet sich selbst an (Eltern-PIN `4711`) und misst die Trefferfläche, indem er
**klickt** statt rechnet: `getComputedStyle` am Pseudo-Element liefert in Chromium die Werte des
Host-Elements, eine Messung der Balkenhöhe wäre also wertlos.
`empty-state.mjs` braucht eine **leere** Box: eigene Wegwerf-Datenbank, leeres Musikverzeichnis, und
er löscht die fünf Beispielsender selbst, die die Box beim ersten Start anlegt. Ohne das zeigt der
Radio-Reiter Inhalte und der Weg prüft dort nichts:

```bash
TONADO_DB_PATH=/tmp/leer.db TONADO_MEDIA_DIR=/tmp/leer-media .venv/Scripts/uvicorn core.main:app --port 8081
TONADO_API=http://127.0.0.1:8081 TONADO_APP=http://localhost:5203 node tools/journeys/empty-state.mjs
`sheet.mjs` braucht eine **noch nicht eingerichtete** Box: Der Hilfe-Knopf sitzt im Assistenten, und
`/setup` schickt eine fertige Box sofort auf die Startseite. Der Weg schließt die Einrichtung selbst
ab, bevor er zur Bibliothek weitergeht — also eine frische Wegwerf-Datenbank je Lauf:

```bash
TONADO_DB_PATH=/tmp/blatt.db .venv/Scripts/uvicorn core.main:app --port 8080
TONADO_APP=http://localhost:5204 node tools/journeys/sheet.mjs
`audio-test-tone.mjs` prüft die Tonprobe im Audio-Schritt und braucht dieselbe **frische**
Wegwerf-Datenbank je Lauf, aus demselben Grund: Ein zweiter Lauf startet sonst hinter dem
Audio-Schritt und meldet „nicht erreichbar", obwohl nichts kaputt ist. Die Antwort der Box wird im
Browser abgefangen (`page.route`) — „Soundkarte belegt" lässt sich auf einem Entwicklungsrechner
nicht herstellen, geprüft wird die Oberfläche: dass der Satz der Box ankommt statt einer
Pauschalmeldung, dass er in einer Live-Region steht, dass er **stehen bleibt** (er verlangt eine
Handlung), dass die Erfolgsmeldung von selbst geht und dass der Ausblend-Timer des ersten Versuchs
die Meldung des zweiten nicht wegwischt.

```bash
TONADO_DB_PATH=/tmp/ton.db .venv/Scripts/uvicorn core.main:app --port 8080
node tools/journeys/audio-test-tone.mjs
```

`wizard-footer.mjs` klickt sich durch die Ersteinrichtung und braucht dafuer eine **frische**
Wegwerf-Datenbank je Lauf: Der Assistent merkt sich seinen Schritt, ein zweiter Lauf startet also
mitten drin und misst die ersten Schritte nicht mehr.

```bash
TONADO_DB_PATH=/tmp/wiz.db .venv/Scripts/uvicorn core.main:app --port 8080
TONADO_APP=http://localhost:5205 node tools/journeys/wizard-footer.mjs
```

Den Browser findet `../browser.mjs` selbst; sonst `TONADO_PLAYWRIGHT` setzen.

Ein Ordner als erstes Argument lässt die Wege zusätzlich ein Bildschirmfoto ablegen:
`node tools/journeys/offline.mjs /pfad/zu/bildern`. Ohne Argument wird keins geschrieben.

## Was wo geprüft wird

| Datei | Weg | Was es beweist |
|---|---|---|
| `offline.mjs` | Box antwortet nicht, dann wieder | Die App sagt „Die Box antwortet gerade nicht" statt „du hast nichts", und der Hinweis verschwindet schnell, wenn die Box zurück ist |
| `savesetting.mjs` | Einstellung speichern schlägt fehl | Der Regler springt auf den Stand der Box zurück, die Meldung bleibt stehen |
| `wizard-noreader.mjs` | Figuren-Assistent ohne Lesefeld | Keine Animation, die Arbeit vortäuscht; ein Weg zurück |
| `toast.mjs` | Hinweis erscheint, Zeiger darauf, Seite versteckt | Die Zeit hält an und läuft danach weiter |
| `busy.mjs` | Neustart, Box kommt nicht zurück | Vollbild erklärt den Abbruch, Seite dahinter gesperrt, Rückkehr lädt neu |
| `library-tabs.mjs` | Reiter der Bibliothek wählen, mit Maus und Tastatur | Die Reiter sind eine Wahlgruppe, jeder mindestens 44 px, Pfeiltasten wechseln, Trefferzahl bleibt sichtbar |
| `hover-focus.mjs` | Tastaturfokus auf runder Fläche, Zeiger auf gesperrtem Knopf | Die Form bleibt rund, und ein gesperrter Knopf reagiert nicht auf die Maus (ein bedienbarer schon) |
| `pin-input.mjs` | PIN im Assistenten tippen, dann in den Einstellungen nachsehen — **braucht eine noch nicht eingerichtete Box** (frische Wegwerf-DB) | Die Ziffern verteilen sich von selbst, der Cursor springt in die Wiederholung, die Box hat die PIN hinterher wirklich gespeichert, und beide Stellen zeigen dieselben vier Kästchen |
| `restore-busy.mjs` | Sicherung einspielen, Box antwortet langsam, dann mit einer Absage — **braucht TONADO_PIN** | Das Vollbild erscheint, sperrt die Seite dahinter und verhindert den zweiten Klick; ein Fehlschlag bleibt stehen, nennt den Grund der Box und hat einen Weg heraus |
| `recovery-password-copy.mjs` | Notfall-Passwort kopieren, einmal mit und einmal ohne sicheren Kontext — **braucht eine noch nicht eingerichtete Box** | Der Knopf legt das Passwort wirklich in die Zwischenablage (nachgelesen), und auch über einfaches HTTP, wo es `navigator.clipboard` nicht gibt |
| `health-race.mjs` | Box weg, Abfrage hängt, Eltern tippen „Erneut versuchen“ | Die spät scheiternde alte Abfrage kippt die Anzeige nicht zurück auf „offline“ |

## Grenze des Aufbaus

Ein Tab im Hintergrund meldet in diesem Chromium **nicht** `document.hidden` (gemessen). `toast.mjs`
stellt diesen Fall deshalb über ein ausgelöstes Ereignis nach: Das belegt, dass der Speicher richtig
reagiert, nicht dass der Browser es meldet.

Keiner dieser Wege lief je auf echter Hardware.

`hardware-cancel.mjs` meldet sich selbst an (Experten-PIN `9999`, Eltern-PIN `4711`, Box eingerichtet), öffnet "Hardware neu einrichten" und prüft auf jedem Schritt die Zeile "Einrichtung abbrechen" (Höhe, Lage, Kontrast, unter allen anderen Knöpfen), dazu einen scheiternden Abbruch (Meldung muss stehen) und den echten. Er legt Bilder in `TONADO_SHOTS` ab: **die muss jemand ansehen**, die Zahlen allein hatten den unsichtbaren Knopf nicht gefunden.
