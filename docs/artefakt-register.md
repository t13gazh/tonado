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

Entfernen eines Worktrees: `git worktree remove ~/Worktrees/tonado--<zweig>`,
danach die Zeile hier streichen.

Jeder Oberflächen-Worktree braucht ein eigenes `web/node_modules`: Eine Verzweigung auf das
Verzeichnis des Hauptbaums funktioniert nicht, Vite antwortet mit 403.
