-- Card notes and mulligan ratings from /cloud. Append-only and anonymous: no account, address or device is stored.
CREATE TABLE cloud_feedback (
 id uuid PRIMARY KEY,
 kind text NOT NULL CHECK(kind IN('mulligan','note')),
 detail jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX cloud_feedback_history ON cloud_feedback(created_at DESC);
INSERT INTO migrations(version) VALUES(5);
