# Was Tonado kann

Diese Seite ist für dich, wenn du wissen willst, was deine Box heute tatsächlich leistet und was als Nächstes dazukommt. Kein Fachjargon, keine Code-Referenzen.

## Was Tonado heute kann (Stand: Version 0.4, Beta)

### Musik abspielen

- **Figur auflegen → Musik spielt.** Eine Figur oder Karte mit einem winzigen Funk-Chip auflegen, der Rest passiert von allein.
- **Mehrere Quellen in einer Bibliothek:** eigene Musik-Dateien (gängige Formate), Internetradio, Podcasts (du fügst sie über die Adresse des Podcasts hinzu) und eigene Playlisten.
- **Suche** über Ordner, Radio-Sender, Podcasts und Playlisten — Umlaute und Akzente egal: „Uber" findet auch „Über".
- **Cover-Bilder** werden automatisch aus deinen Musik-Dateien gezogen oder aus einem Bild namens cover.jpg im Ordner. Wenn nichts da ist, zeigt Tonado eine farbige Kachel mit dem Anfangsbuchstaben.
- **Verschiedene Quellen pro Figur:** eine Figur kann einem Ordner, einem Radiosender, einem Podcast oder einer Playlist zugeordnet werden.

### Einschlafen und Lautstärke

- **Einschlaftimer:** Musik nach einer eingestellten Zeit sanft ausblenden lassen statt abrupt stoppen.
- **Countdown im Player:** Du siehst, wie viel Zeit der Timer noch läuft. Die letzte Minute färbt sich warm.
- **Lautstärke-Obergrenze:** Maximale Lautstärke begrenzen, damit das Kinderohr geschützt bleibt, egal wie oft der „lauter"-Knopf gedrückt wird.
- **Start-Lautstärke:** Die Box startet immer mit einer definierten Lautstärke — egal wie laut sie zuletzt war.

### Kontrolle aus der Ferne

- **Smartphone als Fernbedienung:** Musik abspielen, pausieren, skippen, Lautstärke regeln, alles vom Handy aus.
- **PIN-Schutz für Eltern-Bereiche:** Bibliothek, Figur-Zuordnung und Einstellungen sind vor neugierigen Kinderfingern geschützt.
- **Experten-PIN** für System-Seiten (Hardware neu erkennen lassen, Box neu starten, Updates installieren, Backup einspielen) als zweite Schutzstufe.

### Figuren verwalten

- **Figuren einrichten:** In **Figuren** auf **Neue Figur** tippen → Figur oder Karte auflegen → Inhalt und Namen wählen → fertig. Die Zuordnung ist sofort nutzbar.
- **Figuren-Übersicht:** Alle Figuren als Kacheln nebeneinander, Zuordnungen auf einen Blick.
- **Figur ändern:** Inhalt einer Figur später beliebig austauschen, ohne die Karte neu zu beschreiben.
- **Verhalten beim Abnehmen einstellbar:** Spielt weiter (für Figuren, die im Halter stecken) oder pausiert (für Karten, die beim Kippen runterfallen).

### Gesten-Steuerung (optional, mit Bewegungssensor)

- **Kippen links/rechts** = vorheriger/nächster Titel.
- **Schütteln** = Shuffle.
- **Kippen vor/zurück** passt sich dem „Abnehmen"-Verhalten an: Spielt die Musik beim Abnehmen weiter: Play/Pause + Stop. Pausiert sie beim Abnehmen: Lautstärke +/-.
- **Drei Empfindlichkeitsstufen** (sanft / normal / wild) für unterschiedlich bewegungsfreudige Kinder.

### Hardware-freundlich

- **Automatische Hardware-Erkennung** findet selbst, was angeschlossen ist — Figuren-Lesegerät, Audio-Ausgang, Bewegungssensor, physische Tasten.
- **Physische Tasten** für Lautstärke / Play-Pause / Skip — einfach an die Box schrauben, Tonado lernt sie im Setup.
- **Ein- und Ausschalter** (mit einem kleinen Zusatz-Modul, siehe Hardware-Anleitung): sauberes Hoch- und Herunterfahren per Taster, kein Stecker-Ziehen mehr.
- **Akku** (ab der nächsten Version, mit dem Zusatz-Modul PiSugar 3): Die Box spielt ohne Kabel, die App zeigt den Ladestand, und bei leerem Akku fährt sie von selbst sauber herunter.
- **Gute Klangqualität:** kleiner Verstärker-Aufsatz (Details in der Hardware-Anleitung), Lautsprecher direkt anschließbar.

### Updates und Sicherheit

- **Updates aus der App:** „Nach Updates suchen" in den System-Einstellungen, ein Klick, Box aktualisiert sich selbst. Vorher siehst du in normaler Sprache, was neu ist. Schlägt die Installation fehl, stellt die Box die vorherige Version wieder her.
- **Backup exportieren:** Alle Figur-Zuordnungen, Radio-Listen, Einstellungen als einzelne Datei herunterladen. Sicher aufbewahren.
- **Backup wiederherstellen:** Bei einem Neuaufbau oder Umzug auf einen anderen Pi dieselbe Datei zurückspielen.
- **WLAN-Notfall:** Wenn das Heim-WLAN länger ausfällt, spannt die Box automatisch ein eigenes Setup-Netz auf, damit du sie wieder einrichten kannst, ohne den Pi auseinanderzubauen.

### Für unterwegs und offline

- **Komplett lokal:** Kein Abo, keine Cloud, kein Tracking. Die Musik bleibt bei dir.
- **App zum Homescreen:** Die Web-App lässt sich wie eine richtige App aufs Handy legen: ein Symbol auf dem Startbildschirm, ein Tipp, fertig.
- **Offline nutzbar:** Lokale Musik-Dateien spielen auch ohne Internet. Nur Radio und Podcasts brauchen das WLAN.
- **Einrichtung ohne Internet:** Im Einrichtungs-Assistenten „Ohne Internet nutzen" wählen — die Box spannt dann dauerhaft ihr eigenes, gesichertes WLAN auf.

## Was bald dazu kommt

Diese Funktionen sind als Nächstes geplant. Eine feste Reihenfolge oder ein Datum versprechen wir nicht.

- **Sprachaufnahme direkt in der App:** Figur auflegen → aufnehmen — fertig. Besonders schön für eigene Gute-Nacht-Geschichten oder Grüße von Großeltern.
- **Offline-Schalter in der App:** Streaming-Features werden klar als „aus" markiert, lokale Musik läuft weiter. (Die Einrichtung „Ohne Internet" gibt es schon.)
- **WLAN in der App wechseln:** Neues WLAN hinzufügen, zwischen gespeicherten Netzen umschalten, ohne Computer oder Kabel.
- **Dateien von der Box herunterladen:** Wenn du Musik auf die Box geladen hast und sie auf dem Handy nicht mehr hast, ziehst du sie dir wieder runter.
- **Update-Rollback beim Start:** Wenn die Box nach einem Update nicht mehr hochfährt, kehrt sie automatisch zur vorherigen Version zurück.
- **Offline-Update per USB-Stick:** Update-Paket auf einen USB-Stick ziehen, in die Box stecken — fertig. Praktisch, wenn die Box woanders steht als dein Computer.

Alles Weitere, was wir uns vorstellen können (etwa ein frei wählbarer Box-Name, ein Farbthema für die App oder ein Katalog öffentlich-rechtlicher Kindersender), sammeln wir im [Backlog](../../BACKLOG.md). Wünsche und Ideen gern als [Issue](https://github.com/t13gazh/tonado/issues).
