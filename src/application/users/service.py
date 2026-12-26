from __future__ import annotations

from domain.events.enum import AVAILABLE_GENRES, AVAILABLE_TYPES
from domain.users.entities import User, UserPreferences
from domain.users.enum import PreferenceCategory
from domain.users.repository import IUserRepository

_AVAILABLE_VALUES: dict[PreferenceCategory, list[str]] = {
    PreferenceCategory.GENRE: AVAILABLE_GENRES,
    PreferenceCategory.EVENT_TYPE: AVAILABLE_TYPES,
}

class InvalidPreferenceError(ValueError):
    """Raised when a preference category or value is not supported."""

class UserPreferencesService:
    def __init__(self, user_repository: IUserRepository):
        self._user_repository = user_repository

    async def register_or_touch(self, user: User) -> None:
        await self._user_repository.upsert(user)

    async def get_preferences(self, user_id: int) -> UserPreferences:
        return await self._user_repository.get_preferences(user_id)

    async def toggle_notifications(self, user_id: int) -> UserPreferences:
        return await self._user_repository.toggle_notifications(user_id)

    async def toggle_value(self, user_id: int, category: str, value: str | None) -> UserPreferences:
        parsed = self._parse_category(category)
        if value is None or value not in _AVAILABLE_VALUES[parsed]:
            raise InvalidPreferenceError(f"Unknown {parsed.value} value: {value!r}")
        return await self._user_repository.toggle_preference(user_id, parsed, value)

    async def select_all(self, user_id: int, category: str) -> UserPreferences:
        parsed = self._parse_category(category)
        return await self._user_repository.replace_preferences(user_id, parsed, _AVAILABLE_VALUES[parsed])

    async def clear_all(self, user_id: int, category: str) -> UserPreferences:
        parsed = self._parse_category(category)
        return await self._user_repository.replace_preferences(user_id, parsed, [])

    @staticmethod
    def _parse_category(category: str) -> PreferenceCategory:
        try:
            return PreferenceCategory(category)
        except ValueError as e:
            raise InvalidPreferenceError(f"Unknown preference category: {category!r}") from e