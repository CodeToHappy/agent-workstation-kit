"""Small CLI. Commands return JSON for scripts and readable text for people."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from .jobs import check, close, gate, handoff, list_tasks, note, start, stats
from .memory import Memory
from .project import KitError, Workspace, project_guides, route
from .privacy import audit


def _ws(path):
    return Workspace(path or Path.cwd())


def main(argv=None):
    parser = argparse.ArgumentParser(prog="workkit")
    parser.add_argument("--path", default=".", help="project checkout, default is current directory")
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("init")
    guide = subs.add_parser("guides"); guide.add_argument("--apply", action="store_true")
    r = subs.add_parser("route"); r.add_argument("prompt"); r.add_argument("paths", nargs="*")
    task = subs.add_parser("task")
    task_sub = task.add_subparsers(dest="action", required=True)
    for action in ("list",):
        task_sub.add_parser(action)
    new = task_sub.add_parser("start"); new.add_argument("id"); new.add_argument("title"); new.add_argument("--owner", default=os.getenv("USER") or "operator")
    for action in ("inspect","handoff","gate","close"):
        p = task_sub.add_parser(action); p.add_argument("id"); p.add_argument("--remove", action="store_true")
    n = task_sub.add_parser("note"); n.add_argument("id"); n.add_argument("kind"); n.add_argument("body")
    task_sub.add_parser("stats")
    c = task_sub.add_parser("check"); c.add_argument("id"); c.add_argument("command", nargs=argparse.REMAINDER)
    mem = subs.add_parser("memory")
    mem_sub = mem.add_subparsers(dest="action", required=True)
    q = mem_sub.add_parser("search"); q.add_argument("query"); q.add_argument("--limit", type=int, default=5); q.add_argument("--history", action="store_true")
    g = mem_sub.add_parser("get"); g.add_argument("slug")
    s = mem_sub.add_parser("store"); s.add_argument("slug"); s.add_argument("description"); s.add_argument("body"); s.add_argument("--layer", default="M5"); s.add_argument("--supersedes", default="")
    aud = subs.add_parser("audit"); aud.add_argument("--history", action="store_true"); aud.add_argument("--staged", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            print(json.dumps({"root": str(Workspace.init(args.path).root)})); return 0
        ws = _ws(args.path)
        if args.command == "guides": result = project_guides(ws, args.apply)
        elif args.command == "route": result = route(ws, args.prompt, args.paths)
        elif args.command == "audit": result = audit(ws.root, history=args.history, staged=args.staged)
        elif args.command == "memory":
            memory = Memory(ws.state / "memory")
            result = (memory.search(args.query, args.limit, args.history) if args.action == "search"
                      else memory.read(args.slug) if args.action == "get"
                      else memory.store(args.slug, args.description, args.body, layer=args.layer, supersedes=args.supersedes))
        else:
            if args.action == "list": result = list_tasks(ws)
            elif args.action == "start": result = start(ws, args.id, args.title, args.owner)
            elif args.action == "inspect": result = inspect(ws, args.id)
            elif args.action == "note": result = note(ws, args.id, args.kind, args.body)
            elif args.action == "handoff": result = handoff(ws, args.id)
            elif args.action == "gate": result = gate(ws, args.id)
            elif args.action == "close": result = close(ws, args.id, remove=args.remove)
            elif args.action == "check": result = check(ws, args.id, args.command)
            elif args.action == "stats": result = stats(ws)
            print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except KitError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr); return 2


if __name__ == "__main__":
    raise SystemExit(main())
