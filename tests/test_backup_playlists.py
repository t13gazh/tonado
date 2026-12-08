"""Tests for playlist backup/restore and the config import allowlist."""

import aiosqlite
import pytest

from core.services.backup_service import BackupService
from core.services.config_service import ConfigService


@pytest.fixture
async def backup_service(tmp_db: aiosqlite.Connection, config_service: ConfigService):
    service = BackupService(tmp_db, config_service)
    yield service, config_service, tmp_db


async def _seed_playlist(db: aiosqlite.Connection) -> int:
    cursor = await db.execute("INSERT INTO playlists (name) VALUES ('Gute Nacht')")
    playlist_id = cursor.lastrowid
    for position, (content_type, content_path, title) in enumerate(
        [
            ("folder", "hoerspiele/baeren", "Bärengeschichte"),
            ("stream", "http://example.com/radio", "Kinderradio"),
        ],
        start=1,
    ):
        await db.execute(
            "INSERT INTO playlist_items "
            "(playlist_id, position, content_type, content_path, title) "
            "VALUES (?, ?, ?, ?, ?)",
            (playlist_id, position, content_type, content_path, title),
        )
    await db.commit()
    return playlist_id


@pytest.mark.asyncio
async def test_export_contains_playlists_with_items(backup_service) -> None:
    service, _, db = backup_service
    playlist_id = await _seed_playlist(db)

    backup = await service.export_backup()

    assert len(backup["playlists"]) == 1
    playlist = backup["playlists"][0]
    assert playlist["id"] == playlist_id
    assert playlist["name"] == "Gute Nacht"
    assert [i["content_path"] for i in playlist["items"]] == [
        "hoerspiele/baeren",
        "http://example.com/radio",
    ]
    assert playlist["items"][0]["title"] == "Bärengeschichte"
    assert playlist["items"][1]["position"] == 2


@pytest.mark.asyncio
async def test_roundtrip_restores_playlists(backup_service) -> None:
    service, _, db = backup_service
    playlist_id = await _seed_playlist(db)

    backup = await service.export_backup()

    await db.execute("DELETE FROM playlist_items")
    await db.execute("DELETE FROM playlists")
    await db.commit()

    counts = await service.import_backup(backup)
    assert counts["playlists"] == 1

    cursor = await db.execute("SELECT id, name FROM playlists")
    rows = await cursor.fetchall()
    # The id is preserved so cards pointing at "playlist:<id>" keep working.
    assert rows == [(playlist_id, "Gute Nacht")]

    cursor = await db.execute(
        "SELECT position, content_type, content_path, title FROM playlist_items "
        "WHERE playlist_id = ? ORDER BY position",
        (playlist_id,),
    )
    assert await cursor.fetchall() == [
        (1, "folder", "hoerspiele/baeren", "Bärengeschichte"),
        (2, "stream", "http://example.com/radio", "Kinderradio"),
    ]


@pytest.mark.asyncio
async def test_import_keeps_existing_playlist_of_same_name(backup_service) -> None:
    """A name collision must not duplicate or overwrite the local playlist."""
    service, _, db = backup_service
    await _seed_playlist(db)

    data = {
        "version": "1",
        "config": {},
        "cards": [],
        "radio_stations": [],
        "podcasts": [],
        "playlists": [
            {
                "id": 99,
                "name": "gute nacht",  # differs only in capitalisation
                "items": [{"position": 1, "content_type": "folder", "content_path": "x"}],
            }
        ],
    }

    counts = await service.import_backup(data)
    assert counts["playlists"] == 0

    cursor = await db.execute("SELECT COUNT(*) FROM playlists")
    assert (await cursor.fetchone())[0] == 1
    cursor = await db.execute("SELECT COUNT(*) FROM playlist_items")
    assert (await cursor.fetchone())[0] == 2


@pytest.mark.asyncio
async def test_import_rejects_playlist_item_traversal(backup_service) -> None:
    service, _, _ = backup_service
    data = {
        "version": "1",
        "config": {},
        "cards": [],
        "radio_stations": [],
        "podcasts": [],
        "playlists": [
            {
                "name": "Bad",
                "items": [
                    {
                        "position": 1,
                        "content_type": "folder",
                        "content_path": "../../etc/passwd",
                    }
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="content_path"):
        await service.import_backup(data)


@pytest.mark.asyncio
async def test_import_without_playlists_key_still_works(backup_service) -> None:
    """Backwards compatibility: backups written before playlists were included."""
    service, _, db = backup_service

    counts = await service.import_backup(
        {
            "version": "1",
            "config": {"player.max_volume": 60},
            "cards": [
                {
                    "card_id": "old1",
                    "name": "Alt",
                    "content_type": "folder",
                    "content_path": "alt/pfad",
                }
            ],
            "radio_stations": [],
            "podcasts": [],
        }
    )
    assert counts["playlists"] == 0
    assert counts["cards"] == 1

    cursor = await db.execute("SELECT COUNT(*) FROM playlists")
    assert (await cursor.fetchone())[0] == 0


@pytest.mark.asyncio
async def test_import_skips_keys_outside_allowlist(backup_service) -> None:
    """M-3: a tampered backup must not write arbitrary config keys."""
    service, config, _ = backup_service
    await config.set("auth.pin_hash.parent", "original_hash")

    counts = await service.import_backup(
        {
            "version": "1",
            "config": {
                "auth.pin_hash.parent": "attacker_hash",
                "system.shell_command": "rm -rf /",
                "player.max_volume": 65,
            },
            "cards": [],
            "radio_stations": [],
            "podcasts": [],
        }
    )

    assert counts["config"] == 1
    assert counts["config_skipped"] == 2
    assert await config.get("auth.pin_hash.parent") == "original_hash"
    assert await config.get("system.shell_command") is None
    assert await config.get("player.max_volume") == 65


@pytest.mark.asyncio
async def test_import_skips_out_of_range_value(backup_service) -> None:
    """An allowlisted key with a bogus value is skipped, not applied."""
    service, config, _ = backup_service
    await config.set("player.max_volume", 50)

    counts = await service.import_backup(
        {
            "version": "1",
            "config": {"player.max_volume": 9000},
            "cards": [],
            "radio_stations": [],
            "podcasts": [],
        }
    )

    assert counts["config"] == 0
    assert counts["config_skipped"] == 1
    assert await config.get("player.max_volume") == 50


@pytest.mark.asyncio
async def test_restore_keeps_device_state_but_never_auth_or_setup(
    backup_service,
) -> None:
    """Gyro calibration and button assignment survive a restore.

    They are wizard-written device state, not API settings — dropping them
    would make a restore on the same box look like broken gestures. auth.*
    and setup.* must still never be written: the first would lock parents
    out, the second controls the reset guard.
    """
    service, config, _ = backup_service

    counts = await service.import_backup(
        {
            "version": "1",
            "config": {
                "gyro.axis_map": {"x": "y"},
                "gyro.calibrated": True,
                "hardware.buttons": [{"gpio": 12, "action": "volume_up"}],
                "auth.pin_hash": "deadbeef",
                "setup.completed": True,
            },
            "cards": [],
            "radio_stations": [],
            "podcasts": [],
        }
    )

    assert await config.get("gyro.calibrated") is True
    assert await config.get("gyro.axis_map") == {"x": "y"}
    assert await config.get("hardware.buttons") == [
        {"gpio": 12, "action": "volume_up"}
    ]
    assert await config.get("auth.pin_hash") is None
    assert await config.get("setup.completed") is None
    assert counts["config"] == 3
    assert counts["config_skipped"] == 2
