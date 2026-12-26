"""Conservative checks on committed blobs. Report categories, never matching values."""
import ipaddress
import os
import re
from functools import lru_cache
from pathlib import Path, PurePosixPath

from .project import KitError, git, git_call

LIMIT = 1_048_576
CREDENTIAL = re.compile(
    r"""(?ix)
    -----BEGIN\ (?:[A-Z0-9]+[ ])*PRIVATE\ KEY-----
    |(?:gh[pousr]_|github_pat_|sk-|AKIA|xox[baprs]-)[\w-]{16,}
    |[a-z][\w+.-]*://[^\s/]+:[^/\s]+@
    |\bbearer\s+[\w.~+/=-]{10,}
    |\b(?:password|passwd|secret|access[_-]?key|api[_-]?key|token|cookie)["']?\s*[:=]\s*["']?[\w.~+/=-]{7,}
    |(?:口令|密钥|密码)\s*[:=：]\s*\S+
    """
)
PRIVATE_MAIL = re.compile(r"\b[\w.+-]+@([a-z0-9.-]+\.[a-z]{2,})\b", re.I)
SAFE_DOMAINS = {"users.noreply.github.com", "example.org", "example.com", "example.net"}
FILE_NAMES = {".env", ".netrc", ".npmrc", ".pypirc", "id_rsa", "id_ed25519", "credentials.json"}
EXTENSIONS = {".key", ".pem", ".pfx", ".p12", ".sqlite", ".sqlite3", ".log", ".bak", ".dump", ".wk"}


@lru_cache(maxsize=1)
def _read_terms(path, stamp, size):
    return tuple(line.strip().casefold() for line in path.read_text(encoding="utf-8-sig").splitlines()
                 if line.strip())


def private_terms():
    configured = os.getenv("WORKKIT_PRIVATE_TERMS")
    if not configured:
        return ()
    path = Path(configured)
    try:
        info = path.stat()
        if not path.is_absolute() or not path.is_file() or info.st_size > LIMIT:
            raise ValueError
        return _read_terms(path, info.st_mtime_ns, info.st_size)
    except (OSError, ValueError) as exc:
        raise KitError("Check the local WORKKIT_PRIVATE_TERMS file.") from exc


def categories(text, terms=()):
    flags = set()
    if CREDENTIAL.search(text):
        flags.add("credential")
    if any(d.lower() not in SAFE_DOMAINS for d in PRIVATE_MAIL.findall(text)):
        flags.add("private-email")
    if re.search(r"(?i)(?:[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:home|users)/)[\w.-]+", text):
        flags.add("machine-path")
    if re.search(r"(?i)\b[\w.-]+\.(?:internal|lan|private|corp)\b", text):
        flags.add("private-host")
    for ip in re.findall(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", text):
        try:
            if not ipaddress.ip_address(ip).is_global:
                flags.add("private-address")
        except ValueError:
            pass
    terms = (*terms, *private_terms())
    if terms:
        lower = text.casefold()
        if any(t.casefold() in lower for t in terms if t):
            flags.add("local-term")
    return flags


def clean_text(text, limit=500):
    if not isinstance(text, str) or not text.strip() or len(text) > limit or "\0" in text:
        raise KitError(f"Supply a non-empty text of at most {limit} characters.")
    if categories(text):
        raise KitError("Potentially sensitive content. Remove identifiers, credentials and local paths.")
    return " ".join(text.split())


def _location(path, terms):
    kinds = categories(path, terms)
    label = "<redacted path>" if kinds else path
    p = PurePosixPath(path.lower())
    if (p.name in FILE_NAMES or p.name.startswith(".env.") or p.suffix in EXTENSIONS
            or any(f in p.parts for f in (".ssh", ".aws", ".workkit", ".git"))):
        kinds.add("sensitive-file")
    return label, kinds


def _items(root, ref):
    args = ("ls-files", "--stage", "-z") if ref is None else ("ls-tree", "-rz", ref)
    for item in git_call(root, *args).stdout.split(b"\0"):
        if not item:
            continue
        meta, name = item.split(b"\t", 1)
        mode, second, third = meta.decode("ascii").split()
        if ref is None and third != "0":
            raise KitError("Resolve index conflicts before scanning.")
        yield name.decode("utf-8", errors="strict"), mode, (second if ref is None else third)


def _inspect_blob(root, oid, terms):
    if int(git(root, "cat-file", "-s", oid)) > LIMIT:
        return {"oversized"}
    blob = git_call(root, "cat-file", "blob", oid).stdout
    if b"\x00" in blob:
        return {"binary"}
    try:
        return categories(blob.decode("utf-8"), terms)
    except UnicodeError:
        return {"binary"}


def audit(root, *, history=False, staged=False, terms=(), ref="HEAD", restrict=None):
    """Inspect tracked material only. History means every commit reachable from the given tip."""
    if staged and history:
        raise KitError("Choose staged or history, not both.")
    if not re.fullmatch(r"HEAD|[a-f0-9]{40,64}", ref):
        raise KitError("Expected HEAD or a full commit identifier.")
    if staged:
        refs = [None]
    else:
        if history and git(root, "rev-parse", "--is-shallow-repository") == "true":
            raise KitError("History requires a full clone.")
        listed = git_call(root, "rev-list", *(["-1"] if not history else []), ref, check=False)
        if listed.returncode:
            raise KitError("Cannot inspect the requested revision.")
        refs = listed.stdout.decode("utf-8").splitlines()
        if not refs:
            raise KitError("There is no commit to audit yet.")
    blobs, findings, checked = {}, [], set()

    def report(where, flags, revision):
        for kind in sorted(flags):
            findings.append({"revision": revision[:12] if revision else "index", "file": where, "kind": kind})

    for revision in refs:
        if revision:
            metadata = git(root, "show", "-s", "--format=%an%n%ae%n%cn%n%ce%n%B", revision)
            report("<commit>", categories(metadata, terms), revision)
        for path, mode, oid in _items(root, revision):
            if restrict is not None and path not in restrict:
                continue
            if (path, mode, oid) in checked:
                continue
            checked.add((path, mode, oid))
            where, flags = _location(path, terms)
            if mode not in {"100644", "100755"}:
                flags.add("link-or-submodule")
            else:
                if oid not in blobs:
                    blobs[oid] = _inspect_blob(root, oid, terms)
                flags |= blobs[oid]
            report(where, flags, revision)
    return {"ok": not findings, "commits": 0 if staged else len(refs), "blobs": len(blobs),
            "findings": findings}
