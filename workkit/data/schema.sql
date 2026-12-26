CREATE TABLE IF NOT EXISTS tasks(
  id TEXT PRIMARY KEY COLLATE NOCASE,
  title TEXT NOT NULL, owner TEXT NOT NULL, base TEXT NOT NULL,
  start_oid TEXT NOT NULL, created TEXT NOT NULL, closed TEXT,
  review_oid TEXT, review_base TEXT
);
CREATE TABLE IF NOT EXISTS notes(
  id INTEGER PRIMARY KEY, task TEXT REFERENCES tasks(id), kind TEXT, body TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, task TEXT REFERENCES tasks(id), oid TEXT,
  base_oid TEXT, code INTEGER, seconds REAL, created TEXT, accepted INTEGER
);
CREATE TABLE IF NOT EXISTS seen(
  session TEXT, topic TEXT, stamp INTEGER, PRIMARY KEY(session, topic)
);
CREATE INDEX IF NOT EXISTS notes_task ON notes(task, id);
CREATE INDEX IF NOT EXISTS runs_task ON runs(task, id);
