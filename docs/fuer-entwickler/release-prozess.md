# Release-Prozess

Wie ein Update zu den Boxen kommt, und wer das wann darf. Die Regel ist kurz, der Rest erklärt sie.

## Die Regel

1. **`main` ist der Arbeitsstand** und erreicht nie eine Box.
2. **Der Zweig `release` ist das, was Boxen bekommen.** Er wird nur mit `tools/release.py` bewegt, nur vorwärts und nur nach Freigabe durch den Product Owner.
3. **Ein Hotfix** ist ein getesteter Commit auf `main`, dann `tools/release.py`. Es gibt kein neues Image und keinen Tag.
4. **Ein Tag `vX.Y.Z-beta`** startet zusätzlich den Image-Bau (ca. 55 Minuten). Er ist nur nötig, wenn sich das Image oder `system/` ändert, oder bei einem Meilenstein. `-rcN`-Tags sind Testbilder aus `main` und rühren `release` nicht an.

## Was wann zu tun ist

| Situation | Befehl | Ergebnis |
|---|---|---|
| Fehler behoben, soll zu den Boxen | `python tools/release.py --version 0.4.3-beta` | `release` wandert vor, Boxen sehen „Update verfügbar" |
| Neues Image nötig (Systemdateien, Image-Stage, Meilenstein) | `python tools/release.py --version 0.4.3-beta --tag` | wie oben, plus Tag und Image-Bau |
| Testbild einer Änderung | `git tag v0.4.3-beta-rc1 && git push origin v0.4.3-beta-rc1` | Image aus `main`, Boxen bleiben unberührt |
| Nur prüfen, was passieren würde | `... --dry-run` | alle Prüfungen, keine Änderung |

Die Version zählt bei **jeder** Auslieferung hoch, auch bei einem Hotfix. Das ist, was Eltern nach einem Update sehen. Der Tag gehört nur zu Images, die Version steht in `pyproject.toml`.

## Was `tools/release.py` prüft

Bei jedem Verstoß bricht es ab, bevor etwas geändert oder gepusht wird:

- Auf `main`, Arbeitsbaum sauber, `main` gleich `origin/main` (geliefert wird nur, was auf GitHub steht).
- `origin/release` ist Vorfahre von `main`, der Kanal läuft also nur vorwärts.
- Die neue Version ist höher als die aktuelle und hat das Format `X.Y.Z[-alpha|-beta]`.
- `web/build` ist nicht älter als `web/src` (Commit-Zeit; der Build ist nicht byte-reproduzierbar, ein Neu-Bau würde nichts beweisen).
- `CHANGELOG.md` und `WAS-IST-NEU.md` haben unter `[Unreleased]` Inhalt. Das Werkzeug macht daraus den Abschnitt der neuen Version und öffnet einen neuen leeren. `WAS-IST-NEU.md` ist der Text, den Eltern im Update-Dialog sehen.
- Doku-Wächter (`tools/check_docs.py`) und die komplette Testsuite sind grün.
- Bei `--tag`: der Tag existiert weder lokal noch auf GitHub.

Die Version steht an mehreren Stellen (`pyproject.toml`, `web/package.json`, `web/package-lock.json`, README-Badge und Status-Zeile). Das Werkzeug zählt sie **alle** hoch, bevor Doku-Wächter und Tests laufen, denn Tests wie `test_version_consistency` sagen erst dann etwas, wenn die neue Version drinsteht. Nennt eine der Stellen die aktuelle Version nicht, bricht es ab. Bei jeder Ablehnung (Prüfung rot, Nein bei der Nachfrage, Probelauf) stellt es alle Dateien wieder her.

Dann fragt es nach (`ja` eintippen), committet und pusht **atomar** `main` und `release` zusammen, ohne Force. Es gibt bewusst keine Möglichkeit, die Bestätigung oder eine Prüfung zu überspringen.

**Ehrlich zur Grenze:** Das Werkzeug ist eine Hilfe, kein Schloss. Wer Push-Rechte hat, kann `release` auch von Hand vorschieben. Das Repo-Regelwerk auf GitHub (`release channel is forward-only`) verhindert nur, dass der Verlauf umgeschrieben oder der Zweig gelöscht wird. Es prüft nicht, ob getestet wurde.

## Warum ein Zweig und keine Tags

Ein beweglicher Zweig lässt sich ohne Sortierlogik und ohne Image-Bau ausliefern, und App und Root-Skript benennen dieselbe Zeichenkette. `UPDATE_BRANCH` in `core/services/system_service.py` und `REF` in `system/update-system.sh` sind dieselbe Aussage; ein Test und `tools/check_docs.py` halten sie gleich.

## Wie die Box damit umgeht

- Update-Suche: `git fetch origin +refs/heads/release:refs/remotes/origin/release`, dann Vergleich `HEAD..origin/release`. Version und Notizen kommen aus `origin/release`.
- Update: `git pull --ff-only origin release`. Das funktioniert auch auf Images, die per Tag geklont sind (kein Zweig, `HEAD (no branch)`).
- Steht eine Box **vor** `release` (zum Beispiel eine Testbox auf einem neueren `main`-Stand), gibt es nichts zu holen. Die App sagt „bereits aktuell".
- Fehlt der Kanal oder lässt er sich nicht abrufen, steht in der App ein Satz, nie die Git-Ausgabe. Das Log (`journalctl -u tonado`) hat die Einzelheiten.
- Das Root-Skript `update-system.sh` klont `release` selbst. Zwischen dem Pull der App und dem Klon des Skripts kann `release` weitergewandert sein. Das heilt sich selbst: Hat der neuere Commit `system/` verändert, steht das beim nächsten Update im Unterschied und das Skript läuft erneut; hat er es nicht, sind die Systemdateien identisch.
- Ändert sich `update-system.sh` selbst, startet es danach die neue Fassung einmal (Vergleich per `cmp`, kein Zustand, keine Schleife). So kommen neue Dienste in **einem** Lauf an. Einmalig anders: Boxen mit der alten Fassung brauchen dafür einen zweiten Lauf (`sudo /usr/local/lib/tonado/update-system.sh`).

## Images und Zweig

Ein Final-Image (ohne `-rc`) muss auf einem Commit liegen, der in `release` enthalten ist, sonst könnte seine Box sich nie aktualisieren (`git pull --ff-only` käme nicht voran). Der Workflow `pi-image.yml` prüft das und bricht sonst ab. `tools/release.py --tag` erfüllt es automatisch.

## Fehler korrigieren

`release` wird nie zurückgedreht (das verbietet auch die GitHub-Regel), denn Boxen ziehen nur vorwärts. Ein schlechter Release wird mit einem Revert-Commit auf `main` und einem **neuen** Release korrigiert.

Eine einzelne Box, die auf einem verworfenen Stand steht, wird von Hand zurückgesetzt: `git -C /opt/tonado fetch origin release && git -C /opt/tonado reset --hard origin/release`, danach `sudo systemctl restart tonado`.

## Übergang (einmalig)

Boxen, die noch den alten Update-Code haben, ziehen weiter `main`. Sie holen sich so den neuen Code, danach folgen sie `release`. `release` wurde am 2026-12-15 aus dem damaligen `main` (`5d8bb59`) angelegt. Alles bis dahin kam also noch ohne das Werkzeug dorthin, ab dem nächsten Release gilt der Ablauf oben.
