# Datenschutz

Kurz gesagt: Tonado hat kein Konto, kein Abo, keine Werbung und kein Tracking. Deine Musik, deine Einstellungen und alles, was du über deine Familie eingibst, bleiben auf der Box. Nach draußen geht nur, was die Box für Radio, Podcasts und Updates braucht. Diese Seite sagt dir genau, was das ist.

## Was auf der Box gespeichert ist

Alles liegt auf der SD-Karte in der Box. Es gibt keine Kopie bei uns, denn wir betreiben keinen Server, mit dem sich deine Box verbindet.

- **Deine Musik** in den Ordnern, die du angelegt hast.
- **Figuren und Karten:** welche Figur was abspielt, der Name, den du vergeben hast, ein Titelbild und die Stelle, an der ein Hörspiel zuletzt stand (damit es dort weitergeht).
- **Radio-Sender, Podcasts und Playlisten**, die du angelegt oder zur Auswahl bekommen hast.
- **Einstellungen:** zum Beispiel Maximale Lautstärke, Einschlaftimer, Verhalten beim Wegnehmen der Figur.
- **Deine PINs.** Sie sind nicht im Klartext gespeichert, sondern nur als Prüfwert.
- **WLAN-Zugangsdaten:** das Passwort deines Heim-WLANs (damit sich die Box verbinden kann) und die Zugangsdaten des Notfall-WLANs.
- **Technische Meldungen** der Box, zum Beispiel Fehler. Sie dienen der Fehlersuche, sind auf 30 MB begrenzt und werden nach spätestens sieben Tagen gelöscht.

**Was die Box nicht speichert:** eine Liste, was dein Kind wann gehört hat. Es gibt keinen Hörverlauf und keine Nutzungsstatistik. Gemerkt wird nur die letzte Stelle je Figur.

## Was ins Internet geht

Die Box funktioniert mit eigener Musik ohne Internet. Verbindungen nach draußen gibt es in diesen Fällen:

- **Internetradio:** Wenn du einen Sender startest, verbindet sich die Box direkt mit dem Sender. Der Sender sieht dabei die Adresse deines Internetanschlusses, so wie bei jedem Radio im Netz. Mitgeliefert sind öffentlich-rechtliche Sender (zum Beispiel WDR, NDR, Deutschlandfunk, SWR). Wenn du eigene Adressen einträgst, geht die Verbindung dorthin.
- **Podcasts:** Beim Start ruft die Box im Hintergrund die Listen der Folgen von allen Podcasts ab, die bei ihr eingetragen sind. Mitgeliefert sind einige Kinder-Podcasts, unter anderem vom Bayerischen Rundfunk und vom WDR. Deren Anbieter sehen dabei die Adresse deines Anschlusses. Ohne Internetverbindung klappt das einfach nicht, die Box startet trotzdem normal.
- **Updates:** Die Box sucht nicht von selbst nach Updates. Erst wenn du in den Einstellungen **Nach Updates suchen** antippst, verbindet sie sich mit GitHub, dem Quellcode-Archiv des Projekts. GitHub sieht dabei die Adresse deines Anschlusses.
- **Uhrzeit:** Wie bei Raspberry-Pi-Systemen üblich, gleicht das Betriebssystem die Uhr normalerweise über das Internet ab. Das übernimmt das Betriebssystem, nicht Tonado.

**Die App selbst** lädt keine Schriften, Skripte oder Werbung von fremden Servern. Sie wird komplett von deiner Box ausgeliefert.

**Ohne Internet:** Wählst du bei der Einrichtung **Ohne Internet nutzen**, hat die Box keine Verbindung ins Internet, diese Zugriffe finden dann nicht statt. Sie spannt nur ihr eigenes WLAN auf.

## Wer im Heim-WLAN was darf

- **Einstellungen und Bibliothek** sind mit deiner **Eltern-PIN** geschützt. Für System-Seiten kannst du zusätzlich eine **Experten-PIN** vergeben.
- **Abspielen, Pausieren und Lautstärke** kann jeder, der in deinem Heim-WLAN ist, ohne PIN. Eine zu hohe Lautstärke wird auf deine **Maximale Lautstärke** zurückgeregelt.
- **Während der Einrichtung** ist das WLAN „Tonado-Setup" offen. Richte die Box deshalb in einem Rutsch ein. Danach schützt das Notfall-WLAN mit seinem Passwort den Notfallzugang.
- **Die Verbindung zwischen Handy und Box** ist im Heim-WLAN nicht zusätzlich verschlüsselt (sie läuft über `http`, nicht `https`). Dein WLAN selbst ist verschlüsselt, aber wer in deinem Heim-WLAN angemeldet ist, könnte theoretisch mitlesen, auch die PIN-Eingabe. Gib das Heim-WLAN deshalb nur an Menschen weiter, denen du das zutraust, und nutze für Gäste ein Gast-WLAN, wenn dein Router eins hat.

## Sicherung

Die Sicherungsdatei enthält deine Figuren-Zuordnungen, Radio-Sender, Podcasts, Playlisten und Einstellungen. Sie enthält **keine** PINs und **keine** WLAN-Passwörter. Namen von Figuren und Ordnern stehen aber im Klartext darin, also bewahre sie wie private Familiendaten auf. Mehr dazu unter [Sicherung](BACKUP.md).

## Wenn du die Box weitergibst oder entsorgst

Beschreibe die SD-Karte neu (siehe [Tonado auf eine SD-Karte spielen](flashen.md)). Damit sind alle Daten auf ihr überschrieben, auch deine PINs und WLAN-Zugangsdaten. Wer die Box weiterschenkt, sollte das vorher tun.

## Was Tonado nicht tut

- Kein Konto, keine Anmeldung bei uns.
- Kein Tracking, keine Auswertung, keine Werbung.
- Keine Weitergabe von Daten an Dritte durch Tonado.
- Keine versteckten Verbindungen: Der Quellcode ist öffentlich und prüfbar unter [github.com/t13gazh/tonado](https://github.com/t13gazh/tonado).

Fragen oder etwas, das hier nicht stimmt? Schreib uns ein [Issue](https://github.com/t13gazh/tonado/issues).
