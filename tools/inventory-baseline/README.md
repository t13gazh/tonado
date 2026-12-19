# Bezugsstand der Bedienelemente

`inventory.json` ist der Stand vom **2026-12-18**, erzeugt mit

```bash
node tools/ui-inventory.mjs <irgendein-ordner> --seed
```

Er liegt hier, damit `ui-inventory-diff.mjs` nach einem Umbau etwas zum Vergleichen hat:

```bash
node tools/ui-inventory.mjs /tmp/inv-nach --seed
node tools/ui-inventory-diff.mjs tools/inventory-baseline /tmp/inv-nach
```

Ohne diese Datei war das Vergleichswerkzeug ein einmaliges Ritual: Es brauchte ein „Vorher", das
nirgends lag, und nach dem Zusammenführen eines Zweigs gab es keinen Stand mehr, gegen den jemand
hätte diffen können.

Die Bildschirmfotos aus demselben Lauf sind **nicht** eingecheckt — nur die Liste. Sie wiegt 37 KB,
die Fotos wären einige Megabyte, und verglichen wird ohnehin nur die Liste.

## Was in diesem Stand steht

| | |
|---|---|
| Zustände | 19 |
| Bedienelemente gesehen | 362 |
| davon unterscheidbar | 144 |
| unter 24 px Klickziel | 0 |

Die Schieberegler, die in der Fassung vom 17.12. noch mit 8 px Höhe hier standen, sind auf 44 px
Trefferfläche gebracht (`fix/slider-hit-area`).

**Die unterscheidbaren Bedienelemente haben sich am 18.12. verdoppelt (74 in der Fassung vom
17.12., 72 im Vergleichslauf vom 18.12. mit demselben Werkzeug → 144), ohne dass die App
gewachsen wäre.** Das Werkzeug suchte die Reiter der Bibliothek als `button`, sie sind aber
seit dem Umbau auf `Segmented` ein `radiogroup` aus `radio`-Knöpfen. Es fand also keinen Reiter,
schaltete nie um und nahm den Ordner-Reiter viermal unter vier Namen auf — Radio, Podcasts und
Playlisten hatten überhaupt kein Netz, während der Vergleich „keine Regression" meldete. Seit dem
18.12. bricht ein Lauf ab, wenn sich ein Reiter nicht auswählen lässt.

## Wann die Datei neu geschrieben wird

Nach einem bewussten Umbau, **nachdem** der Vergleich geprüft wurde — nie davor. Wer sie vorher
überschreibt, löscht genau die Information, gegen die geprüft werden sollte.

Die Datei sagt nichts darüber, ob ein Bedienelement noch *wirkt*. Dafür gibt es
`check-settings-controls.mjs` und die Klickwege in `../journeys/`.
