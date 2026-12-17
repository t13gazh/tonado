# Changelog

Alle nennenswerten Änderungen an Tonado werden hier dokumentiert.

Format basiert auf [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).
Versionierung folgt [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

### Verbessert

- **Kommt die Box zurück, bleibt sie auch zurück.** Tippt man „Erneut versuchen“, während eine ältere Abfrage noch offen hängt, kam zuerst die gute Antwort und danach die alte, gescheiterte — und die App behauptete wieder, die Box sei weg. Die späte Antwort wird jetzt verworfen. Im Browser nachgestellt (`tools/journeys/health-race.mjs`).
- **Die Einstellungen haben nur noch eine Form für „an und aus".** Auf einem Bildschirm standen bisher drei: eine Pille mit „An"/„Aus", ein Schiebeschalter und ein Knopfpaar. Jetzt ist es überall derselbe Schiebeschalter, und er sagt auch, *was* er schaltet — der Pillenschalter hieß nur „An", und der Schiebeschalter hatte für die Vorlesefunktion gar keinen Namen. Die Wahlreihen („Figur wegnehmen", Empfindlichkeit, Rettungs-Intervall) nutzen dieselbe Leiste wie die Bibliothek.
- **Alle Bedienelemente der Einstellungen sind jetzt mindestens 44 Pixel hoch.** Gemessen vorher: 28 bis 40 Pixel bei Schaltern, Wahlreihen und den Knöpfen für PIN und Passwort.

- **Die Sortierleiste der Bibliothek bricht nicht mehr um.** „Neu zuerst" stand zweizeilig und die Leiste saß dadurch schief neben „+ Neuer Ordner". Jetzt passt jede Beschriftung in eine Zeile (nachgemessen: nichts wird abgeschnitten).
- **„Abbrechen" ist in Dialogen wieder zu sehen.** Der Knopf hatte dieselbe Farbe wie die Fläche, auf der er sitzt, und sah dadurch aus wie Text neben einem kräftigen „Speichern". Er hat jetzt einen Rand.
- **Hinweise zeigen zusätzlich ein Symbol.** Erfolg und Fehler unterschieden sich nur durch die Farbe — bei Rot-Grün-Schwäche war „Gespeichert" dasselbe wie „Fehlgeschlagen".

- **Die Abschnitte der Einstellungen kommen aus einem Baustein.** Dieselben drei Gestaltungsangaben standen in der App 24-mal, dazu zehn leicht abweichende Fassungen. Für die Bedienung ändert sich nichts; im Vergleich vorher/nachher ist kein Bedienelement verschwunden oder gewandert.

- **Eingabefelder behalten ihre Beschriftung.** Bei PIN-Feldern und bei den Einschlafminuten stand die Erklärung nur als blasser Text *im* Feld — beim ersten Tippen war sie weg, und wer sich die Oberfläche vorlesen lässt, hörte ein Feld ohne Namen. Jetzt steht die Beschriftung dauerhaft daneben und ist mit dem Feld verknüpft. Fehlermeldungen beim Anmelden gehören jetzt sichtbar zum Feld, statt lose darunter zu stehen.

- **Die vier Sortierleisten der Bibliothek kommen aus einem Baustein.** Dasselbe Markup stand bisher viermal da (Ordner, Radio, Podcasts, Playlisten), die Tastaturbedienung war schon geteilt, die Darstellung nicht. Für die Bedienung ändert sich nichts — im Vergleich vorher/nachher sind alle Bedienelemente identisch geblieben, in Größe und Zustand.

- **Neustart und Herunterfahren zeigen jetzt, was los ist.** Bisher drehte sich nur ein kleines Rad im Knopf, während die Box verschwand — die Seite sah weiter bedienbar aus, obwohl niemand mehr antwortete. Jetzt deckt ein Vollbild die Seite ab, sagt „Die Box startet neu", erklärt, dass die Verbindung kurz abbricht, und sperrt die Seite dahinter (auch für die Tastatur). Ist die Box zurück, lädt die Seite von selbst neu; kommt sie nicht zurück, steht dort, was zu tun ist, mit einem Knopf zum Neuladen. Beim Ausschalten bleibt der Hinweis stehen, bis das Licht aus ist — es kommt ja nichts mehr zurück. Im Browser mit abgeschnittener Box belegt.

- **Die untere Navigation passt jetzt auf schmale Handys.** Die vier Einträge beanspruchten zusammen mehr Platz, als ein 390 Pixel breiter Bildschirm hat; die Reihe saß sichtbar außermittig und die Tippfläche des letzten Eintrags war beschnitten. Jetzt teilen sich die vier den Platz gleichmäßig (gemessen: vorher 81/103/89/121 Pixel breit, jetzt je 90), und die Tippflächen werden dabei sogar größer.
- **Hinweise verschwinden nicht mehr, während man wegschaut.** Der eingeblendete Hinweis lief stur ab, auch wenn der Browser-Tab im Hintergrund war oder der Finger darauf lag. Jetzt hält die Zeit an, solange die Seite nicht sichtbar ist oder der Zeiger auf dem Hinweis ruht, und läuft danach weiter. Erfolgs- und Infomeldungen stehen zudem 4 statt 2,5 beziehungsweise 3,5 Sekunden. Schließen geht jetzt auch mit der Tastatur.
- **Kleine Bildchen sind nicht mehr runder als ihr Rahmen.** Die Eckenrundung der Titelbilder war fest verdrahtet: In den Bibliothekszeilen war ein 32 Pixel kleines Bild dadurch fast kreisrund und runder als die Karte, in der es sitzt. Die Rundung richtet sich jetzt nach der Größe.
- **Die Laufzeit im Player zappelt nicht mehr.** Die mitlaufende Zeit nutzt gleich breite Ziffern, so dass der Text beim Weiterzählen nicht seitlich springt.

- **Die Figuren-Seite nutzt den neuen gemeinsamen Knopf.** Bisher baute fast jede Stelle der App ihre eigene Knopf-Variante (gemessen: 146 von 171 in 99 verschiedenen Fassungen) — mit der Folge, dass 49 Knöpfe gar keine Rückmeldung beim Darüberfahren hatten und 15 beim Gesperrtsein zwar blass wurden, aber den Mauszeiger nicht änderten. Auf der Figuren-Seite kommen jetzt alle Knöpfe aus einem Baustein, der Mindestgröße, Rückmeldung, Sperrzustand und Tastatur-Fokus immer mitbringt. Sichtbar wird das an den Klickzielen: „Neue Figur", „Abbrechen", „Speichern" und „Figur löschen" sind von 36 bis 41 auf 44 Pixel Höhe gewachsen. Der ausgegraute „Neue Figur"-Knopf war bisher eine zweite, von Hand gepflegte Kopie des Knopfinhalts — die entfällt.

### Behoben

- **Der Lade-Kreisel steht nicht mehr still.** Die neue Regel für „Bewegung reduzieren" war zu scharf: Sie hat auch den Kreisel angehalten, der anzeigt, dass gerade etwas lädt. Wer die Einstellung nutzt, sah einen reglosen Kreis und kein Zeichen, dass etwas passiert. Jetzt pulsiert er langsam.
- **„Erneut versuchen" startet keine zusätzliche Dauerabfrage mehr.** Jeder Klick darauf legte bisher eine weitere Abfrageschleife an, die parallel weiterlief — fünf Klicks bei startender Box bedeuteten fünf Abfragen alle drei Sekunden gegen einen Pi, der gerade hochfährt.
- **Eine misslungene Einstellung wird jetzt auch dann zurückgesetzt, wenn die Box weg ist.** Bisher holte die App dafür den gesamten Stand neu — was genau im häufigsten Fall scheitert, nämlich wenn die Box nicht antwortet. Dann blieb der Regler doch auf dem falschen Wert. Jetzt merkt sich die App den zuletzt bestätigten Wert und stellt ihn zurück.
- **Der Figuren-Assistent prüft das Lesefeld nicht mehr zu früh.** Wer die Seite direkt aufrief, sah „Hier fehlt noch das Lesefeld", obwohl eines angeschlossen war, weil der Zustand der Box noch gar nicht geladen war. Jetzt wartet die Seite sichtbar auf die Antwort und startet den Scan, sobald das Lesefeld bekannt ist.
- **Vorgelesene Hinweise sagen wieder, was passiert ist.** Der Hinweis war als „Meldung schließen" beschriftet, und diese Beschriftung ersetzte den eigentlichen Text — wer sich die Oberfläche vorlesen lässt, hörte „Meldung schließen" statt „Gespeichert".
- **Technische Fehlertexte der Einstellungen bleiben im Protokoll.** Sätze wie `expected integer in [0, 100]` konnten seit der letzten Änderung auf dem Bildschirm landen. Jetzt steht dort ein verständlicher Satz; der genaue Grund wird protokolliert.
- **Das Rütteln am PIN-Feld und das Einfahren des Anmelde-Fensters beachten „Bewegung reduzieren".**

- **„Bewegung reduzieren“ wirkt jetzt überall.** Wer am Handy eingestellt hat, dass sich weniger bewegen soll, sah trotzdem drehende, pulsierende und wandernde Elemente: Die Oberfläche hielt sich nur an neun von rund dreißig bewegten Stellen daran. Jetzt steht die Regel einmal zentral — Drehen, Blinken und Wandern hören auf, ein sanftes Pulsieren bleibt in langsamer Form erhalten, damit „es passiert gerade etwas“ noch lesbar ist. Der Lauftext für lange Titel wird eigens abgeschaltet, weil er per Programm gesetzt wird und sich einer Stilregel entzieht. Im Browser gemessen und mit entfernter Regel gegengeprüft.

- **Der Figuren-Assistent täuscht keine Arbeit mehr vor.** Ohne angeschlossenes Lesefeld zeigte er pulsierend „Warte auf Figur oder Karte …“, obwohl gar nichts lief — ohne Zeitgrenze, ohne Meldung, ohne Weiter-Knopf. Jetzt erklärt er, dass das Lesefeld fehlt, und bietet den Weg zurück zu den Figuren. Im Einrichtungs-Assistenten war dieser Fall schon richtig gebaut; hier fehlte er.

- **Wenn die Box neu startet, behauptet die App nicht mehr, deine Sachen seien weg.** Bibliothek und Figuren zeigten in diesem Fall ihren Leerzustand — „Noch keine Inhalte vorhanden“, „Noch keine Figuren eingerichtet“ — und widersprachen damit dem Hinweis darüber. Jetzt steht dort „Die Box antwortet gerade nicht“ mit dem Zusatz, dass nichts verloren ist, und einem Knopf zum erneuten Versuchen. Der Hinweis oben am Bildschirm hat denselben Knopf bekommen.
- **Der Hinweis kommt schneller und geht schneller wieder.** Die App fragte starr alle 30 Sekunden nach dem Zustand der Box; nach einem Neustart hing die Warnung entsprechend lange nach. Solange die Box nicht antwortet, fragt die App jetzt alle drei Sekunden und kehrt bei der ersten Antwort zum ruhigen Takt zurück. Im Browser gemessen: mit dem alten Takt verschwand der Hinweis nach 20 Sekunden, jetzt nach einer.

- **Eine Einstellung, die nicht gespeichert werden konnte, täuscht nicht mehr Erfolg vor.** Schlug das Speichern fehl, blieb der Regler auf dem neuen Wert stehen, während die Box noch den alten hatte — die einzige Spur war ein Hinweis, der nach wenigen Sekunden verschwand. Jetzt holt die App den Stand der Box und stellt alle Bedienelemente darauf zurück, und die Begründung bleibt am Bildschirm stehen, bis das nächste Speichern klappt. Betrifft acht Einstellungen (unter anderem Höchst- und Startlautstärke, Figur-wegnehmen, Bewegungssteuerung, Abschaltzeit). Im Browser mit erzwungenem Fehlschlag belegt: Regler springt zurück, Meldung bleibt auch nach sieben Sekunden stehen.

- **Keine englischen Entwicklermeldungen mehr auf dem Bildschirm.** An acht Stellen zeigte die App den rohen Text aus dem Hintergrund statt der deutschen Fassung — Eltern lasen dann Sätze wie `kind must be 'folder' or 'track'` oder `Setup already completed. Use reset endpoint to re-run.`. Die Stellen nutzen jetzt die aufbereitete Meldung. Gleichzeitig sind die Meldungen, die eine bewusste Ablehnung begründen, auf Deutsch umgestellt und werden wieder im Wortlaut gezeigt, statt durch ein allgemeines „Etwas ist schiefgelaufen" ersetzt zu werden: Wer eine leere Liste abspielen will, liest jetzt „Diese Liste ist noch leer." Beim Umbenennen eines Ordners mit unerlaubten Zeichen kam bisher wörtlich „Folder name contains forbidden characters" an.
- **Eine beschädigte Sicherung meldet sich verständlich.** Bisher erschien die Prüfliste des Programms im Klartext (`Invalid backup: playlists[0].items[2]: missing or empty 'content_path'`). Jetzt steht dort, dass die Datei beschädigt ist und eine andere gewählt werden soll; der technische Grund landet im Protokoll, wo er bei der Fehlersuche hilft.

## [0.4.9-beta] — 2026-12-16

### Hinzugefügt

- **Das Update hat eine eigene Vollbild-Ansicht.** Sobald das Update startet, deckt sie die Seite ab: Die Seite dahinter samt Navigation lässt sich nicht mehr bedienen (auch nicht per Tastatur), ein ruhiger Fortschrittsbalken und der Hinweis „meist ein bis drei Minuten“ zeigen, dass es vorangeht, und ein weiterer Hinweis sagt, dass die Verbindung beim Neustart kurz abbricht. Der Balken ist gefühlt, nicht gemessen: Er läuft nie rückwärts und erreicht 100 % erst, wenn die Box mit der neuen Version zurück ist. Danach zeigt die Seite kurz „Auf vX aktualisiert" und lädt die neue Oberfläche frisch (der Service Worker lieferte sonst einmal noch den alten Stand). Im Browser mit gemockter Box geprüft (Neustart, abgewiesener Zweitstart); auf der echten Box noch nicht.

### Behoben

- **Die App bleibt nach einem Update nicht mehr weiß.** Öffnete jemand die Seite, während die Box gerade Dateien austauschte, lieferte der Webserver für fehlende Dateien die Startseite statt eines Fehlers, und der Zwischenspeicher der App behielt diese falsche Antwort dauerhaft: Ein Neuladen half nicht, die Seite blieb leer. Der Service Worker speichert für Skripte, Stile und Bilder jetzt nie mehr eine HTML-Seite, und das Vorladen beim Aktualisieren bricht ab, wenn eine Datei nicht echt ist. Am Browser mit nachgestelltem Webserver belegt (alter Stand: falsche Antwort gespeichert, neuer Stand: nicht); auf der echten Box noch nicht.
- **Ein zweites Gerät kann kein zweites Update mehr starten.** Läuft schon eines, antwortet `POST /api/system/update/apply` sofort mit „Ein Update läuft bereits" statt hinter dem laufenden zu warten und danach „bereits aktuell" zu melden.

## [0.4.8-beta] — 2026-12-16

### Behoben

- **Nach einem Update steht nicht mehr „Fehler: Verbindung verloren".** Der Dienst startet sich noch vor der Antwort auf `POST /api/system/update/apply` neu und schneidet die Anfrage ab; die Seite hielt das für einen Verbindungsfehler. Bricht die Anfrage jetzt ohne HTTP-Antwort ab (Status 0 oder 408), gilt das als erwarteter Neustart: die Seite wechselt in „Neustart läuft …", wartet auf die Zielversion und meldet dann „fertig". Dazu ein Hinweis, dass die Verbindung kurz abbricht und das normal ist. Ein Fehler erscheint nur noch bei echter Ablehnung (401/403/Serverfehler) oder wenn die Box nach der Zeitgrenze nicht zurückkommt. Am Gerät belegt: Box auf 0.4.6-beta zurückgesetzt, Update auf 0.4.7-beta per App ohne Fehlermeldung. Der größere Umbau (eigene Vollbild-Ansicht) bleibt im Backlog.

## [0.4.7-beta] — 2026-12-16

### Geändert

- **Die Ansage der Adresse nach dem Einrichten ist halb so laut** (Pegel 0,7 auf 0,35). Am Gerät als zu laut gehört; die neue Stärke am Gerät noch nicht gehört.

### Behoben

- **Die Ansage der Adresse hört auf, sobald sich ein Handy mit der Box verbunden hat.** Sie wiederholte sich bisher viermal im Abstand von 10 Sekunden, auch wenn die App längst offen war. Jetzt endet sie, sobald sich ein Gerät per WebSocket verbindet, auch mitten im Satz (`listener_connected` in `address_announcer.py`, gesetzt vom `/ws`-Endpunkt). Mit Tests für Abbruch zwischen den Wiederholungen und mitten im Abspielen belegt, am Gerät noch nicht geprüft.
- **„Zur Startseite" am Ende von „Hardware neu einrichten" sieht aus wie ein Hauptknopf.** Er war grau und wirkte deaktiviert, obwohl er der einzige nächste Schritt ist. Frontend gebaut, im Browser nicht angesehen.

## [0.4.6-beta] — 2026-12-15

### Geändert

- **Gesten-Kalibrierung: „vorne" ist die Seite, die zu dir zeigt.** Beim Kalibrieren stehst du vor der Box und kippst sie nach rechts; die Vorderseite ist die zu dir zeigende Seite. Bisher rechnete die Box „vorne" für jemanden, der hinter ihr steht, und vertauschte so Kippen nach vorne und hinten (Play/Pause und Stopp). Der Kalibrierhinweis nennt die Blickrichtung jetzt. Bereits gespeicherte Kalibrierungen bleiben unverändert; wer vorne/hinten vertauscht findet, kalibriert neu (oder nutzt „Vorne/Hinten vertauscht?" am Ende der Kalibrierung). Mit Tests über 24 Einbaulagen und schräge Winkel belegt, die mit der alten Formel scheitern; am Gerät noch nicht gehört.
- **Kippen vor/zurück: Zuordnung umgedreht.** Spielt die Musik beim Abnehmen der Figur weiter (die Standard-Einstellung), steuert Kippen nach vorn Play/Pause und nach hinten Stopp. Pausiert das Abnehmen die Wiedergabe, steuert Kippen die Lautstärke. Bisher war es genau andersherum. Betrifft Boxen mit Gyro-Sensor: Wer sich an Lautstärke per Kippen gewöhnt hat, findet sie jetzt im Modus „Beim Abnehmen pausieren". Entscheidung des Product Owners; Tests und Doku angepasst, am Gerät noch nicht gehört.

### Verbessert

- **„Hardware ändern" statt kompletter Neu-Einrichtung.** Wer einen Verstärker, Tasten oder das Lesegerät tauscht, durchlief bisher den ganzen Einrichtungsassistenten samt WLAN, PIN und Notfall-WLAN. Der Abschluss scheiterte dann mit „Setup wurde bereits abgeschlossen", weil die Box ihr WLAN nicht ein zweites Mal einrichten lässt; der dafür nötige Neustart nach einer Verstärker-Umstellung blieb aus. Der Knopf unter Einstellungen → System heißt jetzt „Hardware neu einrichten" und führt nur durch Hardware, Ton, Tasten und Figuren, dann „Abschließen". WLAN, PIN und Notfall-WLAN bleiben unberührt. Der Assistent bekommt dafür einen Modus (`full` / `hardware`, `POST /api/setup/reset` mit `mode`, Standard `full`); die Schritte selbst sind unverändert wiederverwendet. Solange dieser Modus läuft, sind die WLAN- und Notfall-WLAN-Endpunkte gesperrt (403), damit das Notfall-Passwort im offenen Assistenten nicht von jedem im Netz lesbar ist. Die volle Neu-Einrichtung auf einer fertigen Box ist damit nicht mehr per Knopf erreichbar. Mit Tests für Modus und Endpunkt belegt, Frontend baut und besteht die Typprüfung; am Gerät noch nicht geprüft.
- **Update-Anzeige ohne Commit-Zähler.** Statt „4 Update(s) verfügbar" (die Zahl der Git-Commits) steht jetzt „Update verfügbar: Version 0.4.5-beta", darunter „4 Verbesserungen" und die Liste der Neuerungen aller Versionen zwischen der installierten und der neuen, in Elternsprache aus `WAS-IST-NEU.md`. Gezählt werden die Stichpunkte der Notizen, nicht die Commits; Schritte unter „Wichtig" zählen nicht mit. Bisher erschienen nur die Notizen der neuesten Version. Das Feld `commits` der Update-Abfrage heißt jetzt `improvements`. Frontend neu gebaut, im Browser nicht angesehen.

### Behoben

- **Die LED im Ein-Knopf blinkt beim Ausschalten und Neustarten jetzt lange genug, um gesehen zu werden.** Beim Herunterfahren beendet das System Tonado etwa 1,5 Sekunden nach dem Befehl, und mit Tonado endet das Blinken. Gemessen am Gerät: fünf schnelle Blinker, dann Stille, sodass es wie ein einmaliges Flackern aussah. Der Befehl zum Ausschalten oder Neustarten folgt jetzt erst 3 Sekunden nach dem Start des Blinkens (nur wenn er erlaubt ist); die Antwort der App und Akku- und Leerlauf-Abschaltung warten dafür nicht. Mit Tests belegt, am Gerät noch nicht geprüft.
- **Nach einer Geste erkennt die Box weitere Gesten wieder, auch wenn sie in einer anderen Lage zur Ruhe kommt.** Nach jeder Geste muss die Box „zur Ruhe kommen", bevor die nächste gilt. Das verlangte bisher, dass die Ruhelage weniger als 10° von der vorherigen abweicht. Auf einem Tisch stimmt das, in der Hand oder bei einem frei hängenden Sensor fast nie: Die Erkennung blieb dann für immer gesperrt, nur Schütteln ging noch. Jetzt gilt die Box auch als ruhig, wenn sie 0,7 Sekunden still liegt und innerhalb des Auslösewinkels der alten Ruhelage ist; nach 4 Sekunden Stillstand nahe der Waagerechten gilt sie als in neuer Ruhelage. Ein festgehaltenes Kippen zählt nie als Ruhelage, damit das Zurückstellen keine Gegengeste auslöst. Das Code-Review dazu hat Fehler in einer ersten Fassung dieser Regel gefunden (langsame Bewegung galt als still, Schütteln löschte den Stillstand nicht), sie sind behoben und mit Gegenproben belegt. An echten Messdaten der Box nachgespielt (vorher gesperrt, nachher bereit), am Gerät noch nicht geprüft.

## [0.4.5-beta] — 2026-12-15

### Behoben

- **Nach der Kalibrierung werden Kippen und Schütteln wieder erkannt.** Die Gesten-Erkennung behielt nach dem Speichern ihre alte Ruhelage aus dem Zustand vor der Kalibrierung. Sie sah die Box dauerhaft als gekippt, löste einmal von allein aus und blieb dann gesperrt, nur Schütteln ging noch. Jetzt beginnt die Erkennung nach Kalibrierung, Abbruch und dem Tauschen von Vorne/Hinten mit der aktuellen Lage neu. Außerdem war Vorne/Hinten bei der Berechnung vertauscht. Mit einem Test über die ganze Kette (Kalibrieren, Neustart der Erkennung, Kippen in alle vier Richtungen, bei drei Einbauwinkeln) belegt, am Gerät noch nicht geprüft.

## [0.4.4-beta] — 2026-12-15

### Behoben

- **Gesten-Kalibrierung funktioniert bei jedem Einbauwinkel des Sensors.** Bisher musste eine Sensor-Achse in Ruhe fast genau nach oben zeigen. Bei einem schräg oder frei hängenden Sensor scheiterte das Speichern, und die App meldete fälschlich, die Box sei nicht weit genug nach rechts gekippt. Jetzt berechnet die Kalibrierung aus Ruhelage und Kippen nach rechts ein eigenes Koordinatensystem. Die Ruhelage wird gleich im ersten Schritt geprüft (die Box darf sich nicht bewegen), das Kippen im zweiten (mindestens etwa 15°). Gespeicherte Kalibrierungen aus früheren Versionen funktionieren unverändert weiter. Mit Tests für alle 24 achsparallelen Einbaulagen und schräge Winkel belegt, am Gerät noch nicht geprüft.
- **Die Box startet still.** Nach dem Einschalten spielte sie das zuletzt gehörte Radio von allein weiter, und zwar einige Sekunden lang mit der alten Lautstärke, bevor die eingestellte Startlautstärke griff. Jetzt startet der Player pausiert, und die Startlautstärke steht, bevor etwas zu hören ist. Bestehende Boxen bekommen die Einstellung mit dem nächsten App-Update, wirksam ab dem folgenden Neustart. Am Gerät noch nicht geprüft.

## [0.4.3-beta] — 2026-12-15

### Behoben

- **Nach der Anmeldung öffnet sich die Systemseite wieder.** Sie schickte einen frisch angemeldeten Experten zurück zu den Einstellungen, weil der gemeinsame Anmeldestatus erst mit der nächsten Abfrage (bis zu 30 Sekunden später) von der Anmeldung erfuhr. Jetzt aktualisiert sich der Status bei jeder Anmeldung und Abmeldung sofort. Im Browser mit einer lokalen Box geprüft, am Gerät noch nicht.

## [0.4.2-beta] — 2026-12-15

### Hinzugefügt

- **Release-Prozess mit eigenem Update-Zweig.** Boxen aktualisieren sich vom Zweig `release`, nicht mehr von `main`. Er wird nur mit `tools/release.py` vorgeschoben, das Tests, Doku-Wächter, aktuelles Frontend, höhere Versionsnummer und gefüllte Notizen verlangt und `main` und `release` atomar und ohne Force pusht. Ein Hotfix erreicht die Boxen so ohne neues Image. Eine GitHub-Regel verhindert Umschreiben und Löschen von `release`. Ein Final-Image muss auf einem Commit in `release` liegen, das prüft der Image-Workflow. Ablauf: `docs/fuer-entwickler/release-prozess.md`.
- **`update-system.sh` startet nach dem Austausch seiner selbst die neue Fassung** (Vergleich per `cmp`, ohne Zustand). Neue Dienste und Hilfsskripte kommen damit in einem Lauf an, nicht erst im zweiten. Auf Boxen mit der alten Fassung ist einmalig noch ein zweiter Lauf nötig. Am Gerät noch nicht geprüft.
- **Die Status-LED blinkt jetzt.** Langsam, wenn der Akku schwach ist (bis das Netzteil steckt oder er wieder über etwa 25 % hat); schnell, sobald die Box herunterfährt oder neu startet, also schon beim Halten der Ein/Aus-Taste. Wer die Taste hält, sieht damit sofort, dass die Box es verstanden hat. Am Gerät noch nicht geprüft.
- **Status-LED an GPIO 23.** Sie leuchtet, solange die Box Strom hat, zum Beispiel die LED in einem eigenen Ein/Aus-Taster. GPIO 23 steht dadurch nicht mehr für Tasten zur Verfügung. Anschluss und Taster am Akku-Board beschreibt die Hardware-Anleitung.
- **Box mit der Taste am Akku ausschalten.** Wer die Ein/Aus-Taste des PiSugar 3 zwei Sekunden hält, fährt die Box sauber herunter. Rund 45 Sekunden nach jedem Herunterfahren über Tonado (Taste, App, leerer Akku) schaltet das Akku-Board den Strom ab. Ein einzelner Druck auf dieselbe Taste schaltet sie wieder ein.
- **Akku-Betrieb mit PiSugar 3 (optional).** Steckt ein Akku-Board in der Box, wird es beim Start erkannt: Die App zeigt oben rechts den Ladestand und ein Blitz-Symbol am Netzteil. Unter Einstellungen lässt sich ein Warnton bei etwa 15 % einschalten (ab Werk aus, einmal pro Entladung). Bei etwa 5 % ohne Netzteil fährt die Box sauber herunter. Ohne Akku ändert sich nichts. Die Uhr des Akkus belegt die Adresse des Bewegungssensors; mit Akku muss der Sensor auf `0x69` gelegt werden (Hardware-Anleitung).

### Behoben

- **Die Update-Suche meldet einen fehlenden Kanal als Fehler statt als „aktuell“**, liest die Version aus der `[project]`-Tabelle der `pyproject.toml` und findet Notizen nur für genau diese Version (`0.4.2` traf vorher auch `0.4.20`).
- **Die Systemseite ist nach dem Abmelden nicht mehr zu sehen.** Meldet sich die App nach 5 Minuten ohne Bedienung ab, erscheint von selbst ein Hinweis „Du wurdest abgemeldet“; nach „OK“ landet man bei den Einstellungen und kann sich neu anmelden. Wer die Systemseite ohne Anmeldung öffnet oder neu lädt, wird direkt zu den Einstellungen geleitet. Ein laufendes Update hält die Anmeldung wach, damit der Hinweis nicht mitten im Neustart erscheint. Im Browser mit einer lokalen Box geprüft, am Gerät noch nicht.
- **Nach einer Pause meldet das Update nicht mehr „Verbindung verloren“.** Die App meldet sich nach 5 Minuten ohne Bedienung ab. Wer danach beim Update auf „Erneut versuchen“ tippte, bekam fälschlich diese Meldung. Jetzt steht dort, dass man sich mit dem Experten-PIN neu anmelden muss. Am Gerät noch nicht geprüft.
- **Das Update in der App klappt jetzt auch auf einer frisch aufgespielten Box.** Auf einem neu geflashten Image brach es mit einer Git-Meldung ab, weil die Box auf einem Release-Stand statt auf einem Zweig steht. Schlägt ein Update fehl, nennt die App jetzt einen verständlichen Satz statt der Git-Ausgabe. Boxen, die schon mit einem Image laufen, können sich damit nicht selbst auf diesen Stand bringen: einmal `git checkout -B main` und `git branch --set-upstream-to=origin/main main` in `/opt/tonado`. Am Gerät noch nicht geprüft.
- **Verstärker zum Aufstecken knacken nicht mehr bei jedem Ton.** Sie knackten laut, sobald die Box anfing, etwas abzuspielen. Die Box hält den Tonausgang jetzt offen; dafür ist ein leises Rauschen auch in Pausen zu hören. Ansagen und Warnton klappen damit auch während Musik läuft. Bereits eingerichtete Boxen bekommen das mit dem nächsten Update, das Systemdateien mitbringt. Am Gerät noch nicht geprüft.
- **Der Bewegungssensor lässt sich jetzt ohne Neustart einschalten.** War er beim Start der Box aus, blieb er auch nach dem Einschalten in den Einstellungen stumm. Auch eine geänderte Empfindlichkeit gilt jetzt sofort.
- **Ein aufgesteckter Verstärker (HifiBerry) lässt sich jetzt einschalten.** Solche Platinen melden sich nicht von selbst, und das Image bringt ihre Einstellung nicht mit. Der Audio-Schritt zeigte deshalb nur den Klinkenausgang und HDMI, und niemand kam je zum HifiBerry. Jetzt steht dort zusätzlich „Verstärker zum Aufstecken (z. B. HifiBerry)". Nach dem Auswählen startet die Box am Ende der Einrichtung einmal neu. Am Gerät bis zum Kartenerscheinen belegt, hörbar noch nicht bestätigt.
- **„Automatisch ausschalten" schaltet die Box jetzt wirklich aus.** Die Einstellung gab es seit Langem, gewirkt hat sie nie: Die Box merkte, dass sie lange nichts zu tun hatte, sagte es aber nur sich selbst und lief weiter. Wer sie gesetzt hatte, musste trotzdem den Stecker ziehen.
- **Jedes Ausschalten merkt sich die Stelle in der Geschichte.** Bisher tat das nur das Abschalten bei leerem Akku. Über „Pi ausschalten" in der App ging die Hörposition verloren, und beim automatischen Ausschalten wäre es genauso gewesen.
- **Die Sicherungsdatei bleibt auch künftig frei von Geheimnissen.** Sie enthielt schon vorher keine PINs und keine WLAN-Passwörter. Der Filter dahinter hatte aber keinen einzigen Test und kannte nur die heute verwendeten Schreibweisen — kämen später Einstellungen mit anderem Namen dazu, wäre die Zusage still gebrochen. Für dich ändert sich nichts.
- **Podcasts im fertigen Image.** Der Ordner über der Musik gehörte `root`, die Box konnte den Podcast-Ordner nicht anlegen und der Radio- und Podcast-Dienst startete nicht.
- **Nach der Einrichtung liest die Box ihre Adresse laut vor.** Bisher musste das Handy die Box im Heimnetz suchen oder sich noch einmal mit dem Einrichtungs-WLAN verbinden; beides klappte auf Android nicht. Jetzt wechselt die Box endgültig ins Heim-WLAN und sagt die Adresse viermal an, Ziffer für Ziffer. Klappt der Wechsel nicht, sagt sie auch das, und das Einrichtungs-WLAN ist wieder da. Die Stimme ist vorab aufgenommen (Piper, Datensatz „Thorsten“, CC0), die Box braucht dafür kein Internet. Braucht der Router länger für die Adresse oder scheitert ein späterer Einrichtungsschritt, wird sie trotzdem angesagt. Laufende Musik wird dafür pausiert; ließ sich die Adresse gar nicht abspielen, versucht es die Box nach dem nächsten Start erneut. Am Gerät einmal hörbar getestet, der Ablauf in der Einrichtung noch nicht.

### Verbessert

- **Die GPIO-Übersicht in der Hardware-Anleitung stimmt wieder.** Sie nannte sich „Gesamtübersicht", kannte aber die Status-LED nicht und ließ einen vom Verstärker belegten Pin aus — wer danach gelötet hat, hätte eine Taste auf einen belegten Pin gelegt. Die belegten Pins stehen jetzt als Tabelle mit derselben Quelle wie die Hardware-Erkennung, dazu die Pins, die für Tasten frei bleiben, und eine Warnung, dass physische Pin-Nummern und GPIO-Nummern zwei verschiedene Zählungen sind.
- **Neue Seite „Datenschutz" für Eltern.** Sie sagt in Alltagssprache, was auf der Box gespeichert ist (kein Hörverlauf, PINs nur als Prüfwert), wann die Box ins Internet geht (Radio, Podcast-Folgenlisten beim Start, Updates auf Knopfdruck, Uhrzeit durch das Betriebssystem), wer im Heim-WLAN was darf und dass die Verbindung zwischen Handy und Box im Heimnetz nicht zusätzlich verschlüsselt ist. Die FAQ sagt jetzt zutreffend, dass die Box beim Start die Folgenlisten der Podcasts abruft.
- **Der Raspberry Pi Zero W wird nicht mehr unterstützt.** Minimum ist der Pi 3B (64-Bit, 1 GB), empfohlen sind 3B+, 4 und 5. Es gibt nur noch ein Image für alle unterstützten Modelle; die 32-Bit-Variante wird nicht mehr gebaut. Die Anleitungen, die Kompatibilitätsliste und die Bauanleitung der Images sind entsprechend aufgeräumt; Kompatibilitätsliste und Messwerte stehen jetzt in der Hardware-Anleitung statt in der README. Die Einrichtung ist nur noch an einer Stelle beschrieben („Erste Schritte"); die Anleitung zum Aufspielen verweist darauf. Im Bild-Bau fällt die zweite Variante weg; das ist in der CI noch nicht durchlaufen.
- **Vierter Doku-Durchgang aus fünf Blickwinkeln** (Eltern ohne Technikwissen, Bastler, skeptischer Elternteil, Faktencheck gegen den Code, Erstbesucher). Korrigiert: Beim Wegnehmen einer Figur spielt die Musik standardmäßig weiter (die Anleitung sagte „pausiert"); Kippen nach links springt zum vorherigen, nach rechts zum nächsten Titel; die Suche findet „Über" mit „Uber", nicht mit „Ueber"; die Knopfnamen „Maximale Lautstärke" und „Lautstärke beim Start" stimmen jetzt mit der App überein; die Sicherung enthält keinen Standard-Einschlaftimer. Ehrlicher gesagt ist jetzt, was „sicher" heißt (Abspielen ist im Heim-WLAN auch ohne PIN möglich, das offene Einrichtungs-WLAN, wohin Radio, Podcasts und Updates verbinden) und was bei einem fehlgeschlagenen Update passiert. Für Bastler: Betriebssystem-Version in den Voraussetzungen, vollständiger Update-Befehl per SSH an einer Stelle, Deinstallation über das mitgelieferte Script. Sicherheits- und Architektur-Doku führen die Trennung von Dienst-Code und root-Code als umgesetzt statt als offen.
- **README und Doku stärker auf den bequemen Weg ausgerichtet.** Der Schnellstart steht jetzt ganz oben und beschreibt das fertige Image in drei Schritten (laden, auf die SD-Karte spielen, im Browser einrichten). Der Weg per Script und SSH ist nur noch ein Hinweis auf die Bastler-Anleitung, der Abschnitt zur Aktualisierung ist aus der README verschwunden (er steht in den Anleitungen zum Aktualisieren). Das Backlog ist auf eine kurze, nach Reihenfolge sortierte Liste gekürzt. „Was bald dazu kommt" stimmt jetzt mit dem Backlog überein; „Was in Zukunft denkbar ist" und „Was Tonado bewusst NICHT sein will" sind entfallen (Letzteres steht in der Vision). In den Häufigen Fragen ist „Kann mein Kind die App bedienen?" nicht mehr mit einem harten Nein beantwortet, sondern als deine Entscheidung.
- **Playlisten sind jetzt in der Sicherung enthalten.** Bisher sicherte die Box Figuren-Zuordnungen, Einstellungen, Radio-Sender und Podcasts — die selbst angelegten Playlisten fehlten, obwohl die Anleitung sie aufzählte. Wer eine Sicherung einspielte, stand ohne seine Playlisten da. Jetzt wandern Name, Reihenfolge und Einträge mit, und zwar so, dass Figuren, die eine Playliste starten, danach wieder die richtige treffen. Existiert auf der Box schon eine Playliste mit demselben Namen, bleibt die vorhandene unangetastet, statt verdoppelt zu werden.
- **Dritter Doku-Faktencheck: die Anleitungen beschreiben wieder die App, die es gibt.** Geprüft wurde jede Anleitung gegen den Code, nicht gegen die Erinnerung. Korrigiert: der beschriebene Weg zum Hochladen von Musik existierte nicht (Musik liegt bei Tonado immer in einem Ordner, der Knopf „Hochladen" erscheint erst im aufgeklappten Ordner); die Einrichtung hat acht Schritte, beschrieben waren zwei; beim Einrichten einer Figur wird erst aufgelegt, dann benannt — nicht umgekehrt; der Knopf heisst „Neue Figur". Zu absolut formulierte Zusagen stehen jetzt mit dem Vorbehalt da, den der Code tatsächlich hergibt (das Einrichtungs-WLAN kommt meistens, aber nicht garantiert von selbst zurück; nach zehn falschen WLAN-Passwörtern verlangt die Box einen Neustart; der stärkere Schutz gegen das Stecker-Ziehen ist noch nicht eingeschaltet). Fachwörter sind aus den Eltern-Texten verschwunden. Der automatische Download von Podcast-Folgen war als fertig geführt, ist aber nicht gebaut — der Stand ist korrigiert, das Feature kommt später. Ausserdem sind die Zahlen in der Entwickler-Doku neu gemessen (Zeilen, Tests, Datenbank-Tabellen) und die Nachbau-Anleitung für das Abbild schickt niemanden mehr auf die falsche Betriebssystem-Grundlage.
- **Lizenz auf GPL-3.0 gewechselt.** Bisher stand Tonado unter MIT — das erlaubte, daraus eine geschlossene Box mit Abo-Zwang zu machen, also genau das, wogegen das Projekt antritt. Zwei verwendete Bibliotheken (`mutagen` unter GPL-2.0-or-later, `python-mpd2` unter LGPL-3.0) machten die MIT-Angabe für das ausgelieferte Image ohnehin unvollständig. Jetzt gilt GPL-3.0-or-later für Backend und Oberfläche: Benutzen, Anpassen, Nachbauen und Verschenken bleibt frei — wer Tonado aber weitergibt oder in ein Gerät einbaut, muss den Quellcode mitliefern und darf technisch nicht verhindern, dass die Empfänger eine eigene Version aufspielen. Für Eltern, die die Box nur benutzen, ändert sich nichts; ihre Musik und Daten sind von der Lizenz nicht betroffen.
- **Zweites Doku-Audit nach dem Gerätetest vom 29.10.2026.** Das Versprechen „die Einrichtungsseite öffnet sich von selbst" ist überall durch den gemessenen Stand ersetzt (auf Android muss `http://192.168.4.1` aufgerufen werden); die widerlegte Annahme „Setup-WLAN bleibt während der Prüfung oben" ist aus der Roadmap und der Image-Architektur verschwunden; das Update-Kapitel verspricht keine automatische Rückkehr zur alten Version mehr, weil es die nicht gibt; der Abschnitt zur vergessenen PIN beschreibt den tatsächlichen Weg statt eines nicht existierenden; die Test- und Bundle-Zahlen sind neu gemessen und haben jetzt je eine einzige Quelle; die offenen Befunde des Gerätetests stehen im Backlog und in den bekannten Einschränkungen der README; die Umlaute in der pi-gen-Stage-Doku sind echte Umlaute.
- **Doku-Audit: Falschaussagen und Widersprüche korrigiert.** Upload (einfacher Datei-Upload, kein Resume), Metadaten (Dauer/Cover per `mutagen`), Wizard (7 Schritte), Install-Script (11 Schritte), Update per SSH (inkl. `pip install`), Service-Zahlen, Image-Namen/-Größen, Pi-Modell-Status, SD-Karten-Größe und veraltete „Alpha"-/„bald"-Aussagen an den Ist-Stand angeglichen; defekte Links repariert; interne Arbeitsnotizen aus öffentlichen Dokumenten entfernt. `SECURITY.md` führt jetzt 0.4.x als unterstützt.
- **Kein „RFID" mehr in der Oberfläche.** Der Setup-Wizard und die System-Seite sagen „Kartenleser" statt „RFID-Leser".

### Behoben

- **Nach dem Wechsel ins Heim-WLAN fand ein Android-Handy die Box nicht.** Android-Browser lösen `tonado.local` oft nicht auf, die Adresse der Box kennt das Handy erst nach dem Wechsel und kann sie dann nicht mehr erfragen. Jetzt probiert die Einrichtungsseite nach dem Wechsel zuerst den Namen und sucht dann selbst im Heimnetz (die üblichen Router-Bereiche, gut eine halbe Minute) nach der Box und öffnet sie, sobald sie sie findet. Ein Hinweis zur Geräteliste des Routers steht als Rückfall dabei.
- **Der QR-Code am Ende der Einrichtung war eine leere weiße Fläche.** Die Bibliothek für den Code wurde erst im letzten Moment nachgeladen, als das Einrichtungs-WLAN schon weg war. Sie wird jetzt vorher geladen. Der Hinweis dazu sagt auch ehrlich, dass der Code für ein zweites Gerät gedacht ist.
- **PIN-Schritt: Felder blieben nach dem Zurückgehen gesperrt.** Wer im Einrichtungs-Assistenten zum PIN-Schritt zurückging, sah „Gespeichert" und konnte keine andere PIN mehr eintippen, nur Neuladen half. Jetzt sind die Felder wieder frei, wie schon beim Notfall-WLAN-Schritt.
- **Ohne Experten-PIN waren Update, Sicherung einspielen und Herunterfahren gesperrt, und eine erste Experten-PIN konnte jeder im Heimnetz setzen.** Die Einrichtung nennt die Experten-PIN freiwillig, die Einstellungen zeigten Eltern ohne sie alle Knöpfe — doch die Box lehnte Update installieren, Sicherung einspielen, Herunterfahren und Neustart nach der Einrichtung mit „Zugriff verweigert" ab. Gleichzeitig durfte nach der Einrichtung jeder im selben WLAN die erste Experten-PIN setzen und damit die Eltern aussperren. Jetzt gilt: Solange keine Experten-PIN existiert, öffnet die Eltern-PIN auch die Expertenstufe; die erste Experten-PIN setzt nur, wer mit der Eltern-PIN angemeldet ist. Ohne Anmeldung kommt weiterhin niemand hinein.
- **Das WLAN-Einrichten ist robuster gegen Doppeltippen, Hänger und ungewöhnliche Netznamen.** Zwei Anfragen kurz hintereinander (zum Beispiel ein doppelter Tipp auf „Verbinden") konnten zwei Wechsel starten, die sich gegenseitig sabotierten; jetzt läuft immer nur einer, der zweite wird abgewiesen. Ein hängender Systembefehl konnte den ganzen Wechsel festhalten, sodass das Einrichtungs-WLAN nicht zurückkam; jetzt wird so ein Befehl nach 30 Sekunden beendet, und der gesamte Wechsel hat ein Zeitbudget von 90 Sekunden, danach kommt das Einrichtungs-WLAN zurück. Netznamen mit Doppelpunkt („Gast:5G") werden in der WLAN-Liste nicht mehr zerlegt; das Auslesen hängt dabei nicht mehr von der bash-Version ab.
- **Die Box stockte bei jeder PIN-Eingabe.** Das Prüfen der PIN rechnete absichtlich lange (damit niemand sie durchprobieren kann), tat das aber mitten im Hauptablauf: in dieser Zeit stand alles still, auch die Musik. Jetzt rechnet die Box das nebenher; auf dem Gerät gemessen war der Stillstand vorher rund 33 ms pro Rechengang, und beim Anmelden fällt er zweimal an. Die Sperre nach fünf Fehlversuchen bleibt unverändert.
- **„Einrichtung fehlgeschlagen" auf einer Box, die längst fertig war.** Ging im letzten Schritt nach dem entscheidenden Punkt etwas schief (das Abschalten des Einrichtungs-WLANs), meldete die Box einen Fehler — und der zweite Versuch endete in einer Sackgasse, weil sie sich selbst schon als fertig führte. Zurück blieb eine Box, die als eingerichtet gilt, bei der aber die automatische WLAN-Rettung nicht bewaffnet war und ein fälliger Neustart für den Lautsprecher ausblieb. Jetzt meldet der zweite Versuch Erfolg und holt genau das Fehlende nach; auf einer gesunden Box passiert dabei nichts.
- **Eine abgebrochene Bewegungs-Kalibrierung schaltete die Gesten dauerhaft ab.** Wer die Kalibrierung mitten drin verliess — Seite zu, weggetippt, Handy weg —, hatte danach eine Box, die auf Kippen und Schütteln nicht mehr reagierte, bis sie neu startete. Nebenbei fragte die App im Hintergrund weiter fünfmal pro Sekunde beim Sensor nach. Jetzt beendet die App die Kalibrierung beim Verlassen selbst, und die Box merkt nach zwei Minuten ohne Fortschritt von allein, dass niemand mehr mitmacht, und nimmt die Gesten wieder auf. Die zuletzt gespeicherte Kalibrierung bleibt dabei unangetastet.
- **Ordner umbenennen konnte einen halb fertigen Stand festschreiben.** Wurde währenddessen eine Figur aufgelegt, teilten sich beide Vorgänge eine Datenbank-Verbindung: das Umbenennen konnte die Figur-Zuordnung des Scans wieder verwerfen, und umgekehrt konnte der Scan ein halb umbenanntes Verzeichnis festschreiben — Figuren hätten danach ins Leere gezeigt. Umbenennen läuft jetzt in einer eigenen Transaktion; ein gleichzeitiger Scan wartet kurz, statt sich einzumischen.
- **Nach einem Neustart des Musik-Dienstes blieb die Box stumm — bis zum Strom-Aus.** Startete der Abspiel-Dienst im Hintergrund neu (Update, Absturz, Wartung), verband sich die Box nicht wieder mit ihm: Figur auflegen tat nichts mehr, und nebenbei schrieb sie jede Sekunde eine Fehlerzeile in das Protokoll, was auf einer Speicherkarte Verschleiss ist. Jetzt verbindet sie sich von selbst wieder, mit wachsenden Abständen zwischen den Versuchen, und schreibt pro Ausfall eine Zeile statt tausender. Der zuletzt gespielte Titel läuft dadurch nicht automatisch weiter — die Box ist wieder bedienbar, Weiterspielen bleibt ein eigenes Thema.
- **Abspielen einer leeren Auswahl erzeugte einen Serverfehler.** Schickte die App eine leere Titelliste oder eine Startposition, die es nicht gibt, antwortete die Box mit einem allgemeinen Fehler. Jetzt kommt eine klare Meldung. Die gleiche Lücke in der Nachbar-Funktion („Ordner ab Position abspielen") ist mit behoben. Die Wiedergabe-Funktionen bleiben bewusst ohne PIN erreichbar — Kinder sollen Musik hören können, ohne sich anzumelden; ein Test hält das jetzt fest, damit es niemand versehentlich zusperrt.
- **Eine fremde oder sehr alte Sicherungsdatei konnte Eltern aussperren.** Beim Einspielen übernahm die Box jede Einstellung, die in der Datei stand — auch solche, die nie über die App gesetzt werden können, etwa die gespeicherte PIN oder den Zustand „Einrichtung abgeschlossen". Eine manipulierte Datei konnte damit die PIN austauschen oder den Rücksetz-Schutz aushebeln. Jetzt übernimmt die Box nur Einstellungen, die sie auch über die App annimmt, geprüft mit denselben Regeln, plus das, was der Einrichtungs-Assistent über die eigene Hardware gelernt hat (Tasten-Belegung, Bewegungssensor) — damit eine Sicherung auf derselben Box nicht still die Kalibrierung verliert. Übergangene Einstellungen werden gezählt und protokolliert, nicht stillschweigend verschluckt.
- **Sicherheitslücke: Die Rechte-Trennung auf der Box war unvollständig.** Die wenigen Hilfsprogramme, die die Box mit Systemrechten ausführt, lagen im selben Ordner wie der App-Code — und diesen Ordner tauscht die Box bei einem Update selbst aus, gehört also dem App-Benutzer. Wer auf irgendeinem Weg in diesen Ordner schreiben konnte, bekam damit die volle Kontrolle über die Box; die ansonsten streng begrenzten Systemrechte waren dadurch wirkungslos. Jetzt liegen diese Hilfsprogramme und die Startdateien der Dienste getrennt davon, in einem Bereich, den nur das Betriebssystem selbst ändern kann, und ein Update holt sie sich eigenständig aus dem offiziellen Projekt statt aus dem Ordner auf der Box. **Boxen, die mit einem älteren Abbild aufgesetzt wurden, bitte mit einem neuen Abbild neu aufsetzen** — ein nachträglicher Umbau der Rechte auf einer laufenden Box ist nicht vorgesehen.
- **Box konnte nach einem Update in eine Startschleife geraten.** Wer zwei Playlisten besitzt, die sich nur in der Groß- und Kleinschreibung unterscheiden (etwa „Mix" und „mix"), bekam beim Start eine Datenbank-Änderung, die nicht durchlaufen konnte — der Dienst brach ab, wurde vom System neu gestartet, brach wieder ab. Die Box wäre nicht mehr hochgekommen. Jetzt läuft sie weiter, behält beide Playlisten unangetastet und schreibt einen Hinweis ins Protokoll, dass eine davon umbenannt werden sollte.
- **Sicherheitslücke: Fremde im Heimnetz konnten die Box zurücksetzen.** Wer bei der Einrichtung keine Experten-PIN vergeben hat — das ist erlaubt und wohl der Normalfall —, hatte eine Box, die jedes Gerät im WLAN ohne Anmeldung auf Werkseinstellung zurücksetzen konnte. Danach gab die Box das Passwort des Notfall-WLANs im Klartext heraus und vergab nach dem nächsten Start die Experten-Rechte an jeden im Netz (Herunterfahren, Update, Sicherung einspielen). Ursache: die Abfrage hing an „ist eine Experten-PIN gesetzt?" statt am Abschluss der Einrichtung. Jetzt gilt: solange die Einrichtung läuft, bleibt der Rücksetz-Weg als Rettungsanker offen; sobald sie abgeschlossen ist, braucht er eine PIN. **Wenn deine Box ohne Experten-PIN läuft und am Netz hing, behandle das Notfall-WLAN-Passwort als verraten und vergib ein neues.**
- **Sicherheitslücke: Die PIN-Sperre ließ sich umgehen.** Die Box erkannte das anfragende Gerät an einer Angabe, die der Anfragende selbst frei wählen durfte. Damit konnte jemand bei jedem Versuch eine neue Identität behaupten und die Sperre nach fünf Fehleingaben beliebig oft umgehen — also die vierstellige PIN durchprobieren. Nebenwirkung: pro erfundener Identität legte die Box einen Zähler im Speicher an, was auf der kleinen Box (512 MB) auch den Arbeitsspeicher füllen konnte. Jetzt zählt nur die Angabe, die der Webserver der Box selbst einsetzt.
- **Das Einrichtungs-WLAN kam nach einem Fehlversuch nicht immer zurück — ohne jede Meldung.** Zwei Ursachen: (1) Nach drei vergeblichen Startversuchen meldete die Box „Einrichtungs-WLAN läuft", obwohl das Funkmodul abgeschaltet war. (2) Hatte die Box beim Hochfahren schon ein Heim-WLAN (also beim erneuten Einrichten), war der Wiederaufbau wirkungslos, weil der Dienst eine Boot-Markierung nicht löschen durfte und der Systemstart trotzdem „erfolgreich" meldete. In beiden Fällen stand die Familie vor einer Box, die nicht mehr erreichbar war, und im Protokoll stand nichts. Jetzt schlägt der Startversuch sichtbar fehl, die Markierung wird mit den nötigen Rechten entfernt, und die Box prüft nach dem Start nach, ob das Einrichtungs-WLAN wirklich läuft.
- **Einrichtung auf Handys mit Aussparung: „Weiter" war nicht erreichbar.** Der Abstand zur Kamera-Aussparung wurde doppelt gerechnet, dadurch war die Seite höher als der Platz und der Knopf rutschte unten aus dem Bild.
- **Sicherung wiederherstellen fragt jetzt nach — und meldet Fehler.** Vorher genügte die Auswahl der Datei: alle Figuren-Zuordnungen und Einstellungen wurden sofort überschrieben, ohne Rückfrage. Ging dabei etwas schief, passierte sichtbar gar nichts. Jetzt gibt es eine klare Rückfrage vorher und eine verständliche Meldung, wenn die Datei nicht gelesen werden kann.
- **Das Passwort des Notfall-WLANs lässt sich markieren und kopieren.** Genau dort, wo die Familie es sich notieren soll, war Markieren appweit gesperrt. Gilt auch für den Netzwerk-Namen.
- **Notfall-WLAN-Schritt: Das Auge-Symbol schließt die Tastatur nicht mehr.** Derselbe Fehler war im WLAN-Schritt längst behoben, an dieser Stelle aber übersehen.
- **Kein toter Knopf mehr auf Android.** Der Verweis auf die WLAN-Einstellungen funktioniert nur auf dem iPhone; auf Android wurde er trotzdem angezeigt und tat beim Antippen nichts. Jetzt erscheint er nur dort, wo er wirkt.

- **Online-Weg im Setup-Wizard funktioniert jetzt.** Auf echter Hardware (Pi 3B+) scheiterte „Mit Heim-WLAN verbinden“ immer: Der Test lief, während das Setup-WLAN das einzige Funkmodul belegte, und fand dadurch kein passendes Gerät. Jetzt sammelt der Wizard nur Netzwerk und Passwort; am Ende („Verbinden und weiter“) schaltet die Box das Setup-WLAN kurz ab (etwa 20–30 Sekunden) und verbindet sich mit dem Heim-WLAN. Klappt das nicht, kommt „Tonado-Setup“ von selbst zurück und der Wizard zeigt den Grund. Ein Hinweistext vorab erklärt die kurze Unterbrechung. Neu: `POST /api/setup/wifi/switch` (läuft im Hintergrund) und `GET /api/setup/wifi/switch-result`; ein Absturz-Rückfall stellt das Setup-WLAN wieder her.
- **Nach dem Wechsel ins Heim-WLAN blieb der Wizard scheinbar hängen.** Die Seite wartete darauf, die Box unter `tonado.local` wiederzufinden — ein Android-Handy löst diesen Namen aus der Seite heraus aber nicht auf, also kam nie eine Antwort, obwohl die Einrichtung längst fertig war. Jetzt erscheint nach 45 Sekunden eine Hinweisseite: „Handy wieder mit dem Heim-WLAN verbinden", mit QR-Code und `tonado.local` zum Abtippen. (Am Handy noch nicht nachgeprüft.)
- **Setup-WLAN verschwand bei jedem Neustart des Dienstes.** Beim Beenden von `tonado.service` (Neustart, Absturz mit automatischem Neustart, Update) rief der Captive-Portal-Dienst immer `setup-ap.sh stop` auf und riss damit das von systemd gehaltene Setup-WLAN mit ab. Eltern waren bis zum nächsten Stromkreislauf ausgesperrt. Das Portal stoppt jetzt nur noch ein WLAN, das es selbst gestartet hat.
- **Setup-WLAN startete nach einem Neustart des WLAN-Dienstes unsichtbar.** Folgte der Start direkt auf einen Stopp (Dienst-Neustart, fehlgeschlagener Wechsel ins Heim-WLAN), riss der noch angehängte `wpa_supplicant` die Schnittstelle nach dem Start wieder herunter: hostapd meldete „AP-ENABLED“, `wlan0` stand aber auf DOWN. `setup-ap.sh` wartet jetzt, bis der Supplicant `wlan0` losgelassen hat, prüft den Link und startet bei Bedarf bis zu dreimal neu.
- **WLAN-Liste blieb leer.** Der Boot-Scan wartete nicht auf `wlan0`, und die Ergebnisdatei war nur für root lesbar (`0600`), der Dienst läuft aber als `pi`. Der Scan wartet jetzt auf das Gerät, wiederholt bei leerem Ergebnis und legt die Datei lesbar ab.
- **„WLAN-Profil konnte nicht angelegt werden“.** Dem Dienst fehlte die polkit-Berechtigung für NetworkManager (`40-tonado-networkmanager.rules`).
- **WLAN-Passwort zu kurz/zu lang:** klare Meldung („8 bis 63 Zeichen“) statt allgemeinem Fehler, schon im Formular geprüft.
- **WLAN-Schritt:** Nach Auswahl eines Netzes verschwindet das Namensfeld, das Passwortfeld bekommt den Fokus, Enter geht weiter, und das Auge-Symbol schließt die Bildschirmtastatur nicht mehr.
- **Versionsnummer im Paket stimmte nicht mit dem Release überein.** `pyproject.toml` und `web/package.json` standen nach `v0.4.1-beta` noch auf `0.4.0-beta`; App, Health-Endpoint und Update-Vergleich meldeten dadurch die alte Version. Beide stehen jetzt auf `0.4.1-beta`.

### Für Entwickler

- **Integritätsgrenze zwischen Dienst-Code und root-Code (K-6).** Die vier root-ausgeführten Helfer (`setup-ap.sh`, `apply-audio-overlay.sh`, `firstrun.sh`, `imager-wifi-probe.sh`) und die vier systemd-Units werden von beiden Installationswegen nach `/usr/local/lib/tonado/` bzw. `/etc/systemd/system/` kopiert (root:root), nicht mehr aus dem Checkout heraus ausgeführt oder dorthin symlinkt; `/opt` bleibt root-eigen, `/opt/tonado` gehört weiter dem Dienst-Benutzer (der Update-Pfad braucht das). Neu: `system/update-system.sh` — root-eigen, ohne Argumente, zieht einen eigenen Shallow-Clone vom offiziellen Remote und installiert daraus die root-Seite; `SystemService.apply_update` ruft es nach einem Update auf, wenn der Pull etwas unter `system/` verändert hat (Fehlschlag ist nicht fatal, wird protokolliert). `uninstall.sh` entfernt jetzt alle vier Units, das Helfer-Verzeichnis und die sudo-/polkit-Regeln. Der QEMU-Smoke-Test prüft Eigentümer und Pfade; `tests/test_system_integrity_boundary.py` hält die Grenze fest.
- **Pi-Image-Build: `gh release` zielt jetzt aufs Tonado-Repo (`GH_REPO`).** Der Upload-Step läuft im pi-gen-Arbeitsverzeichnis, dessen Git-Origin `RPi-Distro/pi-gen` ist — `gh release create/upload` zielte dadurch auf das fremde Repo, bekam `HTTP 403` und legte das Release nie an („release not found", Build rot trotz erfolgreich gebauter Images). Behoben: `GH_REPO: ${{ github.repository }}` im Upload- und Release-Notes-Step erzwingt das richtige Repo unabhängig vom Arbeitsverzeichnis.
- **QEMU-Smoke-Test: Check-Fehler behoben.** Unit-Check prüft Symlinks (`-L`), `cmdline.txt` wird von der gemounteten Boot-Partition gelesen, der redundante dnsmasq-Check ist entfallen, der `build-essential`-Check folgt keinen Symlinks mehr auf den Host. Die Checks meldeten vorher bei jedem Build fälschlich Fehler, obwohl das Image korrekt war.

## [0.4.1-beta] — 2026-06-11

Setup-Wizard-Umbau auf die Single-Radio-Realität plus die headless-Boot-Fixes, die das `v0.4.0-beta`-Image noch nicht enthielt. Der Wizard bekommt eine Offline-First-Gabelung, eine funktionierende WLAN-Liste (Boot-Scan-Cache + manuelle Eingabe) und echte Audio-Aktivierung; der Online-Abschluss schließt die Einrichtung jetzt wirklich ab. **Noch nicht auf echter Hardware re-validiert** — dieses Image ist die Grundlage für die nächste Headless-UAT.

### Hinzugefügt

- **Setup-Wizard: Offline-First-Gabelung.** Der WLAN-Schritt beginnt jetzt mit zwei gleichwertigen Wegen — „Mit Heim-WLAN verbinden" (für Radio, Podcasts, Updates) und „Ohne Internet nutzen" (Musik und Figuren laufen komplett offline). Der Offline-Weg überspringt WLAN-Suche, -Probe und QR-Wiederfinden: die Box macht das gesicherte Notfall-WLAN „Tonado" zu ihrem dauerhaften Netz und spannt es nach jedem Neustart selbst wieder auf (`captive_portal` owner=`offline`, ohne Timeout). Damit ist der frühere „Endlossuche am Ende"-Sackgassen-Effekt aufgelöst — Eltern ohne Heimnetz kommen sauber bis zum Abschluss. Backend: `POST /api/setup/complete` nimmt `{mode: "online"|"offline"}`, der Offline-Pfad setzt `wifi.offline_mode` + deaktiviert den Auto-Fallback-Monitor.
- **Setup-Wizard: WLAN-Liste aus Boot-Scan-Cache + immer sichtbare manuelle Eingabe.** Der WLAN-Chip der Box (CYW43455, Pi 3B+/4/5) kann nicht gleichzeitig einen Access-Point halten und nach Netzen suchen — im AP-Modus blieb die Liste darum leer. Jetzt scannt `imager-wifi-probe.sh` einmal beim Boot im Fenster vor dem Setup-AP (während `wlan0` noch frei ist) und legt das Ergebnis nach `/run/tonado/wifi-scan.json`; der Wizard zeigt diese echte Liste, ohne den AP zu stören. Daneben gibt es als gleichwertigen Weg immer eine manuelle Namens-Eingabe („Netz nicht dabei?"). `GET /api/setup/wifi/scan` liefert zusätzlich `source` + `scanned_at`.
- **Setup-Wizard: Audio-Ausgang wird tatsächlich aktiviert.** Die Auswahl eines I2S-DACs (HifiBerry) schrieb bisher nur den Config-Wert, lud aber kein Overlay — der Testton blieb stumm. Neu: `system/apply-audio-overlay.sh` aktiviert das passende `dtoverlay` in der `config.txt` (mit `dtparam=audio=on`-Konfliktbehandlung), und die Box startet am Ende der Einrichtung bei Bedarf einmal automatisch neu. Der Audio-Schritt weist beim Testton darauf hin, dass er bei einem DAC-Erststart oder Hardware-Wechsel erst nach diesem Neustart hörbar ist.

### Behoben

- **Setup-Wizard: Online-Abschluss schließt die Einrichtung jetzt wirklich ab.** Der Online-Weg finalisierte nur über `confirm-complete` (schrieb den `.setup-complete`-Marker), rief aber nie `wizard.complete_setup()` — die Box blieb intern „nicht fertig", der Auto-Fallback-Recovery-AP wurde nie gearmt und der Eltern-PIN serverseitig nicht erzwungen. Latent, weil bisher kein Headless-UAT bis zum Online-Abschluss kam (alle scheiterten vorher am Boot/AP). `confirm-complete` ist jetzt die einzige Online-Abschluss-Autorität: PIN-Gate zuerst (ohne Eltern-PIN wird nichts finalisiert, der Setup-AP bleibt oben), dann Marker + AP-Abbau, Monitor armen (wenn Auto-Fallback aktiv), Audio-Neustart zuletzt. Idempotent gegen den Fire-and-Forget-Doppelaufruf (Marker-409). Der Offline-Abschluss ist bei einem fehlgeschlagenen AP-Wechsel zudem erneut durchführbar statt mit `403` zu blockieren.
- **Setup-Wizard: WLAN-Suche überlebt Netznamen mit Doppelpunkt.** Das Boot-Scan-Parsing trennte die `nmcli`-Felder falsch (Bash-Pattern matchte `\:` nicht als Paar), sodass eine einzige Nachbar-SSID mit `:` ungültiges JSON erzeugte und die **komplette** gecachte Liste verworfen wurde. Behoben (korrektes Escaping von `\:` und `\\`), plus Härtung gegen Steuerzeichen in SSIDs und ein echter Parser-Test, der den Fehler nachweislich fängt (die alten Tests prüften nur den Skript-Text).

- **Headless-Boot: systemd-Deadlock in `firstrun.sh` entfernt.** `firstrun.service` ist `Before=ssh.service` geordnet, rief aber synchron `systemctl start ssh.service` von innen auf. Da ssh dadurch implizit `After=firstrun` ist, wartete der ssh-Start-Job auf firstruns Ende, während firstrun auf genau diesen Job wartete — zirkulärer Deadlock, der die gesamte systemd-Transaktion blockierte: `multi-user.target` wurde nie erreicht und der `tonado-ap`-Setup-AP nie gestartet (headless-unerreichbar). Maskiert hinter dem fehlenden Exec-Bit (vorher lief das Skript gar nicht erst) und erst auf echter Pi-3B+-Hardware sichtbar, nachdem `+x` es ausführbar machte. Behoben: firstrun ruft `ssh*` nicht mehr per `systemctl` auf — die `Before=`-Ordnung (jetzt inkl. `ssh.socket` gegen Socket-Activation) garantiert ohnehin, dass kein sshd vor den frisch erzeugten Host-Keys hochkommt; systemd startet ssh danach selbst. Deadlock-frei und intent-erhaltend.
- **Headless-Boot: Setup-WLAN „Tonado-Setup" erscheint wieder.** Die Runtime-Skripte unter `system/` (`firstrun.sh`, `imager-wifi-probe.sh`, `setup-ap.sh`) waren im Git-Index `100644` (kein Executable-Bit — Git unter Windows committet Shell-Skripte standardmäßig ohne `+x`). systemd `ExecStart` führt sie per absolutem Pfad aus, was das Bit zwingend braucht; ohne es brach jeder Boot-Service mit `203/EXEC permission denied` ab — `firstrun` (rfkill-Unblock) und der `tonado-ap`-Setup-AP starteten nie, die Box war headless komplett unerreichbar (und durch das zufällige First-User-Passwort ohne Recovery-Login). Behoben auf echter Pi-3B+-Hardware aufgedeckt (das geflashte Image headless gebootet, nicht nur Dev-Install). Fix dreischichtig: Executable-Bit im Git-Index gesetzt (`100755`), Stage 02 zieht `chmod +x /opt/tonado/system/*.sh` nach dem Clone belt-and-braces nach, und der qemu-Smoke-Test assertet das Exec-Bit der `ExecStart`-Ziele, damit es nie wieder still regressiert.

### Für Entwickler

- **Pi-Image-Build: BuildKit für den pi-gen-Container deaktiviert (`DOCKER_BUILDKIT=0`).** Der GitHub-Runner aktivierte BuildKit als Default, das die Plattform-Konsistenz von pi-gens `FROM i386/debian:bookworm` strikt prüft und den Build (armhf) mit `InvalidBaseImagePlatform` abbrach. Der klassische Builder erzwingt das nicht — der `v0.4.0-beta`-Tag-Build (Run 27330026900) scheiterte daran, derselbe Workflow lief am Vortag noch durch.
- **Pi-Image-Build: GitHub-Release wird idempotent angelegt.** Ein gepushter `v*`-Tag erzeugt kein Release-Objekt; der `gh release upload`-Step brach daher mit „release not found" ab (das Image selbst baute sauber, lag aber nur als Workflow-Artefakt vor). Der Build legt das (Pre-)Release jetzt race-tolerant an, bevor er die signierten Images anhängt.
- **Pi-Image-Build: zufälliges `FIRST_USER_PASS` gesetzt.** pi-gen bricht ab, wenn `DISABLE_FIRST_BOOT_USER_RENAME=1` (nötig gegen den headless-Konsolen-Prompt) ohne gesetztes Passwort läuft (arm64-Build-Abbruch). Der Workflow generiert jetzt ein zufälliges, pro-Build verworfenes Passwort (nie geloggt) — niemandem bekannt, also weder Konsolen- noch SSH-Passwort-Login nutzbar. (Backlog: SSH explizit Key-Only baken + `userconf.txt`-Pfad unter diesem Flag prüfen.)

## [0.4.0-beta] — 2026-06-11

Pi-Image-Welle: erstes flashbares Tonado-Image für nicht-technische Eltern. Build-Pipeline (pi-gen + signierte Release-Images), erste headless-Boot-Fixes (Access-Point-Konsolidierung auf einen Mechanismus, fehlende Image-Config-Schritte nachgezogen, dnsmasq-Konflikt behoben, WLAN-Funk entsperrt), neuer Wizard-Schritt fürs Notfall-WLAN und eine Eltern-Flash-Anleitung. **Hinweis:** Das `v0.4.0-beta`-Image enthielt die Boot-Fixes zum Headless-Start noch nicht — sie kamen mit `0.4.1-beta`. Der headless-Image-Pfad ist frisch gebaut und wird auf echter Hardware field-getestet — bis dahin bleibt der SSH-Install-Pfad die erprobte Route.

### Hinzugefügt

- **GitHub-Actions-Workflow `.github/workflows/pi-image.yml`.** Baut aus einem `v*`-Tag (oder per `workflow_dispatch`) automatisch flashbare Pi-Images mit pi-gen, signiert sie (SHA256 + cosign keyless + Build-Provenance) und hängt sie ans Release. Matrix arm64 (Pi 3B+/4/5) + armhf (Pi Zero W), `fail-fast: false`. Docht an die reale `stage-tonado` an: git-clone-im-Chroot via `TONADO_VERSION`/`TONADO_EXPECTED_SHA`, pi-gen auf Commit-SHA gepinnt. PR-Trigger baut den letzten Release-Tag als Stage-Regressionstest. Helper: `scripts/ci/qemu-smoke.sh` (Offline-Rootfs-Checks + best-effort QEMU-Boot) und `scripts/ci/release-notes.sh` (Flash-Anleitung + Prüfsummen idempotent ans Release). Der Workflow ist mit dem Tag-Build Run 27330026900 produktiv gelaufen.
- **pi-gen Stage `scripts/pi-gen-stage/stage-tonado/`.** Infrastruktur, um ein Tonado-Image lokal mit pi-gen zu bauen — 9 Stage-Dateien inkl. Package-Liste, systemd-Unit-Symlinks aus dem Repo, Boot-Overlays (SPI, I2C, OnOff SHIM), First-Boot-Service und Install-Marker. Vorbereitung auf flashbare Images für nicht-technische Eltern (Backlog Prio 3).
- **First-Boot-Service `firstrun.service` + `firstrun.sh`.** Läuft beim allerersten Start, rotiert SSH-Host-Keys vor `sshd`-Start, entsperrt den WLAN-Funk (rfkill) und setzt das WLAN-Land, richtet Git-Trust für den pi-User ein. Idempotent, markiert sich nach Erfolg als erledigt. (Das JWT-Secret erzeugt der Auth-Service selbst pro Gerät in der Datenbank — kein toter Datei-Schreibvorgang mehr.)
- **Imager-WLAN-Probe `imager-wifi-probe.service`.** Beim Boot prüft die Box bis zu 30 Sekunden lang, ob die im Raspberry Pi Imager hinterlegten WLAN-Daten tragen. Klappt’s: kein Setup-WLAN. Klappt’s nicht: Setup-WLAN geht auf, Eltern korrigieren per Browser ohne neu zu flashen.
- **Wizard-Schritt „Notfall-WLAN" (Recovery-Zugangsdaten).** Im Setup schlägt die Box einen Netzwerknamen (Default „Tonado") + ein starkes Passwort für das Ersatz-WLAN vor; Eltern können beides ändern und notieren (Kühlschrank). Dieses WLAN spannt die Box später selbst auf, wenn sie ihr bekanntes WLAN nicht mehr findet. Endpoints `GET`/`POST /api/setup/recovery-wifi`, gespeichert unter `captive_portal.ap_ssid`/`ap_password`.
- **Setup-Wizard-Abschluss mit QR-Code.** Beim letzten Schritt probiert die Box das Heim-WLAN-Passwort, während das Setup-WLAN noch steht (ein falsches Passwort sperrt die Eltern nicht aus). Stimmt es, baut die Box ihr Setup-WLAN ab; sobald das Handy ins Heim-WLAN gewechselt ist, findet die Seite die Box von selbst wieder (Polling), QR-Code als Handy-Fallback, iOS-Hinweise für Safari, gestufte Rückmeldungen nach 30 s / 60 s / 90 s, harter Stop nach 5 min.
- **API-Endpoints `POST /api/setup/test-wifi`, `POST /api/setup/confirm-complete`, `POST /api/setup/cancel-probe`.** Einmal-Token-Guard auf `confirm-complete`, 10-Versuch-Lockout gegen Brute-Force, Rate-Limit-Bucket `wifi_probe` (6/min).
- **Reset ohne Auth solange kein Experten-PIN existiert.** Wenn die Box mitten im Setup steckt und der User nicht weiterkommt, ist `/api/setup/reset` offen — verhindert, dass Eltern die Box durch einen Abbruch verloren sind.

### Verbessert

- **Access-Point-Pfad konsolidiert — eine Quelle für wlan0.** Vorher konkurrierten zwei AP-Implementierungen beim Boot um `wlan0` (das Bash-Skript `setup-ap.sh` und der Python-`CaptivePortalService`), was den headless-Eltern-Pfad des Pi-Images blockierte. Jetzt ist `setup-ap.sh` der einzige privilegierte Mechanismus: Setup-AP (offen, beim Boot via `tonado-ap.service start open`) und Recovery-AP (WPA2, zur Laufzeit via `CaptivePortalService`) gehen beide durch dieses eine Skript. Der `CaptivePortalService` läuft als unprivilegierter Nutzer und delegiert jede `wlan0`-Operation per `sudo -n setup-ap.sh`. WLAN-Land `DE` wird in der hostapd-Config gesetzt (sonst bleibt der Funk rfkill-gesperrt), Configs liegen in `/run` statt `/tmp`, und `wlan0` ist nur noch dynamisch unmanaged (solange der AP läuft) statt über eine statische NetworkManager-Drop-in-Datei.
- **sudoers.d/tonado angepasst** an die AP-Konsolidierung: Recovery-AP-Steuerung (`setup-ap.sh start secured`/`stop`) und Setup-AP-Teardown (`systemctl stop/disable tonado-ap`). Die nicht mehr benötigten `nmcli general reload`- und `rm`-Rechte für die Unmanaged-Config sind entfallen.
- **CSP und CORS im Setup-Modus aufgelockert.** Nur solange die Ersteinrichtung offen ist, darf der Browser quer über die Setup-WLAN- und mDNS-Adressen gehen; sobald `.setup-complete` existiert, greift wieder die strenge Policy.
- **pi-gen-Stage repliziert jetzt alle netzwerkfreien `install.sh`-Schritte.** Eine neue Substage `03-tonado-config` schreibt zur Bake-Time die nginx-Site (inkl. Captive-Portal-Auto-Open-Antworten für Android/iOS/Windows), `mpd.conf`, das sudoers-Drop-in (visudo-validiert), das `i2c-dev`-Modul (sonst Gyro + PN532 tot), das WLAN-Land `DE`, das journald-Limit (30 MB, SD-Schonung), deaktiviert Bluetooth/triggerhappy/ModemManager und `ipv6` — und leert `machine-id` + SSH-Host-Keys, damit nicht alle Geräte dieselbe Identität teilen. Vorher fehlten diese Schritte im Image, weshalb der headless-Boot scheiterte (nginx-Default-Seite, MPD ohne Config, kein sudo, SPI/I2C aus).
- **Pre-Commit-Hook fängt 0-Byte-Müll-Dateien im Repo-Root.** Shell-Fragment-Artefakte (Klammern, Python-Literals) landen nicht mehr versehentlich im Commit. Bypass via `SKIP_JUNK_CHECK=1`.

### Behoben

- **Headless-Boot des Pi-Images bis zum Setup-WLAN.** Eine Kette von Image-Bugs verhinderte, dass eine frisch geflashte Box ohne Monitor/Tastatur bis zum Setup-WLAN durchbootete:
  - **Doppelter Konsolen-Prompt:** `DISABLE_FIRST_BOOT_USER_RENAME=1` im Build-Workflow — sonst verlangt Bookworm interaktiv eine Benutzeranlage auf der Konsole (headless ein Totalausfall).
  - **WLAN-Funk gesperrt:** WLAN-Land wird jetzt gesetzt (Bake-Time + rfkill-Entsperrung beim First-Boot) — ohne Regulierungs-Land bleibt der Funk rfkill-gesperrt und der Setup-AP startet nie.
  - **dnsmasq-Konflikt:** Der mitgelieferte `dnsmasq.service` wird maskiert — sonst belegt er Port 53 und die eigene Captive-Portal-dnsmasq-Instanz bekommt keinen Socket → Setup-WLAN ohne DHCP, Handy ohne IP.
  - **Fehlende Pakete:** `rfkill`, `iw`, `wireless-tools`, `spi-tools` ergänzt — die Boot-Skripte brauchen sie.
  - **Ausführbar-Bit:** Der Build setzt `+x` auf alle Stage- und `system/`-Skripte (Windows-Checkout verliert es, sonst überspringt pi-gen die Hooks stumm).
- **Build-Schutz gegen versehentlich mitgepackte `tonado.db`.** Ein blockierender CI-Schritt (`scripts/ci/assert-no-baked-db.sh`) bricht den Image-Build ab, falls eine SQLite-DB ins Image geriete — sonst teilten alle Geräte denselben Auth-Zustand/JWT-Secret.
- **Notfall-WLAN-Wizard-Härtung (aus Mehr-Perspektiven-Review).** Doppeltes Speichern beim Übernehmen verhindert; ein fehlgeschlagener „Neues Passwort vorschlagen"-Klick zeigt jetzt einen Hinweis statt still zu scheitern; Passwort-Obergrenze (63 Zeichen) auch im Frontend gespiegelt; SSID-Feld meldet Leereingabe an Screenreader. Der Wizard-Reset (`/api/setup/reset`) setzt jetzt auch die WLAN-Test-Sperre zurück — sonst blieb ein ausgesperrter Elternteil nach dem Reset bis zum Neustart gesperrt. `/api/setup/complete` stellt sicher, dass ein Recovery-Passwort existiert (Notfall-WLAN bleibt erreichbar, auch falls der Schritt umgangen wurde).
- **Eltern-Doku präzisiert.** `flashen.md` nennt die Mindestlänge (10 Zeichen) des Notfall-WLAN-Passworts und den vorausgefüllten Vorschlag; `ERSTE-SCHRITTE.md` korrigiert die Einrichtungs-Adresse (`http://192.168.4.1` statt `tonado.local`) und die PIN-Länge (vier Ziffern).
- **Gesundheits-Endpoint-Test auf aktuelle Version synchronisiert** (stand noch auf `0.2.1-alpha`).
- **README-Versionsangabe korrigiert.** Badge und Status-Zeile standen noch auf `0.3.0-beta`, obwohl `0.3.1-beta` ausgeliefert ist.

### Für Entwickler

- **Versions-Konsistenz-Test (`tests/test_version_consistency.py`).** `pyproject.toml` ist die einzige Quelle; der Test prüft `web/package.json`, README-Badge und README-Status-Zeile dagegen. Schlägt fehl, wenn ein Release-Bump eine Referenz vergisst.
- **Health-Endpoint-Test entkoppelt.** `tests/test_api.py` vergleicht jetzt gegen die zur Laufzeit gelesene `VERSION` statt gegen einen hartkodierten String — kein manuelles Nachziehen pro Bump mehr.

## [0.3.1-beta] — 2026-04-23

Update-Härtungs-Welle: Auto-Update-Pfad wird zuverlässig, vier Sicherheits-Findings geschlossen, inline Progress-UI im Update-Dialog.

### Wichtig beim Upgrade von 0.3.0-beta

Diese Version behebt einen Bug im Auto-Update-Pfad, der genau in 0.3.0-beta steckt. Das heißt: der Weg „in der App auf Nach Updates suchen klicken und installieren" kann auf einem Pi Zero W oder frisch aufgesetzten Pi 3B+ noch stolpern, weil er die alte (fehlerhafte) Update-Pipeline durchläuft.

**Einmaliger Umweg:** Per SSH auf die Box, dann

```bash
curl -sSL https://raw.githubusercontent.com/t13gazh/tonado/main/system/install.sh | sudo bash
```

Danach läuft „Nach Updates suchen" zuverlässig aus der App — für alle weiteren Updates reicht der App-Weg.

Wer bereits auf Pi 4 / Pi 5 oder einem Pi 3B+ mit gecachten Python-Wheels ist, kann das Update über die App versuchen; klappt es dort nicht sauber, deckt der SSH-Weg oben dasselbe ab.

### Behoben

- **Auto-Update auf dem Pi bleibt nicht mehr stecken.** Bei großen Installationen lief der Update-Versuch vorher still in einen Rollback, der Status blieb unklar. Der Update-Dialog zeigt jetzt live: „Wird installiert → Neustart → Prüfung → Auf vX.Y.Z aktualisiert". Bei „Box antwortet noch nicht" gibt es zwei klare Optionen: Seite neu laden oder erneut versuchen. „Box ist bereits aktuell" meldet sich explizit statt stummer Bestätigung.
- **Update-Check schont die SD-Karte.** „Nach Updates suchen" ist auf 6 Versuche pro Minute begrenzt — reicht für normales Nutzen, blockiert automatische Schleifen.
- **Browser-Cache hält Update-Status nicht mehr fest.** Nach einer Update-Installation sieht man den neuen Stand sofort, kein manuelles „Cache leeren" mehr nötig.

### Sicherheit

- **Box läuft mit minimalen Root-Rechten.** Das Install-Script legt jetzt eine exakte sudo-Regel für nur drei Kommandos an (Neustart, Herunterfahren, Reboot) und entfernt die Raspberry-Pi-Standard-Pauschalregel. Der interne API-Port ist nur noch lokal auf der Box erreichbar, der Zugang läuft ausschließlich über den Web-Server.

### Für Entwickler

- `core/services/system_service.py::_apply_update_unlocked`: pip `async_run(timeout=600)`, HEAD-Bewegung per `rev-parse` verifiziert (`no_changes`-Shortcut), rc-Checks auf reset/clean/pull, strukturiertes Logging an jedem Hauptschritt, `new_commit_hash` in der Apply-Response damit der Client pollen kann.
- `core/utils/subprocess.py`: `await proc.wait()` nach `proc.kill()` bei Timeout — vermeidet Zombie-PIDs auf Pi Zero W.
- `core/utils/rate_limit.py`: Dedizierter 6/min-Bucket für `/api/system/update/check` vor dem `_SAFE_METHODS`-Exempt, Trailing-Slash-Normalisierung (`path.rstrip("/")`), 429-Body lokalisiert.
- `core/routers/system.py`: Custom `APIRoute`-Klasse stempelt `Cache-Control: no-store, no-cache, must-revalidate` auch auf `HTTPException`-Pfaden. Angewendet auf `/info`, `/health`, `/update/check`, `/update/apply`.
- `system/install.sh` + `system/sudoers.d/tonado`: Visudo-validierter Drop-in mit exakten `/usr/bin/systemctl`, `/usr/sbin/shutdown`, `/usr/sbin/reboot`-Pfaden (Bookworm-usrmerge), Platzhalter `%TONADO_USER%` via `sed` gefüllt. `/etc/sudoers.d/010_pi-nopasswd` wird nach erfolgreicher Validierung entfernt.
- `system/tonado.service` + `system/install.sh`: Uvicorn bindet auf `127.0.0.1:8080`; Nginx-Upstream unverändert.
- Frontend: Phase-basierter Update-State, Poll auf `/api/system/info`, `AbortSignal.timeout(3000)` pro Request, `onDestroy`-Cleanup mit Timer-Refs und `componentAlive`-Flag, ARIA-Live-Region, 429-Handler in `api.ts`, 7 neue i18n-Keys DE/EN.
- Tests: 9 neue Backend-Cases (pip-Timeout-Rollback, Already-up-to-date, Pre-Pull-Reset-Abort, Rollback-Reset-Log, Rate-Limit-Bucket, Per-IP-Isolation, Polling-GET-Exempt, no-store auf 403, Trailing-Slash-Bucket). Gesamt: 411 grün.

## [0.3.0-beta] — 2026-04-22

Erste Beta — aus der Alpha-Linie promoviert, nachdem Pi 3B+ und Pi Zero W auf frischer Hardware live verifiziert sind, 398 Backend-Tests grün sind und die wichtigsten UX-Polishs + Konsistenz-Fixes drin sind.

### Was du merkst

- Sleep-Timer zeigt die Restzeit direkt im Player, plus Verlängern um 5 oder 10 Minuten.
- Cover-Bilder in Player und Bibliothek — aus den Musik-Dateien oder aus einer cover.jpg im Ordner.
- Suche in der Bibliothek: ein Feld findet über Ordner, Radio, Podcasts und Playlisten gleichzeitig.
- Browser-Audio bleibt beim Figuren-Wechsel stabil, kein Abbrechen mehr bei jedem Stream.
- PIN-Eingabe im Setup mit vier einzelnen Ziffern-Boxen, springt automatisch zur nächsten Zeile.
- Hilfe-Taste in jedem Setup-Schritt mit Tipps fürs Troubleshooting.
- WLAN-Rettung: fällt dein Heim-WLAN länger aus, öffnet die Box automatisch ihren Einrichtungs-Modus mit QR-Code.
- Figuren-Löschen nur noch im aufgeklappten Detail — kein versehentliches Tippen mehr auf der Kachel.
- Einheitliches Aussehen bei Fehlermeldungen, Auswahl-Leisten und Schaltern in allen Einstellungen.

Deine Figuren, Einstellungen und Musik bleiben beim Update erhalten.

### Für Entwickler

Detaillierte Änderungs-Historie zwischen v0.2.1-alpha und v0.3.0-beta: siehe Git-Commits (`git log v0.2.1-alpha..v0.3.0-beta --oneline`). Das vorherige, ausführliche Release-Notes-Format war zu Dev-lastig für den Update-Dialog und wurde mit v0.3.0-beta auf `WAS-IST-NEU.md` als primäre Quelle umgestellt.


## [0.2.1-alpha] — 2026-04-08

### Hinzugefügt

- **OnOff SHIM:** Sauberes Ein-/Ausschalten per Taster. Kernel-Overlays für GPIO 17 (Button) und GPIO 4 (Power-Off). Wird vom Install-Script automatisch konfiguriert.

### Verbessert

- **Update-Dialog:** Zeigt jetzt verständliche Änderungsübersicht statt technischer Commit-Hashes. Bei fehlenden Changelog-Einträgen werden Commit-Beschreibungen als Fallback angezeigt.
- **Backup-Export:** Nutzt jetzt Auth-Token (behebt 403-Fehler wenn Eltern-PIN gesetzt ist).
- **Backup-Version:** Dynamisch aus pyproject.toml statt fest auf "0.1.0".

## [0.2.0-alpha] — 2026-04-08

### Hinzugefügt

- **Bibliothek-Schutz:** Upload, Ordner erstellen und Löschen erfordern Eltern-PIN (wenn gesetzt). Login-Sheet erscheint inline bei geschützten Aktionen.
- **Auth-Store:** Automatischer Logout nach 5 Minuten Inaktivität.
- **Spezifische Upload-Fehler:** Zu große Dateien (413) und fehlende Berechtigung (403) werden klar benannt.
- **CHANGELOG.md:** Eingeführt ab diesem Release.

### Behoben

- **RFID-Erkennung:** RC522 Receiver Gain auf 33 dB erhöht (Chip-Default 18 dB war zu niedrig für zuverlässige Kartenlesung).
- **Startup-Reihenfolge:** PlaybackDispatcher wird vor Service-Start registriert — erste Karte nach dem Booten wird jetzt erkannt.
- **Nginx Upload-Limit:** Von 1 MB auf 500 MB erhöht (Audio-Dateien wurden beim Upload abgelehnt).
- **Install-Script:** Schritt-Nummerierung korrigiert (1/11 durchgängig).

## [0.1.0-alpha] — 2026-03-28

Erster funktionsfähiger Release. Alle 8 Meilenstein-1-Phasen implementiert.

### Enthalten

- Player mit MPD-Steuerung, Cover Art, Fortschrittsanzeige
- Bibliothek: Ordner, Internetradio, Podcasts, Playlisten
- Figuren-Wizard: RFID-Karte scannen und Inhalt zuweisen
- Eltern-Einstellungen: PIN, Lautstärkelimit, Sleep-Timer mit Fade-Out
- Hardware-Erkennung: RC522 (SPI), PN532 (I2C), USB-RFID-Reader
- Gesten-Steuerung: Kippen, Schütteln (MPU6050)
- GPIO-Button-Erkennung: Interaktiver Scan
- Setup-Wizard: 6 Schritte, Re-Run-sicher
- PWA: Service Worker, Offline-Cache, Homescreen-fähig
- Auto-Updates, Backup/Restore, OverlayFS-Vorbereitung
- 113 Backend-Tests, 1.3 MB Frontend (ungezippt)

[Unreleased]: https://github.com/t13gazh/tonado/compare/v0.4.1-beta...HEAD
[0.4.1-beta]: https://github.com/t13gazh/tonado/compare/v0.4.0-beta...v0.4.1-beta
[0.4.0-beta]: https://github.com/t13gazh/tonado/compare/v0.3.1-beta...v0.4.0-beta
[0.3.1-beta]: https://github.com/t13gazh/tonado/compare/v0.3.0-beta...v0.3.1-beta
[0.3.0-beta]: https://github.com/t13gazh/tonado/compare/v0.2.1-alpha...v0.3.0-beta
[0.2.1-alpha]: https://github.com/t13gazh/tonado/compare/v0.2.0-alpha...v0.2.1-alpha
[0.2.0-alpha]: https://github.com/t13gazh/tonado/releases/tag/v0.2.0-alpha
