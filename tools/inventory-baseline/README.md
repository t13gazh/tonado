# Bezugsstand der Bedienelemente

`inventory.json` ist der Stand vom **2026-12-17**, erzeugt mit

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
| Bedienelemente gesehen | 313 |
| davon unterscheidbar | 74 |
| unter 24 px Klickziel | 3 |

Die drei verbliebenen sind die **Schieberegler** (Lautstärke im Player, Lautstärke-Grenze und
Start-Lautstärke in den Einstellungen): Sie sind 8 px hoch. Der sichtbare Balken ist schmal
gewollt, aber die Trefferfläche ist es damit auch. Behoben ist das nicht.

## Wann die Datei neu geschrieben wird

Nach einem bewussten Umbau, **nachdem** der Vergleich geprüft wurde — nie davor. Wer sie vorher
überschreibt, löscht genau die Information, gegen die geprüft werden sollte.

Die Datei sagt nichts darüber, ob ein Bedienelement noch *wirkt*. Dafür gibt es
`check-settings-controls.mjs` und die Klickwege in `../journeys/`.
