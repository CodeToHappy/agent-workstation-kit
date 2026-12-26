"""Local, inspectable Markdown memory with SQLite search and successor links."""
from __future__ import annotations

import hashlib
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .project import KitError, confined, identity, linked, now

MAX_BODY = 300_000


def _slug(value):
    return identity(value.lower())


@contextmanager
def _db(path, *, read=False):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS notes(
        slug TEXT PRIMARY KEY, description TEXT NOT NULL, layer TEXT NOT NULL,
        status TEXT NOT NULL, superseded_by TEXT NOT NULL DEFAULT '',
        body TEXT NOT NULL, modified TEXT NOT NULL, digest TEXT NOT NULL
      );
      CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(slug,description,body,content='notes',content_rowid='rowid');
      CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    """)
    try:
        yield db
        if not read:
            db.commit()
    finally:
        db.close()


def _frontmatter(text):
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        raise KitError("Memory frontmatter is incomplete.")
    values = {}
    for line in text[4:end].splitlines():
        key, sep, value = line.partition(":")
        if sep:
            values[key.strip()] = value.strip().strip("[]\"'")
    return values, text[end + 5:]


def _read(path):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeError as exc:
        raise KitError("Memory must be UTF-8.") from exc
    if len(text) > MAX_BODY:
        raise KitError("Memory note is too large.")
    meta, body = _frontmatter(text)
    slug = path.stem
    if _slug(slug) != slug:
        raise KitError("Memory filename must be a short slug.")
    return {
        "slug": slug, "description": meta.get("description") or body.splitlines()[0][:140],
        "layer": meta.get("layer", "M5"), "status": meta.get("status", "active"),
        "supersedes": meta.get("supersedes", ""), "superseded_by": meta.get("superseded_by", ""),
        "body": body.strip(), "modified": meta.get("modified", now()),
    }


def _write(path, note):
    text = (
        "---\n"
        f"name: {note['slug']}\n"
        f"description: {note['description']}\n"
        f"layer: {note['layer']}\n"
        f"status: {note['status']}\n"
        + (f"supersedes: [{note['supersedes']}]\n" if note["supersedes"] else "")
        + (f"superseded_by: {note['superseded_by']}\n" if note["superseded_by"] else "")
        + f"modified: {note['modified']}\n---\n\n{note['body']}\n"
    )
    if linked(path):
        raise KitError("Refusing to write a linked memory file.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class Memory:
    def __init__(self, root):
        self.root = Path(root).resolve()
        if linked(self.root):
            raise KitError("Memory root cannot be a link.")
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "index.sqlite"

    def reindex(self):
        notes = [_read(path) for path in self.root.glob("*.md") if path.name != "MEMORY.md"]
        with _db(self.index) as db:
            db.execute("DELETE FROM notes")
            db.execute("DELETE FROM notes_fts")
            for note in notes:
                digest = hashlib.sha256(note["body"].encode()).hexdigest()
                db.execute("INSERT OR REPLACE INTO notes VALUES(?,?,?,?,?,?,?,?)",
                           (note["slug"], note["description"], note["layer"], note["status"],
                            note["superseded_by"], note["body"], note["modified"], digest))
            for note in notes:
                if note["supersedes"]:
                    for old in note["supersedes"].split(","):
                        old = old.strip()
                        if old and (self.root / f"{old}.md").is_file():
                            db.execute("UPDATE notes SET status='superseded',superseded_by=? WHERE slug=?",
                                       (note["slug"], old))
            for row in db.execute("SELECT rowid,slug,description,body FROM notes"):
                db.execute("INSERT INTO notes_fts(rowid,slug,description,body) VALUES(?,?,?,?)", row)
        return len(notes)

    def _resolve(self, db, slug):
        path, seen = [], set()
        while True:
            if slug in seen:
                raise KitError("Memory successor chain contains a cycle.")
            seen.add(slug); path.append(slug)
            row = db.execute("SELECT status,superseded_by,description,layer FROM notes WHERE slug=?", (slug,)).fetchone()
            if not row:
                raise KitError("Memory successor is missing.")
            if row[0] == "active":
                if row[1]:
                    raise KitError("Active memory has a successor marker.")
                incoming = db.execute(
                    "SELECT slug FROM notes WHERE superseded_by=? AND status='active'", (slug,)
                ).fetchall()
                if incoming:
                    raise KitError("Active memory has an ambiguous successor relation.")
                return slug, path, row
            targets = [row[1]] if row[1] else []
            if len(targets) != 1:
                raise KitError("Memory successor is missing or ambiguous.")
            slug = targets[0]

    def search(self, query, limit=5, history=False):
        if not isinstance(query, str) or not query.strip() or not 1 <= int(limit) <= 50:
            raise KitError("Supply a query and a limit from 1 to 50.")
        self.reindex()
        with _db(self.index) as db:
            tokens = [t for t in re.findall(r"[\w-]+", query, re.UNICODE) if t]
            match = " OR ".join('"'+t.replace('"', '\"')+'"' for t in tokens)
            if not match:
                raise KitError("Query has no searchable terms.")
            rows = db.execute(
                "SELECT n.slug,n.description,n.layer,n.status,n.body FROM notes_fts f "
                "JOIN notes n ON n.rowid=f.rowid WHERE notes_fts MATCH ? "
                "ORDER BY bm25(notes_fts) LIMIT ?", (match, int(limit) * 3)).fetchall()
            results = []
            for slug, desc, layer, status, body in rows:
                if status == "active":
                    self._resolve(db, slug)
                if not history and status != "active":
                    try:
                        current, chain, current_row = self._resolve(db, slug)
                    except KitError:
                        continue
                    results.append({"slug": current, "description": current_row[2], "layer": current_row[3],
                                    "redirect_chain": chain, "body": body})
                else:
                    results.append({"slug": slug, "description": desc, "layer": layer,
                                    "status": status, "body": body})
            return results[:int(limit)]

    def store(self, slug, description, body, *, layer="M5", supersedes=""):
        slug = _slug(slug)
        if not description or not body or len(body) > MAX_BODY:
            raise KitError("Supply a description and a non-empty body.")
        path = confined(self.root, slug + ".md")
        if path.exists() and linked(path):
            raise KitError("Refusing a linked memory path.")
        note = {"slug": slug, "description": description, "layer": layer, "status": "active",
                "supersedes": supersedes, "superseded_by": "", "body": body, "modified": now()}
        _write(path, note)
        return {"saved": True, "slug": slug, "supersedes": supersedes}

    def read(self, slug):
        slug = _slug(slug)
        self.reindex()
        with _db(self.index) as db:
            row = db.execute("SELECT status,superseded_by,description,layer,body FROM notes WHERE slug=?", (slug,)).fetchone()
            if not row:
                raise KitError("Memory note not found.")
            result = {"slug": slug, "description": row[2], "layer": row[3], "status": row[0], "body": row[4]}
            if row[0] != "active":
                current, chain, current_row = self._resolve(db, slug)
                result.update(current=current, redirect_chain=chain, current_description=current_row[2])
            return result
