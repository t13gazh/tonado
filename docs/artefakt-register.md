# Artefakt-Register

Verzeichnis aller Arbeitsordner, die zu diesem Repo gehören, aber außerhalb davon
liegen — Worktrees, Dumps, Logs, Messreihen. Zweck: Ein Ordner im Home soll nie
rätselhaft sein. Jeder Eintrag hier hat am Ort selbst eine Datei `_OWNER.txt` mit
derselben Aussage.

Regel: Arbeitsordner liegen unter `~/Worktrees/<repo>--<zweig>`, niemals in
`~/Repos` (dort zählt jeder Ordner als eigenes Repo). Einmaliges gehört in das
Temp-Verzeichnis der Sitzung, nicht ins Home.

| Ort | Zweig / Zweck | Angelegt | Löschbar, wenn |
|-----|---------------|----------|----------------|
| `~/Worktrees/tonado--update-rollback` | `feat/update-rollback` — Rollback, wenn der Dienst nach einem Update nicht startet | 2026-12-17 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--single-database-path` | `fix/single-database-path` — eine Datenbank an einem Ort | 2026-12-17 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--nginx-app-assets` | `fix/nginx-app-assets` — fehlende Build-Dateien als 404 statt Startseite | 2026-12-17 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--confirm-dialog` | `feat/confirm-dialog` — eigener Bestätigungs-Dialog statt `confirm()` | 2026-12-17 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--slider-hit-area` | `fix/slider-hit-area` — Schieberegler auf 44 px Trefferfläche | 2026-12-17 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--empty-state` | `feat/empty-state` — Leerzustand als gemeinsamer Baustein | 2026-12-18 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--text-field` | `feat/text-field` — Eingabefeld als gemeinsamer Baustein | 2026-12-18 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--sheet` | `feat/sheet` — gemeinsame Hülle für die handgebauten Overlays | 2026-12-18 | Zweig gemergt oder verworfen |
| `~/Worktrees/tonado--wizard-footer` | `feat/wizard-footer` — Fußzeile des Einrichtungs-Assistenten | 2026-12-18 | Zweig gemergt oder verworfen |

Entfernen eines Worktrees: `git worktree remove ~/Worktrees/tonado--<zweig>`,
danach die Zeile hier streichen.

In den Worktrees der Oberflächen-Zweige (`confirm-dialog`, `slider-hit-area`) steht ein
eigenes `web/node_modules` — rund 80 MB je Baum. Eine Verzweigung auf das Verzeichnis des
Hauptbaums funktioniert nicht: Vite liefert keine Dateien außerhalb des Projektordners aus
und antwortet mit 403.
