# Tonado Architektur

## Überblick

Tonado folgt einer **Service-Architektur**: Unabhängige Python-Services kommunizieren über einen internen Event-Bus. Das Frontend ist eine statische PWA, die über REST und WebSocket mit dem Backend spricht.

```
                 SMARTPHONE (Browser/PWA)
                 +---------------------------+
                 |  Tonado Web-App            |
                 |  Svelte 5 + Tailwind       |
                 |  Mobile-First, Offline-PWA |
                 +-------------+-------------+
                               |
                    REST API   |   WebSocket (Echtzeit)
                               |
                 +-------------v-------------+
                 |         Nginx              |
                 |  Static Files + Reverse    |
                 |  Proxy + WebSocket Upgrade |
                 +-------------+-------------+
                               |
                 +-------------v-----------------+
                 |  Tonado Core (FastAPI/Uvicorn) |
                 |                                |
                 |  ┌─────────────────────────┐   |
                 |  │     Event Bus            │   |
                 |  │  (asyncio, in-process)   │   |
                 |  └──┬──┬──┬──┬──┬──┬──┬────┘   |
                 |     │  │  │  │  │  │  │         |
                 |  ┌──v──v──v──v──v──v──v────┐   |
                 |  │ Player    │ Card        │   |
                 |  │ Service   │ Service     │   |
                 |  │ (MPD)     │ (RFID)      │   |
                 |  ├───────────┼─────────────┤   |
                 |  │ Library   │ Stream      │   |
                 |  │ Service   │ Service     │   |
                 |  │ (Files)   │ (Radio/Pod) │   |
                 |  ├───────────┼─────────────┤   |
                 |  │ Gyro      │ Config      │   |
                 |  │ Service   │ Service     │   |
                 |  │ (MPU6050) │ (SQLite)    │   |
                 |  ├───────────┼─────────────┤   |
                 |  │ Hardware  │ Auth        │   |
                 |  │ Wizard    │ Service     │   |
                 |  │ (Detect)  │ (PIN/JWT)   │   |
                 |  └───────────┴─────────────┘   |
                 +---+-----+-----+-----+-----+---+
                     |     |     |     |     |
                     v     v     v     v     v
                   MPD   RFID  GPIO  I2C   SQLite
                  :6600  SPI   Pins  Bus    WAL
```

## Services im Überblick (Stand: Arbeitsstand `efe24ee`, nach v0.4.1-beta)

Tonado hat aktuell 28 Python-Services/Layer. Die wichtigsten acht sind unten detailliert, die komplette Liste steht in der Tabelle. LOC-Spalte = `wc -l` der jeweiligen Datei, auf 5 gerundet.

