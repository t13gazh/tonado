# Backup-Details (für Bastler)

Technische Details zum Backup-/Restore-Mechanismus. Die Eltern-Sicht dazu steht in **[docs/fuer-eltern/BACKUP.md](../fuer-eltern/BACKUP.md)**.

## Format

Die Backup-Datei ist eine JSON mit folgender Struktur:

```json
{
  "version": "1",
  "created_at": "2026-04-17T12:00:00Z",
  "tonado_version": "0.4.1",
  "config": { ... },
  "cards": [ ... ],
  "radio_stations": [ ... ],
  "podcasts": [ ... ],
  "playlists": [
    {
      "id": 3,
      "name": "Gute Nacht",
      "created_at": "2026-04-10 19:12:03",
      "items": [
        { "position": 1, "content_type": "folder", "content_path": "hoerspiele/baeren", "title": "Bärengeschichte" }
      ]
    }
  ]
}
```

Radio-Stationen und Podcasts liegen als zwei flache Schlüssel direkt im Objekt — es gibt **keinen** `streams`-Wrapper. Das Zeitstempel-Feld heißt `created_at` (nicht `exported_at`).

Dateiname-Muster: `tonado-backup-<datum>.json`.

## Was gesichert wird

| Teil | Enthalten |
|------|-----------|
| Figuren-/Karten-Zuordnungen (`cards`) | ja |
| Eltern-Einstellungen (Lautstärke-Limits, Sleep-Timer-Defaults) | ja |
| Hardware-Konfiguration (GPIO-Button-Belegung, Gyro-Kalibrierung, erkannter Kartenleser, Pi-Modell) | ja, und wird beim Import auch übernommen (siehe „Welche Einstellungen der Import übernimmt") |
| Audio-Ausgang (`audio.*`) | im Export ja, beim Import **nicht** übernommen — gehört zur Hardware der Ursprungs-Box |
| Gespeicherte WLAN-Credentials | nein (absichtlich — Credentials stehen nie im Backup) |
| `jwt_secret` und andere Secrets | nein (werden vor dem Export gefiltert) |
| Playlist-Definitionen (`playlists`) | ja (Name, Reihenfolge und Referenzen auf Audio-Pfade bzw. Stream-URLs, nicht die Dateien selbst) |
| Radio-Stationen + Podcast-Feeds | ja |
| Audio-Dateien (MP3, FLAC, OGG, Cover) | nein (wegen Größe — siehe Backlog „Vollbackup inkl. Content") |

## Versions-Kompatibilität

Akzeptiert wird nur `version: "1"`. Eine Sicherung mit einer anderen Versions-Nummer — also aus einem neueren Tonado-Build — wird **abgelehnt**, nicht „mit Warnung importiert". Grund: unbekannte Felder würden still verschluckt, und das Ergebnis wäre eine halb wiederhergestellte Box.

Ältere Sicherungen ohne `playlists`-Schlüssel laufen weiter durch; dann werden eben keine Playlisten wiederhergestellt.

## Welche Einstellungen der Import übernimmt

Der Import schreibt **nur** die Konfigurations-Schlüssel, die auch über die öffentliche API gesetzt werden dürfen (`PUBLIC_CONFIG_WHITELIST` in `core/schemas/config_whitelist.py`), und prüft dabei Typ und Wertebereich mit denselben Regeln.

Damit kann eine manipulierte oder sehr alte Datei keine Eltern aussperren: `auth.*` (PIN-Hashes, JWT-Secret) wird übergangen, ebenso `setup.*` (daran hängt der Rücksetz-Schutz), `audio.*` und `wifi.*` (gehören zur Ursprungs-Box).

Zusätzlich — und ausserhalb der API-Allowlist — werden die Geräte-Zustände übernommen, die der Einrichtungs-Assistent geschrieben hat: `gyro.axis_map`, `gyro.bias`, `gyro.calibrated`, `hardware.buttons`, `hardware.rfid_type`, `hardware.rfid_device`, `hardware.pi_model`, `hardware.pi_ram_mb` (`_RESTORE_DEVICE_KEYS` in `core/services/backup_service.py`). Ohne sie würde eine Sicherung, die auf derselben Box eingespielt wird, still die Gyro-Kalibrierung und die Tasten-Belegung verlieren. Sie tragen keine Berechtigung; beim Einspielen auf **andere** Hardware gilt weiter die Empfehlung, den Assistenten danach einmal durchlaufen zu lassen.

Übergangene Schlüssel verschwinden nicht still — sie werden im Ergebnis als `config_skipped` gezählt und mit Begründung ins Log geschrieben. Die Antwort des Import-Endpunkts enthält entsprechend `config`, `config_skipped`, `cards`, `stations`, `podcasts` und `playlists`.

## Cross-Box-Wiederherstellung

Backup von Box A auf Box B einspielen:

- Karten- und Playlist-Zuordnungen werden übernommen, wenn die Audio-Pfade gleich sind.
- Playlisten behalten ihre ID, damit Karten, die auf `playlist:<id>` zeigen, weiter funktionieren.
- Existiert auf der Ziel-Box schon eine Playliste mit gleicher ID oder gleichem Namen (auch bei abweichender Groß-/Kleinschreibung), bleibt die vorhandene unangetastet — die aus der Sicherung wird übersprungen, nichts wird überschrieben oder doppelt angelegt.
- Die Hardware-Konfiguration wird beim Import übergangen — der gesicherte Audio-Output (z.B. ein bestimmter DAC-Gerätepfad) existiert auf einer neuen Box mit anderer Hardware ohnehin evtl. nicht. Die Ziel-Box behält ihre eigenen Werte.
- **Empfehlung:** Nach dem Import den Setup-Wizard neu starten (Einstellungen → System → **Einrichtung neu starten**, Experten-PIN). Das re-detektiert die Hardware; die Zuordnungen bleiben erhalten.

## Automatische Backups

Aktuell nicht implementiert. Im Backlog: tägliches Auto-Backup auf einen angeschlossenen USB-Stick.

## Audio-Dateien übertragen

Audio-Dateien sind nicht Teil des Backups. Für die Übertragung der eigentlichen Musik:

- **Über die App:** Upload-Funktion in der Bibliothek.
- **Manuell (Experten):** Dateien direkt in den Musik-Ordner der Box kopieren (siehe Bibliothek-Anleitung und Deployment-Infos in `docs/fuer-entwickler/`).

## Fehlersuche

| Fehler | Ursache | Abhilfe |
|--------|---------|---------|
| `Invalid backup file` | JSON defekt / falsche Kodierung | Backup neu exportieren |
| `Not a valid Tonado backup` | Fremdes Format oder `version`-Feld fehlt | Prüfen, dass die Datei mit `{"version": ...}` beginnt |
| Import-Checkliste zeigt Fehler | Schema-Validation: Pflichtfelder fehlen oder ein Pfad enthält `..` / einen absoluten Pfad | Details in der Meldung — die ersten 5 Fehler werden gelistet |
| `Backup version '…' is not supported` | Sicherung aus einem neueren Tonado-Build | Box erst aktualisieren, dann importieren |
| Einstellungen fehlen nach dem Import | Schlüssel nicht in der Allowlist (`config_skipped` > 0) | Betroffene Werte in den Einstellungen bzw. im Setup-Wizard neu setzen |
| Playliste fehlt nach dem Import | Gleicher Name oder gleiche ID existierte schon, die lokale wurde behalten | Lokale Playliste umbenennen oder löschen, dann erneut importieren |
| Cards importiert, aber Audio spielt nicht | Audio-Dateien fehlen im Media-Ordner | Audio-Dateien manuell übertragen (siehe oben) |
