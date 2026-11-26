CREATE INDEX idx_events_url ON events(url);

ALTER TABLE events DROP COLUMN IF EXISTS description;
ALTER TABLE event_listings DROP COLUMN IF EXISTS description_html;
ALTER TABLE event_listings DROP COLUMN IF EXISTS description_text;