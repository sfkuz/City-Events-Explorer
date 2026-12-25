CREATE TABLE users (
    telegram_user_id BIGINT PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    username TEXT,
    language_code TEXT,
    notification_enabled BOOLEAN NOT NULL DEFAULT true,
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_users_notifiable
ON users (telegram_user_id)
WHERE notification_enabled AND is_active;

CREATE TRIGGER trg_users_Set_updated_at
BEFORE UPDATE ON users
FOR EACH ROW
EXECUTE FUNCTION app_private.set_updated_at();

CREATE TABLE user_genre_preferences(
    user_id BIGINT NOT NULL REFERENCES users(telegram_user_id) ON DELETE CASCADE,
    genre TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, genre)
);

CREATE INDEX idx_user_genre_preferences_genre
ON user_genre_preferences (genre, user_id);

CREATE TABLE user_event_type_preferences(
    user_id BIGINT NOT NULL REFERENCES users(telegram_user_id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, event_type)
);

CREATE INDEX idx_user_event_type_preferences_event_type
ON user_event_type_preferences (event_type, user_id);