from __future__ import annotations

from dataclasses import dataclass, field

from domain.users.enum import PrefernceCategory

@dataclass(slots=True, kw_only=True)
class User:
    user_id: int
    notifications_enabled: bool = True
    username: str | None = None
    language_code: str | None = None

@dataclass(slots=True, kw_only=True)
class UserPreferences:
    user_id: int
    notification_enabled: bool = True
    genres: list[str] = field(default_factory=list)
    event_types: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.genres and not self.event_types

    def selected(self, category: PrefernceCategory) -> list[str]:
        if category is PrefernceCategory.GENRE:
            return self.genres
        return self.event_types