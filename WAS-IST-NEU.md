# Was ist neu

Kurze, eltern-freundliche Übersicht pro Version. Dieser Text wird im
Update-Dialog der Web-App angezeigt. Keine technischen Details, keine
Markdown-Formatierungen wie **fett** oder *kursiv* — nur Klartext,
Überschriften mit `###` und Listen mit `- `.

Die ausführliche Änderungs-Historie für Entwickler steht in
[CHANGELOG.md](CHANGELOG.md).

## [Unreleased]

## [0.7.0-beta] — 2026-12-29

### Neu

- Die Box antwortet mit Tönen: eine erkannte Figur wird quittiert, eine unbekannte mit einem tiefen Ton abgelehnt, und nach dem Start sagt ein Ton, dass sie bereit ist.

### Was du sonst merkst

- Ein ganzes Album lässt sich in einem Rutsch hochladen.
- Die Höchstlautstärke gilt von der ersten Sekunde an, und der Regler bleibt an dieser Grenze stehen.
- Die PIN gibst du jetzt überall in vier Kästchen ein. Eine längere PIN von früher lässt sich damit nicht mehr eingeben.
- "Box ausschalten" fragt vorher nach.
- Im Hardware-Assistenten kannst du die Einrichtung abbrechen, und der Kopfhörer-Ausgang steht immer zur Wahl.
- Beim Einspielen einer Sicherung zeigt die Box, dass sie arbeitet, und ob es geklappt hat.
- Fehlermeldungen bleiben stehen, bis du sie gelesen hast, und stehen beim passenden Feld.

## [0.6.0-beta] — 2026-12-18

### Was du sonst merkst

- Startet die Box nach einem Update nicht mehr, kehrt sie nach ein paar Minuten von selbst zur vorherigen Version zurück. Das gilt ab dem nächsten Update nach diesem.
- Die PIN hat jetzt überall vier Ziffern. Eine längere PIN, die du früher gesetzt hast, funktioniert beim Anmelden weiter.
- Bevor etwas gelöscht oder eine Sicherung eingespielt wird, fragt die App in einem eigenen Fenster nach und sagt, worum es geht.
- Die Lautstärke-Regler, Eingabefelder und Knöpfe in der Einrichtung sind leichter zu treffen.
- Leere Listen erklären, was du als Nächstes tun kannst.
- Fragt das Handy während eines Updates eine alte Datei an, bleibt die Seite nicht mehr leer.

## [0.5.0-beta] — 2026-12-17

### Was du sonst merkst

- In der Bibliothek haben die Reiter jetzt Symbole, und die Sortierung ist ein kleiner Knopf rechts.
- Podcast-Folgen zeigen beim Abspielen ihr Bild, wenn eines hinterlegt ist.
- Beim Neustarten erscheint ein eigener Bildschirm, und die App lädt von selbst neu, sobald die Box wieder da ist.
- Antwortet die Box gerade nicht, sagt die App das, statt leere Listen zu zeigen.
- Lässt sich eine Einstellung nicht speichern, springt sie auf den alten Wert zurück und du siehst, warum.
- Viele Knöpfe sind größer und leichter zu treffen. Fehlermeldungen sind auf Deutsch und sagen, was nicht geklappt hat.

## [0.4.9-beta] — 2026-12-16

### Was du sonst merkst

- Ein Update hat jetzt einen eigenen Bildschirm: Er zeigt, dass es vorangeht, und sagt, dass die Verbindung zwischendurch kurz abbricht. Währenddessen lässt sich nichts anderes antippen, und ein zweites Handy kann kein zweites Update starten. Danach lädt die App von selbst neu.
- Die App bleibt nach einem Update nicht mehr leer, wenn du sie genau währenddessen geöffnet hattest.

## [0.4.8-beta] — 2026-12-16

### Was du sonst merkst

- Nach einem Update zeigt die App keinen Fehler mehr, wenn die Box kurz neu startet. Sie sagt, dass die Verbindung kurz abbricht, und zeigt danach, dass das Update geklappt hat.

