"""Reviewable, additive transfer of selected notes. No remote calls or credentials."""
import base64
import hashlib
import json
import os
from pathlib import Path

from . import jobs
from .memory import Memory, _parse, _slug
from .privacy import categories, clean_text
from .project import KitError, confined, linked, now

MAGIC = b"WORKKIT1"
MAX_BYTES = 4_000_000


def _box(phrase, salt):
    try:
        from cryptography.fernet import Fernet
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
    except ImportError as exc:
        raise KitError("Install Workkit with the sync extra.") from exc
    if len(phrase) < 12:
        raise KitError("Choose a long, unique transfer passphrase.")
    key = Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=64 * 1024).derive(phrase.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def _json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True).encode()


def _location(ws, file):
    path = Path(file)
    if (linked(path) or path.suffix != ".wk" or path.resolve().is_relative_to(ws.root)
            or path.resolve().is_relative_to(ws.root.parent / (ws.root.name + ".workkit"))):
        raise KitError("Choose a .wk file outside this repository and its task checkouts.")
    return path


def _review(data, apply, scope):
    digest = hashlib.sha256(_json([data, scope])).hexdigest()
    if apply and digest != apply:
        raise KitError("The selection or destination changed. Preview again.")
    return digest


def _allowed(doc):
    if categories(doc["slug"]) or categories(doc["body"]):
        raise KitError("Sensitive note cannot be shared.")


def export_bundle(ws, file, notes, task="", phrase="", *, apply=""):
    dest = _location(ws, file)
    if dest.exists():
        raise KitError("Refusing to replace an existing bundle.")
    selected, records = {}, []
    if notes:
        memory = Memory(ws.state / "memory")
        with memory._catalog() as db:
            docs = memory._docs(db)
            pending = [_slug(s) for s in notes]
            while pending:
                slug = pending.pop()
                if slug in selected:
                    continue
                doc = docs.get(slug)
                if not doc or doc["status"] == "archived" or doc["review"]:
                    raise KitError("Unknown, archived or stale memory in selection.")
                _allowed(doc)
                selected[slug] = {k: doc.get(k, "") for k in (
                    "description", "body", "layer", "touches", "supersedes", "depends_on",
                    "derived_from", "verified_at", "stale_after", "modified")}
                pending.extend(doc["depends_on"] + doc["supersedes"] + doc["derived_from"])
                if doc["status"] == "superseded":
                    successor = db.execute("SELECT successor FROM catalog WHERE slug=?", (slug,)).fetchone()[0]
                    if not successor or successor == slug:
                        raise KitError("Unresolved predecessor.")
                    pending.append(successor)
            _validate_graph({s: d["supersedes"] for s, d in selected.items()})
            for name in selected:
                if docs[name]["status"] != "active" and not any(name in d["supersedes"] for d in selected.values()):
                    raise KitError("Export requires a forward supersedes declaration.")
    if task:
        with ws.db(read=True) as db:
            name = jobs._row(db, task, active=False)["id"]
            for row in db.execute("SELECT kind,body FROM notes WHERE task=? ORDER BY id", (name,)):
                records.append([row[0], clean_text(row[1])])
    payload = {"notes": selected, "records": records}
    raw = _json(payload)
    if not (selected or records) or len(raw) > MAX_BYTES or categories(raw.decode()):
        raise KitError("Empty, oversized or sensitive selection.")
    plan = _review(payload, apply, ["export", str(dest.resolve()), task])
    if apply:
        salt = os.urandom(16)
        sealed = MAGIC + salt + _box(phrase, salt).encrypt(raw)
        with dest.open("xb") as stream:
            stream.write(sealed)
    return {"applied": bool(apply), "notes": sorted(selected), "records": len(records), "plan": plan}


def _decode(raw, phrase):
    if not raw.startswith(MAGIC) or len(raw) < 25:
        raise KitError("Invalid bundle.")
    box = _box(phrase, raw[8:24])
    try:
        payload = json.loads(box.decrypt(raw[24:]))
        if (set(payload) != {"notes", "records"} or not isinstance(payload["notes"], dict)
                or not isinstance(payload["records"], list) or categories(_json(payload).decode())):
            raise ValueError
        return payload
    except Exception as exc:
        raise KitError("Bundle could not be verified or contained unsupported data.") from exc


