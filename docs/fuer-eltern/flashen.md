# Tonado auf eine SD-Karte spielen

Du hast einen Raspberry Pi und eine leere SD-Karte und möchtest Tonado das erste Mal aufspielen? Das ist einfacher, als es klingt. Du überträgst dafür eine fertige Tonado-Datei auf die SD-Karte und startest die Box danach einmal — den Rest erledigt die Box selbst. Plane etwa eine Viertelstunde ein, das meiste davon ist Warten.

## 1. Was du brauchst

- Eine **SD-Karte** mit mindestens 8 GB. Alles, was vorher darauf war, wird gelöscht.
- Einen **SD-Kartenleser** an deinem Computer (viele Laptops haben einen eingebaut, sonst tut ein kleiner USB-Adapter).
- Den **Raspberry Pi** deiner Box — also die kleine Platine, die später in der Box steckt.
- Die **Tonado-Datei** zum Aufspielen. Sie heißt ungefähr `tonado-...-.img.xz` und du lädst sie von der Veröffentlichungs-Seite des Projekts herunter (siehe nächster Schritt).
- Das kostenlose Programm **„Raspberry Pi Imager"** auf deinem Computer. Es überträgt die Datei auf die SD-Karte. Du findest es unter [raspberrypi.com/software](https://www.raspberrypi.com/software/) für Windows, Mac und Linux.

## 2. Die Tonado-Datei herunterladen

1. Öffne die **Veröffentlichungs-Seite** von Tonado: [github.com/t13gazh/tonado/releases](https://github.com/t13gazh/tonado/releases).
2. Lade die Datei herunter, die zu deiner Box passt. Es gibt zwei Varianten:
   - eine für **neuere, schnellere** Raspberry Pis,
   - eine für den **kleinen, sparsamen** Raspberry Pi Zero W.

   Im Zweifel die Variante für dein eigenes Modell — auf der Platine steht meist, welcher Pi es ist.
3. Lege die heruntergeladene Datei `tonado-...-.img.xz` an einen Ort, den du wiederfindest (z.B. den Download-Ordner). Du musst sie **nicht** entpacken.

Falls auf der Seite eine kleine Prüfsumme angegeben ist, kannst du sie vergleichen — nötig ist das nicht, der „Raspberry Pi Imager" prüft die Datei beim Schreiben selbst.

## 3. Auf die SD-Karte spielen

1. Stecke die SD-Karte in den Kartenleser an deinem Computer.
2. Öffne den **„Raspberry Pi Imager"**.
3. Beim Betriebssystem ganz nach unten gehen und **„Eigenes Image wählen"** (englisch: „Use custom") antippen. Dann die heruntergeladene Datei `tonado-...-.img.xz` auswählen.
4. Als Ziel deine **SD-Karte** auswählen. Schau genau hin, dass es wirklich die SD-Karte ist und nicht versehentlich eine andere Festplatte.
5. **Wichtig — den Einrichtungs-Dialog gibt es hier nicht.** Bei einem eigenen Tonado-Image zeigt der Imager **keinen** Fragebogen für Benutzername, Passwort oder WLAN. Diesen Dialog kennst du vielleicht von den offiziellen Raspberry-Pi-Systemen — bei Tonado fehlt er **mit Absicht**. Du richtest Tonado später bequem über die App ein, nicht hier. Falls der Imager trotzdem fragt, ob er Einstellungen anpassen soll, wähle **„Nein, Einstellungen nicht anpassen"**.
6. Auf **Schreiben** tippen und bestätigen, dass die SD-Karte komplett überschrieben wird.
7. Warten, bis der Imager „fertig" meldet. Das dauert je nach Karte einige Minuten. Danach kannst du die SD-Karte auswerfen und herausnehmen.

## 4. Die Box zum ersten Mal starten

1. Stecke die fertige SD-Karte in den Raspberry Pi.
2. Schließe den Strom an.
3. Beim **allerersten Start** richtet sich die Box selbst ein — rechne mit ein bis zwei Minuten. Es kann sein, dass sie sich dabei einmal von selbst neu startet. Das ist normal, einfach abwarten.

Du hörst keinen Startton und siehst höchstens eine kleine Leuchte. Sobald die Box bereit ist, geht es am Handy weiter.

## 5. Mit dem Tonado-WLAN verbinden

Beim ersten Mal kennt die Box dein Heim-WLAN noch nicht. Darum spannt sie ein eigenes, kleines WLAN auf, über das du ihr alles Weitere mitteilst.

1. Öffne am Handy die **WLAN-Liste**.
2. Wähle das Netz **„Tonado-Setup"** aus.
3. Es ist **offen — kein Passwort nötig**. Das ist Absicht: Du hast ja noch keine Zugangsdaten, und gleich im Assistenten vergibst du selbst eine PIN.

