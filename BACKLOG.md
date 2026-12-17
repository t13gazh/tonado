# Backlog

Was als Nächstes geplant ist, grob nach Reihenfolge. Erledigtes steht im [CHANGELOG](CHANGELOG.md), die große Linie in der [Roadmap](docs/fuer-entwickler/ROADMAP.md). Ideen und Wünsche gern als [Issue](https://github.com/t13gazh/tonado/issues).

**Leitlinie:** So einfach wie möglich. Kein überladenes UI. Jede Entscheidung misst sich an der Frage: „Würde ein nicht-technischer Elternteil das hinbekommen?"

## Als Nächstes

**Das Image auf echter Hardware absichern**

- [ ] Kompletter Durchlauf des flashbaren Images auf dem Pi 3B+ — Weg „ohne Internet", Kartenleser, Audio, Gyro, Update, Stromausfall
- [ ] Radio und Podcasts auf der Image-Installation: Ursache behoben (Schreibrechte am Podcast-Ordner), auf einer frisch bespielten Karte noch nicht nachgewiesen
- [ ] Android zeigt im Einrichtungs-WLAN keine Meldung „Im WLAN anmelden“ (am Gerät bestätigt, 2026-12-17). Die Seite ist nur über die von Hand eingegebene Adresse erreichbar. Zu prüfen: was die Box auf die Verbindungsprüfung von Android antwortet (HTTP, Port 80), ob die private Adresse des Einrichtungs-WLANs der Grund ist (Vermutung, unbelegt) und ob die DHCP-Option 114 hilft (ab Android 11, braucht HTTPS). Image-Thema
- [ ] Eine Datenbank an einem Ort (Image-Box und Script-Installation weichen heute ab)
- [ ] Einrichtungs-Assistent: Notfall-Passwort kopierbar, Sicherung einspielen mit Rückfrage, Herunterfahren abbrechbar, Notch-Abstand
- [ ] Einrichtungs-Assistent in eigener Vollbild-Ansicht statt innerhalb der Einstellungen (Befund 2026-12-15). Wer ihn über „Einrichtung neu starten" öffnet, soll ohne Einstellungs-Navigation durch die Schritte gehen und nicht nebenbei woanders hin klicken können. Gehört zusammen mit dem Update-Vollbild: eine gemeinsame Vollbild-Hülle für Abläufe, die nicht unterbrochen werden sollen

**Funktionen**

- [ ] Sprachaufnahme direkt in der App (Figur auflegen → aufnehmen)
- [ ] Akku-Betrieb (PiSugar 3): gebaut. Am Gerät belegt (2026-12-10): Ausschalten per Taste samt Abschalten des Boards, Einschalten per Druck, Weiterlauf beim Ziehen des Netzteils. Offen: der Warnton selbst wurde noch nie ausgelöst (der Tonweg über den HifiBerry ist geprüft, mit einem eigenen Testton), Herunterfahren bei leerem Akku, Laden bei lauter Musik, Gyro auf 0x69
- [ ] **Temperaturüberwachung mit Schutzabschaltung.** Heute gibt es nur die Anzeige „CPU-Temperatur" auf der Systemseite (liest `thermal_zone0` beim Öffnen der Seite); niemand überwacht den Wert, nichts reagiert darauf. Gewünscht: Der Dienst misst im Hintergrund (Takt grob 30 s, wie die Akku-Abfrage). Bei dauerhaft zu hoher Temperatur kommt zuerst eine Warnung (Ton/LED-Muster wie beim Akku, in der App sichtbar) und, wenn sie weiter steigt, ein sauberes Herunterfahren über denselben Weg wie bei leerem Akku (`shutdown()` sichert die Hörposition). Offene Punkte vor dem Bau: Schwellen für den Pi 3B+ gegen die Hersteller-Doku prüfen (die Firmware drosselt die CPU selbst, schaltet aber nicht ab); Messung im geschlossenen Gehäuse bei lauter Musik und Laden (Gehäuse ist eng, Akku und Verstärker erwärmen sich mit); ob das PiSugar eine eigene Akkutemperatur meldet (der Akku ist das größere Risiko als die CPU); Wiederanlauf-Schutz, damit die Box nach dem Abschalten nicht sofort neu startet und gleich wieder abschaltet; Einstellung für Eltern nur als Hinweis, die Schwelle selbst nicht änderbar
- [ ] Gyro-Funktion für Kippen vor/zurück frei umschaltbar (Lautstärke ↔ Play/Pause/Stop), unabhängig vom Verhalten beim Abnehmen. Heute hängt die Zuordnung an „Figur abnehmen: pausiert / spielt weiter"
- [ ] Box-Name änderbar machen, oder die Box sucht beim Start im LAN nach anderen Boxen und benennt sich selbst eindeutig um (z. B. `tonado-2`). Heute heißen alle Boxen `tonado`, bei zwei Boxen im selben Netz ist `tonado.local` mehrdeutig (Befund 2026-12-15, zwei Boxen am selben Router)
- [ ] Offline-Schalter in der App
- [ ] WLAN in den Einstellungen wechseln
- [ ] Dateien von der Box herunterladen

**Updates**

- [ ] Update absichern: Die Box zieht per `git pull` vom Zweig `release` (siehe `docs/fuer-entwickler/release-prozess.md`); noch offen sind signierte Tags bzw. eine Prüfsumme
- [ ] Rollback, wenn die Box nach einem Update nicht startet. **Vor dem 1.0-Image.** Ein Update, das beim Einspielen scheitert, geht schon heute zurück; nicht abgedeckt ist eine neue Version, die sauber eingespielt wird und dann nicht startet. Weg: letzte funktionierende Version merken und nach mehreren Fehlstarts dorthin zurückgehen (braucht eine Systemdatei)
- [ ] Update per USB-Stick
- [ ] **Update als eigene Vollbild-Ansicht mit echtem Fortschritt** (Befund beim Gerätetest 2026-12-15, 0.4.3 → 0.4.4). Heute läuft das Update als Zeile in den Systemeinstellungen. Gewünscht:
  - Eigene Vollbild-Ansicht, sobald das Update startet. Währenddessen lässt sich in den Einstellungen nichts anderes anklicken (kein Zurück in die Einstellungen, keine zweite Aktion).
  - Fortschritt, den man sieht: echt, wo er sich messen lässt (Schritte wie Holen, Einspielen, Systemdateien, Neustart), sonst gefühlt (gestufte Anzeige mit ehrlichen Zwischenzielen). Ein Spinner allein zeigt nur, dass etwas passiert, nicht wie weit. Kein Fortschrittsbalken, der lügt.
  - Am Ende ein klarer Hinweis, falls die Box neu startet: Die Verbindung bricht dabei ab und stellt sich von selbst wieder her, die Seite lädt dann neu. Heute steht nach dem Update in der Zeile „Verbindung fehlgeschlagen", weil der Neustart die Abfrage abschneidet; das wirkt wie ein Fehler.
  - Gerätetest 2026-12-16 (0.4.6 → 0.4.7, Pi 3B+, ohne Hardware): Das Update lief durch, die Box stand danach auf 0.4.7 und der Dienst lief. Trotzdem gab es keinen Hinweis auf den Neustart, und die Update-Zeile zeigte „Fehler: Verbindung verloren". Es war nur ein Neustart des Dienstes `tonado`, kein Neustart des Geräts (`last -x`: letzter Boot 30 Minuten vorher). Die Abbruch-Meldung erscheint also schon beim kurzen Dienst-Neustart, nicht erst beim Geräte-Neustart. Die Zeile „1 Update" ist dagegen richtig: gezählt werden die Stichpunkte der Notizen, 0.4.7 hat einen.
  - Der Neustart-Abbruch darf nie als Fehler erscheinen, solange ein Neustart erwartet wird. Die Seite wartet auf die Rückkehr der Box (Abfrage mit Zeitgrenze) und meldet erst danach „fertig" oder, nach der Zeitgrenze, was zu tun ist.
  - Vorarbeit: Regeln für Fortschrittsanzeigen nachlesbar machen (Abschnitt in `docs/fuer-entwickler/UI-GUIDELINES.md`, ggf. Skill unter `.claude/`), damit künftige Wartezustände (Update, Sicherung einspielen, Einrichtung neu starten, Herunterfahren) dasselbe Muster nutzen. Erst die Regeln schreiben, dann die Ansicht bauen.
  - Gleiches Muster prüfen für: Sicherung einspielen, Einrichtung neu starten, Herunterfahren/Neustart aus der App.

**Gestaltung und Gesamterlebnis**

- [x] **UX-/UI-Audit durchgeführt (2026-12-16).** Bericht: [`docs/fuer-entwickler/ux-audit-2026-12-16.md`](docs/fuer-entwickler/ux-audit-2026-12-16.md)
  — sechs Prüfer gegen die belegten Regeln und 30 Screenshots der laufenden App. Kernzahl: 146 von 171 Knöpfen
  bauen eine eigene Variante, in 99 verschiedenen Klassenketten. Die nächsten Schritte (Bausteine, Style-Guide,
  Umbau) stehen dort mit Reihenfolge und eingesparten Dubletten.

- [ ] **Die Box bekommt eine eigene kleine Sprache (PO 2026-12-16).** Heute antwortet sie nur bei schwachem Akku.
  Neu: Quittungston wenn eine Figur erkannt wurde, tieferer Ablehnungston bei unbekannter Figur, Ton beim
  Start („Box ist bereit“). Bewusst nicht dabei: WLAN weg, Update läuft, allgemeine Fehler — die bleiben
  im Handy. Ohne Image auslieferbar. Vorlage: `warning_tone()` in `core/services/battery_service.py:46`
  (Wellenform im Speicher, Lautstärke gekoppelt, 10 ms Ein-/Ausblenden gegen Knacken — das Knack-Problem am
  I2S-Verstärker ist gelöst und darf nicht zurückkommen). Achtung: der Ton „bereit“ markiert den Start des
  Tonado-Dienstes, nicht den Start der Box — die ersten 15 bis 40 Sekunden bleiben stumm. Sichtbare Rückmeldung
  während des Hochfahrens braucht das Kernel-Overlay `gpio-led` (eigener Eintrag unter „Danach“, Image-Thema).

- [ ] **Design-System und Umbau (aus dem Audit abgeleitet).** Ausgangspunkt: [`docs/fuer-entwickler/UI-GUIDELINES.md`](docs/fuer-entwickler/UI-GUIDELINES.md). Bausteine:
  - Erledigt durch den Bericht oben: Review des Gesamtsystems und die Lücken-Liste (fehlende Zustände, uneinheitliche Muster, Fachjargon).
  - Design-System: Farben, Abstände, Typografie, Zustände als feste Werte; wiederverwendbare Bausteine (Knöpfe, Zeilen, Hinweise, Wartezustand) statt Einzellösungen je Seite. Der falsch gestaltete Knopf am Ende von „Hardware neu einrichten" war ein Beispiel für so eine Einzellösung.
  - Style-Guide (wie es aussieht) und Design-Prinzipien (warum, und woran man Entscheidungen misst).
  - Gesamterlebnis optimieren: aus dem Audit abgeleitete Verbesserungen, nach Wirkung geordnet.
  - Reihenfolge: Audit zuerst, dann Regeln und Bausteine, dann Umbau. Der Update-Vollbild-Eintrag unter „Updates" nutzt dieselben Regeln für Fortschrittsanzeigen und sollte danach oder als erster Baustein darin entstehen.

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
- [ ] LED-Muster beim Hochfahren. Heute leuchtet die LED ab dem Einschalten dauerhaft (Firmware, `gpio=23=op,dh`), Tonado übernimmt den Pin erst nach etwa 15 bis 40 s; „startet noch" und „bereit" sehen gleich aus. Vorschlag: Herzschlag (kurz-kurz-Pause) beim Booten, Dauerlicht bei bereit; die anderen Muster (gleichmäßig langsam = Akku schwach, gleichmäßig schnell = Herunterfahren) bleiben unterscheidbar. Weg: Kernel-Overlay `gpio-led` mit Trigger, der Kernel blinkt ab etwa 4 s ohne Userspace und beim Halt über Tonados Ende hinaus (dann entfällt auch die 3-s-Wartezeit in `system_service.py`). Voraussetzungen: Tonado steuert die LED über `/sys/class/leds/` statt `gpiod` (Dateien gehören root, braucht udev-Regel), Parameter des Overlays gegen die Doku prüfen. Image-Thema, kein Hotfix. Ein zweites kurzes Drücken beim Hochfahren schadet nicht (am 2026-12-15 geprüft, ein Durchgang); langes Drücken beim Hochfahren ungeprüft.
- [ ] Eltern-Dashboard (was wurde wie lange gehört)
- [ ] Migration von Phoniebox

## Noch ungeklärt (Hardware oder Produktfrage)

- [ ] Aufnahme per Mikrofon an der Box
- [ ] Spotify als optionale Quelle
- [ ] Bluetooth-Lautsprecher und -Kopfhörer
- [ ] NFC-Handy als Schlüssel
- [ ] Nachtlicht, mehrere Boxen in einer App, Multiroom

## Technische Schulden

- [ ] Webserver (nginx) soll für fehlende Dateien unter `/_app/` einen Fehler 404 liefern statt der Startseite mit 200 (`location /_app/ { try_files $uri =404; }`). Heute zeigt ein Gerät, das mitten in einem Update eine Datei anfragt, die Startseite als Skript; der Service Worker speichert das seit 0.4.9 nicht mehr, die eigentliche Ursache bleibt. Die Zeile gehört an drei Stellen: `system/install.sh`, die pi-gen-Stufe `03-tonado-config` und der Update-Weg für Systemdateien. Image-Thema, kein Hotfix.
- [ ] Vor dem nächsten Release: `update-system.sh` soll sich nach dem Aktualisieren einmal selbst neu starten (mit Schleifenschutz). Sonst kommen neue Dienste wie `tonado-audio` erst beim übernächsten Update an; für diesen Wechsel hilft nur ein zweiter Lauf oder ein Hinweis in den Release-Notizen (Review 2026-12-12).
- [ ] Testton im Audio-Schritt über MPD statt über `aplay` abspielen. Heute greift `POST /api/setup/test-audio` direkt auf die Karte zu und scheitert mit „Device or resource busy", solange MPD sie hält (am Pi 3B+ gesehen, 2026-12-11). Der zweite Versuch klappt, weil MPD inzwischen pausiert hat — für Eltern sieht das nach einem defekten Ausgang aus.
- [ ] Hardware-Watchdog mit systemd-Anbindung
- [ ] Eigene Eingabe-Schicht für Gesten, Tasten und Karten
- [ ] Ein zentrales Verzeichnis aller Konfigurationsschlüssel
- [ ] Öffentliche und vollständige Systeminfo als getrennte Antwort-Typen
- [ ] Gemeinsames Komponenten-Set für die Oberfläche
- [ ] README: Preise und Gesamtkosten neu ermitteln (die Angaben stammen noch aus der Zeit mit dem Pi Zero W)
- [ ] Hardware-Angaben in der Bastler-Anleitung von einem Bastler mit echtem Aufbau gegenprüfen lassen