def _validate_graph(graph):
    successor = {}
    for current, parents in graph.items():
        for old in parents:
            if old not in graph or old in successor:
                raise KitError("Missing predecessor or conflicting versions.")
            successor[old] = current
    done = set()
    for start in graph:
        seen = set()
        while start in successor and start not in done:
            if start in seen:
                raise KitError("Replacement cycle in bundle.")
            seen.add(start)
            start = successor[start]
        done.update(seen)


def _materialize(doc, root, slug):
    if not isinstance(doc, dict) or not all(k in doc for k in ("body", "layer", "description")):
        raise KitError("Invalid memory in bundle.")
    fields = ["---"]
    for key, value in doc.items():
        if key not in ("description", "layer", "touches", "supersedes", "depends_on", "derived_from",
                       "verified_at", "stale_after", "modified", "body"):
            raise KitError("Invalid memory field.")
        if key == "body":
            continue
        if isinstance(value, list) and all(isinstance(s, str) for s in value):
            value = ",".join(value)
        if not isinstance(value, str) or "\n" in value or "\r" in value:
            raise KitError("Invalid memory field.")
        if value:
            fields.append(f"{key}: {value}")
    if not isinstance(doc["body"], str):
        raise KitError("Invalid memory body.")
    path = confined(root, _slug(slug) + ".md")
    content = "\n".join([*fields, "---", "", doc["body"], ""]).encode()
    result = _parse(path, content)
    _allowed(result)
    if result["slug"] != slug or any(result.get(k, "") != v for k, v in doc.items()):
        raise KitError("Non-canonical note in bundle.")
    return path, content


def import_bundle(ws, file, into="", phrase="", *, apply=""):
    src = _location(ws, file)
    if not src.is_file() or src.stat().st_size > MAX_BYTES * 2:
        raise KitError("Missing or oversized bundle.")
    data = _decode(src.read_bytes(), phrase)
    if data["records"] and not into:
        raise KitError("Choose a receiving task with --into.")
    memory = Memory(ws.state / "memory")
    pending, records, written = {}, [], []
    try:
        with ws.db() as ledger, memory._catalog() as db:
            existing = memory._docs(db)
            for slug, doc in data["notes"].items():
                path, content = _materialize(doc, memory.root, slug)
                if slug in existing:
                    if any(existing[slug].get(k, "") != v for k, v in doc.items()):
                        raise KitError("A local note differs. Resolve it manually.")
                else:
                    pending[path] = content
            # Validate the whole graph before the first write, including local successors.
            graph = {s: d.get("supersedes", []) for s, d in {**existing, **data["notes"]}.items()}
            _validate_graph(graph)
            for item in data["notes"].values():
                if any(dep not in graph for dep in item.get("depends_on", []) + item.get("derived_from", [])):
                    raise KitError("Missing dependency.")
            if into:
                into = jobs._row(ledger, into)["id"]
                seen = set(map(tuple, ledger.execute("SELECT kind,body FROM notes WHERE task=?", (into,))))
                for pair in data["records"]:
                    if (not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(x, str) for x in pair)
                            or pair[0] not in jobs.KINDS):
                        raise KitError("Invalid task note.")
                    record = (pair[0], clean_text(pair[1]))
                    if record not in seen:
                        seen.add(record)
                        records.append(record)
            names = sorted(p.stem for p in pending)
            plan = _review(data, apply, ["import", str(ws.root), into, names, records])
            if apply:
                for path, content in pending.items():
                    with path.open("xb") as stream:
                        written.append(path)
                        stream.write(content)
                ledger.executemany("INSERT INTO notes(task,kind,body,created) VALUES(?,?,?,?)",
                                   [(into, k, b, now()) for k, b in records])
    except BaseException:
        for path in written:
            if path.is_file() and not linked(path) and path.read_bytes() == pending[path]:
                path.unlink()
        raise
    return {"applied": bool(apply), "plan": plan, "notes": names, "new_records": len(records)}
