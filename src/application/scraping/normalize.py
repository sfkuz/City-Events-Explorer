import logging
from collections import Counter

import asyncpg

from domain.events.entities import Event
from infrastructure.repositories.postgres_event_repository import PostgresEventRepository
from infrastructure.repositories.postgres_event_listings_repository import PostgresEventListingsRepository
from domain.events.enum import AVAILABLE_GENRES, AVAILABLE_TYPES
from application.scraping.dto import ListingToNormalize

logger = logging.getLogger(__name__)

class NormalizationService:
    def __init__(self,
                 pool: asyncpg.Pool,
                 listings_repo: PostgresEventListingsRepository,
                 event_repo: PostgresEventRepository):
        self._pool = pool
        self._listings_repo = listings_repo
        self._event_repo = event_repo

    async def run_normalization(self) -> None:
        logger.info('Starting normalization service')

        listings = await self._listings_repo.get_pending_for_normalization()
        if not listings:
            logger.info('No unprocessed events found')
            return

        results = Counter()

        for listing in listings:
            try:
                event = self._build_event(listing)

                if event is None:
                    await self._listings_repo.mark_as_rejected(listing.listing_id)
                    results['rejected'] += 1
                else:
                    await self._save(listing, event)
                    results['saved'] += 1
            except Exception:
                logger.error(f'Failed to normalize listing {listing.listing_id}', exc_info=True)
                results['failed'] += 1

        logger.info(f"Normalization finished. saved={results['saved']}, rejected={results['rejected']}, failed={results['failed']}")

    @staticmethod
    def _build_event(listing: ListingToNormalize) -> Event | None:
        genres = [g.strip() for g in str(listing.genre or "").lower().split(",")]
        genre = next((g for g in genres if g in AVAILABLE_GENRES), None)
        if genre is None:
            return None

        event_type = str(listing.event_type).lower() if listing.event_type else ""
        if event_type not in AVAILABLE_TYPES:
            event_type = None

        try:
            return Event(
                title=listing.title,
                location=listing.location or listing.city_text,
                genre=genre,
                event_type=event_type,
                start_at=listing.event_start_at,
                end_at=listing.event_end_at,
                organizer_name="unknown",
                url=listing.source_event_url,
                cover_image_url=listing.cover_image_url,
                price=listing.price,
            )
        except ValueError as e:
            logger.warning(f'Listing {listing.listing_id} has invalid data: {e}')
            return None
        
    async def _save(self, listing: ListingToNormalize, event: Event) -> None:
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                event_id = listing.canonical_event_id
                updated = False

                if event_id is not None:
                    updated = await self._event_repo.update(conn, event_id, event)

                if not updated:
                    event_id = await self._event_repo.insert(conn, event)

                await self._listings_repo.mark_as_normalized(conn, listing.listing_id, event_id)