# Backlog

Was als Nächstes geplant ist, grob nach Reihenfolge. Erledigtes steht im [CHANGELOG](CHANGELOG.md), die große Linie in der [Roadmap](docs/fuer-entwickler/ROADMAP.md). Ideen und Wünsche gern als [Issue](https://github.com/t13gazh/tonado/issues).

**Leitlinie:** So einfach wie möglich. Kein überladenes UI. Jede Entscheidung misst sich an der Frage: „Würde ein nicht-technischer Elternteil das hinbekommen?"

## Als Nächstes — die Welle bis zur Veröffentlichung

**Festgelegt am 2026-12-17 (PO).** Ziel ist ein Beta-Image, das man guten Gewissens veröffentlichen kann; weiterentwickelt wird danach über den Zweig `release`, ohne neues Image. Die letzten Durchläufe (Flashen → Ersteinrichtung → Update) liefen am Gerät rund durch, das Erlebnis trägt.

Die Reihenfolge ist bewusst so gewählt: zuerst, was einen fremden Nutzer am Reinkommen hindert, dann, was ihn nach einem misslungenen Update rettet, und zum Schluss der teure Hardware-Durchlauf — als Abnahme auf genau dem Stand, der ins Image geht. Wer früher prüft, prüft einen Stand, den es danach nicht mehr gibt.

**1. Android zeigt im Einrichtungs-WLAN keine Meldung „Im WLAN anmelden" — erst messen, dann bauen**

Am Gerät bestätigt (2026-12-17): Die Einrichtungsseite ist nur über die von Hand eingegebene Adresse erreichbar. Wichtig dabei — **der naheliegende Fix ist längst gebaut:** Die pi-gen-Stufe `03-tonado-config` beantwortet `/generate_204` und `/gen_204` mit einem 302 auf das Portal, dnsmasq löst jeden Namen auf `192.168.4.1` auf, Windows (`connecttest.txt`, `ncsi.txt`) und Apple (`hotspot-detect.html`) sind ebenfalls bedient. Android tut trotzdem nichts. Die Vermutung „die private Adresse ist der Grund" ist damit eine von mehreren und unbelegt.

- Erster Schritt ist eine Messung, kein Umbau: Handy ins Einrichtungs-WLAN, danach das nginx-Zugriffsprotokoll lesen. Dann steht fest, **welche** Adresse das Handy anfragt und was es zurückbekommt.
- Zweiter Verdacht, den dieselbe Messung mitprüft: Android fragt parallel über HTTPS. Auf Port 443 hört niemand, und „Verbindung abgelehnt" wertet Android möglicherweise anders als eine Zeitüberschreitung.
- DHCP-Option 114 (ab Android 11) verlangt HTTPS — also ein Zertifikat, dem ein fremdes Handy im Einrichtungs-WLAN nicht traut. Kein naheliegender Weg.
- **Zeitbudget: ein Abend.** Kommt dabei keine Ursache heraus, bleibt die Umgehung der Normalfall und wird als solcher behandelt: Die Box sagt die Adresse über den Lautsprecher an (das ist der Weg, der gar kein Netz braucht), und die Flash-Anleitung nennt sie. Beides steht bereits.

**2. Webserver liefert fehlende Dateien unter `/_app/` als Fehler 404 statt der Startseite**

`location /_app/ { try_files $uri =404; }`. Heute bekommt ein Gerät, das mitten in einem Update eine Datei anfragt, die Startseite mit Status 200 als Skript geliefert. Der Service Worker speichert das seit 0.4.9 nicht mehr, die Ursache bleibt. Die Zeile gehört an drei Stellen: `system/install.sh`, die pi-gen-Stufe `03-tonado-config` und den Update-Weg für Systemdateien. Image-Thema, kein Hotfix.

**Gebaut auf `fix/nginx-app-assets` (2026-12-17), gemergt am 2026-12-18.** Statt die Zeile dreimal zu pflegen, gibt es die Seite jetzt einmal als `system/nginx/tonado.conf`; die drei Wege installieren diese Datei. Beim Zusammenführen kam heraus, dass die beiden Here-Dokumente längst auseinandergelaufen waren: Die Antworten auf die Verbindungsprüfung von Android, Windows und Apple standen **nur** im Image — eine Skript-Installation öffnete ihr Portal nie von selbst. Neu ist außerdem, dass `update-system.sh` die Seite überhaupt pflegt (bisher kam eine Korrektur nur mit einem neuen Image); hält sie `nginx -t` nicht stand, wird die vorherige zurückgelegt. Belegt: 8 Tests, davon zwei mit echtem Ablauf des Update-Abschnitts, alle gegen vier Mutationen gegengeprüft; dazu zwei neue Prüfungen am gebauten Abbild in `scripts/ci/qemu-smoke.sh`. Am Gerät bestanden (2026-12-18): `nginx -t` auf echtem Bookworm, fehlende Datei antwortet 404.

**3. Rollback, wenn die Box nach einem Update nicht mehr startet**

**Abgegrenzter Fall (PO 2026-12-17):** Gemeint ist der Fall, dass ein Update sauber eingespielt wird und der Dienst danach nicht mehr hochkommt. Ein Update, das schon beim Einspielen scheitert, geht bereits heute zurück. Eine Box, die gar nicht mehr durchbootet, ist ein anderes Thema (Watchdog) und steht unter „Technische Schulden" — hier nicht mitbauen.

Weg: letzte funktionierende Version merken und nach mehreren Fehlstarts dorthin zurückgehen. Braucht eine Systemdatei, also Image-Thema. **Vor dem 1.0-Image.**

**Gebaut auf `feat/update-rollback` (2026-12-17), gemergt am 2026-12-18.** Drei Teile: Die App schreibt vor dem Neustart den bisherigen Commit nach `/opt/tonado/.update-pending` und löscht ihn nach 120 s Betrieb wieder; `tonado.service` bekommt ein Startlimit (5 Starts in 300 s) und `OnFailure=tonado-rollback.service`; `system/rollback.sh` setzt den Checkout zurück und startet den Dienst wieder. Belegt: 755 Tests grün, davon 19 neue — das Skript läuft dabei echt gegen ein Wegwerf-Repo. Am Gerät bestanden (2026-12-18): kaputte Fassung eingespielt, nach 46 s lief die vorige wieder. Begründung und Grenzen: `docs/fuer-entwickler/pi-image-architecture.md`, Abschnitt 7.6.

**4. Eine Datenbank an einem Ort — Beifang von Punkt 3**

Vollständig verglichen am 2026-12-17: Programm und Musik liegen auf beiden Installationswegen schon am selben Ort (`/opt/tonado` beziehungsweise `/home/<user>/tonado/media`). Nur die Datenbank weicht ab — Image `/opt/tonado/config/tonado.db`, Script-Weg `/home/<user>/tonado/config/tonado.db`, und zwar in genau einer Zeile (`system/install.sh:16`).

Da beide existierenden Boxen aus dem Image stammen und niemand per Script installiert hat (PO 2026-12-17), entfällt jeder Kompatibilitätspfad: Zeile ändern, Doku durchsehen, fertig. Kein Byte zieht um. Im selben Zug `core/settings.py` geradeziehen — dort hängen `data_dir` und `media_dir` am Home-Verzeichnis des Dienst-Benutzers, `db_path` an einem absoluten Pfad. Zwei Wurzeln in einer Klasse sind der Grund, warum das überhaupt auseinanderlaufen konnte.

**Gebaut auf `fix/single-database-path` (2026-12-17), gemergt am 2026-12-18.** `CONFIG_DIR` in `system/install.sh` zeigt jetzt auf `/opt/tonado/config`, also dorthin, wo das Image es ohnehin hat und wo `wifi_service.py` und `tonado-ap.service` die Markierung `.setup-complete` per absolutem Pfad erwarten. Dazu: die tote Einstellung `data_dir` (dritte Wurzel, von nichts gelesen) ist weg, und `tests/test_paths_single_place.py` hält die vier Stellen zusammen, die diese Pfade nennen. Beim Bauen und im Review gefunden, jeweils mit eigenem Wächter: Das Verzeichnis darf erst **nach** dem `git clone` entstehen (sonst scheitert eine frische Skript-Installation an einem nicht-leeren Zielverzeichnis); es muss **sofort** dem Dienst-Benutzer gehören (der Dienst startet lange vor dem abschließenden `chown -R` neu und könnte die Datenbank sonst nicht anlegen); und eine ältere Skript-Installation nimmt ihre Datenbank mit, statt leer anzufangen — das Repo ist öffentlich, es kann solche Boxen geben, auch wenn wir keine kennen.

Nebenbefund derselben Prüfung: `system/tonado.service:16` verdrahtet `/home/pi/tonado/media` hart auf den Benutzer „pi". Die Flash-Anleitung sagt beim Imager „Einstellungen: Nein", damit heißt der Benutzer immer pi und es passt. Wer dort doch einen eigenen Namen setzt, bekommt ein Medienverzeichnis, das dem Dienst nicht gehört. In der Beta harmlos, vor einer breiten Veröffentlichung eine Zeile wert. **Behoben auf `fix/service-user-and-config-perms` (2026-12-18)** — siehe unten.

**5. Kompletter Durchlauf des flashbaren Images auf dem Pi 3B+ — die Abnahme**

Auf dem Stand, der wirklich ins Image geht, also nach 1 bis 4. Umfang: Weg „ohne Internet", Kartenleser, Audio, Gyro, Update, Stromausfall. Dazu gehört der Nachweis für Radio und Podcasts auf einer frisch bespielten Karte — die Ursache (Schreibrechte am Podcast-Ordner) ist behoben, der Beleg auf einer neuen Karte fehlt.

**Rechte am Einstellungs-Ordner auf den beiden vorhandenen Boxen nachziehen (Befund 2026-12-17)**

Der Ordner `/opt/tonado/config` ist auf den heutigen Boxen für alle lesbar (755), die Datenbank darin ebenfalls (644) — und der Musikdienst `mpd` ist Mitglied der Gruppe des Dienst-Benutzers. Darin stehen die Eltern-PIN (als Hash), das WLAN-Passwort und der Schlüssel, mit dem die App Anmeldungen ausstellt. Wer auf der Box irgendein anderes Programm übernimmt, liest beides mit.

Neu aufgesetzte Boxen und neue Images bekommen 700 (`fix/single-database-path`). Für die zwei laufenden Boxen braucht es eine Zeile im Weg für Systemdateien (`chmod 700` auf den Ordner, `chmod 600` auf die Datenbank) — eine Rechteverschärfung auf einem laufenden Gerät ist eine Auslieferungs-Entscheidung, deshalb liegt sie hier und nicht im Zweig.

**Gebaut auf `fix/service-user-and-config-perms` (2026-12-18).** `update-system.sh` zieht die Rechte beim nächsten Update nach (700 auf den Ordner, 600 auf Datenbank, Schreib-Protokoll und Index); eine Verknüpfung an dieser Stelle wird gemeldet, nie verfolgt. Belegt: vier Tests, davon zwei mit echtem Durchlauf des Abschnitts, gegen zwei Mutationen gegengeprüft. **Offen fürs Gerät:** ein echter Update-Lauf auf einer der beiden Boxen.

Im selben Zug der Nebenbefund von Punkt 4 (harter Benutzer „pi" in `system/tonado.service`) — und der war schlimmer als notiert: Weil `update-system.sh` die Unit bei jedem App-Update aus dem Repo überschreibt, bekam eine per Skript mit eigenem Benutzernamen aufgesetzte Box beim nächsten Update eine Unit mit `User=pi` und einen Musikordner, der ihr nicht gehört — also keinen lauffähigen Dienst mehr. Die Unit trägt jetzt `%TONADO_USER%`, die drei Installationswege setzen den Namen ein und weisen eine Kopie mit übrigem Platzhalter ab; das Here-Dokument in `install.sh` entfällt (eine Quelle statt zwei). Belegt: zwölf Tests, davon zwei mit echtem Durchlauf, gegen drei Mutationen gegengeprüft.

## Funktionen

- [x] **Die Box bekommt eine eigene kleine Sprache (PO 2026-12-16).** Gebaut auf `feat/box-sounds` (2026-12-18): Quittungston, Ablehnungston, Startton, kein Schalter (PO 2026-12-18). Die Ton-Erzeugung liegt jetzt einmal in `core/services/sounds.py` — der Akku-Warnton kommt dort byte-gleich heraus —, gespielt von `core/services/sound_service.py`. Belegt: 31 Tests, sechs Mutationen gegengeprüft. **Offen fürs Gerät:** wie die drei Töne klingen und ob der Quittungston über laufender Musik mischt (hängt am Mischer, siehe technische Schuld zum Testton). Die alte Festlegung „unbekannte Figur: kein Sound" ist damit abgelöst. Ursprünglicher Wortlaut: Heute antwortet sie nur bei schwachem Akku.
  Neu: Quittungston wenn eine Figur erkannt wurde, tieferer Ablehnungston bei unbekannter Figur, Ton beim
  Start („Box ist bereit“). Bewusst nicht dabei: WLAN weg, Update läuft, allgemeine Fehler — die bleiben
  im Handy. Ohne Image auslieferbar. Vorlage: `warning_tone()` in `core/services/battery_service.py:46`
  (Wellenform im Speicher, Lautstärke gekoppelt, 10 ms Ein-/Ausblenden gegen Knacken — das Knack-Problem am
  I2S-Verstärker ist gelöst und darf nicht zurückkommen). Achtung: der Ton „bereit“ markiert den Start des
  Tonado-Dienstes, nicht den Start der Box — die ersten 15 bis 40 Sekunden bleiben stumm. Sichtbare Rückmeldung
  während des Hochfahrens braucht das Kernel-Overlay `gpio-led` (eigener Eintrag unter „Danach“, Image-Thema).
  Deckt auch den früher getrennt geführten Punkt „Startup-Sound" ab.
- [ ] Akku-Betrieb (PiSugar 3): gebaut. Am Gerät belegt (2026-12-10): Ausschalten per Taste samt Abschalten des Boards, Einschalten per Druck, Weiterlauf beim Ziehen des Netzteils. Offen: der Warnton selbst wurde noch nie ausgelöst (der Tonweg über den HifiBerry ist geprüft, mit einem eigenen Testton), Herunterfahren bei leerem Akku, Laden bei lauter Musik, Gyro auf 0x69
- [ ] Einrichtungs-Assistent in eigener Vollbild-Ansicht statt innerhalb der Einstellungen (Befund 2026-12-15). Wer ihn über „Einrichtung neu starten" öffnet, soll ohne Einstellungs-Navigation durch die Schritte gehen und nicht nebenbei woanders hin klicken können. Die Vollbild-Hülle für Abläufe, die nicht unterbrochen werden sollen, gibt es seit 0.4.9 (Update) und 0.5.0 (Neustart/Herunterfahren) — hier wiederverwenden, nicht neu bauen
- [ ] Einrichtungs-Assistent, Kleinteile (jedes für sich, unterschiedlich groß):
  - Sicherung einspielen mit Rückfrage
  - Notch-Abstand
  - Notfall-Passwort kopierbar. In den Einstellungen gibt es den Kopier-Knopf schon (`web/src/routes/settings/+page.svelte:222`); im Assistenten ist es ein Eingabefeld mit Sichtbar-Umschalter
  - ~~Herunterfahren abbrechbar~~ — zurückgestellt: widerspricht dem Vollbild-Halt aus 0.5.0, der bewusst stehen bleibt, bis das Licht aus ist. Erst klären, was gewollt ist
- [ ] **Temperaturüberwachung mit Schutzabschaltung.** Heute gibt es nur die Anzeige „CPU-Temperatur" auf der Systemseite (liest `thermal_zone0` beim Öffnen der Seite); niemand überwacht den Wert, nichts reagiert darauf. Gewünscht: Der Dienst misst im Hintergrund (Takt grob 30 s, wie die Akku-Abfrage). Bei dauerhaft zu hoher Temperatur kommt zuerst eine Warnung (Ton/LED-Muster wie beim Akku, in der App sichtbar) und, wenn sie weiter steigt, ein sauberes Herunterfahren über denselben Weg wie bei leerem Akku (`shutdown()` sichert die Hörposition).
  **Zuerst messen, dann bauen:** Die Firmware drosselt die CPU bereits selbst und schaltet nur nicht ab; das größere Risiko ist der Akku im engen Gehäuse, nicht die CPU. Eine Box, die sich mitten im Hörspiel von allein ausschaltet, ist für ein Kind schlimmer als eine gedrosselte. Offene Punkte: Messung im geschlossenen Gehäuse bei lauter Musik und Laden; ob das PiSugar eine eigene Akkutemperatur meldet; Schwellen für den Pi 3B+ gegen die Hersteller-Doku; Wiederanlauf-Schutz, damit die Box nach dem Abschalten nicht sofort neu startet und gleich wieder abschaltet; Einstellung für Eltern nur als Hinweis, die Schwelle selbst nicht änderbar
- [ ] Box-Name: entweder änderbar machen, oder die Box sucht beim Start im LAN nach anderen Boxen und benennt sich selbst eindeutig um (z. B. `tonado-2`). Heute heißen alle Boxen `tonado`, bei zwei Boxen im selben Netz ist `tonado.local` mehrdeutig (Befund 2026-12-15, zwei Boxen am selben Router). Schließt den früher getrennt geführten Punkt „Box-Name frei wählbar (mDNS-Name)" ein
- [ ] WLAN in den Einstellungen wechseln (Entscheidung steht: Variante A, Single-Radio — der AP stoppt, die Box verbindet sich, bei Fehler kommt der AP zurück)
- [ ] Sprachaufnahme direkt in der App (Figur auflegen → aufnehmen). **Blocker, vor jeder Planung zu klären:** Mikrofonzugriff im Browser (`getUserMedia`) gibt es nur im sicheren Kontext — HTTPS oder `localhost`. Die Box läuft auf HTTP, am Handy ist beides nicht gegeben. Gegenprobe am Handy ist eine Minute Arbeit. Die Alternative „Aufnahme per Mikrofon an der Box" steht unter „Noch ungeklärt"
- [ ] Offline-Schalter in der App. **Nicht definiert:** WLAN aus? Nur Streams aus? Nur die Abfragen nach außen? Drei verschiedene Bauaufträge — erst entscheiden
- [ ] Dateien von der Box herunterladen. **Zweck unklar** und überschneidet sich mit „Vollbackup inklusive Musik" unter „Danach": einzelne Titel retten oder alles sichern sind verschiedene Dinge

## Updates

- [ ] Update-Vollbild **am echten Gerät nachweisen.** Gebaut und im Browser mit gemockter Box geprüft (0.4.8: der Neustart-Abbruch gilt nicht mehr als Fehler; 0.4.9: eigene Vollbild-Ansicht, gesperrte Seite dahinter, Scheinfortschritt mit Untergrenzen, abgewiesener Zweitstart). Auf der echten Box noch nicht gesehen
- [ ] Gleiches Wartezustands-Muster für **Sicherung einspielen**. Neustart und Herunterfahren haben es seit 0.5.0; die Regeln dafür stehen in [`UI-GUIDELINES.md`](docs/fuer-entwickler/UI-GUIDELINES.md)
- [ ] Update per USB-Stick
- [ ] Signierte Tags oder eine Prüfsumme für den Update-Weg. **Nutzen vorher klären:** Die Box zieht per `git pull` über HTTPS von GitHub (siehe [`release-prozess.md`](docs/fuer-entwickler/release-prozess.md)). Wogegen eine Signatur dann schützt, deren Schlüssel auf demselben Rechner liegt, ist offen

## Gestaltung und Gesamterlebnis

- [ ] **PIN-Eingabe in den Einstellungen wie in der Einrichtung.** Die Einrichtung zeigt vier einzelne Ziffernfelder, die Einstellungen ein normales Textfeld. Gleiches Aussehen an beiden Stellen (PO, 2026-12-18; Verhalten ist schon gleich: genau vier Ziffern)
- [ ] **Design-System: Umbau läuft.** Grundlage sind der [UX-/UI-Audit vom 2026-12-16](docs/fuer-entwickler/ux-audit-2026-12-16.md) (sechs Prüfer, 30 Screenshots, Kernzahl: 146 von 171 Knöpfen bauten eine eigene Variante in 99 Klassenketten) und der [Plan](docs/fuer-entwickler/plan-design-system.md). Stand nach 0.5.0: Farb-Tokens, `Button`, `Segmented`, `Card`, Fokus- und Bewegungsregeln stehen und sind in [`UI-GUIDELINES.md`](docs/fuer-entwickler/UI-GUIDELINES.md) festgehalten; Figuren-Seite und Einstellungen sind migriert.
  **Nacht vom 2026-12-18 (`refactor/design-system-pages`):** Das Prüfnetz hatte ein Loch, das erst beim Benutzen auffiel — `tools/ui-inventory.mjs` suchte die Reiter der Bibliothek als `button`, seit dem `Segmented`-Umbau sind sie aber ein `radiogroup`. Es schaltete also nie um und nahm den Ordner-Reiter viermal unter vier Namen auf; Radio, Podcasts und Playlisten hatten überhaupt kein Netz, während der Vergleich „keine Regression" meldete. Behoben, mit Abbruch, wenn sich ein Reiter nicht auswählen lässt: unterscheidbare Bedienelemente 72 → 144 bei unveränderter App.
  Danach migriert, jede Datei vollständig: Systemseite, Fehlerseite, alle vier Bibliotheks-Reiter und die Bibliotheks-Seite. Handgebaute Knopfflächen 120 → 83 (Wächter `check-button-usage.mjs`), Klickziele unter 24 px 10 → 0, im Vorher-Nachher-Vergleich kein Bedienelement verschwunden oder gesperrt. Vier Arten bleiben bewusst von Hand (Zeilen, Pillen mit Auswahlzustand, Symbolflächen in Zeilen, Knöpfe mit DOM-Referenz) — festgehalten in `UI-GUIDELINES.md` 1.5a. **Offen fürs Auge:** die Bildschirmfotos aus demselben Lauf hat niemand angesehen; der Vergleich prüft Vorhandensein und Größe, nicht Aussehen.

  Restweg:
  - Startseite (Player) migrieren — bewusst ausgelassen, weil sie das Herz des Produkts ist und eine stille Abweichung dort zuerst dem PO auffällt
  - Einrichtungs-Assistent (noch 5 handgebaute Flächen) und die verbleibenden 26 Dateien aus dem Wächter-Bericht
  - Farb- und Schriftentscheidung: wartet auf den PO. Die Bausteine nehmen Tokens entgegen, die Werte sind davon unabhängig
  - Style-Guide (wie es aussieht) und Design-Prinzipien (warum, und woran man Entscheidungen misst)
  - **Befunde der drei UI-Reviewer vom 2026-12-19** (Layout/Geometrie, Formulare/Rückmeldung, Motion), alle älter als die Migration und deshalb bewusst nicht in derselben Nacht gefixt:
    - *Platzhalter statt Beschriftung* in allen vier Bibliotheks-Reitern (Sendername und -adresse, Podcastname und Feed, Playlistname, Pfad und Anzeigename, Ordnername). Dauerhafte Labels plus `aria-describedby` am Fehlertext. Trifft vier frisch migrierte Dateien — eigene Welle.
    - *Fehlerbänder ohne Live-Region und mit Selbstlöschung*: das rote Band der Bibliothek (trägt blockierende Formularfehler aus den Reitern und löscht sich nach 5 s) und die Meldungszeile der Systemseite (immer blau, auch bei „fehlgeschlagen"). `role="status"`, Ton nach Art der Meldung, blockierende Fehler zusätzlich am Feld.
    - *Wartezustand beim Einspielen einer Sicherung* — deckt sich mit dem Punkt unter „Updates"; der Knopf bleibt heute aktiv, ein Doppelklick spielt zweimal ein.
    - *Upload-Balken ohne `role="progressbar"`* und ohne Prozentzahl; bei Fehlschlag bricht die ganze Schleife ab, ohne zu sagen, welche Dateien durchkamen.
    - *Audio-Ausgang im Assistenten* sieht aus wie Optionsfelder, ist aber eine Knopfliste ohne Gruppensemantik und ohne Pfeiltasten.
    - *Rastersprünge*: `gap-2.5` (10 px) in allen vier Reitern und der Hardware-Karte, `py-1.5` (6 px) in Titel- und Eingabezeilen, `text-[10px]` ohne Token. Systemisch, nicht auf die zehn migrierten Dateien beschränkt.
    - *Zwei Ausrichtungen untereinander* auf der Systemseite: „Systeminformationen" setzt die Werte links, „Hardware" direkt darunter rechts; dazu fehlt der Info-Tabelle ein Spaltenabstand.
    - *Kleinteile*: Titelzeile im Ordner-Reiter ohne `min-h-11` (die Episodenzeile daneben hat es), Zeilen ohne Hover-Zustand in drei von vier Reitern, `tabular-nums` fehlt bei den Podcast-Zeiten, die Knöpfe im Update-Vollbild sind noch handgeschrieben, `Card` verrechnet die Beschreibung per negativer Marge gegen den Titel.
  - Aus dem Audit abgeleitete Verbesserungen, nach Wirkung geordnet

## Danach

- [ ] Diagnose-Rückkanal: Protokoll oder Diagnose-Paket, das jemand mitschicken kann, wenn eine fremde Box Probleme macht. Zurückgestellt am 2026-12-17: Es gibt nur zwei Boxen, beide eigene — es gibt noch niemanden, von dem etwas zurückkommen könnte
- [ ] Farbthema der App
- [ ] Radio- und Podcast-Katalog öffentlich-rechtlicher Sender
- [ ] Kategorien und Tags, Filter und Sortierung in der Bibliothek
- [ ] Bibliothek verwalten: Titel verschieben und löschen, Reihenfolge ändern, Metadaten bearbeiten, ganze Ordner hochladen. Dazu gehört, dass sich die Bibliothek auf einem zweiten Handy von selbst aktualisiert, wenn jemand einen Ordner umbenennt (das Backend meldet die Änderung schon, die App hört noch nicht zu)
- [ ] Gleicher Inhalt auf mehreren Figuren
- [ ] Vollbackup inklusive Musik
- [ ] Englisch und weitere Sprachen
- [ ] **Gesten frei belegbar**, Klopfen als Alternative zum Kippen. Schließt den früher getrennt geführten Punkt ein, Kippen vor/zurück zwischen Lautstärke und Play/Pause/Stop umschaltbar zu machen: Heute hängt die Zuordnung an „Figur abnehmen: pausiert / spielt weiter". Entweder man baut die Zuordnungs-Oberfläche einmal, oder gar nicht
- [ ] Kindersicherung für die physischen Tasten, Lautstärke-Schritte einstellbar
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

- [ ] **Mischer für kurze Töne auf allen Boxen, nicht nur auf denen mit I2S-Verstärker.** Der ursprüngliche Vorschlag hieß „Testton über MPD statt über `aplay`"; die Annahme dahinter stimmt so nicht (geprüft 2026-12-18). MPD spielt immer nur eine Sache — ein Ton über MPD würde das Hörspiel unterbrechen statt daneben zu klingen, und genau das wäre bei Quittungs- und Ablehnungston falsch. Die eigentliche Ursache ist der fehlende Mischer: `system/audio-keepalive.sh` legt `/etc/asound.conf` mit `dmix` **nur** an, wenn ein `hifiberry`-Overlay aktiv ist. Auf einer Box am 3,5-mm-Klinkenausgang gibt es genau einen Tonkanal, und den hält MPD. Weg: dmix auch ohne I2S-Overlay einrichten — dann mischen Töne über die Musik und die Tonprobe klappt auch während der Wiedergabe. **Zuerst messen, dann bauen:** Eingriff in die Audio-Konfiguration einer laufenden Box, und die Testbox hat keine Tonausgabe. Zwischenlösung gebaut (`feat/box-sounds`): Die Tonprobe sagt jetzt „Die Box spielt gerade", statt einen Defekt vorzutäuschen, und ein Quittungston, der nicht mischen kann, entfällt lautlos.
- [ ] Hardware-Watchdog mit systemd-Anbindung. Deckt den Fall ab, dass die Box gar nicht mehr durchbootet — abgegrenzt vom Rollback in der Welle oben, der den Fall „Dienst startet nach dem Update nicht" behandelt
- [ ] Eigene Eingabe-Schicht für Gesten, Tasten und Karten
- [ ] Ein zentrales Verzeichnis aller Konfigurationsschlüssel
- [ ] Öffentliche und vollständige Systeminfo als getrennte Antwort-Typen
- [ ] README: Preise und Gesamtkosten neu ermitteln (die Angaben stammen noch aus der Zeit mit dem Pi Zero W)
- [ ] Hardware-Angaben in der Bastler-Anleitung von einem Bastler mit echtem Aufbau gegenprüfen lassen. Kein Entwicklungs-Task — braucht einen echten Menschen mit Aufbau, gehört als Aufruf nach außen
