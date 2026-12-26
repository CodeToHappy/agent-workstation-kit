"""Read-only, project-bound MCP over stdio. No socket, auth store or shell."""
import json
import sqlite3

from . import __version__, jobs
from .context import MAX_INPUT, context, resume
from .memory import Memory
from .privacy import categories
from .project import KitError

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
TOOLS = {
    "task_list": ("List active work in this project.", (), ()),
    "task_resume": ("Read decisions, next steps and the live gate for a task.", (), ("task",)),
    "memory_search": ("Find local project notes. Returns short excerpts of current versions.", ("query",), ("file",)),
    "memory_read": ("Read original evidence and successor information.", ("slug",), ()),
    "memory_review": ("List rules needing review and recurring incidents.", (), ()),
    "project_context": ("Return relevant memory hints for a prompt or file.", (), ("prompt", "file")),
}


def _specs():
    for name, (description, required, optional) in TOOLS.items():
        yield {"name": name, "description": description, "annotations": {"readOnlyHint": True},
               "inputSchema": {"type": "object", "required": list(required), "additionalProperties": False,
                               "properties": {key: {"type": "string", "maxLength": 1500}
                                              for key in required + optional}}}


def _call(ws, cwd, name, args, lang):
    if name == "task_list":
        return jobs.list_tasks(ws)[:50]
    if name == "task_resume":
        return resume(ws, cwd, args.get("task", ""), lang)
    if name == "project_context":
        return context(ws, args.get("prompt", ""), args.get("file", ""))
    mem = Memory(ws.state / "memory")
    if name == "memory_read":
        row = mem.read(args["slug"])
        row["truncated"] = len(row["body"]) > 8000
        row["body"] = row["body"][:8000]
        return row
    if name == "memory_search":
        rows = mem.search(args["query"], limit=5, path=args.get("file", ""))
        for row in rows:
            row["body"] = row["body"][:400]
        return rows
    return mem.review()


def serve(ws, cwd, source, output, lang="en"):
    initialized = False

    def reply(request_id, value=None, *, code=0, message=""):
        answer = {"jsonrpc": "2.0", "id": request_id}
        if code:
            answer["error"] = {"code": code, "message": message}
        else:
            answer["result"] = value
        output.write(json.dumps(answer, ensure_ascii=False) + "\n")
        output.flush()

    while raw := source.readline(MAX_INPUT + 1):
        if len(raw) > MAX_INPUT:
            while raw and not raw.endswith("\n"):
                raw = source.readline(MAX_INPUT + 1)
            reply(None, code=-32600, message="Request too large")
            continue
        try:
            request = json.loads(raw)
        except (ValueError, RecursionError):
            reply(None, code=-32700, message="Invalid JSON")
            continue
        if (not isinstance(request, dict) or request.get("jsonrpc") != "2.0"
                or not isinstance(request.get("method"), str)):
            reply(None, code=-32600, message="Invalid request")
            continue
        if "id" not in request:
            continue
        rid, method, params = request["id"], request["method"], request.get("params", {})
        if not isinstance(params, dict):
            reply(rid, code=-32602, message="Expected an object")
        elif method == "initialize":
            version = params.get("protocolVersion")
            initialized = True
            reply(rid, {"protocolVersion": version if version in VERSIONS else VERSIONS[0],
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": "workkit", "version": __version__}})
        elif method == "ping":
            reply(rid, {})
        elif not initialized:
            reply(rid, code=-32002, message="Initialize first")
        elif method == "tools/list":
            reply(rid, {"tools": list(_specs())})
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments", {})
            if not isinstance(name, str) or name not in TOOLS or not isinstance(args, dict):
                reply(rid, code=-32602, message="Invalid tool call")
                continue
            _, required, optional = TOOLS[name]
            if (set(required) - args.keys() or args.keys() - set(required + optional)
                    or any(not isinstance(s, str) or len(s) > 1500 for s in args.values())):
                reply(rid, code=-32602, message="Invalid tool arguments")
                continue
            try:
                text = json.dumps(_call(ws, cwd, name, args, lang), ensure_ascii=False)
                if len(text) > 32000 or categories(text):
                    raise KitError("Result too large or sensitive")
                reply(rid, {"content": [{"type": "text", "text": text}], "isError": False})
            except (OSError, ValueError, KitError, sqlite3.Error):
                reply(rid, {"content": [{"type": "text", "text": "Check the task or memory ID and local data."}],
                            "isError": True})
        else:
            reply(rid, code=-32601, message="Method not found")
