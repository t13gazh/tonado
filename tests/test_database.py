"""Tests for DatabaseManager startup and migrations."""

from __future__ import annotations

from pathlib import Path

import aiosqlite
import pytest

from core.database import DatabaseManager


@pytest.mark.asyncio
async def test_startup_survives_legacy_case_duplicate_playlists(
    tmp_path: Path, caplog
) -> None:
    """An install holding "Mix" and "mix" must still boot.

    The case-insensitive UNIQUE index cannot be created on such a database.
    While it lived in the schema script, that failure propagated out of
    executescript() and aborted startup — and systemd restarts the service,
    so the box would never come up again. Losing the index is acceptable
    (PlaylistService pre-checks names itself); losing the box is not.
    """
    db_path = tmp_path / "legacy.db"

    # Build a pre-index database with the offending pair.
    async with aiosqlite.connect(str(db_path)) as db:
        await db.execute(
            "CREATE TABLE playlists ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "name TEXT NOT NULL, "
            "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        )
        await db.execute("INSERT INTO playlists (name) VALUES ('Mix')")
        await db.execute("INSERT INTO playlists (name) VALUES ('mix')")
        await db.commit()

    mgr = DatabaseManager(db_path)
    with caplog.at_level("WARNING"):
        await mgr.start()  # must not raise
    try:
        conn = mgr.connection
        cursor = await conn.execute("SELECT name FROM playlists ORDER BY name")
        names = [row[0] for row in await cursor.fetchall()]
        # Both rows are still there — no silent data loss.
        assert names == ["Mix", "mix"]
    finally:
        await mgr.stop()

    assert any(
        "differing only in capitalisation" in r.message for r in caplog.records
    ), "the skipped index must be reported so the owner can fix the names"


@pytest.mark.asyncio
async def test_startup_creates_name_index_on_clean_db(tmp_path: Path) -> None:
    """On a clean database the uniqueness index is in place."""
    mgr = DatabaseManager(tmp_path / "clean.db")
    await mgr.start()
    try:
        conn = mgr.connection
        cursor = await conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='index' AND name='idx_playlists_name_nocase'"
        )
        assert await cursor.fetchone() is not None

        await conn.execute("INSERT INTO playlists (name) VALUES ('Mix')")
        await conn.commit()
        with pytest.raises(Exception):
            await conn.execute("INSERT INTO playlists (name) VALUES ('mix')")
            await conn.commit()
    finally:
        await mgr.stop()
