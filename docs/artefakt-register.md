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

Entfernen eines Worktrees: `git worktree remove ~/Worktrees/tonado--<zweig>`,
danach die Zeile hier streichen.
