# Backlog

Was als Nächstes geplant ist, grob nach Reihenfolge. Erledigtes steht im [CHANGELOG](CHANGELOG.md), die große Linie in der [Roadmap](docs/fuer-entwickler/ROADMAP.md). Ideen und Wünsche gern als [Issue](https://github.com/t13gazh/tonado/issues).

**Leitlinie:** So einfach wie möglich. Kein überladenes UI. Jede Entscheidung misst sich an der Frage: „Würde ein nicht-technischer Elternteil das hinbekommen?"

## Als Nächstes

**Das Image auf echter Hardware absichern**

- [ ] Kompletter Durchlauf des flashbaren Images auf dem Pi 3B+ — Weg „ohne Internet", Kartenleser, Audio, Gyro, Update, Stromausfall
- [ ] Radio und Podcasts auf der Image-Installation nutzbar machen
- [ ] Setup-Seite öffnet sich auf Android nicht von selbst
- [ ] Eine Datenbank an einem Ort (Image-Box und Script-Installation weichen heute ab)
- [ ] Einrichtungs-Assistent: Notfall-Passwort kopierbar, Sicherung einspielen mit Rückfrage, Herunterfahren abbrechbar, Notch-Abstand

**Funktionen**

- [ ] Sprachaufnahme direkt in der App (Figur auflegen → aufnehmen)
- [ ] Akku-Betrieb (PiSugar 3): gebaut, am Gerät noch offen: Warnton hörbar (neben Musik läuft er am Klinkenausgang fehlerfrei durch, HifiBerry ungeprüft), Herunterfahren bei leerem Akku. Ausschalten per Taste samt Abschalten des Boards und Einschalten per Druck am Gerät belegt (2026-12-10)
- [ ] Abschalten nach Leerlauf wirkt nicht: `timer_service.py` meldet nur `idle_shutdown`, niemand reagiert darauf, die Box fährt nie herunter
- [ ] Offline-Schalter in der App
- [ ] WLAN in den Einstellungen wechseln
- [ ] Dateien von der Box herunterladen

**Updates**

- [ ] Update über GitHub-Releases statt `git pull`, mit Prüfsumme und Änderungsübersicht in der App
- [ ] Rollback, wenn die Box nach einem Update nicht startet
- [ ] Update per USB-Stick

## Danach

- [ ] Box-Name frei wählbar (mDNS-Name)
- [ ] Farbthema der App
- [ ] Radio- und Podcast-Katalog öffentlich-rechtlicher Sender
- [ ] Kategorien und Tags, Filter und Sortierung in der Bibliothek
- [ ] Bibliothek verwalten: Titel verschieben und löschen, Reihenfolge ändern, Metadaten bearbeiten, ganze Ordner hochladen
- [ ] Gleicher Inhalt auf mehreren Figuren
- [ ] Vollbackup inklusive Musik
- [ ] Englisch und weitere Sprachen
- [ ] Gesten frei belegbar, Klopfen als Alternative zum Kippen
- [ ] Kindersicherung für die physischen Tasten, Lautstärke-Schritte einstellbar
- [ ] Startup-Sound, Status-LED, Ein/Aus-Taster mit Haltezeit
- [ ] Eltern-Dashboard (was wurde wie lange gehört)
- [ ] Migration von Phoniebox

## Noch ungeklärt (Hardware oder Produktfrage)

- [ ] Aufnahme per Mikrofon an der Box
- [ ] Spotify als optionale Quelle
- [ ] Bluetooth-Lautsprecher und -Kopfhörer
- [ ] NFC-Handy als Schlüssel
- [ ] Nachtlicht, mehrere Boxen in einer App, Multiroom

## Technische Schulden

- [ ] Hardware-Watchdog mit systemd-Anbindung
- [ ] Eigene Eingabe-Schicht für Gesten, Tasten und Karten
- [ ] Ein zentrales Verzeichnis aller Konfigurationsschlüssel
- [ ] Öffentliche und vollständige Systeminfo als getrennte Antwort-Typen
- [ ] Gemeinsames Komponenten-Set für die Oberfläche
- [ ] README: Preise und Gesamtkosten neu ermitteln (die Angaben stammen noch aus der Zeit mit dem Pi Zero W)
- [ ] Hardware-Angaben in der Bastler-Anleitung von einem Bastler mit echtem Aufbau gegenprüfen lassen
