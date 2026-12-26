"""Project-local settings, guide generation and deterministic routing."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess
import tempfile
import tomllib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .language import INSTRUCTIONS_ZH

DATA = Path(__file__).parent / "data"
TARGETS = {
    "codex": "AGENTS.md", "claude": "CLAUDE.md", "gemini": "GEMINI.md",
    "cursor": ".cursor/rules/workkit.mdc", "copilot": ".github/copilot-instructions.md",
}
START = "<!-- workkit:start "
END = "<!-- workkit:end -->"


class KitError(Exception):
    """A safe, user-actionable error."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git_call(root, *args, check=True):
    env = os.environ.copy()
    for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(var, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                                stdin=subprocess.DEVNULL, timeout=60, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise KitError("Cannot run Git. Check PATH and repository access.") from exc
    if check and result.returncode:
        raise KitError(f"Git {args[0]} failed. Inspect the repository with git status and git worktree list.")
    return result


def git(root, *args):
    return git_call(root, *args).stdout.decode("utf-8").strip()


def linked(path):
    """Also reject Windows junctions on versions predating Path.is_junction."""
    try:
        st = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def confined(parent, rel):
    if (not isinstance(rel, str) or not rel or any(c in rel for c in "\r\n\0:")
            or any(part in ("", ".", "..") for part in rel.replace("\\", "/").split("/"))):
        raise KitError("Expected a relative path inside the project.")
    path = parent
    for part in rel.replace("\\", "/").split("/"):
        path = path / part
        if linked(path):
            raise KitError("Refusing to follow a symbolic link or a junction.")
    if not path.resolve().is_relative_to(parent.resolve()):
        raise KitError("Path escapes its project.")
    return path


def identity(value):
    if (not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value)
            or re.fullmatch(r"(?i)con|prn|aux|nul|com[1-9]|lpt[1-9]", value)):
        raise KitError("Use a short identifier with letters, digits, hyphens and underscores.")
    return value


