# Häufige Fragen

Kurze Antworten auf die Fragen, die sich Eltern meistens als Erstes stellen. Länger im Detail: siehe [Was Tonado kann](features.md).

## Kann mein Kind die App bedienen?

Das entscheidest du. Gedacht ist die App für dich: Musik verwalten, Figuren einrichten, Grenzen setzen. Dein Kind bedient die Box im Alltag mit Figuren — auflegen startet die Musik, wegnehmen lässt die Musik weiterspielen oder pausiert sie, je nachdem, was du eingestellt hast. Tasten für Lautstärke und Skip liegen optional direkt an der Box.

Ob und ab wann dein Kind auch die App benutzen darf, hängt vom Alter und von euch ab. Die Bereiche mit Einstellungen sind mit deiner **PIN** gesichert, sodass die Box auch dann nicht verstellt wird, wenn dein Kind das Handy in die Hand nimmt.

## Muss ich Updates manuell machen?

Nein, aber du stößt sie an. In den Einstellungen tippst du auf **Nach Updates suchen** — wenn es ein Update gibt, bekommst du eine kurze Änderungsübersicht und kannst in Ruhe entscheiden. Empfohlen, aber kein Zwang. Details in der [Update-Anleitung](UPDATE.md).

## Was passiert, wenn das WLAN ausfällt?

Deine lokale Musik spielt weiter. Nur Internetradio und Podcasts brauchen Netz — die sind dann vorübergehend aus. Die Box selbst läuft normal weiter und reagiert auf Figuren wie sonst auch.

## Geht das auch komplett ohne Internet?

Ja. Bei der Einrichtung kannst du **„Ohne Internet nutzen"** wählen: Die Box spannt dann dauerhaft ihr eigenes, gesichertes WLAN auf. Eigene Musik-Dateien und die Figuren-Funktion laufen komplett ohne Internet, weil sie direkt von der SD-Karte der Box kommen. Internetradio, Podcast-Folgen und Updates brauchen eine Verbindung. Einen **Offline-Schalter in der App** (Streaming-Features sichtbar deaktivieren) planen wir noch — siehe [Was bald dazu kommt](features.md#was-bald-dazu-kommt) und die [Roadmap](../fuer-entwickler/ROADMAP.md).

## Wie lade ich neue Musik hoch?

Musik liegt bei Tonado immer in einem Ordner — du legst also zuerst einen an. In der App die **Bibliothek** öffnen, auf **+ Neuer Ordner** tippen, einen Namen eingeben und **Speichern**. Dann den Ordner antippen, damit er sich aufklappt, und auf **Hochladen** tippen. Diesen Knopf gibt es nur im aufgeklappten Ordner. Jetzt eine oder mehrere Dateien vom Handy oder Computer auswählen, fertig. Für ein Hörspiel mit vielen Kapiteln legst du am besten einen eigenen Ordner an.

## Was, wenn mein Kind die Figur wegnimmt?

Das entscheidest du. In den Einstellungen gibt es zwei Modi:

- **Musik weiterspielen** (so ist die Box eingestellt, wenn du nichts änderst) — gut für Figuren, die fest im Halter stecken.
- **Musik pausieren** — gut für lose Karten, die beim Kippen der Box runterfallen.

Du findest die Einstellung unter **Figur wegnehmen**.

Legt dein Kind eine andere Figur auf, wechselt die Musik sofort — egal welcher Modus aktiv ist.

## Kann ich die Lautstärke begrenzen?

Ja. In den Eltern-Einstellungen gibt es eine **Maximale Lautstärke**. Auch wenn dein Kind den „lauter"-Knopf tausend Mal drückt, kommt nichts Lauteres als dein eingestellter Wert raus. Dazu kannst du eine **Lautstärke beim Start** festlegen, mit der die Box immer hochfährt.

## Ist das sicher?

Im Alltag ja, mit ehrlichen Grenzen:

- **Lokal und ohne Tonado-Konto:** Deine Musik, deine Einstellungen und die Figuren-Zuordnungen liegen nur auf der Box. Es gibt kein Abo-Konto und keine Datenübermittlung an uns. Ins Internet geht die Box nur für Radio und Podcasts (beim Start holt sie die Folgenlisten der Podcasts, beim Hören verbindet sie sich mit dem Sender) und wenn du ein Update anstößt (dann lädt sie es von GitHub). Alles Genaue steht auf der Seite [Datenschutz](datenschutz.md).
- **Eltern-PIN für Verwaltung:** Bibliothek, Figuren-Zuordnung und Einstellungen sind mit einer Eltern-PIN gesichert, vier Ziffern. Nach fünf falschen Eingaben ist die Anmeldung kurz gesperrt. System-Einstellungen haben zusätzlich eine Experten-PIN.
- **Abspielen ist offen:** Wer im selben Heim-WLAN ist, kann Musik starten, stoppen und die Lautstärke ändern, auch ohne PIN. Eine zu laute Einstellung wird auf die **Maximale Lautstärke** zurückgeregelt.
- **Beim Einrichten:** Solange du die Box einrichtest, ist das WLAN „Tonado-Setup" offen. Richte sie deshalb in einem Rutsch ein und nicht nebenbei.

## Was passiert, wenn die Box vom Netz getrennt wird?

Mit dem optionalen Ein-/Ausschalter (siehe Hardware-Anleitung) fährt die Box sauber herunter, wenn du den Knopf drückst. Ohne diesen Zusatz geht Stecker ziehen meistens gut: Deine Einstellungen und Figuren-Zuordnungen werden so gespeichert, dass ein plötzlicher Stromausfall sie nicht zerreißt. Eine Garantie ist das aber nicht — bei ganz unglücklichem Timing kann die Speicherkarte doch Schaden nehmen. Wir arbeiten noch an einem stärkeren Schutz dafür.

Mit dem Akku-Zusatz (PiSugar 3, ab der nächsten Version) spielt die Box weiter, wenn du den Stecker ziehst, und fährt bei leerem Akku von selbst sauber herunter.

Deshalb drei ruhige Empfehlungen: den Ein-/Ausschalter nachrüsten, wenn du magst; wenn du die Box bewusst ausschalten willst, sie vorher in den **Einstellungen** unter **System** mit **Box ausschalten** herunterfahren; und ab und zu eine Sicherung deiner Einstellungen anlegen (siehe [Sicherung](BACKUP.md)).

## Läuft die Box auch mit Akku?

Ja, mit dem Zusatz-Modul PiSugar 3 (ab der nächsten Version). Die App zeigt den Ladestand oben rechts. Wie lange eine Ladung reicht, haben wir noch nicht gemessen. Details in der [Hardware-Anleitung](../fuer-bastler/hardware.md#akku-optional).

## Was, wenn ich eine Figur verliere?

Der Inhalt ist an die Figur gebunden, nicht an eine Datei. Also: neue Karte oder Figur nehmen, sie der gleichen Musik zuordnen (in **Figuren → Neue Figur**) — und dein Kind hat sein Lieblings-Hörbuch wieder. Die alten Dateien auf der Box bleiben dabei erhalten.

## Noch eine Frage?

Für alles, was hier nicht steht:

- **[Was Tonado kann](features.md)** — der vollständige Überblick.
- **[GitHub Issues](https://github.com/t13gazh/tonado/issues)** — wir helfen gern und freuen uns über Feedback.
