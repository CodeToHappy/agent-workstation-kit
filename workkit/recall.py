"""Rank lexical, file and optional on-device semantic evidence."""
from __future__ import annotations

import array
import fnmatch
import hashlib
import math
import os
import re
import sqlite3
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from .privacy import categories
from .project import KitError, identity, linked


def paths(value):
    items = sorted({s.strip().replace("\\", "/") for s in value.split(",") if s.strip()})
    if (len(items) > 20 or len(value) > 1024 or categories(value) or
            any(not re.fullmatch(r"[\w./ *?-]+", s) or any(p in ("", ".", "..") for p in s.split("/"))
                for s in items)):
        raise KitError("Use project-relative file patterns separated by commas.")
    return items


def fields(touches="", depends_on="", verified_at="", stale_after="", derived_from=""):
    result = {"touches": paths(touches)}
    for key, value in (("depends_on", depends_on), ("derived_from", derived_from)):
        result[key] = sorted({identity(v.strip().lower()) for v in value.split(",") if v.strip()})
    for key, value in (("verified_at", verified_at), ("stale_after", stale_after)):
        if value:
            try:
                day = date.fromisoformat(value)
            except ValueError as exc:
                raise KitError("Expected a date in YYYY-MM-DD format.") from exc
            if key == "verified_at" and day > datetime.now(timezone.utc).date():
                raise KitError("Verification cannot be in the future.")
            result[key] = day.isoformat()
    return result


def warnings(docs, targets):
    today = datetime.now(timezone.utc).date().isoformat()
    cache = {}

    def visit(name, seen):
        if name in cache:
            return cache[name]
        if name in seen or len(seen) >= 32:
            return ["cycle or depth limit"]
        doc = docs[name]
        issues = []
        if doc.get("stale_after", "9999-12-31") <= today:
            issues.append("expired")
        if doc.get("verified_at") and doc["verified_at"] < doc["modified"][:10]:
            issues.append("changed after verification")
        for dep in dict.fromkeys(doc["depends_on"] + doc["derived_from"]):
            if dep not in docs or targets[dep] or docs[dep]["status"] != "active":
                issues.append("missing or retired: " + dep)
            elif docs[dep]["modified"] > doc["modified"] or visit(dep, seen | {name}):
                issues.append("recheck: " + dep)
        cache[name] = issues
        return issues

    for slug in docs:
        visit(slug, set())
    return cache


class OnnxEncoder:
    """BERT-style tokenizer and last_hidden_state, normalized CLS pooling."""

    def __init__(self, root, key):
        import numpy
        import onnxruntime
        from tokenizers import Tokenizer

        self.key, self.np = key, numpy
        self.tokens = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokens.enable_truncation(max_length=256)
        self.tokens.enable_padding(pad_id=0)
        opt = onnxruntime.SessionOptions()
        opt.intra_op_num_threads = 2
        self.session = onnxruntime.InferenceSession(str(root / "model_quantized.onnx"), opt,
                                                    providers=["CPUExecutionProvider"])

    def encode(self, texts):
        np = self.np
        vectors = []
        for start in range(0, len(texts), 16):
            items = self.tokens.encode_batch(texts[start:start + 16])
            inputs = {"input_ids": [s.ids for s in items], "attention_mask": [s.attention_mask for s in items],
                      "token_type_ids": [s.type_ids for s in items]}
            batch = {node.name: np.asarray(inputs[node.name], dtype=np.int64)
                     for node in self.session.get_inputs()}
            hidden = self.session.run(None, batch)[0]
            cls = hidden[:, 0, :] if hidden.ndim == 3 else hidden
            vectors.extend((cls / np.maximum(1e-12, np.linalg.norm(cls, axis=1, keepdims=True))).tolist())
        return vectors


@lru_cache(maxsize=1)
def _load(root, key):
    return OnnxEncoder(root, key)


def encoder():
    folder = os.environ.get("WORKKIT_MODEL_DIR")
    if not folder:
        return None
    root = Path(folder)
    if not root.is_absolute() or linked(root):
        return None
    try:
        model_files = [root / f for f in ("model_quantized.onnx", "tokenizer.json")]
        if any(linked(p) or not p.is_file() for p in model_files):
            return None
        signature = [(str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in model_files]
        return _load(root, hashlib.sha256(repr(signature).encode()).hexdigest())
    except Exception:
        # The optional native runtimes raise provider-specific exceptions.
        return None


def semantic(db, docs, query):
    model = encoder()
    if not model:
        return {}
    try:
        missing, vectors = {}, {}
        for slug, d in docs.items():
            if d["status"] != "active":
                continue
            text = d["description"] + "\n" + d["body"][:900]
            key = hashlib.sha256((model.key + text).encode()).hexdigest()
            row = db.execute("SELECT vector FROM embeddings WHERE slug=? AND key=?", (slug, key)).fetchone()
            if row:
                vectors[slug] = array.array("f", row[0])
            else:
                missing[slug] = (text, key)
        if missing:
            data = model.encode([text for text, _ in missing.values()])
            for slug, vector in zip(missing, data, strict=True):
                vectors[slug] = array.array("f", vector)
                db.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?,?)",
                           (slug, missing[slug][1], vectors[slug].tobytes()))
        target = model.encode([query[:500]])[0]
        return {slug: math.fsum(a*b for a, b in zip(target, vec, strict=True)) for slug, vec in vectors.items()}
    except sqlite3.Error:
        raise
    except Exception:
        return {}


def rank(db, docs, query, path, lexical, history, scores):
    """RRF avoids comparing raw BM25 and cosine values from incompatible scales."""
    matches = paths(path) if path else []
    names = re.findall(r"[a-z0-9][a-z0-9_-]*", query.lower())
    exact = list(dict.fromkeys(s for s in names if s in docs))
    anchors = [s for s, doc in docs.items() if any(fnmatch.fnmatchcase(p, pattern)
               for p in matches for pattern in doc["touches"])]
    dense = semantic(db, docs, query) if query and not history else {}
    ordered = sorted(dense, key=dense.get, reverse=True)
    similar = [s for s in ordered if dense[s] >= .60][:20]
    if not similar and len(ordered) >= 2:
        top, second = ordered[:2]
        if dense[top] >= .45 and dense[top] - dense[second] >= .12:
            similar = [top]
    fused = {}
    for group, weight in ((lexical, 1), (similar, .9), (anchors, 1.6)):
        for pos, slug in enumerate(group):
            fused[slug] = fused.get(slug, 0) + weight / (30 + pos)
    for slug in fused:
        fused[slug] *= 1 + min(3, max(-3, scores.get(slug, 0))) * .05
        if docs[slug]["layer"] == "M2":
            fused[slug] *= 1.12
        if docs[slug]["review"]:
            fused[slug] *= .45
    ranked = sorted(fused, key=lambda s: (-fused[s], s))
    return list(dict.fromkeys(exact + ranked))
