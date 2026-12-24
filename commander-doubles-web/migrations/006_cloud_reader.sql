-- Marks entries the league administrator wrote, and holds the one read-only key for reading /cloud feedback.
ALTER TABLE cloud_feedback ADD COLUMN from_owner boolean NOT NULL DEFAULT false;
CREATE TABLE cloud_reader (
 only_row boolean PRIMARY KEY DEFAULT true CHECK(only_row),
 token_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO migrations(version) VALUES(6);
