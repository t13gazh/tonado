# Hardware

Übersicht aller unterstützten Hardware-Komponenten, Verkabelung und Konfiguration.

## Raspberry Pi

Tonado läuft auf Raspberry Pi Modellen mit WLAN, 64-Bit und mindestens 1 GB RAM. Getestet ist der Pi 3B+; Pi 3B, Pi 4 und Pi 5 sind ungetestet (siehe [Kompatibilität](#kompatibilität)):

| Modell | RAM | Bewertung | Hinweis |
|---|---|---|---|
| **Pi 3B** | 1 GB | Minimum | 64-Bit, WLAN eingebaut |
| **Pi 3B+** | 1 GB | Empfohlen | Gutes Preis-Leistungs-Verhältnis |
| **Pi 4** | 1–8 GB | Optimal | Überdimensioniert, aber zukunftssicher |
| **Pi 5** | 4–8 GB | Optimal | Neuestes Modell, volle Leistung |

**Nicht unterstützt:** Pi Zero W, Pi 1, Pi B+ v1.2 und ältere Modelle ohne eingebautes WLAN oder mit weniger als 1 GB RAM. Der Pi Zero 2 W ist ungetestet und derzeit kaum zu bekommen — wir empfehlen ihn nicht.

> **Empfehlung für Einsteiger:** Pi 3B+ — günstig, genug Leistung, einfach zu bekommen.

### Kompatibilität

Stand v0.4.1-beta:

| Modell | Status | Hinweise |
|---|---|---|
| Raspberry Pi 3B+ | Beta-getestet | Referenz-Plattform. HifiBerry MiniAmp, RC522, MPU6050 und GPIO-Tasten verifiziert. |
| Raspberry Pi 3B | Ungetestet | Minimum. Gleiche Bauform wie der 3B+, Rückmeldungen willkommen. |
| Raspberry Pi 4 | Ungetestet | Sollte funktionieren — Rückmeldungen willkommen. |
| Raspberry Pi 5 | Ungetestet | Neuer GPIO-Controller (RP1); die verwendete GPIO-Bibliothek sollte das abstrahieren, ist aber nicht verifiziert. |

**Performance (Pi 3B+):** API-Antworten 15–25 ms, rund 50 MB RAM im Betrieb, etwa 10 s bis zur Bereitschaft. Die Oberfläche ist ca. 1,1 MB groß (ca. 158 KB komprimiert, gemessen im Dezember 2026).

## Audio

### Option 1: HifiBerry MiniAmp (empfohlen)

Der HifiBerry MiniAmp ist ein kleiner Verstärker, der direkt auf die GPIO-Leiste des Pi gesteckt wird. Kein Löten nötig.

**Vorteile:**
- Gute Klangqualität (I2S, digital)
- Verstärker eingebaut — Lautsprecher direkt anschließbar
- Kein Klinkenanschluss nötig

**Anschluss:**
1. MiniAmp auf die GPIO-Leiste des Pi aufstecken. **Achtung:** Der 40-Pin-Header ist mechanisch symmetrisch — der HAT passt rein physisch in beide Richtungen, elektrisch ist aber nur eine Ausrichtung korrekt. Orientiere dich am **Pin-1-Marker** (meist ein kleines Dreieck oder ein weißer Punkt auf der Platine) und richte ihn am Pin-1-Ende des Pi-Headers aus (die Ecke neben der SD-Karten-Seite, am nächsten zu Pin 2 mit dem quadratischen Pad). Ein verkehrt aufgesteckter HAT kann den HifiBerry **und** den Pi beschädigen — im Zweifel lieber zweimal prüfen, bevor Strom drauf kommt.
2. Lautsprecher (4–8 Ohm, 3W) an die Schraubklemmen anschließen
3. Tonado erkennt den HifiBerry automatisch bei der Installation

**Kompatible Lautsprecher:** Jeder kleine Lautsprecher mit 4–8 Ohm und 3–5 Watt. Gibt es ab 3 € bei den üblichen Shops.

> **Hinweis:** Der HifiBerry MiniAmp belegt für die I2S-Audiodaten GPIO 18, 19 und 21, außerdem GPIO 16 (Stummschaltung) und GPIO 26 (Verstärker abschalten). Er funktioniert zusammen mit dem RC522 RFID-Reader (getestet).

### Option 2: 3.5mm Klinkenausgang

Der eingebaute Klinkenausgang des Pi. Einfach, aber schlechtere Klangqualität.

**Vorteile:**
- Kein zusätzliches Board nötig
- Standard-Kopfhörer oder Aktivlautsprecher anschließbar

**Einschränkungen:**
- Ab Pi 3B vorhanden
- Analog-Ausgang — hörbares Rauschen bei geringer Lautstärke
- Externer Verstärker oder Aktivlautsprecher nötig

**Konfiguration:** Tonado erkennt automatisch ob ein HifiBerry vorhanden ist. Ohne HifiBerry wird der Onboard-Audio-Ausgang verwendet.

### Option 3: USB-Audio

Ein externer USB-DAC oder USB-Soundkarte.

**Konfiguration:** In `/etc/mpd.conf` das `device` unter `audio_output` anpassen:

```
audio_output {
    type    "alsa"
    name    "USB Audio"
    device  "hw:1,0"
}
```

Die Geräte-Nummer (`hw:1,0`) mit `aplay -l` herausfinden.

## RFID-Reader

Tonado erkennt RFID-Reader automatisch. Es werden drei Typen unterstützt:

### Option 1: RC522 (SPI) — getestet und empfohlen

Günstiger, weit verbreiteter Reader. Wird über SPI an die GPIO-Leiste angeschlossen.

**Verkabelung:**

| RC522 Pin | Pi Pin | GPIO | Funktion |
|---|---|---|---|
| SDA | Pin 24 | GPIO 8 (CE0) | Chip Select |
| SCK | Pin 23 | GPIO 11 (SCLK) | Clock |
| MOSI | Pin 19 | GPIO 10 (MOSI) | Data Out |
| MISO | Pin 21 | GPIO 9 (MISO) | Data In |
| GND | Pin 20 | GND | Masse |
| RST | Pin 22 | GPIO 25 | Reset |
| 3.3V | Pin 17 | 3.3V | Strom |

> **Wichtig:** Der RC522 arbeitet mit 3.3V. Niemals an 5V anschließen — das zerstört den Chip.

**Voraussetzung:** SPI muss aktiviert sein. Das Install-Script macht das automatisch. Manuell: In `/boot/firmware/config.txt` die Zeile `dtparam=spi=on` sicherstellen.

### Option 2: USB-RFID-Reader

USB-Reader, die sich als HID-Tastatur anmelden. Einfach per USB anstecken — keine Verkabelung, keine GPIO-Belegung.

**Vorteile:**
- Plug & Play, keine Verkabelung
- Funktioniert mit allen Pi-Modellen
- Keine SPI/I2C-Konfiguration nötig

**Einschränkung:** Belegt einen USB-Port.

**Kompatible Reader:** Die meisten 13.56 MHz USB-Reader, die MIFARE-Karten lesen und sich als HID-Keyboard anmelden. Häufig als "RFID USB Reader 13.56MHz" zu finden.

### Option 3: PN532 (I2C)

Vielseitiger Reader mit I2C-Anschluss. Kann auch NFC-Tags lesen.

**Verkabelung:**

| PN532 Pin | Pi Pin | GPIO | Funktion |
|---|---|---|---|
| SDA | Pin 3 | GPIO 2 (SDA) | I2C Data |
| SCL | Pin 5 | GPIO 3 (SCL) | I2C Clock |
| GND | Pin 6 | GND | Masse |
| VCC | Pin 1 | 3.3V | Strom |

> **Hinweis:** Am PN532-Board den DIP-Switch auf I2C stellen (nicht SPI oder UART). I2C-Adresse ist typischerweise `0x24`, Prüfung mit `/usr/sbin/i2cdetect -y 1`.

**Voraussetzung:** I2C muss aktiviert sein. Das Install-Script macht das automatisch.

> **Status:** Noch nicht getestet. Wenn du einen PN532 hast und testen möchtest, melde dich gerne per [Issue](https://github.com/t13gazh/tonado/issues).

### Kompatible RFID-Chips

Tonado liest die **UID** (eindeutige Seriennummer) des Chips — kein Beschreiben nötig.

| Chip-Typ | Frequenz | Kompatibel |
|---|---|---|
| MIFARE Classic 1K | 13.56 MHz | Ja |
| MIFARE Classic 4K | 13.56 MHz | Ja |
| MIFARE Ultralight | 13.56 MHz | Ja |
| NTAG213/215/216 | 13.56 MHz | Ja |
| 125 kHz Chips | 125 kHz | Nein — falsche Frequenz |

Die Chips gibt es als Karten, Aufkleber, Schlüsselanhänger oder zum Einbauen in Figuren. Alle Formate funktionieren, solange sie 13.56 MHz verwenden.

## Gyro-Sensor (optional)

Der MPU6050 Gyro-Sensor ermöglicht Gesten-Steuerung.

**Kippen vor/zurück** richtet sich nach dem Figur-Abnahme-Verhalten (**Einstellungen > Karten**):

| Abnahme-Verhalten | Kippen vor | Kippen zurück |
|---|---|---|
| **Spielt weiter** (Default — nur sinnvoll mit Magnet-Figuren / Karten im Halter) | Lautstärke + | Lautstärke − |
| **Pausiert** (normale Figuren, die beim Kippen vom Lesefeld fallen) | Play/Pause | Stop |

**Immer aktiv, unabhängig vom Modus:**

| Geste | Aktion |
|---|---|
| Kippen links/rechts | Nächster/Vorheriger Titel |
| Schütteln | Shuffle |

> **Hintergrund:** Ohne Magnet-Halterung fallen Figuren beim Kippen vom Lesefeld — in diesem Fall wäre eine kontinuierliche Volume-Geste nicht nutzbar. Deshalb schaltet Tonado in diesem Modus auf diskrete Play/Stop-Gesten um.

### Verkabelung

| MPU6050 Pin | Pi Pin | GPIO | Funktion |
|---|---|---|---|
| VCC | Pin 1 | 3.3V | Strom |
| GND | Pin 6 | GND | Masse |
| SDA | Pin 3 | GPIO 2 (SDA) | I2C Data |
| SCL | Pin 5 | GPIO 3 (SCL) | I2C Clock |

> **Hinweis:** Der MPU6050 und der PN532 teilen sich den I2C-Bus. Beide können gleichzeitig angeschlossen werden — sie haben unterschiedliche I2C-Adressen (MPU6050: 0x68, PN532: 0x24).

> **Mit Akku-Board (PiSugar 3):** Die Uhr des Akkus belegt `0x68`. Verbinde dann den Pin `AD0` des MPU6050 mit 3,3 V, damit er auf `0x69` liegt. Tonado findet ihn dort von selbst. Mehr dazu unter [Akku](#akku-optional).

### Empfindlichkeit

Drei Profile, einstellbar über die App unter **Einstellungen > Gesten**:

| Profil | Beschreibung |
|---|---|
| Sanft | Kleine Bewegungen genügen — für vorsichtige Kinder |
| Normal | Standard — für die meisten Kinder |
| Wild | Kräftiges Kippen/Schütteln nötig — für wilde Kinder |

> **Kalibrierung:** Die Achsen-Zuordnung hängt von der Einbau-Orientierung ab. Nach dem Einbau über **Einstellungen > System > Gesten kalibrieren** kalibrieren.

## Akku (optional)

Mit dem Akku-Board **PiSugar 3** läuft die Box ohne Netzkabel. Erprobt ist der PiSugar 3 Plus am Pi 3B+. Tonado erkennt das Board beim Start selbst (I2C, `0x57`), eine Software des Herstellers ist nicht nötig. Neu gesteckte Hardware braucht einen Neustart.

- **Ladestand:** Die App zeigt ihn oben rechts, am Netzteil mit Blitz-Symbol.
- **Warnton:** bei etwa 15 %, einmal pro Entladung. Ab Werk aus, einschaltbar in den Einstellungen. Bei stummer Box bleibt er aus.
- **Leerer Akku:** Bei etwa 5 % ohne Netzteil fährt die Box sauber herunter.
- **Ein und aus:** Die Ein/Aus-Taste am Akku zwei Sekunden halten fährt die Box sauber herunter, rund 45 Sekunden später schaltet das Board den Strom ab. Ein einzelner Druck schaltet wieder ein. Dafür hebt Tonado die Fehlbedienungs-Sperre des Boards auf, die Box kann also auch durch einen versehentlichen Druck angehen. Wird Tonado regulär beendet, trennt langes Halten wieder wie ab Werk sofort den Strom. Nach einem Absturz bleibt die Taste bis zum nächsten Start von Tonado ohne Wirkung.
- **Noch nicht am Gerät geprüft:** ob der Warnton über den HifiBerry gut hörbar ist und das Herunterfahren bei leerem Akku.

Mit dem PiSugar braucht es keinen OnOff SHIM.

## Eigener Ein/Aus-Taster am Akku-Board (optional)

Wer die Taste am PiSugar 3 von außen nicht erreicht, kann einen zweiten Taster anlöten. Er verhält sich wie die Taste auf dem Board: ein Druck schaltet ein, zwei Sekunden halten fährt herunter. Es ist keine Einstellung nötig.

**Taster** (Schließer, der von selbst zurückfedert, kein Rastschalter):

| Tasterkontakt | Lötstelle auf dem PiSugar |
|---|---|
| Kontakt 1 | **Power Button Pad** (Nr. 10 in der PCB-Anleitung des Herstellers) |
| Kontakt 2 | **BAT** (Nr. 2) |

Auf dem 3 Plus sind die beiden Lötflächen neben den Tasten mit **PWR** und **BAT** beschriftet; die Stiftleiste des Boards ist dafür nicht geeignet. Die Nummern zeigt die [PCB-Anleitung von PiSugar](https://docs.pisugar.com/docs/product-wiki/battery/pisugar3/pisugar-3-series).

> **Vorsicht:** BAT ist direkt der Pluspol des Akkus (3 bis 4,2 V). Er darf nie GND oder einen Pin des Pi berühren, sonst Kurzschluss. Akku vor dem Löten trennen.

**LED im Taster:** Sie braucht eigene Anschlüsse, getrennt von den Tasterkontakten. Sie kommt an den Pi und leuchtet, solange die Box Strom hat.

| Die LED … | bedeutet |
|---|---|
| leuchtet dauerhaft | Die Box läuft |
| blinkt langsam (eine Sekunde an, eine Sekunde aus) | Der Akku ist schwach (unter etwa 15 %, ohne Netzteil). Es hört auf, sobald das Netzteil steckt oder der Akku wieder über etwa 25 % hat |
| blinkt schnell | Die Box fährt herunter oder startet neu, zum Beispiel nach zwei Sekunden Halten der Taste |
| ist aus | Die Box ist heruntergefahren |

Beim Start leuchtet sie schon, bevor die Box bereit ist.

| LED | Anschluss |
|---|---|
| Plus (Anode) | Pin 16 (GPIO 23), über einen Vorwiderstand von 330 Ω bis 1 kΩ |
| Minus (Kathode) | Pin 14 (GND) |

Hat der Taster schon einen Vorwiderstand eingebaut, muss er für 3 bis 6 V ausgelegt sein. Modelle für 12 V bleiben dunkel. Die LED darf höchstens 16 mA ziehen. GPIO 23 ist deshalb für eigene Tasten gesperrt.

## OnOff SHIM (optional)

Der [Pimoroni OnOff SHIM](https://shop.pimoroni.com/products/onoff-shim) ermöglicht sauberes Ein- und Ausschalten per Taster. Ohne SHIM oder [Akku-Board](#akku-optional) muss der Pi über die App heruntergefahren und der Strom manuell getrennt werden.

**Funktionsweise:**
- **Einschalten:** Taster drücken → SHIM gibt Strom → Pi bootet
- **Ausschalten:** Taster drücken → Kernel erkennt GPIO 17 → sauberer Shutdown → GPIO 4 signalisiert SHIM → Strom wird gekappt

### Verkabelung

Der SHIM steckt direkt auf die GPIO-Leiste (Physical Pins 1–12). Kein Löten nötig.

| SHIM-Funktion | Pi Pin | GPIO | Richtung |
|---|---|---|---|
| Shutdown-Trigger | Pin 11 | GPIO 17 | Input (Button) |
| Power-Off-Signal | Pin 7 | GPIO 4 | Output (nach Halt) |
| Stromversorgung | Pin 2, 4 | 5V | — |
| Masse | Pin 6, 9 | GND | — |

### Konfiguration

Das Install-Script konfiguriert die nötigen Kernel-Overlays automatisch in `/boot/firmware/config.txt`:

```ini
dtoverlay=gpio-shutdown,gpio_pin=17,active_low=1
dtoverlay=gpio-poweroff,gpiopin=4,active_low=1
```

> **Hinweis:** Ein externer Taster wird an die Button-Pins des SHIM angeschlossen, nicht direkt an den Pi.

## Beispiel-Konfigurationen

### Minimal (ca. 50 €)

- Pi 3B
- USB-RFID-Reader
- HifiBerry MiniAmp + kleiner Lautsprecher
- Kein Gyro

### Standard (ca. 80 €)

- Pi 3B+
- RC522 RFID-Reader (SPI)
- HifiBerry MiniAmp + kleiner Lautsprecher
- 5–10 RFID-Karten oder -Figuren

### Komplett (ca. 100 €)

- Pi 3B+ oder 4
- RC522 RFID-Reader (SPI)
- HifiBerry MiniAmp + kleiner Lautsprecher
- MPU6050 Gyro-Sensor
- OnOff SHIM + Taster
- 10+ RFID-Figuren
- Gehäuse (3D-Druck / Holzbox)

## GPIO-Belegung (Gesamtübersicht)

Wenn alle Komponenten angeschlossen sind:

```
Pin 1  (3.3V)   ← MPU6050 VCC, PN532 VCC
Pin 2  (5V)     ← OnOff SHIM Strom
Pin 3  (SDA)    ← MPU6050 SDA, PN532 SDA
Pin 4  (5V)     ← OnOff SHIM Strom
Pin 5  (SCL)    ← MPU6050 SCL, PN532 SCL
Pin 6  (GND)    ← MPU6050 GND, PN532 GND, OnOff SHIM
Pin 7  (GPIO4)  ← OnOff SHIM Power-Off Signal
Pin 9  (GND)    ← OnOff SHIM
Pin 11 (GPIO17) ← OnOff SHIM Shutdown Button
Pin 17 (3.3V)   ← RC522 3.3V
Pin 19 (MOSI)   ← RC522 MOSI
Pin 20 (GND)    ← RC522 GND
Pin 21 (MISO)   ← RC522 MISO
Pin 22 (GPIO25) ← RC522 RST (dauerhaft high, s. unten)
Pin 16 (GPIO23) ← Status-LED (+), über Vorwiderstand; GND an einen freien GND-Pin
Pin 23 (SCLK)   ← RC522 SCK
Pin 24 (CE0)    ← RC522 SDA
```

> **Pin ist nicht GPIO.** Oben stehen die **physischen** Pin-Nummern (1 bis 40, so wie du
> steckst). Unten stehen **GPIO**-Nummern (die Nummern des Chips). Beide Zählungen gehen
> durcheinander, wenn man sie verwechselt: physischer Pin 19 ist GPIO 10, GPIO 19 ist
> physischer Pin 35.

### Belegte GPIOs

Diese GPIOs sind durch Hardware belegt und stehen nicht für Tasten zur Verfügung. Tonado
rechnet damit selbst — der Einrichtungs-Assistent zeigt beim Einlernen nur freie Pins an.
Quelle und einzige Pflegestelle ist `OCCUPIED_GPIOS` in `core/hardware/detect.py`:

| Komponente | GPIO |
|---|---|
| HifiBerry MiniAmp (I2S, Mute, Abschaltung) | 16, 18, 19, 20, 21, 26 |
| RC522 über SPI | 7, 8, 9, 10, 11, 24, 25 |
| I2C (Gyro, PN532, Akku-Board) | 2, 3 |
| OnOff SHIM | 4, 17 |
| Serielle Konsole | 14, 15 |
| HAT-EEPROM | 0, 1 |
| Status-LED | 23 |

Für Tasten bleiben damit 5, 6, 12, 13, 22, 27 — abzüglich dessen, was bei dir verbaut ist.

> **GPIO 25 (RC522 RST):** Das Install-Script setzt den Pin in der `config.txt` mit `gpio=25=op,dh` dauerhaft auf high, damit der RC522 nicht im Reset bleibt. Tonado steuert den Pin zur Laufzeit nicht an, der Treiber setzt den Chip per Soft-Reset über SPI zurück (`core/hardware/rfid.py`). Der MiniAmp nutzt GPIO 25 nicht ([HifiBerry: GPIO-Belegung](https://www.hifiberry.com/docs/hardware/gpio-usage-of-hifiberry-boards/)).

## Troubleshooting

### RFID-Reader wird nicht erkannt

```bash
# SPI aktiv?
ls /dev/spidev*
# Sollte /dev/spidev0.0 zeigen

# I2C aktiv?
ls /dev/i2c*
# Sollte /dev/i2c-1 zeigen

# USB-Reader angeschlossen?
ls /dev/hidraw*

# Hardware-Erkennung manuell ausführen
cd /opt/tonado && .venv/bin/python -c "from core.hardware.detect import detect_all; print(detect_all())"
```

### Kein Audio / HifiBerry nicht erkannt

```bash
# Audio-Geräte anzeigen
aplay -l

# HifiBerry in config.txt?
grep hifiberry /boot/firmware/config.txt

# MPD Audio-Ausgabe testen
mpc volume 50
mpc add http://st01.dlf.de/dlf/01/128/mp3/stream.mp3
mpc play
```

### Gyro reagiert nicht

```bash
# I2C-Geräte scannen. Voller Pfad, damit es auch per
# "ssh pi@box '...'" klappt: /usr/sbin liegt dort nicht im Suchpfad.
/usr/sbin/i2cdetect -y 1
# MPU6050 sollte auf Adresse 0x68 erscheinen (mit Akku-Board: 0x69; 0x68 ist dann die Uhr des Akkus)
```
