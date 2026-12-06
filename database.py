import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import DB_PATH


@dataclass(frozen=True)
class TrackedPlayer:
    puuid: str
    riot_id: str
    platform: str
    note: str
    added_at: int


class Database:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tracked_players (
                    puuid TEXT PRIMARY KEY,
                    riot_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    added_at INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )

    def add_player(self, puuid: str, riot_id: str, platform: str, note: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tracked_players (puuid, riot_id, platform, note, added_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(puuid) DO UPDATE SET
                    riot_id = excluded.riot_id,
                    platform = excluded.platform,
                    note = excluded.note
                """,
                (puuid, riot_id, platform, note.strip(), int(time.time())),
            )

    def remove_player(self, puuid: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM tracked_players WHERE puuid = ?", (puuid,))

    def get_all_players(self) -> list[TrackedPlayer]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT puuid, riot_id, platform, note, added_at FROM tracked_players ORDER BY added_at DESC"
            ).fetchall()
        return [
            TrackedPlayer(
                puuid=row["puuid"],
                riot_id=row["riot_id"],
                platform=row["platform"],
                note=row["note"],
                added_at=row["added_at"],
            )
            for row in rows
        ]

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )