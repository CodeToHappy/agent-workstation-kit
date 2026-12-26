"""Small project memory. Markdown owns the facts. SQLite owns a disposable index."""
from __future__ import annotations

import hashlib
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .privacy import categories, clean_text
from .project import KitError, confined, identity, linked, now

MAX_BODY = 300_000
LAYERS = {"M1", "M2", "M3", "M4", "M5"}


def _slug(value):
    return identity(value.lower())


def _tokens(text):
    # Split Han characters so an adjacent phrase can match inside a sentence.
    # FTS5's default unicode61 tokenizer keeps long runs of Han together.
    return re.sub(r"([\u3400-\u9fff])", r" \1 ", text)


def _references(value):
    return [_slug(s.strip()) for s in value.split(",") if s.strip()]


def _parse(path, raw):
    slug = path.stem
    if _slug(slug) != slug:
        raise KitError("Memory filenames must be lowercase identifiers.")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    fields = {}
    if text.startswith("---\n"):
        front, end, text = text[4:].partition("\n---\n")
        if not end:
            raise KitError("Memory frontmatter is incomplete.")
        for line in front.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip().strip("[]\"'")
    text = text.strip()
    if not text or len(text) > MAX_BODY or categories(text):
        raise KitError("Empty, oversized or potentially sensitive memory.")
    layer = fields.get("layer", "M5")
    if layer not in LAYERS or fields.get("status", "active") not in {"active", "superseded", "archived"}:
        raise KitError("Invalid memory layer or status.")
    return {
        "slug": slug, "description": clean_text(fields.get("description") or text.splitlines()[0][:140]),
        "layer": layer, "status": fields.get("status", "active"), "body": text,
        "supersedes": _references(fields.get("supersedes", "")),
        "next": _references(fields.get("superseded_by", "")),
    }


def _index(db, root, force):
    files = []
    fingerprint = hashlib.sha256(b"kit:v1")
    for path in sorted(root.glob("*.md")):
        if linked(path) or not path.is_file() or path.stat().st_size > MAX_BODY * 4 + 4096:
            raise KitError("Unsupported memory file.")
        raw = path.read_bytes()
        fingerprint.update(path.name.encode() + b"\0" + hashlib.sha256(raw).digest())
        files.append((path, raw))
    key = fingerprint.hexdigest()
    if not force and db.execute("SELECT 1 FROM version WHERE digest=?", (key,)).fetchone():
        return len(files)
    docs = {path.stem: _parse(path, raw) for path, raw in files}
    # Build links after collecting all notes. File iteration order must not choose a winner.
    targets = {slug: set(doc["next"]) for slug, doc in docs.items()}
    for slug, doc in docs.items():
        for old in doc["supersedes"]:
            if old not in docs:
                raise KitError("Memory successor is missing or ambiguous.")
            targets[old].add(slug)
    db.execute("DELETE FROM catalog")
    db.execute("DELETE FROM terms")
    for slug, doc in docs.items():
        choices = targets[slug]
        status = "superseded" if choices else doc["status"]
        successor = next(iter(choices)) if len(choices) == 1 else ""
        db.execute("INSERT INTO catalog VALUES(?,?,?,?,?,?)",
                   (slug, doc["description"], doc["layer"], status, successor, doc["body"]))
        db.execute("INSERT INTO terms VALUES(?,?,?)",
                   (slug, _tokens(doc["description"]), _tokens(doc["body"])))
    db.execute("DELETE FROM version")
    db.execute("INSERT INTO version VALUES(?)", (key,))
    return len(files)


def _resolve(db, slug):
    chain = []
    while True:
        if slug in chain:
            raise KitError("Memory successor chain contains a cycle.")
        chain.append(slug)
        row = db.execute("SELECT * FROM catalog WHERE slug=?", (slug,)).fetchone()
        if not row:
            raise KitError("Memory successor is missing or ambiguous.")
        if row["status"] == "active":
            return row, chain
        if not row["successor"]:
            raise KitError("Memory successor is missing or ambiguous.")
        slug = row["successor"]


def _result(row):
    return {key: row[key] for key in ("slug", "description", "layer", "status", "body")}


class Memory:
    def __init__(self, root):
        if linked(Path(root)):
            raise KitError("Memory root cannot be a link.")
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.index = confined(self.root, "index.sqlite")

    @contextmanager
    def _catalog(self, force=False):
        if linked(self.root) or linked(self.index):
            raise KitError("Refusing to follow a linked memory path.")
        db = sqlite3.connect(self.index)
        db.row_factory = sqlite3.Row
        try:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS version(digest TEXT);
                CREATE TABLE IF NOT EXISTS catalog(
                    slug TEXT PRIMARY KEY, description TEXT, layer TEXT, status TEXT, successor TEXT, body TEXT
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(slug, description, body);
            """)
            db.execute("BEGIN IMMEDIATE")
            _index(db, self.root, force)
            yield db
            db.commit()
        finally:
            db.close()

    def reindex(self):
        with self._catalog(force=True) as db:
            return db.execute("SELECT count(*) FROM catalog").fetchone()[0]

    def search(self, query, limit=5, history=False):
        if not isinstance(query, str) or not query.strip() or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise KitError("Supply a query and a limit from 1 to 50.")
        tokens = re.findall(r"\w+(?:-\w+)*", query[:1024].lower())[:32]
        if not tokens:
            raise KitError("Query has no searchable terms.")
        match = " OR ".join('"' + _tokens(t) + '"' for t in tokens)
        with self._catalog() as db:
            exact = [r[0] for t in tokens for r in db.execute("SELECT slug FROM catalog WHERE slug=?", (t,))]
            ranked = db.execute("SELECT slug FROM terms WHERE terms MATCH ? "
                                "ORDER BY bm25(terms,3,2,1), slug LIMIT ?", (match, limit * 4))
            results = {}
            for slug in dict.fromkeys([*exact, *(r[0] for r in ranked)]):
                row = db.execute("SELECT * FROM catalog WHERE slug=?", (slug,)).fetchone()
                chain = [slug]
                if not history:
                    if row["status"] == "archived":
                        continue
                    row, chain = _resolve(db, slug)
                item = _result(row)
                if len(chain) > 1:
                    item["redirect_chain"] = chain
                results.setdefault(row["slug"], item)
                if len(results) == limit:
                    break
            return list(results.values())

    def store(self, slug, description, body, *, layer="M5", supersedes=""):
        slug = _slug(slug)
        if ("\n" in description or "\r" in description or layer not in LAYERS
                or not body.strip() or len(body) > MAX_BODY or categories(body)):
            raise KitError("Check the memory header, length and sensitive content.")
        description = clean_text(description)
        old = _references(supersedes)
        with self._catalog() as db:
            for name in old:
                row, _ = _resolve(db, name)
                if row["slug"] != name:
                    raise KitError("Supersede the active version only.")
            path = confined(self.root, slug + ".md")
            lines = ["---", "name: " + slug, "description: " + description, "layer: " + layer,
                     "status: active", "modified: " + now()]
            if old:
                lines.append("supersedes: [" + ",".join(old) + "]")
            try:
                with path.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write("\n".join(lines + ["---", "", body.strip(), ""]))
            except FileExistsError as exc:
                raise KitError("Note already exists. Use a new ID and --supersedes.") from exc
        return {"saved": True, "slug": slug, "supersedes": ",".join(old)}

    def read(self, slug):
        slug = _slug(slug)
        with self._catalog() as db:
            row = db.execute("SELECT * FROM catalog WHERE slug=?", (slug,)).fetchone()
            if not row:
                raise KitError("Memory note not found.")
            result = _result(row)
            if row["status"] == "superseded":
                current, chain = _resolve(db, slug)
                result.update(current=current["slug"], redirect_chain=chain,
                              current_description=current["description"])
            return result
