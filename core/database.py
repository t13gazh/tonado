"""Centralized database manager — single SQLite connection for all services."""

import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

logger = logging.getLogger(__name__)

# All table schemas, collected from individual services.
_SCHEMA_SQL = """
-- Card mappings (from card_service)
CREATE TABLE IF NOT EXISTS cards (
    card_id TEXT PRIMARY KEY,
    name TEXT,
    content_type TEXT NOT NULL,
    content_path TEXT NOT NULL,
    cover_path TEXT,
    resume_position REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Key-value config (from config_service)
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    type TEXT DEFAULT 'string'
);

-- Radio stations (from stream_service)
CREATE TABLE IF NOT EXISTS radio_stations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    category TEXT DEFAULT 'custom',
    logo_url TEXT
);

-- Podcasts (from stream_service)
CREATE TABLE IF NOT EXISTS podcasts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    feed_url TEXT NOT NULL UNIQUE,
    last_checked TIMESTAMP,
    auto_download INTEGER DEFAULT 1,
    logo_url TEXT
);

-- Podcast episodes (from stream_service)
CREATE TABLE IF NOT EXISTS podcast_episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    podcast_id INTEGER NOT NULL REFERENCES podcasts(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    audio_url TEXT NOT NULL,
    published TEXT,
    duration TEXT,
    downloaded INTEGER DEFAULT 0,
    local_path TEXT,
    image_url TEXT,
    UNIQUE(podcast_id, audio_url)
);

-- Playlists (from playlist_service)
CREATE TABLE IF NOT EXISTS playlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Playlist items (from playlist_service)
CREATE TABLE IF NOT EXISTS playlist_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    content_type TEXT NOT NULL,
    content_path TEXT NOT NULL,
    title TEXT,
    UNIQUE(playlist_id, position)
);

-- NOTE: the case-insensitive playlist-name index is NOT created here. It is a
-- UNIQUE index, so on an install that already holds e.g. "Mix" and "mix" the
-- statement fails — and inside executescript() that aborts startup, which
-- systemd then retries forever. It is created in _migrate() instead, where a
-- legacy duplicate is logged and tolerated.
"""


class DatabaseManager:
    """Single database connection shared across all services."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def start(self) -> None:
        """Open database, enable WAL mode, and create all tables."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(self._db_path))
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA busy_timeout=5000")
        await self._db.executescript(_SCHEMA_SQL)
        await self._migrate(self._db)
        await self._db.commit()
        logger.info("DatabaseManager started (db=%s)", self._db_path)

    @staticmethod
    async def _migrate(db: aiosqlite.Connection) -> None:
        """Idempotent column additions for schemas that evolved after release.

        SQLite lacks ``ADD COLUMN IF NOT EXISTS``; we introspect ``PRAGMA
        table_info`` and add missing columns. Cheap on every startup, safe
        across existing installs without dropping data.
        """
        cursor = await db.execute("PRAGMA table_info(podcast_episodes)")
        columns = {row[1] for row in await cursor.fetchall()}
        if "image_url" not in columns:
            await db.execute("ALTER TABLE podcast_episodes ADD COLUMN image_url TEXT")
            logger.info("Migrated podcast_episodes: added image_url column")

        # Case-insensitive uniqueness for playlist names ("Mix" vs "mix").
        # Kept out of the schema script on purpose: an install that predates
        # this index may already hold such a pair, and a failing statement in
        # executescript() aborts startup — which systemd retries forever, so
        # the box never comes up again. PlaylistService also pre-checks the
        # name with LOWER() and maps IntegrityError to DuplicatePlaylistName,
        # so skipping the index degrades the guarantee without breaking it.
        try:
            await db.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_playlists_name_nocase "
                "ON playlists(name COLLATE NOCASE)"
            )
        except sqlite3.IntegrityError:
            logger.warning(
                "Playlist names differing only in capitalisation already exist, "
                "so the uniqueness index was not created. Rename one of them in "
                "the app to restore it. Startup continues."
            )

    async def stop(self) -> None:
        """Close the database connection."""
        if self._db:
            await self._db.close()
            self._db = None

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[aiosqlite.Connection]:
        """Yield a private connection holding one exclusive write transaction.

        All services share ``connection``, so a ``rollback()`` there discards
        every uncommitted write that happened to be in flight on it — and a
        ``commit()`` from another service (a card scan, say) would publish a
        half-finished multi-statement operation. An operation that spans
        several statements and must be able to roll back therefore takes its
        own connection: ``BEGIN IMMEDIATE`` claims the writer slot up front,
        and WAL plus ``busy_timeout`` make the shared connection wait instead
        of interleaving. Commits on success, rolls back on any exception.
        """
        db = await aiosqlite.connect(str(self._db_path), isolation_level=None)
        try:
            await db.execute("PRAGMA busy_timeout=5000")
            await db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                try:
                    await db.rollback()
                except Exception:
                    logger.exception("Rollback on the private connection failed")
                raise
            else:
                await db.commit()
        finally:
            await db.close()

    @property
    def connection(self) -> aiosqlite.Connection:
        """Return the shared connection. Raises if not started."""
        if self._db is None:
            raise RuntimeError("DatabaseManager not started")
        return self._db
