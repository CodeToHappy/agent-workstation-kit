"""Opt-in, project-only client integration. No home writes or trust changes."""
import json
import tomllib

from .privacy import categories
from .project import DATA, KitError, confined, guide_changes, replace_file

CLIENTS = {
    "codex": ".codex/config.toml", "claude": ".mcp.json", "cursor": ".cursor/mcp.json",
    "gemini": ".gemini/settings.json", "copilot": ".vscode/mcp.json",
}
HOOKS = {"codex": ".codex/hooks.json", "claude": ".claude/settings.json"}
SKILLS = {"codex": ".agents", "claude": ".claude", "gemini": ".gemini",
          "cursor": ".cursor", "copilot": ".github"}
EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PreCompact")
ENTRY = {"command": "workkit", "args": ["mcp"]}


def _config(name, before, *, hooks=False):
    source = before.decode("utf-8-sig") if before else ""
    if categories(source):
        raise KitError("Move sensitive settings out of project files before connecting.")
    try:
        if name == "codex" and not hooks:
            servers = tomllib.loads(source).get("mcp_servers", {})
            if not isinstance(servers, dict):
                raise TypeError
            if "workkit" in servers:
                if servers["workkit"] != ENTRY:
                    raise KitError("Existing Workkit MCP settings differ. Review the project config.")
                return before
            updated = source.rstrip() + '\n\n[mcp_servers.workkit]\ncommand = "workkit"\nargs = ["mcp"]\n'
            tomllib.loads(updated)
            return updated.encode()
        config = json.loads(source) if source else {}
        if not isinstance(config, dict):
            raise TypeError
        if hooks:
            events = config.setdefault("hooks", {})
            if not isinstance(events, dict):
                raise TypeError
            changed = False
            for event in EVENTS:
                groups = events.setdefault(event, [])
                if not isinstance(groups, list):
                    raise TypeError
                item = {"hooks": [{"type": "command", "command": "workkit hook", "timeout": 15}]}
                if event == "PreToolUse":
                    item["matcher"] = "^(Edit|Write|MultiEdit|NotebookEdit|apply_patch)$"
                if item not in groups:
                    groups.append(item)
                    changed = True
            if not changed:
                return before
        else:
            servers = config.setdefault("servers" if name == "copilot" else "mcpServers", {})
            if not isinstance(servers, dict):
                raise TypeError
            entry = {**ENTRY, "type": "stdio"} if name in ("claude", "copilot") else ENTRY
            if "workkit" in servers:
                if servers["workkit"] != entry:
                    raise KitError("Existing Workkit MCP settings differ. Review the project config.")
                return before
            servers["workkit"] = entry
        return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()
    except (TypeError, ValueError) as exc:
        raise KitError("Cannot merge client settings. Use valid JSON or TOML without conflicting entries.") from exc


def install(ws, *, apply=False):
    plan = guide_changes(ws)
    skill = (DATA / "handoff.md").read_bytes()
    for client in ws.config["targets"]:
        for rel in [CLIENTS[client], HOOKS.get(client), SKILLS[client] + "/skills/workkit/SKILL.md"]:
            if not rel:
                continue
            path = confined(ws.root, rel)
            before = path.read_bytes() if path.exists() else None
            if rel.endswith("SKILL.md"):
                if before not in (None, skill):
                    raise KitError("Existing Workkit skill has manual edits.")
                after = skill
            else:
                after = _config(client, before, hooks=rel == HOOKS.get(client))
            if before != after:
                plan[rel] = (before, after)
    if apply:
        for rel, (before, after) in plan.items():
            replace_file(confined(ws.root, rel), after, before)
    return list(plan)