| Service | Datei | LOC | Zweck |
|---------|-------|-----|-------|
| `base` | `core/services/base.py` | ~25 | Start/Stop-Lifecycle-Mixin für die Services dieser Tabelle |
| `event_bus` | `core/services/event_bus.py` | ~55 | In-process Publish/Subscribe für asynchrone Service-Kommunikation |
| `hardware_detector` | `core/services/hardware_detector.py` | ~95 | Kombiniert RFID/Audio/Gyro/Pi-Detection in `HardwareProfile` |
| `sound_service` | `core/services/sound_service.py` | ~100 | Spielt die drei Antworttoene der Box: Figur erkannt, Figur unbekannt, Box bereit |
| `status_led_service` | `core/services/status_led_service.py` | ~105 | Status-LED an GPIO 23: leuchtet dauerhaft, blinkt langsam bei schwachem Akku, schnell beim Herunterfahren |
| `dependencies` | `core/dependencies.py` | ~135 | DI-Schicht: FastAPI-Dependencies, die Router an Service-Instanzen binden |
| `config_service` | `core/services/config_service.py` | ~140 | SQLite-basierte Key-Value-Konfiguration mit Type-Inference |
| `sounds` | `core/services/sounds.py` | ~150 | Erzeugt die Toene (Wellenform, Lautstaerke, Ein-/Ausblenden) und spielt sie ueber ALSA ab |
| `address_announcer` | `core/services/address_announcer.py` | ~155 | Liest nach der Einrichtung die Adresse der Box vor (vorab aufgenommene Schnipsel) |
| `websocket_hub` | `core/services/websocket_hub.py` | ~165 | WebSocket-Fanout für Echtzeit-Events (State, Karten, Gesten) |
| `DatabaseManager` | `core/database.py` | ~185 | Eine geteilte SQLite-Verbindung, WAL-Modus, Schema-Anlage und idempotente Migrationen |
| `playback_dispatcher` | `core/playback_dispatcher.py` | ~190 | Mappt Karten/Gesten/Buttons auf konkrete Player-Aktionen |
| `button_service` | `core/services/button_service.py` | ~200 | GPIO-Button-Scanning (Setup) + Runtime-Listener |
| `battery_service` | `core/services/battery_service.py` | ~225 | PiSugar 3: Ladestand, Warnton, Herunterfahren bei leerem Akku, Ein/Aus-Taste (nur mit Akku-Board) |
| `auth_service` | `core/services/auth_service.py` | ~230 | PIN-Hash, JWT-Tokens, Tier-Auth, Setup-Seal |
| `captive_portal` | `core/services/captive_portal.py` | ~250 | hostapd/dnsmasq-Orchestrierung für AP-Setup-Modus + Auto-Fallback (Owner-Flag: setup/auto/manual/offline) |
| `playlist_service` | `core/services/playlist_service.py` | ~270 | User-Playlists quer über Library/Streams/Podcasts |
| `card_service` | `core/services/card_service.py` | ~290 | RFID-Scan-Loop, Mapping, 2s-Cooldown, Resume-Position |
| `backup_service` | `core/services/backup_service.py` | ~385 | Export/Import von Config, Karten, Radio-Sendern, Podcast-Feeds und Playlisten als JSON (Details: [Backup-Format](../fuer-bastler/backup-details.md)) |
| `library_service` | `core/services/library_service.py` | ~385 | Media-Ordner verwalten, Upload-Pfade, Cover-Art, Dauer |
| `timer_service` | `core/services/timer_service.py` | ~390 | Sleep-Timer, Volume-Enforcement, Idle-Loop, Resume-Save |
| `stream_service` | `core/services/stream_service.py` | ~400 | Radio + Podcasts (RSS), httpx-basiert mit SSRF-Schutz |
| `connectivity_monitor` | `core/services/connectivity_monitor.py` | ~415 | WLAN-Watchdog, triggert Captive Portal bei anhaltendem WLAN-Ausfall (Auto-Fallback AP) |
| `gyro_service` | `core/services/gyro_service.py` | ~440 | MPU6050-Polling, Gesture-Dispatch, Kalibrierung |
| `setup_wizard` | `core/services/setup_wizard.py` | ~445 | First-Boot-State-Machine, Hardware-Fingerprint |
| `player_service` | `core/services/player_service.py` | ~550 | MPD-Steuerung (Play/Seek/Volume/Outputs) via python-mpd2 |
| `system_service` | `core/services/system_service.py` | ~825 | `/update/*`, Restart/Shutdown/Reboot, Backup-Export, OverlayFS |
| `wifi_service` | `core/services/wifi_service.py` | ~1170 | NetworkManager-Wrapper (Scan, Connect, Status, AP-Wechsel und -Wiederherstellung), Status-Timeout + Subprocess-Cleanup |

Tests: 601 gesammelt, davon 600 grün und 1 übersprungen (gemessen am Arbeitsstand `efe24ee` mit `pytest -q`). Diese Zahl steht nur hier — andere Dokumente verweisen hierauf, statt sie zu wiederholen. Hardware-Services laufen auf Windows/Mac im Mock-Modus, damit die Suite auch ohne Pi grün bleibt.

## Services im Detail

### Player Service
- **Aufgabe:** Audio-Wiedergabe steuern (Play, Pause, Skip, Volume, Seek)
- **Kommunikation:** Direkt mit MPD via `python-mpd2` (async)
- **Events:** Publiziert Player-State-Changes auf den Event-Bus
- **Kein subprocess**, kein Shell-Script. Direkter MPD-Socket.

### Card Service
- **Aufgabe:** RFID-Karten erkennen, Card-to-Content Mapping verwalten
- **Hardware:** RC522 (SPI via `spidev`), PN532 (I2C via `smbus2`), USB HID
- **Auto-Detection:** Beim Start prüfen welcher Reader angeschlossen ist
- **Events:** Publiziert `card_scanned(card_id)` → Player Service reagiert

