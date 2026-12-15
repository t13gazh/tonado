# Backlog

Was als Nächstes geplant ist, grob nach Reihenfolge. Erledigtes steht im [CHANGELOG](CHANGELOG.md), die große Linie in der [Roadmap](docs/fuer-entwickler/ROADMAP.md). Ideen und Wünsche gern als [Issue](https://github.com/t13gazh/tonado/issues).

**Leitlinie:** So einfach wie möglich. Kein überladenes UI. Jede Entscheidung misst sich an der Frage: „Würde ein nicht-technischer Elternteil das hinbekommen?"

## Als Nächstes

**Das Image auf echter Hardware absichern**

- [ ] Kompletter Durchlauf des flashbaren Images auf dem Pi 3B+ — Weg „ohne Internet", Kartenleser, Audio, Gyro, Update, Stromausfall
- [ ] Radio und Podcasts auf der Image-Installation: Ursache behoben (Schreibrechte am Podcast-Ordner), auf einer frisch bespielten Karte noch nicht nachgewiesen
- [ ] Setup-Seite öffnet sich auf Android nicht von selbst
- [ ] Eine Datenbank an einem Ort (Image-Box und Script-Installation weichen heute ab)
- [ ] Einrichtungs-Assistent: Notfall-Passwort kopierbar, Sicherung einspielen mit Rückfrage, Herunterfahren abbrechbar, Notch-Abstand

**Funktionen**

- [ ] Sprachaufnahme direkt in der App (Figur auflegen → aufnehmen)
- [ ] Akku-Betrieb (PiSugar 3): gebaut. Am Gerät belegt (2026-12-10): Ausschalten per Taste samt Abschalten des Boards, Einschalten per Druck, Weiterlauf beim Ziehen des Netzteils. Offen: der Warnton selbst wurde noch nie ausgelöst (der Tonweg über den HifiBerry ist geprüft, mit einem eigenen Testton), Herunterfahren bei leerem Akku, Laden bei lauter Musik, Gyro auf 0x69
- [ ] Offline-Schalter in der App
- [ ] WLAN in den Einstellungen wechseln
- [ ] Dateien von der Box herunterladen

**Updates**

- [ ] Update absichern: Die Box zieht per `git pull` vom Zweig `release` (siehe `docs/fuer-entwickler/release-prozess.md`); noch offen sind signierte Tags bzw. eine Prüfsumme
- [ ] Rollback, wenn die Box nach einem Update nicht startet
- [ ] Update per USB-Stick

## Danach

- [ ] Box-Name frei wählbar (mDNS-Name)
- [ ] Farbthema der App
- [ ] Radio- und Podcast-Katalog öffentlich-rechtlicher Sender
- [ ] Kategorien und Tags, Filter und Sortierung in der Bibliothek
- [ ] Bibliothek verwalten: Titel verschieben und löschen, Reihenfolge ändern, Metadaten bearbeiten, ganze Ordner hochladen. Dazu gehört, dass sich die Bibliothek auf einem zweiten Handy von selbst aktualisiert, wenn jemand einen Ordner umbenennt (das Backend meldet die Änderung schon, die App hört noch nicht zu)
- [ ] Gleicher Inhalt auf mehreren Figuren
- [ ] Vollbackup inklusive Musik
- [ ] Englisch und weitere Sprachen
- [ ] Gesten frei belegbar, Klopfen als Alternative zum Kippen
- [ ] Kindersicherung für die physischen Tasten, Lautstärke-Schritte einstellbar
- [ ] Startup-Sound (Status-LED und Ein/Aus-Taster mit Haltezeit sind gebaut)
- [ ] Eltern-Dashboard (was wurde wie lange gehört)
- [ ] Migration von Phoniebox

## Noch ungeklärt (Hardware oder Produktfrage)

- [ ] Aufnahme per Mikrofon an der Box
- [ ] Spotify als optionale Quelle
- [ ] Bluetooth-Lautsprecher und -Kopfhörer
- [ ] NFC-Handy als Schlüssel
- [ ] Nachtlicht, mehrere Boxen in einer App, Multiroom

## Technische Schulden

- [ ] Vor dem nächsten Release: `update-system.sh` soll sich nach dem Aktualisieren einmal selbst neu starten (mit Schleifenschutz). Sonst kommen neue Dienste wie `tonado-audio` erst beim übernächsten Update an; für diesen Wechsel hilft nur ein zweiter Lauf oder ein Hinweis in den Release-Notizen (Review 2026-12-12).
- [ ] Testton im Audio-Schritt über MPD statt über `aplay` abspielen. Heute greift `POST /api/setup/test-audio` direkt auf die Karte zu und scheitert mit „Device or resource busy", solange MPD sie hält (am Pi 3B+ gesehen, 2026-12-11). Der zweite Versuch klappt, weil MPD inzwischen pausiert hat — für Eltern sieht das nach einem defekten Ausgang aus.
- [ ] Hardware-Watchdog mit systemd-Anbindung
- [ ] Eigene Eingabe-Schicht für Gesten, Tasten und Karten
- [ ] Ein zentrales Verzeichnis aller Konfigurationsschlüssel
- [ ] Öffentliche und vollständige Systeminfo als getrennte Antwort-Typen
- [ ] Gemeinsames Komponenten-Set für die Oberfläche
- [ ] README: Preise und Gesamtkosten neu ermitteln (die Angaben stammen noch aus der Zeit mit dem Pi Zero W)
- [ ] Hardware-Angaben in der Bastler-Anleitung von einem Bastler mit echtem Aufbau gegenprüfen lassen
