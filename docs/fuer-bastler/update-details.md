# Update-Details (für Bastler)

Technische Details zum Update-Mechanismus. Die Eltern-Sicht dazu steht in **[docs/fuer-eltern/UPDATE.md](../fuer-eltern/UPDATE.md)**.

## Was im Hintergrund passiert

- Tonado zieht die neueste freigegebene Version per `git pull` vom Zweig `release` des öffentlichen Repos. Der Zweig `main` ist der Arbeitsstand und erreicht keine Box.
- Wenn sich die Python-Abhängigkeiten geändert haben (`pyproject.toml`), werden sie nachinstalliert.
- Schlägt die Dependency-Installation fehl, rollt Tonado automatisch auf die vorherige Version zurück — inklusive Abhängigkeiten. Der Fehler wird im UI angezeigt.
- Zuletzt wird der Service neu gestartet (Audio fällt für 5-15 Sekunden aus, je nach Pi-Modell).

## Voraussetzungen

- Der Pi muss online sein (Internet erreichbar, nicht nur LAN).
- Der Installations-Pfad (Standard: `/opt/tonado`) muss ein Git-Checkout sein. Bei manueller Installation per `install.sh` ist das automatisch der Fall.
- **Experten-PIN muss gesetzt sein.** Ohne PIN verweigert die Box Updates aus Sicherheitsgründen.

## Release-Kanäle

Tonado ist seit `v0.3.0-beta` in der Beta-Phase. Boxen aktualisieren sich vom Zweig `release`. Er wird nur nach Tests und Freigabe vorgeschoben, mit höherer Versionsnummer und Update-Notizen, und ein Hotfix erreicht die Boxen so ohne neues Image. Wer wann was freigibt, steht in [docs/fuer-entwickler/release-prozess.md](../fuer-entwickler/release-prozess.md).

## Manuelles Update via SSH

Bevorzugt über die App. Per SSH auf dem Pi geht es so (die letzte Zeile erneuert die root-eigenen Hilfsskripte und Units; ohne sie kommen Änderungen an `system/` nie an):

```bash
cd /opt/tonado
sudo -u pi git pull --ff-only origin release
sudo -u pi .venv/bin/pip install -e ".[pi]" -q
sudo /usr/local/lib/tonado/update-system.sh
sudo systemctl restart tonado
```

## Rollback

Falls ein Update schiefgeht und der Auto-Rollback nicht reichte:

```bash
cd /opt/tonado
git log --oneline -5         # letzte Commits anschauen
git reset --hard <commit>    # auf den gewünschten Commit
.venv/bin/pip install -e ".[pi]"
sudo systemctl restart tonado
```

## Fehlersuche

| Symptom | Ursache | Abhilfe |
|---------|---------|---------|
| „Kein Git-Repository" | Pi wurde per ZIP statt `install.sh` eingerichtet | Neu installieren oder `git init` manuell |
| „Das Update konnte nicht geladen werden …" | Kein Internet oder GitHub nicht erreichbar | Netz prüfen, später erneut versuchen; Einzelheiten stehen im Log (`journalctl -u tonado`) |
| „Die Box findet gerade keine Updates." | Der Zweig `release` ließ sich nicht abrufen | Internet prüfen; bleibt es so, im Log nach `Update check` suchen |
| „Abhängigkeiten konnten nicht installiert werden. Rollback durchgeführt." | Neue Python-Version fehlt, Speicher voll, Paket-Registry down | `df -h` prüfen, `.venv/bin/pip install -e ".[pi]"` manuell, dann Issue öffnen |

## Hinweis zur automatischen Update-Prüfung

Die Web-App prüft **nicht automatisch** auf Updates. Sie müssen manuell angestoßen werden. Hintergrund: Die Box soll keine Hintergrund-Internetverbindungen aufbauen.