## [0.4.7-beta] — 2026-12-16

### Was du sonst merkst

- Die Ansage der Adresse nach dem Einrichten ist leiser und hört auf, sobald du die Box mit dem Handy geöffnet hast.

## [0.4.6-beta] — 2026-12-15

### Was du sonst merkst

- Neu unter Einstellungen, System: „Hardware neu einrichten". Wenn du einen Verstärker, Tasten oder das Lesegerät tauschst, gehst du nur noch durch Hardware, Ton, Tasten und Figuren. WLAN und PIN bleiben, wie sie sind.
- Kippen nach vorne und hinten steuert jetzt Play/Pause und Stopp, wenn die Musik beim Abnehmen der Figur weiterspielt. Pausiert das Abnehmen die Musik, ändert Kippen die Lautstärke.
- Beim Einrichten der Bewegungssteuerung zählt als „vorne" die Seite, die zu dir zeigt. Das steht jetzt im Hinweis. Wenn bei dir vorne und hinten vertauscht waren, richte die Bewegungssteuerung einmal neu ein.
- Die Status-LED blinkt kurz, bevor die Box herunterfährt oder neu startet.
- Die Box erkennt das Kippen jetzt auch mehrmals hintereinander. Vorher blieb sie nach der ersten Geste gesperrt, wenn sie in einer etwas anderen Lage zur Ruhe kam.
- Die Update-Anzeige sagt jetzt, auf welche Version du aktualisierst, und fasst alle Neuerungen seit deiner Version zusammen, statt eine Zahl „Updates" zu nennen, die nichts bedeutet.

## [0.4.5-beta] — 2026-12-15

### Was du sonst merkst

- Nach der Kalibrierung erkennt die Box das Kippen wieder. Vorher blieb die Erkennung nach dem Speichern hängen, nur Schütteln ging noch.

## [0.4.4-beta] — 2026-12-15

### Was du sonst merkst

- Die Box startet jetzt still. Vorher spielte sie nach dem Einschalten das zuletzt gehörte Radio von allein weiter, kurz mit der alten Lautstärke. Das wirkt nach dem nächsten Neustart.
- Die Gesten-Kalibrierung klappt jetzt auch, wenn der Sensor schräg im Gehäuse sitzt. Sie meldet außerdem gleich im richtigen Schritt, wenn etwas nicht passt, und nicht erst am Ende.

## [0.4.3-beta] — 2026-12-15

### Was du sonst merkst

- Die Systemseite öffnet sich nach der Anmeldung jetzt sofort. Kurz nach dem Anmelden hat sie dich zuvor zu den Einstellungen zurückgeschickt.

## [0.4.2-beta] — 2026-12-15

### Wichtig: bitte das Passwort des Notfall-WLANs erneuern

Wir haben eine Lücke gefunden und geschlossen. Sie betrifft dich, wenn du bei der Einrichtung keine Experten-PIN vergeben hast — das war erlaubt und wohl der Normalfall. In diesem Fall konnte jedes Gerät in deinem WLAN deine Box ohne Anmeldung zurücksetzen und danach das Passwort des Notfall-WLANs im Klartext auslesen.

Hat deine Box ohne Experten-PIN in einem WLAN gehängt, behandle dieses Passwort als verraten und vergib ein neues. So geht das:

- Einstellungen öffnen, beim Abschnitt Experten-PIN eine Experten-PIN setzen und sich damit anmelden.
- Weiter zu System, dort auf Einrichtung neu starten tippen.
- Im Schritt Notfall-WLAN auf Neues Passwort vorschlagen tippen und mit Übernehmen speichern. Den neuen Namen und das neue Passwort gleich aufschreiben.

Nach diesem Update gilt: Solange die Einrichtung läuft, bleibt der Weg zum Zurücksetzen als Rettungsanker offen. Ist die Einrichtung abgeschlossen, braucht er eine PIN.

### Akku, wenn du magst

