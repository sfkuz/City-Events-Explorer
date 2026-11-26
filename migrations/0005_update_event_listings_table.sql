ALTER TABLE event_listings
ADD COLUMN canonical_event_id UUID REFERENCES events(id) ON DELETE SET NULL;

ALTER TABLE event_listings
ADD CONSTRAINT event_listings_canonical_event_id_unique UNIQUE (canonical_event_id);