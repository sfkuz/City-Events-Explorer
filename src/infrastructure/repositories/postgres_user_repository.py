from __future__ import annotations

from typing import Sequence

import asyncpg

from domain.users.entities import User, UserPreferences
from domain.users.enum import PreferenceCategory
from domain.users.repository import IUserRepository

_PREFERENCE_TABLES: dict[PreferenceCategory, tuple[str, str]] = {
    PreferenceCategory.GENRE: ('user_genre_preferences', 'genre'),
    PreferenceCategory.EVENT_TYPE: ('user_event_type_preferences', 'event_type'),
}


class PostgresUserRepository(IUserRepository):
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    @staticmethod
    def _map_to_domain(row: asyncpg.Record) -> UserPreferences:
        return UserPreferences(
            user_id=row['telegram_user_id'],
            notifications_enabled=row['notifications_enabled'],
            genres=list(row['genres']),
            event_types=list(row['event_types']),
        )

    async def upsert(self, user: User) -> None:
        await self._pool.execute(
            """
                INSERT INTO users (telegram_user_id, chat_id, username, language_code)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (telegram_user_id) DO UPDATE
                SET chat_id = EXCLUDED.chat_id,
                    username = EXCLUDED.username,
                    language_code = EXCLUDED.language_code,
                    is_active = true
                WHERE (users.chat_id, users.username, users.language_code, users.is_active)
                    IS DISTINCT FROM
                      (EXCLUDED.chat_id, EXCLUDED.username, EXCLUDED.language_code, true)
            """,
            user.telegram_user_id, user.chat_id, user.username, user.language_code,
        )

    async def get_preferences(self, user_id: int) -> UserPreferences:
        async with self._pool.acquire() as conn:
            return await self._fetch_preferences(conn, user_id)

    async def toggle_notifications(self, user_id: int) -> UserPreferences:
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    """
                        UPDATE users
                        SET notifications_enabled = NOT notifications_enabled
                        WHERE telegram_user_id = $1
                    """,
                    user_id,
                )
                return await self._fetch_preferences(conn, user_id)

    async def toggle_preference(self, user_id: int, category: PreferenceCategory, value: str) -> UserPreferences:
        table, column = _PREFERENCE_TABLES[category]

        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await self._lock_user(conn, user_id)
                result = await conn.execute(
                    f"DELETE FROM {table} WHERE user_id = $1 AND {column} = $2",
                    user_id, value,
                )
                if result == "DELETE 0":
                    await conn.execute(
                        f"INSERT INTO {table} (user_id, {column}) VALUES ($1, $2)",
                        user_id, value,
                    )
                return await self._fetch_preferences(conn, user_id)

    async def replace_preferences(
            self, user_id: int, category: PreferenceCategory, values: Sequence[str]
    ) -> UserPreferences:
        table, column = _PREFERENCE_TABLES[category]

        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await self._lock_user(conn, user_id)
                await conn.execute(f"DELETE FROM {table} WHERE user_id = $1", user_id)
                await conn.execute(
                    f"INSERT INTO {table} (user_id, {column}) SELECT $1, unnest($2::text[])",
                    user_id, list(values),
                )
                return await self._fetch_preferences(conn, user_id)

    @staticmethod
    async def _lock_user(conn: asyncpg.Connection, user_id: int) -> None:
        row = await conn.fetchrow(
            "SELECT telegram_user_id FROM users WHERE telegram_user_id = $1 FOR UPDATE",
            user_id,
        )
        if row is None:
            raise LookupError(f"User {user_id} not found")

    async def _fetch_preferences(self, conn: asyncpg.Connection, user_id: int) -> UserPreferences:
        row = await conn.fetchrow(
            """
                SELECT u.telegram_user_id,
                       u.notifications_enabled,
                       ARRAY(
                           SELECT g.genre FROM user_genre_preferences g
                           WHERE g.user_id = u.telegram_user_id
                           ORDER BY g.genre
                       ) AS genres,
                       ARRAY(
                           SELECT t.event_type FROM user_event_type_preferences t
                           WHERE t.user_id = u.telegram_user_id
                           ORDER BY t.event_type
                       ) AS event_types
                FROM users u
                WHERE u.telegram_user_id = $1
            """,
            user_id,
        )
        if row is None:
            raise LookupError(f"User {user_id} not found")
        return self._map_to_domain(row)