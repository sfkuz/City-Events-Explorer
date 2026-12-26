from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

from domain.users.entities import User, UserPreferences
from domain.users.enum import PreferenceCategory

class IUserRepository(ABC):

    @abstractmethod
    async def upsert(self, user: User) -> None:
        ...

    @abstractmethod
    async def get_preferences(self, user_id: int) -> UserPreferences:
        ...

    @abstractmethod
    async def toggle_notifications(self, user_id: int) -> UserPreferences:
        ...

    @abstractmethod
    async def toggle_preference(self, user_id: int, category: PreferenceCategory, value: str) -> UserPreferences:
        ...

    @abstractmethod
    async def replace_preferences(
            self, user_id: int, category: PreferenceCategory, values: Sequence[str]) -> UserPreferences:
        ...