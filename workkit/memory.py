"""Small project memory. Markdown owns the facts. SQLite owns a disposable index."""
from __future__ import annotations

import hashlib
import fnmatch
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from . import recall
from .privacy import categories, clean_text, private_terms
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
    if _slug(slug) != slug or categories(slug):
        raise KitError("Memory filenames must be lowercase identifiers.")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if categories(text):
        raise KitError("Review sensitive content in local memory.")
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
    if not text or len(text) > MAX_BODY:
        raise KitError("Empty, oversized or potentially sensitive memory.")
    layer = fields.get("layer", "M5")
    if layer not in LAYERS or fields.get("status", "active") not in {"active", "superseded", "archived"}:
        raise KitError("Invalid memory layer or status.")
    return {
        **recall.fields(**{k: fields.get(k, "") for k in
                           ("touches", "depends_on", "verified_at", "stale_after", "derived_from")}),
        "modified": fields.get("modified", ""),
        "slug": slug, "description": clean_text(fields.get("description") or text.splitlines()[0][:140]),
        "layer": layer, "status": fields.get("status", "active"), "body": text,
        "supersedes": _references(fields.get("supersedes", "")),
        "next": _references(fields.get("superseded_by", "")),
    }


def _index(db, root, force):
    files = []
    fingerprint = hashlib.sha256(("kit:v4:" + now()[:10]).encode())
    fingerprint.update(json.dumps(private_terms()).encode())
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
    warnings = recall.warnings(docs, targets)
    db.execute("DELETE FROM details")
    db.execute("DELETE FROM catalog")
    db.execute("DELETE FROM terms")
    for slug, doc in docs.items():
        choices = targets[slug]
        status = "superseded" if choices else doc["status"]
        successor = next(iter(choices)) if len(choices) == 1 else ""
        extra = {k: v for k, v in doc.items() if k not in {"body", "description", "status", "layer", "slug", "next"}}
        extra["review"] = warnings[slug]
        db.execute("INSERT INTO details VALUES (?,?)", (slug, json.dumps(extra)))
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
                CREATE TABLE IF NOT EXISTS details(slug TEXT PRIMARY KEY, extra TEXT);
                CREATE TABLE IF NOT EXISTS feedback(slug TEXT PRIMARY KEY, score INTEGER);
                CREATE TABLE IF NOT EXISTS embeddings(slug TEXT PRIMARY KEY, key TEXT, vector BLOB);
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

    def search(self, query, limit=5, history=False, *, path=""):
        if (not isinstance(query, str) or not (query.strip() or path)
                or not isinstance(limit, int) or not 1 <= limit <= 50):
            raise KitError("Supply a query and a limit from 1 to 50.")
        tokens = re.findall(r"\w+(?:-\w+)*", query[:1024].lower())[:32]
        if not tokens and not path:
            raise KitError("Query has no searchable terms.")
        # Use bigrams for long Chinese prompts while keeping exact phrases eligible.
        for phrase in re.findall(r"[\u3400-\u9fff]{4,}", query[:500]):
            tokens.extend(phrase[i:i + 2] for i in range(len(phrase) - 1))
        match = " OR ".join('"' + _tokens(t) + '"' for t in dict.fromkeys(tokens[:64]))
        with self._catalog() as db:
            docs = self._docs(db)
            lexical = [r[0] for r in db.execute(
                "SELECT slug FROM terms WHERE terms MATCH ? ORDER BY bm25(terms,3,2,1),slug LIMIT ?",
                (match, max(60, limit * 4)))] if match else []
            ranked = recall.rank(db, docs, query, path, lexical, history, self._scores(db))
            results = {}
            for slug in ranked:
                row, chain = docs[slug], [slug]
                if not history:
                    if row["status"] == "archived":
                        continue
                    current, chain = _resolve(db, slug)
                    row = docs[current["slug"]]
                item = dict(row)
                if len(chain) > 1:
                    item["redirect_chain"] = chain
                results.setdefault(row["slug"], item)
                if len(results) == limit:
                    break
            return list(results.values())

    @staticmethod
    def _scores(db):
        return dict(db.execute("SELECT slug,score FROM feedback"))

    @staticmethod
    def _docs(db):
        scores = Memory._scores(db)
        return {r["slug"]: {**_result(r), **json.loads(r["extra"]), "feedback": scores.get(r["slug"], 0)}
                for r in db.execute("SELECT catalog.*,extra FROM catalog JOIN details USING(slug)")}

    def feedback(self, slug, helpful):
        with self._catalog() as db:
            row, _ = _resolve(db, _slug(slug))
            name = row["slug"]
            db.execute("INSERT INTO feedback VALUES(?,?) ON CONFLICT(slug) DO UPDATE SET score=score+excluded.score",
                       (name, 1 if helpful else -1))
            return {"slug": name, "feedback": self._scores(db)[name]}

    def review(self):
        with self._catalog() as db:
            docs = self._docs(db)
        active = [d for d in docs.values() if d["status"] == "active"]
        covered = {name for d in active if d["layer"] == "M2" and not d["review"] for name in d["derived_from"]}
        buckets = {}
        for doc in active:
            if doc["layer"] == "M4" and doc["slug"] not in covered and not doc["review"]:
                for path in doc["touches"]:
                    buckets.setdefault(path, []).append(doc["slug"])
        return {"active": len(active), "covered": len(covered),
                "needs_review": {d["slug"]: d["review"] for d in active if d["review"]},
                "candidates": {p: sorted(ids) for p, ids in buckets.items() if len(ids) >= 2}}

    def correct(self, previous, slug, replacement, *, apply=""):
        """Replace a short current rule as a new version. Never edit the original file."""
        previous, slug = _slug(previous), _slug(slug)
        replacement = clean_text(replacement)
        with self._catalog() as db:
            docs = self._docs(db)
            old = docs.get(previous)
            if (not old or old["status"] != "active" or old["layer"] not in ("M1", "M2", "M3")
                    or slug in docs or categories(slug)):
                raise KitError("Choose a current M1–M3 note and an unused replacement ID.")
            dependents = sorted(d["slug"] for d in docs.values()
                                if d["status"] == "active" and previous in d["depends_on"])
            plan_id = hashlib.sha256(json.dumps([old, slug, replacement, dependents], sort_keys=True).encode()).hexdigest()
            if apply:
                if apply != plan_id:
                    raise KitError("Preview changed. Review the source again.")
                fields = {k: old[k] for k in ("touches", "depends_on", "derived_from")}
                self._create(slug, replacement, replacement, old["layer"], [previous], fields)
        return {"applied": bool(apply), "plan": plan_id, "recheck": dependents, "previous": previous,
                "before": old["body"], "slug": slug, "after": replacement}

    def promote(self, slug, rule, incidents, *, apply="", exclude=""):
        slug, rule = _slug(slug), clean_text(rule)
        with self._catalog() as db:
            docs = self._docs(db)
            ids = sorted(set(_references(incidents)))
            cases = [docs.get(k) for k in ids]
            if (slug in docs or categories(slug) or len(ids) < 2 or any(not c or c["status"] != "active" or
                    c["layer"] != "M4" or c["review"] for c in cases)):
                raise KitError("Choose a new rule ID and at least two active incidents.")
            shared = sorted(set.intersection(*(set(c["touches"]) for c in cases)))
            if not shared:
                raise KitError("The incidents must share a file pattern.")
            excluded = recall.paths(exclude)
            if any(fnmatch.fnmatchcase(p, pattern) for p in excluded for pattern in shared):
                raise KitError("The proposed scope also matches a negative example. Narrow the file patterns.")
            evidence = [{k: v for k, v in case.items() if k != "feedback"} for case in cases]
            plan_id = hashlib.sha256(json.dumps([slug, rule, evidence, excluded], sort_keys=True).encode()).hexdigest()
            if apply:
                if apply != plan_id:
                    raise KitError("Preview changed. Review the incidents again.")
                self._create(slug, rule, rule, "M2", [], recall.fields(
                    touches=",".join(shared), derived_from=",".join(ids)))
        return {"slug": slug, "rule": rule, "paths": shared, "plan": plan_id, "applied": bool(apply),
                "excluded_paths": excluded, "evidence": [{"id": c["slug"], "summary": c["description"]} for c in cases]}

    def _create(self, slug, description, body, layer, old, fields):
        path = confined(self.root, slug + ".md")
        lines = ["---", "name: " + slug, "description: " + description, "layer: " + layer,
                 "status: active", "modified: " + now()]
        if old:
            lines.append("supersedes: [" + ",".join(old) + "]")
        for k, v in fields.items():
            if v:
                lines.append(k + ": " + (",".join(v) if isinstance(v, list) else v))
        try:
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write("\n".join(lines + ["---", "", body.strip(), ""]))
        except FileExistsError as exc:
            raise KitError("Note already exists. Use a new ID and --supersedes.") from exc

    def store(self, slug, description, body, *, layer="M5", supersedes="", touches="",
              depends_on="", verified_at="", stale_after=""):
        slug = _slug(slug)
        if ("\n" in description or "\r" in description or layer not in LAYERS
                or not body.strip() or len(body) > MAX_BODY or categories(body) or categories(slug)):
            raise KitError("Check the memory header, length and sensitive content.")
        description = clean_text(description)
        old = _references(supersedes)
        fields = recall.fields(touches, depends_on, verified_at, stale_after)
        with self._catalog() as db:
            for name in old + fields["depends_on"]:
                row, _ = _resolve(db, name)
                if row["slug"] != name:
                    raise KitError("Supersede the active version only.")
            self._create(slug, description, body, layer, old, fields)
        return {"saved": True, "slug": slug, "supersedes": ",".join(old)}

    def read(self, slug):
        slug = _slug(slug)
        with self._catalog() as db:
            row = db.execute("SELECT * FROM catalog WHERE slug=?", (slug,)).fetchone()
            if not row:
                raise KitError("Memory note not found.")
            result = self._docs(db)[slug]
            if row["status"] == "superseded":
                current, chain = _resolve(db, slug)
                result.update(current=current["slug"], redirect_chain=chain,
                              current_description=current["description"])
            return result