- Mit dem Akku-Board PiSugar 3 läuft die Box auch ohne Kabel. Die App zeigt oben rechts den Ladestand.
- Ist der Akku fast leer, fährt die Box von selbst sauber herunter. Einen Warnton davor kannst du in den Einstellungen einschalten.
- Die Taste am Akku schaltet ein. Zwei Sekunden halten schaltet aus.

### Was du sonst merkst

- Die Box kommt nach einem Update nicht mehr in eine Startschleife, wenn zwei deiner Playlisten sich nur in Groß- und Kleinschreibung unterscheiden (etwa „Mix" und „mix"). Beide bleiben erhalten.
- Tonado steht jetzt unter einer Lizenz, die verhindert, dass jemand daraus eine geschlossene Box mit Abo-Zwang macht. Für dich ändert sich nichts — deine Musik und deine Daten gehören weiter dir.
- Die Anleitungen für Eltern wurden mit der App abgeglichen: Die beschriebenen Wege gibt es jetzt wirklich genau so.
- Updates kommen jetzt nur noch als getestete, freigegebene Versionen zu deiner Box, und die Versionsnummer wird mit jedem Update höher.
- Auf einer frisch eingerichteten Box klappt das Update jetzt auch. Wenn etwas schiefgeht, steht in der App ein verständlicher Satz.
- Meldet sich die App nach 5 Minuten Pause ab, sagt sie das mit einem Hinweis, und die Systemseite bleibt ohne Anmeldung verschlossen.

Deine Figuren, Einstellungen und Musik bleiben beim Update erhalten.

## [0.4.1-beta] — 2026-06-11

### Einrichtung ohne Stolpersteine

Die Einrichtung einer frisch aufgespielten Box ist überarbeitet. Das WLAN „Tonado-Setup" taucht jetzt zuverlässig auf, und die Liste deiner WLAN-Netze ist wieder gefüllt. Dein Netz nicht dabei? Dann gibst du den Namen einfach von Hand ein.

### Ton direkt beim Einrichten

Wenn du einen Verstärker-Aufsatz (z. B. HifiBerry) nutzt, wird der Audio-Ausgang beim Einrichten wirklich eingeschaltet. Der Testton ist hörbar; dafür startet die Box am Ende der Einrichtung einmal von selbst neu.

### Was du sonst merkst

- Die Einrichtung schließt sich sauber ab: Ohne Eltern-PIN geht es nicht weiter, danach ist die Box wirklich fertig.
- Ohne Internet nutzen: Die Box spannt ihr gesichertes Netz nach jedem Neustart selbst wieder auf.

Hinweis: Der Aufspiel-Weg wird weiter auf echter Hardware getestet.

Deine Figuren, Einstellungen und Musik bleiben beim Update erhalten.

## [0.4.0-beta] — 2026-06-11

### Tonado zum Aufspielen — ohne Technik-Kenntnisse

Ab jetzt gibt es eine fertige Tonado-Datei, die du mit dem „Raspberry Pi Imager" direkt auf eine SD-Karte spielst. Kein SSH, kein Terminal, keine Befehle. SD-Karte rein, Strom an, mit dem WLAN „Tonado-Setup" verbinden — und die Box führt dich durch den Rest. Die Anleitung dazu findest du unter „Tonado auf eine SD-Karte spielen".

### Mit oder ohne Internet — du entscheidest

Gleich am Anfang der Einrichtung fragt die Box, wie du sie nutzen willst:

- Mit Heim-WLAN verbinden — dann laufen auch Radio, Podcasts und Updates.
- Ohne Internet nutzen — die Box spannt dauerhaft ihr eigenes, gesichertes WLAN auf und ist immer darüber erreichbar. Deine hochgeladene Musik und deine Figuren funktionieren vollständig auch ohne Internet.

### Was du sonst merkst

- Notfall-WLAN: Die Box schlägt dir im Setup ein eigenes Ersatz-Netz mit Namen und Passwort vor. Schreib dir beides auf — falls dein Heim-WLAN mal ausfällt, erreichst du die Box darüber wieder.
- Nach dem Einrichten verbindest du dein Handy einmal selbst wieder mit dem Heim-WLAN — die App findet die Box per QR-Code sofort wieder.

