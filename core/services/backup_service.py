"""Backup and restore service.

Exports config, card mappings, streams and playlists as a single JSON file.
Imports/restores from a backup file.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from core.schemas.config_whitelist import validate_public_config
from core.services.base import BaseService
from core.services.config_service import ConfigService
from core.services.system_service import VERSION

logger = logging.getLogger(__name__)


_SENSITIVE_KEY_EXACT = {"auth.jwt_secret", "auth.pin_hash.parent", "auth.pin_hash.expert"}

# Backup schema versions this service knows how to restore. A backup tagged
# with anything else is likely from a future Tonado build and importing it
# blindly would drop fields silently.
_KNOWN_BACKUP_VERSIONS = {"1"}

# Restore writes config keys the public API also accepts, validated with the
# same type/range rules (core.schemas.config_whitelist). A tampered or very old
# backup therefore cannot touch auth.* (PIN hashes, JWT secret — would lock
# parents out), setup.* (the wizard-completed state the reset guard hangs on),
# audio.* or wifi.* (belong to the originating box). Anything else is counted in
# `config_skipped` and logged, never applied silently.
#
# On top of that, the keys below are restored as-is. They are device state the
# wizard wrote, not settings the API exposes, and dropping them would mean a
# restore on the same box silently loses the gyro calibration and the button
# assignment — the parents-facing backup doc promises they come back. They carry
# no authorisation, and a restore onto *different* hardware is covered by the
# documented advice to re-run the wizard afterwards.
_RESTORE_DEVICE_KEYS = frozenset(
    {
        "gyro.axis_map",
        "gyro.bias",
        "gyro.calibrated",
        "hardware.buttons",
        "hardware.rfid_type",
        "hardware.rfid_device",
        "hardware.pi_model",
        "hardware.pi_ram_mb",
    }
)


class BackupService(BaseService):
    """Manages backup and restore of Tonado configuration."""

    def __init__(self, db: aiosqlite.Connection, config: ConfigService) -> None:
        super().__init__()
        self._db = db
        self._config = config

    @staticmethod
    def _is_sensitive(key: str) -> bool:
        """Check if a config key contains sensitive data."""
        if key in _SENSITIVE_KEY_EXACT:
            return True
        k = key.lower()
        # The word list, not the exact set above, is what keeps the promise in
        # docs/fuer-eltern/datenschutz.md once someone adds a new key. It
        # therefore covers the usual spellings rather than only today's keys:
        # a leak here is silent, and the backup file is made to be passed on.
        return any(
            word in k
            for word in (
                "secret",
                "pin_hash",
                "password",
                "passphrase",
                "psk",
                "token",
                "credential",
                "private_key",
            )
        )

    async def export_backup(self) -> dict[str, Any]:
        """Export all config and card mappings as a JSON-serializable dict.

        Sensitive keys (JWT secrets, PIN hashes, etc.) are excluded.
        """
        # Config — filter out secrets
        raw_config = await self._config.get_all()
        all_config = {k: v for k, v in raw_config.items() if not self._is_sensitive(k)}

        # Cards
        cursor = await self._db.execute(
            "SELECT card_id, name, content_type, content_path, cover_path, resume_position "
            "FROM cards ORDER BY name"
        )
        cards = [
            {
                "card_id": row[0],
                "name": row[1],
                "content_type": row[2],
                "content_path": row[3],
                "cover_path": row[4],
                "resume_position": row[5] or 0,
            }
            for row in await cursor.fetchall()
        ]

        # Radio stations (custom only)
        cursor = await self._db.execute(
            "SELECT name, url, category FROM radio_stations WHERE category = 'custom'"
        )
        stations = [
            {"name": row[0], "url": row[1], "category": row[2]}
            for row in await cursor.fetchall()
        ]

        # Podcasts
        cursor = await self._db.execute(
            "SELECT name, feed_url, auto_download FROM podcasts"
        )
        podcasts = [
            {"name": row[0], "feed_url": row[1], "auto_download": bool(row[2])}
            for row in await cursor.fetchall()
        ]

        # Playlists with their items. The id is exported on purpose: cards of
        # content_type "playlist" store "playlist:<id>" in content_path, so
        # dropping the id would break those card assignments on restore.
        cursor = await self._db.execute(
            "SELECT id, name, created_at FROM playlists ORDER BY name"
        )
        playlist_rows = await cursor.fetchall()
        playlists = []
        for pl_id, pl_name, pl_created in playlist_rows:
            cursor = await self._db.execute(
                "SELECT position, content_type, content_path, title "
                "FROM playlist_items WHERE playlist_id = ? ORDER BY position",
                (pl_id,),
            )
            playlists.append(
                {
                    "id": pl_id,
                    "name": pl_name,
                    "created_at": pl_created,
                    "items": [
                        {
                            "position": row[0],
                            "content_type": row[1],
                            "content_path": row[2],
                            "title": row[3],
                        }
                        for row in await cursor.fetchall()
                    ],
                }
            )

        backup = {
            "version": "1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "tonado_version": VERSION,
            "config": all_config,
            "cards": cards,
            "radio_stations": stations,
            "podcasts": podcasts,
            "playlists": playlists,
        }

        logger.info(
            "Backup created: %d config keys, %d cards, %d stations, %d podcasts, "
            "%d playlists",
            len(all_config), len(cards), len(stations), len(podcasts), len(playlists),
        )
        return backup

    async def export_to_file(self, path: Path) -> Path:
        """Export backup to a JSON file."""
        data = await self.export_backup()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Backup written to %s", path)
        return path

    @staticmethod
    def _path_looks_unsafe(path: str) -> bool:
        """Reject parent-directory traversal, absolute paths, and Windows-style paths."""
        if not path:
            return False
        if ".." in path or path.startswith(("/", "~")) or "\\" in path:
            return True
        return False

    @staticmethod
    def _validate_backup(data: dict[str, Any]) -> list[str]:
        """Validate backup structure. Returns list of errors (empty = valid)."""
        errors: list[str] = []
        version = data.get("version")
        if not isinstance(version, str):
            errors.append("Missing or invalid 'version' field")
        elif version not in _KNOWN_BACKUP_VERSIONS:
            errors.append(
                f"Backup version '{version}' is not supported — "
                "maybe from a newer Tonado build"
            )
        for i, card in enumerate(data.get("cards", [])):
            if not isinstance(card, dict):
                errors.append(f"cards[{i}]: not a dict")
                continue
            for field in ("card_id", "name", "content_type", "content_path"):
                if not isinstance(card.get(field), str) or not card[field].strip():
                    errors.append(f"cards[{i}]: missing or empty '{field}'")
            for path_field in ("content_path", "cover_path"):
                path = card.get(path_field)
                if isinstance(path, str) and BackupService._path_looks_unsafe(path):
                    errors.append(
                        f"cards[{i}]: {path_field} contains path traversal or absolute path"
                    )
        for i, station in enumerate(data.get("radio_stations", [])):
            if not isinstance(station, dict):
                errors.append(f"radio_stations[{i}]: not a dict")
                continue
            for field in ("name", "url"):
                if not isinstance(station.get(field), str) or not station[field].strip():
                    errors.append(f"radio_stations[{i}]: missing or empty '{field}'")
        for i, podcast in enumerate(data.get("podcasts", [])):
            if not isinstance(podcast, dict):
                errors.append(f"podcasts[{i}]: not a dict")
                continue
            for field in ("name", "feed_url"):
                if not isinstance(podcast.get(field), str) or not podcast[field].strip():
                    errors.append(f"podcasts[{i}]: missing or empty '{field}'")
        for i, playlist in enumerate(data.get("playlists", [])):
            if not isinstance(playlist, dict):
                errors.append(f"playlists[{i}]: not a dict")
                continue
            if not isinstance(playlist.get("name"), str) or not playlist["name"].strip():
                errors.append(f"playlists[{i}]: missing or empty 'name'")
            items = playlist.get("items", [])
            if not isinstance(items, list):
                errors.append(f"playlists[{i}]: 'items' must be a list")
                continue
            for j, item in enumerate(items):
                if not isinstance(item, dict):
                    errors.append(f"playlists[{i}].items[{j}]: not a dict")
                    continue
                for field in ("content_type", "content_path"):
                    if not isinstance(item.get(field), str) or not item[field].strip():
                        errors.append(
                            f"playlists[{i}].items[{j}]: missing or empty '{field}'"
                        )
                path = item.get("content_path")
                if isinstance(path, str) and BackupService._path_looks_unsafe(path):
                    errors.append(
                        f"playlists[{i}].items[{j}]: content_path contains path "
                        "traversal or absolute path"
                    )
        if not isinstance(data.get("config", {}), dict):
            errors.append("'config' must be a dict")
        return errors

    async def import_backup(self, data: dict[str, Any]) -> dict[str, int]:
        """Import a backup, restoring config, cards, stations, and podcasts.

        Validates structure before importing. Returns counts of imported items.
        Raises ValueError if backup is malformed.
        """
        errors = self._validate_backup(data)
        if errors:
            raise ValueError(f"Invalid backup: {'; '.join(errors[:5])}")

        counts = {
            "config": 0,
            "config_skipped": 0,
            "cards": 0,
            "stations": 0,
            "podcasts": 0,
            "playlists": 0,
        }

        # Restore config — allowlist only, see module comment
        skipped_keys: list[str] = []
        for key, value in data.get("config", {}).items():
            if not isinstance(key, str):
                counts["config_skipped"] += 1
                continue
            if key in _RESTORE_DEVICE_KEYS:
                checked = value
            else:
                try:
                    checked = validate_public_config(key, value)
                except ValueError as exc:
                    skipped_keys.append(f"{key} ({exc})")
                    counts["config_skipped"] += 1
                    continue
            await self._config.set(key, checked)
            counts["config"] += 1
        if skipped_keys:
            logger.warning(
                "Backup import skipped %d config key(s) not settable via the "
                "public API: %s",
                len(skipped_keys), ", ".join(skipped_keys),
            )

        # Restore cards
        for card in data.get("cards", []):
            await self._db.execute(
                "INSERT OR REPLACE INTO cards "
                "(card_id, name, content_type, content_path, cover_path, resume_position) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    card["card_id"],
                    card["name"],
                    card["content_type"],
                    card["content_path"],
                    card.get("cover_path"),
                    card.get("resume_position", 0),
                ),
            )
            counts["cards"] += 1

        # Restore custom radio stations
        for station in data.get("radio_stations", []):
            await self._db.execute(
                "INSERT OR IGNORE INTO radio_stations (name, url, category) VALUES (?, ?, ?)",
                (station["name"], station["url"], station.get("category", "custom")),
            )
            counts["stations"] += 1

        # Restore podcasts
        for podcast in data.get("podcasts", []):
            await self._db.execute(
                "INSERT OR IGNORE INTO podcasts (name, feed_url, auto_download) VALUES (?, ?, ?)",
                (podcast["name"], podcast["feed_url"], int(podcast.get("auto_download", True))),
            )
            counts["podcasts"] += 1

        # Restore playlists. The original id is kept so that cards pointing at
        # "playlist:<id>" keep working. OR IGNORE covers both collisions on an
        # already-populated box: a taken id and a name that only differs in
        # capitalisation (unique NOCASE index). A skipped playlist keeps its
        # existing content, so its items are skipped too.
        for playlist in data.get("playlists", []):
            cursor = await self._db.execute(
                "INSERT OR IGNORE INTO playlists (id, name, created_at) VALUES (?, ?, ?)",
                (playlist.get("id"), playlist["name"], playlist.get("created_at")),
            )
            if cursor.rowcount == 0:
                logger.info(
                    "Playlist '%s' already exists, left untouched", playlist["name"]
                )
                continue
            playlist_id = cursor.lastrowid
            for position, item in enumerate(playlist.get("items", []), start=1):
                await self._db.execute(
                    "INSERT OR IGNORE INTO playlist_items "
                    "(playlist_id, position, content_type, content_path, title) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        playlist_id,
                        item.get("position", position),
                        item["content_type"],
                        item["content_path"],
                        item.get("title"),
                    ),
                )
            counts["playlists"] += 1

        await self._db.commit()

        logger.info(
            "Backup imported: %d config (%d skipped), %d cards, %d stations, "
            "%d podcasts, %d playlists",
            counts["config"], counts["config_skipped"], counts["cards"],
            counts["stations"], counts["podcasts"], counts["playlists"],
        )
        return counts

    async def import_from_file(self, path: Path) -> dict[str, int]:
        """Import backup from a JSON file."""
        data = json.loads(path.read_text(encoding="utf-8"))
        return await self.import_backup(data)