### Library Service
- **Aufgabe:** Audio-Bibliothek verwalten (Browse, Search, Upload)
- **Storage:** `~/tonado/media/` — Ordner = Album, `cover.jpg` pro Ordner
- **Upload:** Streaming-Upload per `POST /api/library/upload/{ordner}` (max. 500 MB pro Datei, kein Resume)
- **Metadata:** Ordnername ist Titel. Dauer und eingebettete Cover liest `mutagen` aus den Audio-Dateien; ein Cover-Bild im Ordner (`cover.jpg`) hat Vorrang.

### Stream Service
- **Aufgabe:** Internetradio und Podcasts (RSS)
- **Podcast:** RSS-Feed parsen, Folgen auflisten und als Stream abspielen. **Automatischer Download der Folgen ist noch nicht umgesetzt** — die Spalten `downloaded` und `local_path` in `podcast_episodes` werden gelesen, aber nie gesetzt; es gibt keinen Download-Code. Die Config `podcasts.auto_download` ist entsprechend wirkungslos.
- **Radio:** URL-basiert, vorkonfigurierter Katalog deutscher Kindersender
- **MPD:** Streams werden als MPD-Playlist-Einträge behandelt

### Gyro Service
- **Aufgabe:** MPU6050 Gyro-Sensor auslesen, Gesten erkennen
- **Gesten:** Kippen links/rechts = Skip, Schütteln = Shuffle. Kippen vor/zurück ist an `card.remove_pauses` gekoppelt:
  - Spielt-weiter-Modus (Default): vor/zurück = Play/Pause / Stop
  - Pausiert-beim-Abnehmen-Modus: vor/zurück = Volume +/−