Hinweis: Der neue Aufspiel-Weg ist frisch und wird gerade auf echter Hardware getestet. Wer mag, kann weiterhin den bewährten Weg über die Bastler-Anleitung nutzen.

Deine Figuren, Einstellungen und Musik bleiben beim Update erhalten.

## [0.3.1-beta] — 2026-04-23

### Auto-Update wird zuverlässig

Das Einrichten neuer Versionen dauert auf dem kleinen Pi Zero W manchmal länger als eine halbe Minute. Genau dieser längere Teil hat den Update-Knopf in 0.3.0-beta still hängen lassen. Ab dieser Version läuft es sauber durch.

### Wichtig für dieses eine Update

Der Fix lebt an genau der Stelle, die in 0.3.0-beta den Fehler hatte. Der Update-Knopf in der App zieht also immer noch die alte Logik, bis du einmal manuell auf 0.3.1 gehst. Einmaliger Umweg per SSH auf die Box:

curl -sSL https://raw.githubusercontent.com/t13gazh/tonado/main/system/install.sh | sudo bash

Ab dann läuft „Nach Updates suchen" zuverlässig aus der App — für alle weiteren Updates reicht der App-Weg.

### Was du sonst merkst

- Live-Statuszeile im Update-Dialog: Wird installiert, Neustart, Prüfung, Auf neue Version aktualisiert.
- „Seite neu laden"-Button für die seltenen Fälle, in denen die Box länger braucht als erwartet.
- Update-Check ist begrenzt auf 6 Versuche pro Minute — schont die SD-Karte, falls die App mal in einer Schleife nachfragt.
- „Box ist bereits aktuell" bekommt eine eigene kurze Bestätigung statt stummer Rückkehr.

### Sicherheit

Die Box läuft jetzt mit minimalen Root-Rechten: genau drei Kommandos (Neustart, Herunterfahren, Reboot) dürfen ohne Passwort laufen, alles andere braucht den Standard-Login. Die interne Schnittstelle ist nur noch lokal auf der Box erreichbar — Zugang läuft ausschließlich über den Web-Server.

Deine Figuren, Einstellungen und Musik bleiben beim Update erhalten.

## [0.3.0-beta] — 2026-04-22

### Erste Beta

Die Box ist jetzt offiziell aus dem Experimentier-Stadium raus. Auf
Pi 3B+ und Pi Zero W gründlich getestet, Hauptfunktionen stabil.

### Was du merkst

- Sleep-Timer zeigt die Restzeit direkt im Player — mit Knopf zum
  Verlängern um 5 oder 10 Minuten.
- Cover-Bilder in Player und Bibliothek. Entweder aus den Musik-Dateien
  selbst, oder du legst eine cover.jpg in den Ordner.
- Suche in der Bibliothek: ein Feld für alle Bereiche (Ordner, Radio,
  Podcasts, Playlisten).
- Browser-Audio bleibt beim Figuren-Wechsel stabil — kein Abbrechen mehr
  bei jedem Stream.
- PIN-Eingabe im Setup mit vier einzelnen Ziffern-Boxen, springt
  automatisch zur nächsten Zeile.
- Hilfe-Taste in jedem Setup-Schritt mit Tipps fürs Troubleshooting.
- WLAN-Rettung: fällt dein Heim-WLAN länger aus, öffnet die Box
  automatisch ihren Einrichtungs-Modus mit QR-Code zum Verbinden.

### Polish

- Einheitliches Aussehen bei Fehlermeldungen, Auswahl-Leisten und
  Schaltern in allen Einstellungen.
- Figuren-Löschen nur noch im aufgeklappten Detail-Fenster — nicht mehr
  versehentlich auf der Kachel.
- Hochgeladene Ordner-Cover gewinnen über das eingebettete Bild in der
  MP3.

Deine Figuren, Einstellungen und Musik bleiben beim Update erhalten.
