from __future__ import annotations

from datetime import datetime
from abc import ABC, abstractmethod
from typing import Any, Sequence
from uuid import UUID

from domain.events.entities import Event

class IEventRepository(ABC):

    @abstractmethod
    async def insert(self, conn: Any, event: Event) -> UUID:
        ...

    @abstractmethod
    async def update(self, conn: Any, event_id: UUID, event: Event) -> bool:
        ...

    @abstractmethod
    async def get_by_id(self, event_id: UUID) -> Event | None:
        ...

    @abstractmethod
    async def get_all(self, limit: int = 100) -> Sequence[Event]:
        ...

    @abstractmethod
    async def delete(self, event_id: UUID) -> None:
        ...

    @abstractmethod
    async def get_by_event_type(self, event_type: str) -> Sequence[Event]:
        ...

    @abstractmethod
    async def get_by_event_genre(self, genre: str) -> Sequence[Event]:
        ...

    @abstractmethod
    async def get_by_start_at(self, start_at: datetime) -> Sequence[Event]:
        ...

    @abstractmethod
    async def search_events(
            self,
            genres: list[str] | None = None,
            types: list[str] | None = None,
            date_from: datetime | None = None,
            date_to: datetime | None = None,
            limit: int = 1,
            offset: int = 0
    ) -> Sequence[Event]:
        ...

    @abstractmethod
    async def count_search_events(
            self,
            genres: list[str] | None = None,
            types: list[str] | None = None,
            date_from: datetime | None = None,
            date_to: datetime | None = None
    ) -> int:
        ...