- **Konfigurierbar:** Sensitivity-Profile (sanft/normal/wild) über Web-UI
- **Events:** Publiziert `gesture_detected(gesture, action)` → PlaybackDispatcher führt Aktion aus
- **Basiert auf:** phonie-gyro Logik (https://github.com/t13gazh/phonie-gyro)

### Config Service
- **Aufgabe:** Alle Einstellungen zentral verwalten
- **Storage:** SQLite mit WAL-Modus (überlebt Stromausfälle)
- **Schema:** Key-Value mit Typisierung und Defaults
- **Keine Flat-Files.** Eine Datenbank für alles.

### Hardware Wizard
- **Aufgabe:** Beim ersten Boot und auf Anfrage Hardware erkennen
- **Erkennt:** Pi-Modell, RFID-Reader (SPI/I2C/USB), Audio-Output, Gyro, GPIO-Belegung
- **UI:** Web-basierter Schritt-für-Schritt-Wizard
- **Kein SSH, kein Terminal.** Alles im Browser.

### Auth Service
- **Aufgabe:** PIN-basierte Zugriffskontrolle
- **Drei Tiers:**
  - **Offen:** Player-Ansicht, keine PIN nötig
  - **Eltern:** Bibliothek, Karten, Uploads, Einstellungen — PIN geschützt
  - **Experte:** Hardware, System, WiFi, Debug — separate PIN
- **Implementierung:** PBKDF2-Hash für PINs, JWT-Token mit Tier-Claims

## Event-Bus

Leichtgewichtiger In-Process Event-Bus (asyncio). Kein externer Message-Broker (kein Redis, kein ZMQ — zu schwer für schwache Hardware wie den Pi 3B).

```python
# Beispiel: RFID-Karte löst Wiedergabe aus
card_service.on("card_scanned") → event_bus → player_service.play(card_mapping)

# Beispiel: Kind drückt GPIO-Button
button_service.on("button_press", "next") → event_bus → playback_dispatcher → player_service.next()

# Beispiel: MPD State Change → WebSocket Push
player_service.on("state_changed") → event_bus → websocket_hub.broadcast(state)
```

## Datenmodell

### SQLite Schema

Eine Datenbank (`tonado.db`), eine geteilte Verbindung (`DatabaseManager`, `core/database.py`). Quelle der Wahrheit ist `core/database.py` — der folgende Auszug ist eine Kopie davon.

```sql
-- Card-to-Content Mapping
CREATE TABLE IF NOT EXISTS cards (
    card_id TEXT PRIMARY KEY,     -- RFID UID
    name TEXT,                    -- "Die drei ???, Folge 1"
    content_type TEXT NOT NULL,   -- 'folder', 'stream', 'podcast', 'command'
    content_path TEXT NOT NULL,   -- Pfad, URL oder Kommando
    cover_path TEXT,              -- Cover-Art Pfad
    resume_position REAL DEFAULT 0,  -- Sekunden (Hörbuch-Fortschritt)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Konfiguration
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    type TEXT DEFAULT 'string'   -- 'string', 'int', 'bool', 'json'
);

-- Radio-Sender
CREATE TABLE IF NOT EXISTS radio_stations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    category TEXT DEFAULT 'custom',
    logo_url TEXT
);

-- Podcast-Feeds
CREATE TABLE IF NOT EXISTS podcasts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    feed_url TEXT NOT NULL UNIQUE,
    last_checked TIMESTAMP,
    auto_download INTEGER DEFAULT 1,   -- wirkungslos, es gibt keinen Download-Code
    logo_url TEXT
);

-- Podcast-Folgen
CREATE TABLE IF NOT EXISTS podcast_episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    podcast_id INTEGER NOT NULL REFERENCES podcasts(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    audio_url TEXT NOT NULL,
    published TEXT,
    duration TEXT,
    downloaded INTEGER DEFAULT 0,   -- wird nur gelesen, nie gesetzt
    local_path TEXT,                -- dito
    image_url TEXT,
    UNIQUE(podcast_id, audio_url)
);

-- Playlisten
CREATE TABLE IF NOT EXISTS playlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS playlist_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    content_type TEXT NOT NULL,
    content_path TEXT NOT NULL,
    title TEXT,
    UNIQUE(playlist_id, position)
);
```

Der `UNIQUE`-Index auf `playlists(name COLLATE NOCASE)` liegt bewusst **nicht** im Schema-Skript, sondern in `DatabaseManager._migrate()`: ein Bestand mit „Mix" und „mix" würde das Statement scheitern lassen, und ein Fehler innerhalb von `executescript()` bricht den Start ab — systemd würde endlos neu starten. Ebenfalls in `_migrate()`: das Nachrüsten von `podcast_episodes.image_url`.

## Filesystem-Layout (auf dem Pi)

```
/opt/tonado/                    # Anwendung
├── core/                       # Python Backend
│   ├── main.py                 # FastAPI Entry Point
│   ├── services/               # Alle Services
│   ├── routers/                # API-Routen
│   └── schemas/                # Pydantic Models
├── web/                        # Frontend Build (statisch)
├── system/                     # Install-/Boot-Skripte, systemd-Units
└── config/                     # tonado.db (SQLite)

~/tonado/                       # User-Daten
├── media/                      # Audio-Bibliothek
│   ├── Die drei Fragezeichen/
│   │   ├── cover.jpg
│   │   ├── track01.mp3
│   │   └── track02.mp3
│   └── Bibi Blocksberg/
│       └── ...
└── podcasts/                   # angelegt, aber leer — Podcast-Download ist nicht umgesetzt
```

**Logs gehen nach journald**, nicht in ein Verzeichnis unter `/opt/tonado`. Abrufen mit `journalctl -u tonado -f`; das Install-Script begrenzt das Journal auf 30 MB / 7 Tage, um SD-Schreibvorgänge zu sparen.

## Sicherheit

- **Kein `shell=True`** — nirgendwo, niemals
- **Kein `subprocess` für Player-Befehle** — MPD direkt via Socket
- **Input-Validierung** an jeder API-Grenze
- **PIN-Hashing** mit PBKDF2 (stdlib, kein C-Compiler nötig)
- **JWT-Tokens** mit kurzer Laufzeit
- **Read-Only Root-Filesystem** (OverlayFS) — optional, hinter Config-Flag `system.overlayfs_experimental`

## Performance-Ziele

| Metrik | Ziel | Grund |
|--------|------|-------|
| Frontend Bundle | < 150 KB gzipped | Schwache Hardware wie der Pi 3B (Auslieferung der Dateien) |
| API Response | < 200 ms | Gefühlte Sofort-Reaktion |
| RFID → Play | < 1 Sekunde | Kind erwartet sofortige Reaktion |
| WebSocket Latency | < 500 ms | Echtzeit-Gefühl auf dem Smartphone |
| RAM-Verbrauch Total | < 300 MB | Schwache Hardware wie der Pi 3B hat 1 GB, die sich MPD, nginx und Tonado teilen |
| Boot bis spielbereit | < 30 Sekunden | Kinder sind ungeduldig |
