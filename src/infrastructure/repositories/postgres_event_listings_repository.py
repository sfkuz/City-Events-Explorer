from __future__ import annotations
import logging
import json
from typing import Sequence
import asyncpg
from uuid import UUID
from datetime import datetime


from application.scraping.dto import EventCard, ListingToNormalize, PendingDetailEvent, EventDetails

logger = logging.getLogger(__name__)


class PostgresEventListingsRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def upsert_discovered_events(self, source_id: str, cards: Sequence[EventCard]) -> None:
        if not cards:
            return

        query = """
                INSERT INTO event_listings (source_id, external_event_id, source_event_url, title,
                                            event_start_at, event_end_at, city_text, location, genre, event_type,
                                            cover_image_url, price, price_currency, metadata_json,
                                            detail_status, first_seen_at, last_seen_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14::jsonb, $15, NOW(),
                        NOW()) ON CONFLICT (source_id, external_event_id) DO
                UPDATE SET
                    source_event_url = EXCLUDED.source_event_url,
                    title = EXCLUDED.title,
                    event_start_at = EXCLUDED.event_start_at,
                    event_end_at = EXCLUDED.event_end_at,
                    city_text = EXCLUDED.city_text,
                    location = EXCLUDED.location,
                    genre = COALESCE(EXCLUDED.genre, event_listings.genre),
                    event_type = COALESCE(EXCLUDED.event_type, event_listings.event_type),
                    cover_image_url = EXCLUDED.cover_image_url,
                    price = EXCLUDED.price,
                    metadata_json = EXCLUDED.metadata_json,
                    listing_status = 'active',
                    normalization_status = CASE
                        WHEN (event_listings.source_event_url, event_listings.title,
                              event_listings.event_start_at, event_listings.event_end_at,
                              event_listings.city_text, event_listings.location,
                              event_listings.genre, event_listings.event_type,
                              event_listings.cover_image_url, event_listings.price)
                            IS DISTINCT FROM
                              (EXCLUDED.source_event_url, EXCLUDED.title,
                              EXCLUDED.event_start_at, EXCLUDED.event_end_at,
                              EXCLUDED.city_text, EXCLUDED.location,
                              COALESCE(EXCLUDED.genre, event_listings.genre),
                              COALESCE(EXCLUDED.event_type, event_listings.event_type),
                              EXCLUDED.cover_image_url, EXCLUDED.price)
                        THEN 'pending'
                        ELSE event_listings.normalization_status
                    END,
                    last_seen_at = NOW()
                """

        values = []
        for card in cards:
            if card.event_start_at is None or len(card.external_event_id) > 255:
                logger.warning(f"Skipped invalid card {card.source_event_url}: no start date or too long external id")
                continue

            detail_status = 'done' if card.detail_complete else 'pending'
            meta_json = json.dumps(card.metadata_json) if card.metadata_json else '{}'

            values.append((
                source_id, card.external_event_id, card.source_event_url, card.title,
                card.event_start_at, card.event_end_at, card.city_text, card.location,
                card.genre, card.event_type, card.cover_image_url, card.price_min,
                card.price_currency, meta_json, detail_status
            ))

        try:
            await self._pool.executemany(query, values)
            logger.info(f"Upserted {len(cards)} events for source {source_id}")
        except Exception as e:
            logger.error(f"Failed to upsert events: {e}")
            raise

    async def get_pending_for_normalization(self) -> list[ListingToNormalize]:
        query = """
            SELECT id, canonical_event_id, source_event_url, title,
                event_start_at, event_end_at, city_text, location,
                genre, event_type, cover_image_url, price
            FROM event_listings
            WHERE detail_status = 'done'
                AND listing_status = 'active'
                AND normalization_status = 'pending'
            """
        rows = await self._pool.fetch(query)
        return [ListingToNormalize(
            listing_id=r['id'],
            canonical_event_id=r['canonical_event_id'],
            source_event_url=r['source_event_url'],
            title=r['title'],
            event_start_at=r['event_start_at'],
            event_end_at=r['event_end_at'],
            city_text=r['city_text'],
            location=r['location'],
            genre=r['genre'],
            event_type=r['event_type'],
            cover_image_url=r['cover_image_url'],
            price=r['price'],
        ) for r in rows]

    async def mark_as_normalized(self, conn: asyncpg.Connection, listing_id: UUID, event_id: UUID) -> None:
        await conn.execute(
            """
            UPDATE event_listings
            SET normalization_status = 'normalized',
                canonical_event_id = $2
            WHERE id = $1
            """,
            listing_id, event_id
        )

    async def mark_as_rejected(self, listing_id: UUID) -> None:
        await self._pool.execute(
            "UPDATE event_listings SET normalization_status = 'rejected' WHERE id = $1",
            listing_id, 
        )

    async def get_events_for_details(self, limit: int = 50) -> list[PendingDetailEvent]:
        query = """
            SELECT el.id, el.source_event_url, el.detail_attempts, s.code as source_code
            FROM event_listings el
            JOIN sources s ON el.source_id = s.id
            WHERE el.listing_status = 'active'
                AND el.detail_status IN ('pending', 'failed')
                AND (el.next_detail_retry_at IS NULL OR el.next_detail_retry_at <= NOW())
            ORDER BY el.first_seen_at ASC
            LIMIT $1
        """
        rows = await self._pool.fetch(query, limit)
        return [PendingDetailEvent(
            listing_id=row['id'],
            source_code=row['source_code'],
            source_event_url=row['source_event_url'],
            detail_attempts=row['detail_attempts'],
        ) for row in rows]

    async def mark_detail_success(self, listing_id: UUID, details: EventDetails) -> None:
        query = """
            UPDATE event_listings
            SET detail_status = 'done',
                price = COALESCE($2, price),
                detail_fetched_at = NOW(),
                last_error = NULL
            WHERE id = $1
        """
        await self._pool.execute(query, listing_id, details.price)
        logger.debug(f"Details successfully saved for listing {listing_id}")

    async def mark_detail_failed(self, listing_id: UUID, error_msg: str, attempts: int, next_retry: datetime, status: str) -> None:
        query = """
            UPDATE event_listings
            SET detail_status = $2,
                detail_attempts = $3,
                last_error = $4,
                last_error_at = NOW(),
                next_detail_retry_at = $5
            WHERE id = $1
        """
        await self._pool.execute(query, listing_id, status, attempts, error_msg, next_retry)
        logger.warning(f"Detail fetch failed for listing {listing_id}. Status: {status}, Next retry: {next_retry}")