**„Kein Internet"? Keine Sorge — das ist richtig so.**
Sobald du mit „Tonado-Setup" verbunden bist, warnt dein Handy meist: „Dieses WLAN hat keinen Internetzugang" und fragt, ob die Verbindung gehalten werden soll. Antworte mit **„Ja"** bzw. **„Verbindung behalten"** (bei Android). Auf dem iPhone tippe gegebenenfalls auf die entsprechende Benachrichtigung. Das ist völlig normal — die Box ist kein Internet-Router, sie öffnet nur ihre eigene Einrichtungs-Seite. **So kommst du zur Einrichtung:** Öffne den Browser und gib `http://192.168.4.1` ein (mit `http`, **nicht** `https`). Bei manchen Handys springt die Seite auch von selbst auf — verlass dich aber nicht darauf, auf Android-Handys bleibt sie meist aus.

## 6. Der Einrichtungs-Assistent

Jetzt führt dich die Box Schritt für Schritt durch die Einrichtung — **acht Schritte**, oben siehst du immer, wo du gerade bist:

1. **Hardware** — die Box schaut selbst, was bei ihr angeschlossen ist. Du musst nichts eintragen, nur weitertippen.
2. **WLAN** — hier kommt die wichtigste Frage (siehe gleich unten).
3. **Audio** — wo der Ton herauskommt, mit **Ton testen** zum Ausprobieren.
4. **Tasten** — falls Knöpfe an deiner Box sind, lernt sie sie hier. Sonst **Ohne Tasten fortfahren**.
5. **Figur** — deine erste Figur oder Karte: auflegen, dann Inhalt und Namen wählen. Geht auch später: **Später einrichten**.
6. **PIN** — die Eltern-PIN, Pflicht.
7. **Notfall-WLAN** — das Ersatz-Netz der Box, zum Aufschreiben.
8. **Fertig** — die Box wechselt in dein Heim-WLAN.

Im **WLAN**-Schritt fragt die Box zuerst, wie du sie nutzen willst:

- **„Mit Heim-WLAN verbinden"** — der übliche Weg. Die Box hängt sich in dein WLAN ein, dann funktionieren auch Radio, Podcasts und Updates.
- **„Ohne Internet nutzen"** — wenn du kein Heim-WLAN hast (oder bewusst keins nutzen willst). Dann spannt die Box dauerhaft ihr eigenes, gesichertes WLAN auf und ist immer darüber erreichbar. Hochgeladene Musik und Figuren laufen vollständig auch ohne Internet — nur Radio, Podcasts und Updates brauchen eine Internet-Verbindung. **Schreib dir den Netzwerknamen und das Passwort gut auf** — darüber erreichst du die Box später jedes Mal.

Danach fragt sie dich — je nach Wahl — nach:

- **Deinem Heim-WLAN** (nur beim Online-Weg) — du wählst es aus der Liste oder tippst den Namen von Hand ein und gibst das Passwort ein.
- **Dem Audio-Ausgang** — also wo der Ton herauskommt.
- **Einer Eltern-PIN** — vier Ziffern, die du zur Sicherheit zweimal eintippst und mit denen du später die Einstellungen schützt. Ohne diese PIN geht es nicht weiter. Eine zweite, strengere PIN für die System-Seiten ist freiwillig.
- **Einem Notfall-WLAN** — ein Netzwerkname und ein Passwort (mindestens 10 Zeichen), das die Box später selbst aufspannt, falls sie dein Heim-WLAN einmal nicht findet. Die Box füllt beides schon mit einem sicheren Vorschlag aus — du kannst ihn übernehmen oder ändern. **Schreib dir beides gut auf** (z.B. an den Kühlschrank) — du brauchst es nur im Notfall, dann aber sofort griffbereit.

Hast du den Online-Weg gewählt, schaltet die Box am Ende ihr Einrichtungs-WLAN ab und verbindet sich mit deinem Heim-WLAN. **Verbinde dann auch dein Handy wieder selbst mit dem Heim-WLAN** — die App findet die Box danach per QR-Code (oder über `tonado.local`) wieder. Hast du „Ohne Internet" gewählt, bleibst du einfach mit dem WLAN der Box verbunden.

Klappt der Wechsel nicht, holt die Box ihr Einrichtungs-WLAN **normalerweise** von selbst zurück und zeigt dir, was schiefgelaufen ist. Verlass dich aber nicht darauf: Es kann passieren, dass danach gar kein Netz der Box mehr auftaucht. Dann hilft immer das Gleiche — Stecker ziehen, zehn Sekunden warten, wieder einstecken. Danach ist „Tonado-Setup" wieder da und du kannst es erneut versuchen.

Noch ein Hinweis zum WLAN-Passwort: Tippst du es zehnmal hintereinander falsch, macht die Box aus Sicherheitsgründen Schluss und bittet dich um einen Neustart. Auch das löst du mit Stecker ziehen und wieder einstecken.

Mehr zu den ersten Schritten mit der fertig eingerichteten Box findest du unter **[Erste Schritte](ERSTE-SCHRITTE.md)**.

## Klappt nicht?

**Das WLAN „Tonado-Setup" taucht nicht auf.**
Warte ein bis zwei Minuten länger und aktualisiere die WLAN-Liste am Handy. Hilft das nicht: Stecker kurz ziehen, wieder anschließen und erneut versuchen.

**Die Einrichtungs-Seite öffnet sich nicht von selbst.**
Öffne den Browser am Handy und gib `http://192.168.4.1` ein (mit `http`, nicht `https`).

Weitere Antworten findest du in den **[Häufigen Fragen](FAQ.md)**.
