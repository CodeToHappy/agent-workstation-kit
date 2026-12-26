"""Git task isolation, handoff and evidence bound to an exact pair of commits."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from .language import LABELS
from .privacy import audit, clean_text
from .project import KitError, confined, git, git_call, identity, now, policy_matches, repository

KINDS = ("fact", "decision", "rejected", "next", "evidence")


def _path(ws, task):
    return confined(ws.root.parent, f"{ws.root.name}.workkit/{identity(task)}")


def _row(db, task, *, active=True):
    row = db.execute("SELECT * FROM tasks WHERE id=?", (identity(task),)).fetchone()
    if row is None or (active and row["closed"]):
        raise KitError("Unknown or closed task. Check task list.")
    return dict(row)


def start(ws, task, title, owner):
    """Use the current local branch of the primary checkout, never guess a branch."""
    path = _path(ws, task)
    title, owner = clean_text(title, 140), clean_text(owner, 64)
    base = git(ws.root, "branch", "--show-current")
    if not base:
        raise KitError("Switch the primary checkout to a named branch first.")
    clean_text(task, 64)
    clean_text(base)
    oid = git(ws.root, "rev-parse", "--verify", "refs/heads/" + base)
    with ws.db() as db:
        if path.exists() or db.execute("SELECT 1 FROM tasks WHERE id=?", (task,)).fetchone():
            raise KitError("Task or directory already exists. Pick a new identifier.")
        db.execute("INSERT INTO tasks(id,title,owner,base,start_oid,created) VALUES (?,?,?,?,?,?)",
                   (task, title, owner, base, oid, now()))
        git(ws.root, "worktree", "add", "-q", "-b", "kit/" + task, str(path), oid)
    return {"id": task, "branch": "kit/" + task, "base": base, "path": str(path), "owner": owner}


def list_tasks(ws, all_tasks=False):
    with ws.db(read=True) as db:
        query = "SELECT id,title,owner,base,created,closed FROM tasks"
        if not all_tasks:
            query += " WHERE closed IS NULL"
        return [dict(r) for r in db.execute(query + " ORDER BY created,id")]


def inspect(ws, task):
    with ws.db(read=True) as db:
        item = _row(db, task)
    path = _path(ws, item["id"])
    if not path.is_dir() or repository(path) != ws.root:
        raise KitError("Checkout is missing or belongs to another repository.")
    if git(path, "branch", "--show-current") != "kit/" + item["id"]:
        raise KitError("Unexpected task branch. Restore the branch before continuing.")
    return {**item, "path": str(path), "oid": git(path, "rev-parse", "HEAD"),
            "base_oid": git(ws.root, "rev-parse", "--verify", "refs/heads/" + item["base"]),
            "dirty": bool(git(path, "status", "--porcelain=v1", "-uall"))}


def note(ws, task, kind, body):
    if kind not in KINDS:
        raise KitError("Unknown note type.")
    body = clean_text(body)
    with ws.db() as db:
        item = _row(db, task)
        db.execute("INSERT INTO notes(task,kind,body,created) VALUES (?,?,?,?)",
                   (item["id"], kind, body, now()))
    return {"task": item["id"], "recorded": kind}


def handoff(ws, task, lang="en"):
    """Emit the last two entries per category, never a transcript or test log."""
    with ws.db(read=True) as db:
        item = _row(db, task, active=False)
        key = item["id"]
        def label(text):
            return LABELS.get(text, text) if lang == "zh-CN" else text

        lines = [f"# {key} · {item['title']}", f"{label('Owner')} {item['owner']} · {label('Base')} {item['base']}"]
        for kind in KINDS:
            rows = db.execute("SELECT body FROM notes WHERE task=? AND kind=? ORDER BY id DESC LIMIT 2",
                              (key, kind)).fetchall()
            if rows:
                lines.extend(["", "## " + label(kind.title())] + ["- " + r[0] for r in reversed(rows)])
        run = db.execute("SELECT oid,accepted FROM runs WHERE task=? ORDER BY id DESC LIMIT 1", (key,)).fetchone()
        if run:
            verdict = label("passed" if run["accepted"] else "failed")
            lines += ["", f"{label('Last check')} {run['oid'][:12]} {verdict}"]
        if item["closed"]:
            lines.append(label("Archived") + " " + item["closed"])
    return "\n".join(lines)


def _plan(ws, task):
    state = inspect(ws, task)
    head, base = state["oid"], state["base_oid"]
    reasons = []
    if state["dirty"]:
        reasons.append("dirty worktree")
    if head == base:
        reasons.append("no changes")
    if git_call(ws.root, "merge-base", "--is-ancestor", base, head, check=False).returncode:
        reasons.append("base moved")
    changed = git_call(ws.root, "diff", "--name-only", "--no-renames", "-z", base, head).stdout
    paths = [p.decode("utf-8") for p in changed.split(b"\0") if p]
    if not paths and "no changes" not in reasons:
        reasons.append("no changes")
    if policy_matches(ws, paths, "deny"):
        reasons.append("denied path")
    if paths and not audit(ws.root, ref=head, restrict=set(paths))["ok"]:
        reasons.append("privacy check")
    return state, paths, reasons


def check(ws, task, command, timeout=120):
    """Run a trusted operator's explicit argv locally, without a shell or captured logs."""
    if not command or not 1 <= timeout <= 3600:
        raise KitError("Supply a check command and a timeout of 1 to 3600 seconds.")
    before, _, reasons = _plan(ws, task)
    if reasons:
        raise KitError("Cannot check this checkout. " + ", ".join(reasons))
    start_time = time.monotonic()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith("GIT_") and name not in {"GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_ALLOW_PROTOCOL"}:
            env.pop(name)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        result = subprocess.run(command, cwd=before["path"], timeout=timeout, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        code = result.returncode
    except subprocess.TimeoutExpired:
        code = 124
    except OSError:
        code = 127
    elapsed = round(time.monotonic() - start_time, 3)
    accepted = False
    try:
        after = inspect(ws, task)
        accepted = code == 0 and not after["dirty"] and all(
            after[k] == before[k] for k in ("oid", "base_oid"))
    except KitError:
        pass
    with ws.db() as db:
        _row(db, task)
        db.execute("INSERT INTO runs(task,oid,base_oid,code,seconds,created,accepted) VALUES (?,?,?,?,?,?,?)",
                   (before["id"], before["oid"], before["base_oid"], code, elapsed, now(), int(accepted)))
    return {"id": before["id"], "oid": before["oid"], "base_oid": before["base_oid"],
            "code": code, "seconds": elapsed, "accepted": accepted}


def approve(ws, task, oid):
    state, _, reasons = _plan(ws, task)
    if reasons or oid != state["oid"]:
        raise KitError("Review the clean current revision and its base before recording a decision.")
    with ws.db() as db:
        _row(db, task)
        db.execute("UPDATE tasks SET review_oid=?,review_base=? WHERE id=?",
                   (oid, state["base_oid"], task))
    return {"approved": oid, "base_oid": state["base_oid"]}


def gate(ws, task):
    state, paths, reasons = _plan(ws, task)
    review = policy_matches(ws, paths, "review")
    if review and (state["review_oid"], state["review_base"]) != (state["oid"], state["base_oid"]):
        reasons.append("review")
    with ws.db(read=True) as db:
        last = db.execute("SELECT * FROM runs WHERE task=? ORDER BY id DESC LIMIT 1", (state["id"],)).fetchone()
    if not last or not last["accepted"] or any(last[k] != state[k] for k in ("oid", "base_oid")):
        reasons.append("missing or stale check")
    return {"id": state["id"], "oid": state["oid"], "base_oid": state["base_oid"],
            "ready": not reasons, "reasons": reasons, "review": review, "changed": len(paths)}


def close(ws, task, *, remove=False):
    """Archive by default. A requested cleanup only removes a clean merged worktree."""
    state = inspect(ws, task)
    with ws.db() as db:
        _row(db, task)
        if remove:
            path = Path(state["path"])
            if state["dirty"] or git_call(ws.root, "merge-base", "--is-ancestor", state["oid"],
                                           state["base_oid"], check=False).returncode:
                raise KitError("Keep this worktree until its changes are clean and merged.")
            if git(path, "ls-files", "--others", "--ignored", "--exclude-standard"):
                raise KitError("The checkout contains ignored files. Preserve them before removal.")
            git(ws.root, "worktree", "remove", str(path))
        db.execute("UPDATE tasks SET closed=? WHERE id=?", (now(), task))
    return {"archived": state["id"], "removed": remove, "branch_kept": True}


def stats(ws):
    with ws.db(read=True) as db:
        tasks, closed = db.execute("SELECT count(*),count(closed) FROM tasks").fetchone()
        runs, passed, seconds = db.execute("SELECT count(*),sum(accepted),sum(seconds) FROM runs").fetchone()
        return {"open": tasks - closed, "closed": closed, "checks": runs,
                "accepted": passed or 0, "seconds": round(seconds or 0, 3)}
