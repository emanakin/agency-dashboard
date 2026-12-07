PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO metadata VALUES ('schema_version', '1');
CREATE TABLE IF NOT EXISTS records (
  kind TEXT NOT NULL CHECK(kind IN ('sources','organizations','offices','contacts','routes','applicants','shortlists','searches')),
  id TEXT NOT NULL,
  organization_id TEXT,
  payload TEXT NOT NULL CHECK(json_valid(payload)),
  updated_at TEXT NOT NULL,
  PRIMARY KEY(kind,id)
);
CREATE INDEX IF NOT EXISTS records_organization ON records(organization_id,kind);
CREATE TABLE IF NOT EXISTS batches (
  id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, input_path TEXT NOT NULL,
  imported_at TEXT NOT NULL, summary TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 50,
  scope TEXT NOT NULL, instruction TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','in_progress','done','blocked')),
  owner TEXT, lease_until TEXT, attempts INTEGER NOT NULL DEFAULT 0,
  result TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  sequence INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL,
  event_type TEXT NOT NULL, entity_id TEXT NOT NULL, details TEXT NOT NULL
);