def replace_file(path, data, expected=None):
    """Publish one complete file. Never replace a file that changed after planning."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        name = Path(temp.name)
        temp.write(data)
    try:
        if linked(path) or (path.read_bytes() if path.exists() else None) != expected:
            raise KitError("A file changed while planning. Inspect it and retry.")
        if expected is not None:
            name.chmod(stat.S_IMODE(path.stat().st_mode))
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def repository(path):
    common = Path(git(path, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    if common.name != ".git" or linked(common) or not common.is_dir():
        raise KitError("Use a non-bare Git repository with a regular .git directory.")
    return common.resolve().parent


def _valid_config(config):
    policy = config.get("policy")
    routing = config.get("routing")
    if not isinstance(policy, dict) or not isinstance(routing, dict):
        return False
    for values in (config.get("targets"), config.get("instructions"), policy.get("review"), policy.get("deny")):
        if not isinstance(values, list) or not all(isinstance(s, str) and s.strip() for s in values):
            return False
    return (config.get("version") == 1 and bool(config["instructions"]) and bool(config["targets"])
            and set(config["targets"]) <= TARGETS.keys()
            and all(isinstance(routing.get(t), str) and routing[t].strip()
                    for t in ("quick", "standard", "deep", "review"))
            and not any("<!-- workkit:" in s for s in config["instructions"]))


class Workspace:
    def __init__(self, path):
        self.root = repository(path)
        self.state = confined(self.root, ".git/workkit")
        self.config_file = confined(self.root, "workkit.toml")
        if not self.config_file.is_file() or not self.state.is_dir():
            raise KitError("Run workkit init in the main checkout first.")
        try:
            self.config = tomllib.loads(self.config_file.read_text(encoding="utf-8-sig"))
        except (tomllib.TOMLDecodeError, UnicodeError) as exc:
            raise KitError("Invalid workkit.toml. Check the TOML syntax and UTF-8 encoding.") from exc
        if not _valid_config(self.config):
            raise KitError("Invalid policy, routing, instructions or targets in workkit.toml.")
        # Validate the parsed values too: quoted TOML escapes may hide sensitive strings.
        from .privacy import categories
        for values in (self.config["instructions"], self.config["routing"].values(),
                       self.config["policy"]["deny"], self.config["policy"]["review"]):
            if any(categories(s) for s in values if isinstance(s, str)):
                raise KitError("Potentially sensitive content. Remove identifiers, credentials and local paths.")

    @classmethod
    def init(cls, path, lang="en"):
        root = repository(path)
        config = confined(root, "workkit.toml")
        if not config.exists():
            template = (DATA / "workkit.toml").read_text(encoding="utf-8")
            if lang == "zh-CN":
                default = tomllib.loads(template)
                for en, zh in zip(default["instructions"], INSTRUCTIONS_ZH, strict=True):
                    template = template.replace(json.dumps(en), json.dumps(zh, ensure_ascii=False))
            replace_file(config, template.encode("utf-8"))
        state = confined(root, ".git/workkit")
        state.mkdir(mode=0o700, exist_ok=True)
        ws = cls(root)
        with ws.db() as db:
            db.executescript((DATA / "schema.sql").read_text(encoding="utf-8"))
        return ws

    @contextmanager
    def db(self, *, read=False):
        path = confined(self.state, "state.sqlite")
        db = sqlite3.connect(path.as_uri() + ("?mode=ro" if read else "?mode=rwc"), uri=True, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            if not read:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if not read:
                db.commit()
        finally:
            db.close()


def _guide_hash(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()


def _project(original, rules, target):
    text = original.decode("utf-8") if original else ""
    nl = "\r\n" if "\r\n" in text else "\n"
    body = nl.join("- " + item.strip() for item in rules) + nl
    tag = START + _guide_hash(body) + " -->" + nl
    block = tag + body + END
    if START not in text and END not in text:
        if not text and target == "cursor":
            text = "---\nalwaysApply: true\n---\n"
        return (text + (nl * 2 if text else "") + block + nl).encode()
    first = text.find(START)
    last = text.find(END)
    if first < 0 or first >= last or text.count(START) != 1 or text.count(END) != 1:
        raise KitError(f"Ambiguous generated block in {target}. Review it manually.")
    old_tag, _, old_body = text[first:last].partition(nl)
    if old_tag != START + _guide_hash(old_body) + " -->":
        raise KitError(f"Edited generated block in {target}. Move edits outside the markers before syncing.")
    return (text[:first] + block + text[last + len(END):]).encode()


def guide_changes(ws):
    plan = {}
    for name in ws.config["targets"]:
        rel = TARGETS[name]
        path = confined(ws.root, rel)
        before = path.read_bytes() if path.exists() else None
        after = _project(before, ws.config["instructions"], name)
        if before != after:
            plan[rel] = (before, after)
    return plan


def project_guides(ws, apply=False):
    plan = guide_changes(ws)
    if apply:
        for rel, (before, after) in plan.items():
            replace_file(confined(ws.root, rel), after, before)
    return list(plan)


def policy_matches(ws, paths, category):
    return sorted({p for p in paths for pat in ws.config["policy"][category]
                   if fnmatch.fnmatchcase(p.lower(), pat.lower())
                   or ("/" not in pat and fnmatch.fnmatchcase(p.split("/")[-1].lower(), pat.lower()))})


def route(ws, prompt, paths):
    """Recommend a capability budget. Never select a vendor or start a model."""
    paths = [p.replace("\\", "/") for p in paths]
    for path in paths:
        confined(ws.root, path)
    blocked = policy_matches(ws, paths, "deny")
    review = policy_matches(ws, paths, "review")
    if blocked or review:
        tier, why = "review", "denied path" if blocked else "review path"
    elif (len({p.split("/")[0] for p in paths}) >= 3 or
          re.search(r"deadlock|migration|architecture|concurrency|race condition|并发|死锁|架构|迁移", prompt, re.I)):
        tier, why = "deep", "cross-component or architectural change"
    elif paths and all(p.endswith((".md", ".txt", ".rst")) for p in paths):
        tier, why = "quick", "documentation only"
    else:
        tier, why = "standard", "bounded implementation"
    return {"tier": tier, "label": ws.config["routing"][tier], "reason": why,
            "blocked": blocked, "review": review}
