from __future__ import annotations

from dataclasses import dataclass, field

from domain.users.enum import PreferenceCategory

@dataclass(slots=True, kw_only=True)
class User:
    telegram_user_id: int
    chat_id: int
    username: str | None = None
    language_code: str | None = None

@dataclass(slots=True, kw_only=True)
class UserPreferences:
    user_id: int
    notifications_enabled: bool = True
    genres: list[str] = field(default_factory=list)
    event_types: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.genres and not self.event_types

    def selected(self, category: PreferenceCategory) -> list[str]:
        if category is PreferenceCategory.GENRE:
            return self.genres
        return self.event_types